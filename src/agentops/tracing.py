"""Trazabilidad con Langfuse Cloud. Si no hay llaves en .env, todo es un no-op (los tests no usan red)."""
from __future__ import annotations

import functools
import os

from .guardrails import enmascarar_pii


def activo() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def _mascara(data=None, **_kwargs):
    """Aplica enmascarar_pii a cualquier cadena dentro de entradas/salidas antes de enviarlas."""
    if isinstance(data, str):
        return enmascarar_pii(data)
    if isinstance(data, dict):
        return {k: _mascara(data=v) for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        return [_mascara(data=v) for v in data]
    return data


def iniciar() -> None:
    """Crea el cliente global de Langfuse con la máscara de PII (llamar una vez al arrancar la CLI)."""
    if not activo():
        return
    from langfuse import Langfuse

    Langfuse(mask=_mascara)


def observar(nombre: str, generacion: bool = False):
    """Decorador de nodo: observación en Langfuse si hay llaves; si no, devuelve la función intacta."""

    def deco(fn):
        if not activo():
            return fn
        from langfuse import observe

        return observe(name=nombre, as_type="generation" if generacion else "span")(fn)

    return deco


def registrar_generacion(medicion: dict) -> None:
    """Adjunta modelo, tokens y costo a la observación actual."""
    if not activo():
        return
    from langfuse import get_client

    get_client().update_current_generation(
        model=medicion["modelo"],
        usage_details={
            "input": medicion["entrada"],
            "output": medicion["salida"],
            "cache_creation_input_tokens": medicion["cache_escritura"],
            "cache_read_input_tokens": medicion["cache_lectura"],
        },
        cost_details={"total": medicion["costo_usd"]},
    )


def vaciar() -> None:
    if activo():
        from langfuse import get_client

        get_client().flush()
