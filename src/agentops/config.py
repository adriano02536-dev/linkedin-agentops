"""Configuración central: modelos, precios (USD por millón de tokens) y rutas."""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[2]
load_dotenv(RAIZ / ".env")

MODELO_REDACTOR = "claude-opus-5-5"
MODELO_JUEZ = "claude-haiku-5-5"

# Precios USD por MTok: (entrada, salida, lectura de caché). Escritura de caché = 1.25x entrada.
# Opus 5.5: 4/20, caché 0.20 (tabla de la skill claude-api, 2026-11-03). Haiku 5.5: 0.10/0.50 hasta 100K tokens;
# su precio de lectura de caché (0.01 = 0.1x) es SUPUESTO: verificar en la página oficial antes de citarlo en el README.
PRECIOS = {
    MODELO_REDACTOR: (4.00, 20.00, 0.20),
    MODELO_JUEZ: (0.10, 0.50, 0.01),
}
MULT_ESCRITURA_CACHE = 1.25

DATOS_EJEMPLO = RAIZ / "data" / "ejemplo"
DATOS_PRIVADO = RAIZ / "data" / "privado"
CACHE_DIR = RAIZ / ".checkpoints"
SALIDAS = RAIZ / "salidas"


def _lista(nombre: str, defecto: str = "") -> list[str]:
    return [x.strip().lower() for x in os.getenv(nombre, defecto).split(",") if x.strip()]


def clientes_confidenciales() -> list[str]:
    return _lista("CLIENTES_CONFIDENCIALES")


def urls_permitidas() -> list[str]:
    return _lista("URLS_PERMITIDAS", "linkedin.com,github.com")


def carpeta_datos() -> Path:
    """Usa data/privado si tiene contenido; si no, los datos ficticios."""
    if DATOS_PRIVADO.exists() and any(DATOS_PRIVADO.rglob("*.md")):
        return DATOS_PRIVADO
    return DATOS_EJEMPLO
