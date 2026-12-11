"""StateGraph: redactor -> evaluador -> (1 revisión máx.) -> HITL -> publicador."""
from __future__ import annotations

import operator
from typing import Annotated, Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from .llm import LLM
from .nodes import crear_nodos
from .rag import Indice

MAX_REVISIONES = 1


class Estado(TypedDict, total=False):
    tema: str
    contexto: str
    borrador: str
    veredicto: dict
    revisiones: int
    aprobado_humano: bool
    resultado_publicacion: str
    costos: Annotated[list, operator.add]


def ruta_post_evaluacion(estado: Estado) -> str:
    if estado["veredicto"]["aprobado"]:
        return "hitl"
    if estado.get("revisiones", 0) < MAX_REVISIONES:
        return "redactor"
    return END  # rechazado por segunda vez: el borrador queda en el estado


def ruta_post_hitl(estado: Estado) -> str:
    return "publicador" if estado.get("aprobado_humano") else END


def construir_grafo(llm: LLM, indice: Indice, publicar: Callable[[str], str], checkpointer=None):
    n = crear_nodos(llm, indice, publicar)
    g = StateGraph(Estado)
    for nombre, fn in n.items():
        g.add_node(nombre, fn)
    g.add_edge(START, "redactor")
    g.add_edge("redactor", "evaluador")
    g.add_conditional_edges("evaluador", ruta_post_evaluacion, {"hitl": "hitl", "redactor": "redactor", END: END})
    g.add_conditional_edges("hitl", ruta_post_hitl, {"publicador": "publicador", END: END})
    g.add_edge("publicador", END)
    return g.compile(checkpointer=checkpointer)
