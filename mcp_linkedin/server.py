"""Servidor MCP (MCPServer ex-FastMCP, mcp 2.x, stdio) para publicar en LinkedIn.

Herramientas: `preview_post` y `publish_post`. Dry-run por defecto: solo con LINKEDIN_LIVE=1
(y token + URN) llama a la API oficial POST https://api.linkedin.com/rest/posts.
Idempotencia: el hash del texto evita publicar dos veces el mismo post.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")

API_POSTS = "https://api.linkedin.com/rest/posts"
LINKEDIN_VERSION = "202511"  # cabecera Linkedin-Version (AAAAMM); ajustar a una versión vigente
VISIBILIDADES = {"PUBLIC", "CONNECTIONS"}


def _salidas() -> Path:
    return Path(os.getenv("AGENTOPS_SALIDAS", RAIZ / "salidas"))


def _hash(texto: str) -> str:
    return hashlib.sha256(texto.strip().encode("utf-8")).hexdigest()[:16]


def _payload(texto: str, visibilidad: str, autor: str) -> dict:
    return {
        "author": autor,
        "commentary": texto,
        "visibility": visibilidad,
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }


def preview_post(texto: str) -> dict:
    """Muestra qué se publicaría, sin enviar nada."""
    return {"caracteres": len(texto), "hash": _hash(texto), "modo": "live" if _live() else "dry-run", "texto": texto}


def _live() -> bool:
    return os.getenv("LINKEDIN_LIVE") == "1"


def publish_post(texto: str, visibilidad: str = "PUBLIC", cliente: httpx.Client | None = None) -> dict:
    """Publica (live) o simula (dry-run) el post. No repite un hash ya publicado."""
    if visibilidad not in VISIBILIDADES:
        return {"estado": "error", "detalle": f"visibilidad inválida: {visibilidad}"}
    if not texto.strip():
        return {"estado": "error", "detalle": "texto vacío"}

    salidas = _salidas()
    salidas.mkdir(parents=True, exist_ok=True)
    h = _hash(texto)
    registro = salidas / f"post_{h}.json"
    if registro.exists():
        return {"estado": "duplicado", "hash": h, "detalle": f"ya registrado en {registro}"}

    token, urn = os.getenv("LINKEDIN_ACCESS_TOKEN", ""), os.getenv("LINKEDIN_PERSON_URN", "")
    payload = _payload(texto, visibilidad, urn or "urn:li:person:SIN-CONFIGURAR")
    meta = {"hash": h, "fecha": datetime.now(timezone.utc).isoformat(), "payload": payload}

    if not _live():
        registro.write_text(json.dumps({**meta, "modo": "dry-run"}, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"estado": "dry-run", "hash": h, "detalle": f"payload guardado en {registro}"}

    if not token or not urn:
        return {"estado": "error", "detalle": "LINKEDIN_LIVE=1 requiere LINKEDIN_ACCESS_TOKEN y LINKEDIN_PERSON_URN"}
    headers = {
        "Authorization": f"Bearer {token}",
        "Linkedin-Version": LINKEDIN_VERSION,
        "X-Restli-Protocol-Version": "2.0.0",
        "Content-Type": "application/json",
    }
    c = cliente or httpx.Client(timeout=30)
    r = c.post(API_POSTS, headers=headers, json=payload)
    if r.status_code != 201:
        return {"estado": "error", "detalle": f"LinkedIn respondió {r.status_code}: {r.text[:200]}"}
    post_id = r.headers.get("x-restli-id", "")
    registro.write_text(json.dumps({**meta, "modo": "live", "post_id": post_id}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"estado": "publicado", "hash": h, "post_id": post_id}


def crear_servidor():
    from mcp.server.mcpserver import MCPServer

    mcp = MCPServer("linkedin")

    @mcp.tool()
    def preview_post_tool(texto: str) -> dict:
        """Vista previa del post (no publica)."""
        return preview_post(texto)

    @mcp.tool()
    def publish_post_tool(texto: str, visibilidad: str = "PUBLIC") -> dict:
        """Publica el post en LinkedIn (dry-run salvo LINKEDIN_LIVE=1)."""
        return publish_post(texto, visibilidad)

    return mcp


if __name__ == "__main__":
    crear_servidor().run(transport="stdio")
