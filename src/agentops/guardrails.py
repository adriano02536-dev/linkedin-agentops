"""Guardrails deterministas (sin IA) y enmascarado de PII."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config

MAX_CARACTERES = 3000
MAX_HASHTAGS = 5
MAX_GANCHO = 220  # caracteres de las 2 primeras líneas no vacías

RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
RE_TELEFONO = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){9,}(?!\d)")
RE_DNI = re.compile(r"(?<!\d)\d{8}(?!\d)")
RE_URL = re.compile(r"https?://([^\s/]+)[^\s]*", re.I)
RE_HASHTAG = re.compile(r"(?<!\w)#\w+")


@dataclass
class ResultadoGuardrail:
    ok: bool
    violaciones: list[str] = field(default_factory=list)


def validar(texto: str) -> ResultadoGuardrail:
    v: list[str] = []
    if len(texto) > MAX_CARACTERES:
        v.append(f"Supera {MAX_CARACTERES} caracteres ({len(texto)}).")
    n_tags = len(RE_HASHTAG.findall(texto))
    if n_tags > MAX_HASHTAGS:
        v.append(f"Más de {MAX_HASHTAGS} hashtags ({n_tags}).")
    if RE_EMAIL.search(texto):
        v.append("Contiene un email.")
    if RE_TELEFONO.search(texto) or RE_DNI.search(texto):
        v.append("Contiene teléfono o DNI.")
    bajo = texto.lower()
    for cliente in config.clientes_confidenciales():
        if cliente in bajo:
            v.append(f"Menciona a un cliente confidencial ({cliente}).")
    permitidas = config.urls_permitidas()
    for host in RE_URL.findall(texto):
        h = host.lower().removeprefix("www.")
        if not any(h == d or h.endswith("." + d) for d in permitidas):
            v.append(f"URL fuera de la lista blanca ({h}).")
    lineas = [l for l in texto.splitlines() if l.strip()]
    if not lineas:
        v.append("Texto vacío.")
    elif len(" ".join(lineas[:2])) > MAX_GANCHO:
        v.append(f"Gancho débil: las 2 primeras líneas superan {MAX_GANCHO} caracteres.")
    return ResultadoGuardrail(ok=not v, violaciones=v)


def enmascarar_pii(texto: str) -> str:
    """Reemplaza emails, teléfonos y DNI antes de enviar a trazas externas."""
    texto = RE_EMAIL.sub("[EMAIL]", texto)
    texto = RE_TELEFONO.sub("[TELEFONO]", texto)
    return RE_DNI.sub("[DNI]", texto)
