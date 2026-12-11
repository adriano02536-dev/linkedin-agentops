"""CLI: `python -m agentops run --tema "..."` y `python -m agentops run --hilo ID --resume si|no|texto`."""
from __future__ import annotations

import argparse
import sqlite3
import sys
import uuid

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from . import config, tracing
from .graph import construir_grafo
from .llm import ClienteAnthropic
from .publicador_mcp import publicar_mcp
from .rag import Indice, cargar_documentos, embedder_fastembed


def _mostrar_costos(costos: list[dict]) -> None:
    total = 0.0
    for c in costos:
        total += c["costo_usd"]
        print(f"  {c['nodo']:<10} {c['modelo']:<18} in={c['entrada']} out={c['salida']} "
              f"cache_w={c['cache_escritura']} cache_r={c['cache_lectura']} "
              f"${c['costo_usd']:.4f} {c['latencia_s']:.1f}s")
    print(f"  TOTAL ${total:.4f}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="agentops")
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("--tema")
    run.add_argument("--hilo", help="ID de la corrida a reanudar")
    run.add_argument("--resume", help="si | no | texto editado")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # la consola Windows (cp1252) falla con emojis
    if not a.hilo and not a.tema:
        ap.error("indica --tema (corrida nueva) o --hilo y --resume (reanudar)")

    tracing.iniciar()
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    indice = Indice(cargar_documentos(config.carpeta_datos()), embedder_fastembed(), cache=config.CACHE_DIR)
    conn = sqlite3.connect(config.CACHE_DIR / "grafo.sqlite", check_same_thread=False)
    grafo = construir_grafo(ClienteAnthropic(), indice, publicar_mcp, SqliteSaver(conn))

    hilo = a.hilo or uuid.uuid4().hex[:8]
    cfg = {"configurable": {"thread_id": hilo}}
    entrada = Command(resume=a.resume) if a.hilo else {"tema": a.tema}
    r = grafo.invoke(entrada, cfg)

    print(f"Hilo: {hilo}")
    _mostrar_costos(r.get("costos", []))
    if "__interrupt__" in r:
        print("\n--- BORRADOR (pendiente de tu aprobación) ---\n" + r["borrador"])
        print(f"\nReanuda con: python -m agentops run --hilo {hilo} --resume si|no|\"texto editado\"")
    else:
        print("Resultado:", r.get("resultado_publicacion", "sin publicar (rechazado o no aprobado)"))
    tracing.vaciar()
