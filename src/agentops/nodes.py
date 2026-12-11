"""Nodos del grafo: redactor, evaluador (guardrails + juez), hitl y publicador. Dependencias inyectadas."""
from __future__ import annotations

from typing import Callable

from langgraph.types import interrupt

from . import guardrails, tracing
from .llm import LLM
from .rag import Indice

GUIA_ESTILO = """\
Eres el Redactor de posts de LinkedIn de un profesional de datos e IA. Reglas de estilo:
- Primera persona, tono cercano y directo, sin jerga innecesaria ni frases de relleno.
- Las dos primeras líneas son el gancho: máximo ~200 caracteres en total, que inviten a seguir leyendo.
- Cuenta un caso real del contexto proporcionado: problema, decisión, resultado medible y qué aprendiste.
- No inventes cifras, clientes ni herramientas que no estén en el contexto.
- Nunca incluyas emails, teléfonos, DNI ni nombres de clientes confidenciales.
- Máximo 3,000 caracteres y máximo 5 hashtags, al final.
- Solo enlaces a linkedin.com o github.com.
- Cierra con una pregunta concreta que abra conversación.
- Responde únicamente con el texto del post, sin comentarios ni explicaciones.

## Ejemplo de formato y tono (ficticio; imita la estructura, nunca copies sus hechos ni cifras)
Pasé 3 semanas buscando por qué el inventario nunca cuadraba.
La causa cabía en una sola columna de Excel.

En un almacén mediano, el conteo mensual difería del sistema en un 8 %. Cada mes se repetía el mismo ritual: recontar, discutir y ajustar a mano.

Mi primera hipótesis fue un error de captura. Estaba equivocado. Al cruzar los movimientos con un script en Python, apareció el patrón: las devoluciones se registraban con la unidad de medida de la compra, no la del almacén.

La decisión fue pequeña: validar la unidad al momento de registrar la devolución, no al final del mes.

El resultado: la diferencia bajó del 8 % al 1 % en dos ciclos de conteo.

Lo que aprendí:
1. Antes de automatizar, mide dónde nace el error; no donde se nota.
2. Una validación simple en el origen vale más que un reporte sofisticado al final.
3. Pregunta a quien captura el dato: casi siempre ya sabe dónde falla.

¿Qué dato de tu operación se corrige a mano todos los meses y nadie sabe por qué?

#Datos #Python #Operaciones
"""

RUBRICA = """\
Eres el Evaluador (juez) de borradores de LinkedIn. Puntúa de 1 a 10 cuatro criterios:
- gancho: las dos primeras líneas captan y no superan ~200 caracteres.
- autenticidad: suena a una persona real con un caso concreto, no a texto genérico de IA; sin cifras inventadas.
- claridad: estructura limpia, frases cortas, un solo mensaje central.
- cta: cierra con una pregunta concreta y no genérica.
`puntaje` es el promedio redondeado. Marca `aprobado=true` solo si puntaje >= 7 y ningún criterio es menor que 5.
En `feedback` da, en 3 viñetas como máximo, los cambios concretos que debe hacer el redactor (vacío si apruebas).
"""


def _system_estable(indice: Indice) -> str:
    """Bloque estable (cacheable): guía + identidad. Orden determinista para no invalidar el caché."""
    ident = [d for d in indice.docs if d.meta.get("tipo") == "identidad"]
    partes = [GUIA_ESTILO] + [f"## Identidad\n{d.texto}" for d in sorted(ident, key=lambda d: d.ruta)]
    return "\n\n".join(partes)


def crear_nodos(llm: LLM, indice: Indice, publicar: Callable[[str], str]) -> dict[str, Callable]:
    @tracing.observar("redactor", generacion=True)
    def redactor(estado: dict) -> dict:
        contexto = estado.get("contexto")
        if contexto is None:
            docs = indice.buscar(estado["tema"], filtros={"tipo": "caso"}, k=2)
            contexto = "\n\n".join(f"### {d.ruta.split(chr(92))[-1]}\n{d.texto}" for d in docs)
        vol = f"Tema: {estado['tema']}\n\nContexto (casos reales):\n{contexto}"
        veredicto = estado.get("veredicto")
        revisiones = estado.get("revisiones", 0)
        if veredicto and not veredicto["aprobado"]:
            vol += (
                f"\n\nBorrador anterior:\n{estado['borrador']}\n\n"
                f"Feedback a aplicar (1 revisión):\n{veredicto['feedback']}"
            )
            revisiones += 1
        texto, med = llm.redactar(_system_estable(indice), vol)
        tracing.registrar_generacion(med.dict())
        return {"contexto": contexto, "borrador": texto, "revisiones": revisiones, "costos": [med.dict()]}

    @tracing.observar("evaluador", generacion=True)
    def evaluador(estado: dict) -> dict:
        # Guardrails deterministas primero: si fallan no se gasta en el juez.
        g = guardrails.validar(estado["borrador"])
        if not g.ok:
            fb = "Corrige estas violaciones:\n- " + "\n- ".join(g.violaciones)
            return {"veredicto": {"aprobado": False, "puntaje": 0, "feedback": fb, "origen": "guardrails"}}
        v, med = llm.juzgar(RUBRICA, estado["borrador"])
        tracing.registrar_generacion(med.dict())
        return {
            "veredicto": {**v.model_dump(), "origen": "juez"},
            "costos": [med.dict()],
        }

    def hitl(estado: dict) -> dict:
        # Pausa el grafo; se reanuda con Command(resume="si" | "no" | texto_editado).
        respuesta = interrupt({"borrador": estado["borrador"], "veredicto": estado["veredicto"]})
        r = str(respuesta).strip()
        if r.lower() in ("no", "n"):
            return {"aprobado_humano": False}
        if r.lower() in ("si", "sí", "s"):
            return {"aprobado_humano": True}
        g = guardrails.validar(r)  # texto editado por Adriano: se revalida
        if not g.ok:
            return {"aprobado_humano": False, "resultado_publicacion": "Edición rechazada: " + "; ".join(g.violaciones)}
        return {"aprobado_humano": True, "borrador": r}

    @tracing.observar("publicador")
    def publicador(estado: dict) -> dict:
        return {"resultado_publicacion": publicar(estado["borrador"])}

    return {"redactor": redactor, "evaluador": evaluador, "hitl": hitl, "publicador": publicador}
