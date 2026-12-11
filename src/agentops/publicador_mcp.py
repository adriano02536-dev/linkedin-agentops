"""Publicador: cliente MCP (stdio) que invoca `publish_post` del servidor mcp_linkedin."""
from __future__ import annotations

import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from . import config


async def _llamar(texto: str, visibilidad: str) -> dict:
    params = StdioServerParameters(command=sys.executable, args=["-m", "mcp_linkedin.server"], cwd=str(config.RAIZ),
                                  env={k: v for k, v in os.environ.items() if k.startswith(("LINKEDIN_", "AGENTOPS_"))})
    async with stdio_client(params) as (leer, escribir):
        async with ClientSession(leer, escribir) as sesion:
            await sesion.initialize()
            r = await sesion.call_tool("publish_post_tool", {"texto": texto, "visibilidad": visibilidad})
            if r.is_error:
                return {"estado": "error", "detalle": "".join(getattr(b, "text", "") for b in r.content)}
            if r.structured_content:
                return r.structured_content
            return json.loads(r.content[0].text)


def publicar_mcp(texto: str, visibilidad: str = "PUBLIC") -> str:
    """Firma compatible con el nodo publicador: texto -> resumen del resultado."""
    r = asyncio.run(_llamar(texto, visibilidad))
    return f"{r.get('estado')}: {r.get('detalle') or r.get('post_id', '')}".strip()
