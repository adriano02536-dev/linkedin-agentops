"""Cliente Anthropic: prompt caching, fallback del servidor, juez estructurado y costo desde `usage`."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Protocol

import anthropic
from pydantic import BaseModel, Field

from . import config


class Criterios(BaseModel):
    gancho: int = Field(ge=1, le=10)
    autenticidad: int = Field(ge=1, le=10)
    claridad: int = Field(ge=1, le=10)
    cta: int = Field(ge=1, le=10)


class Veredicto(BaseModel):
    aprobado: bool
    puntaje: int = Field(ge=1, le=10)
    criterios: Criterios
    feedback: str


@dataclass
class Medicion:
    nodo: str
    modelo: str
    entrada: int
    salida: int
    cache_escritura: int
    cache_lectura: int
    costo_usd: float
    latencia_s: float

    def dict(self) -> dict:
        return asdict(self)


class LLM(Protocol):
    """Interfaz que usan los nodos; los tests inyectan una implementación falsa."""

    def redactar(self, system_estable: str, volatil: str) -> tuple[str, Medicion]: ...

    def juzgar(self, rubrica: str, borrador: str) -> tuple[Veredicto, Medicion]: ...


def costo_usd(usage, modelo: str) -> float:
    """Costo de una llamada incluyendo escritura (1.25x) y lectura de caché."""
    p_in, p_out, p_cache = config.PRECIOS[modelo]
    entrada = getattr(usage, "input_tokens", 0) or 0
    salida = getattr(usage, "output_tokens", 0) or 0
    escritura = getattr(usage, "cache_creation_input_tokens", 0) or 0
    lectura = getattr(usage, "cache_read_input_tokens", 0) or 0
    return (
        entrada * p_in
        + escritura * p_in * config.MULT_ESCRITURA_CACHE
        + lectura * p_cache
        + salida * p_out
    ) / 1_000_000


def _medir(nodo: str, modelo: str, usage, t0: float) -> Medicion:
    return Medicion(
        nodo=nodo,
        modelo=modelo,
        entrada=getattr(usage, "input_tokens", 0) or 0,
        salida=getattr(usage, "output_tokens", 0) or 0,
        cache_escritura=getattr(usage, "cache_creation_input_tokens", 0) or 0,
        cache_lectura=getattr(usage, "cache_read_input_tokens", 0) or 0,
        costo_usd=costo_usd(usage, modelo),
        latencia_s=time.perf_counter() - t0,
    )


def _bloque_estable(texto: str) -> list[dict]:
    # Lo estable va en `system` con breakpoint; lo volátil va en `messages`, después del breakpoint.
    return [{"type": "text", "text": texto, "cache_control": {"type": "ephemeral"}}]


def _verificar_stop(resp) -> None:
    if resp.stop_reason == "refusal":
        cat = getattr(getattr(resp, "stop_details", None), "category", None)
        raise RuntimeError(f"El modelo rechazó la tarea (refusal, categoría={cat}).")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Respuesta truncada por max_tokens; sube el límite.")


class ClienteAnthropic:
    def __init__(self, client: anthropic.Anthropic | None = None):
        # Sin argumentos resuelve ANTHROPIC_API_KEY o el perfil de `ant auth login`.
        self.client = client or anthropic.Anthropic()

    def redactar(self, system_estable: str, volatil: str) -> tuple[str, Medicion]:
        t0 = time.perf_counter()
        resp = self.client.beta.messages.create(
            model=config.MODELO_REDACTOR,
            max_tokens=4000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low"},  # Opus 5.5: el thinking no se desactiva; effort es el control
            system=_bloque_estable(system_estable),
            messages=[{"role": "user", "content": volatil}],
        )
        _verificar_stop(resp)
        texto = "".join(b.text for b in resp.content if b.type == "text").strip()
        # Si saltó el fallback, el costo se mide con el modelo que respondió (si lo conocemos).
        modelo = resp.model if resp.model in config.PRECIOS else config.MODELO_REDACTOR
        return texto, _medir("redactor", modelo, resp.usage, t0)

    def juzgar(self, rubrica: str, borrador: str) -> tuple[Veredicto, Medicion]:
        t0 = time.perf_counter()
        resp = self.client.messages.parse(
            model=config.MODELO_JUEZ,
            max_tokens=1500,
            output_config={"effort": "low"},
            system=_bloque_estable(rubrica),
            messages=[{"role": "user", "content": f"Evalúa este borrador:\n\n{borrador}"}],
            output_format=Veredicto,
        )
        _verificar_stop(resp)
        if resp.parsed_output is None:
            raise RuntimeError("El juez no devolvió un Veredicto válido.")
        return resp.parsed_output, _medir("evaluador", config.MODELO_JUEZ, resp.usage, t0)
