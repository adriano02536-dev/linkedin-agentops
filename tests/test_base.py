import numpy as np
import pytest

from agentops import config, guardrails
from agentops.rag import Indice, cargar_documentos


def _hook(post_ok="Aprendí algo hoy.\nLo cuento en este post."):
    return post_ok


def test_post_valido():
    assert guardrails.validar(_hook()).ok


def test_email_y_telefono():
    r = guardrails.validar("Hola\nmundo carla@ejemplo.com y 999 888 777")
    assert not r.ok and len(r.violaciones) == 2


def test_dni():
    assert not guardrails.validar("Hola\nmi DNI es 12345678").ok


def test_hashtags_y_longitud():
    assert not guardrails.validar("Hola\n" + " ".join(f"#t{i}" for i in range(6))).ok
    assert not guardrails.validar("a\n" + "x" * 3001).ok


def test_url_lista_blanca():
    assert guardrails.validar("Hola\nver https://github.com/x/y").ok
    assert not guardrails.validar("Hola\nver https://malo.com/x").ok


def test_cliente_confidencial(monkeypatch):
    monkeypatch.setenv("CLIENTES_CONFIDENCIALES", "Acme")
    assert not guardrails.validar("Hola\ntrabajé con ACME").ok


def test_gancho_largo():
    assert not guardrails.validar("x" * 230 + "\notra").ok


def test_enmascarar():
    m = guardrails.enmascarar_pii("a@b.com 999 888 777 DNI 12345678")
    assert "@" not in m and "[EMAIL]" in m and "[TELEFONO]" in m


# --- RAG con embedder falso (sin red) ---
def _fake(textos):
    vocab = ["reportes", "manuales", "mentor"]
    return np.array([[t.lower().count(w) + 0.01 for w in vocab] for t in textos], dtype=np.float32)


def test_rag_filtro_y_semantica():
    idx = Indice(cargar_documentos(config.DATOS_EJEMPLO), _fake)
    r = idx.buscar("reportes semanales", filtros={"tipo": "caso"}, k=1)
    assert "reportes" in r[0].texto.lower()
    assert all(d.meta["tipo"] == "caso" for d in idx.buscar("x", {"tipo": "caso"}, k=5))


def test_rag_contacto_sin_email():
    idx = Indice(cargar_documentos(config.DATOS_EJEMPLO), _fake)
    c = idx.buscar("mentor", filtros={"tipo": "contacto"})[0]
    assert "@" not in c.texto and "Carla" in c.texto


def test_rag_excluye_no_publicos(tmp_path):
    (tmp_path / "a.md").write_text("---\ntipo: caso\npublico: false\n---\nsecreto", encoding="utf-8")
    assert Indice(cargar_documentos(tmp_path), _fake).docs == []
