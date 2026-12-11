"""Ruteo del grafo con LLM falso y embedder falso: sin red ni tokens."""
import numpy as np
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from agentops.graph import construir_grafo
from agentops.llm import Criterios, Medicion, Veredicto, costo_usd
from agentops.rag import Documento, Indice

POST_OK = "Automatizar un reporte me ahorró 6 horas.\nLo que aprendí:\n- medir antes\n¿Qué reporte automatizarías primero?"


def _med(nodo):
    return Medicion(nodo, "m", 10, 5, 0, 0, 0.001, 0.01)


def _veredicto(ok):
    return Veredicto(aprobado=ok, puntaje=8 if ok else 4, criterios=Criterios(gancho=7, autenticidad=7, claridad=7, cta=7),
                     feedback="" if ok else "Mejora el gancho")


class LLMFalso:
    def __init__(self, aprobaciones, textos=None):
        self.aprobaciones = list(aprobaciones)
        self.textos = list(textos or [POST_OK] * 5)
        self.redactados = 0
        self.juicios = 0

    def redactar(self, system_estable, volatil):
        self.redactados += 1
        return self.textos.pop(0), _med("redactor")

    def juzgar(self, rubrica, borrador):
        self.juicios += 1
        return _veredicto(self.aprobaciones.pop(0)), _med("evaluador")


def _indice():
    docs = [Documento("c1.md", "caso uno", {"tipo": "caso"}), Documento("i.md", "identidad", {"tipo": "identidad"})]
    return Indice(docs, lambda t: np.ones((len(t), 3), dtype=np.float32))


def _correr(llm, resume=None):
    publicados = []
    g = construir_grafo(llm, _indice(), lambda t: publicados.append(t) or "ok-dry-run", MemorySaver())
    cfg = {"configurable": {"thread_id": "t"}}
    r = g.invoke({"tema": "reportes"}, cfg)
    if resume is not None and "__interrupt__" in r:
        r = g.invoke(Command(resume=resume), cfg)
    return r, publicados


def test_aprobado_pausa_en_hitl_y_publica_al_aceptar():
    llm = LLMFalso([True])
    r, pub = _correr(llm, resume="si")
    assert llm.redactados == 1 and r["resultado_publicacion"] == "ok-dry-run" and pub == [POST_OK]


def test_aprobado_sin_reanudar_se_detiene_en_hitl():
    r, pub = _correr(LLMFalso([True]))
    assert "__interrupt__" in r and pub == []


def test_humano_rechaza_no_publica():
    r, pub = _correr(LLMFalso([True]), resume="no")
    assert pub == [] and r["aprobado_humano"] is False


def test_rechazado_hace_una_revision_y_luego_aprueba():
    llm = LLMFalso([False, True])
    r, pub = _correr(llm, resume="si")
    assert llm.redactados == 2 and r["revisiones"] == 1 and pub


def test_rechazado_dos_veces_termina_sin_publicar():
    llm = LLMFalso([False, False])
    r, pub = _correr(llm, resume="si")
    assert llm.redactados == 2 and llm.juicios == 2 and pub == [] and "__interrupt__" not in r


def test_guardrail_fallido_no_gasta_juez():
    malo = "Escríbeme a alguien@correo.com\n" + "x" * 10
    llm = LLMFalso([True], textos=[malo, POST_OK])
    r, _ = _correr(llm, resume="si")
    assert llm.juicios == 1 and llm.redactados == 2


def test_edicion_invalida_del_humano_no_publica():
    r, pub = _correr(LLMFalso([True]), resume="contacto: yo@mail.com")
    assert pub == []


def test_costos_se_acumulan_y_costo_usd_incluye_cache():
    r, _ = _correr(LLMFalso([True]), resume="si")
    assert len(r["costos"]) == 2

    class U:
        input_tokens = 1000
        output_tokens = 1000
        cache_creation_input_tokens = 1000
        cache_read_input_tokens = 1000

    # Opus 5.5: 1000*4 + 1000*4*1.25 + 1000*0.20 + 1000*20 = 29200 -> 0.0292
    assert abs(costo_usd(U, "claude-opus-5-5") - 0.0292) < 1e-9


def test_system_estable_supera_minimo_cacheable():
    """Opus/Haiku 5.5 no cachean prefijos < 512 tokens (~4 chars/token): guarda margen."""
    from agentops.nodes import GUIA_ESTILO

    # Medido: guía (1,887 chars) + identidad = 943 tokens (~2.4 chars/token en español); mínimo 512.
    assert len(GUIA_ESTILO) >= 1500
