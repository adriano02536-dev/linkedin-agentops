"""RAG híbrido ligero: filtro por metadata primero, similitud coseno después."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import frontmatter
import numpy as np

Embedder = Callable[[list[str]], np.ndarray]


@dataclass
class Documento:
    ruta: str
    texto: str
    meta: dict = field(default_factory=dict)


def embedder_fastembed(modelo: str = "BAAI/bge-small-en-v1.5") -> Embedder:
    """Embeddings locales (costo cero). Se importa perezosamente: descarga el modelo la 1.ª vez."""
    from fastembed import TextEmbedding

    m = TextEmbedding(modelo)

    def _emb(textos: list[str]) -> np.ndarray:
        return np.array(list(m.embed(textos)), dtype=np.float32)

    return _emb


def cargar_documentos(carpeta: Path) -> list[Documento]:
    docs = []
    for p in sorted(Path(carpeta).rglob("*.md")):
        post = frontmatter.loads(p.read_text(encoding="utf-8-sig"))  # tolera BOM de Windows
        docs.append(Documento(str(p), post.content.strip(), dict(post.metadata)))
    return docs


def _sanear_contacto(d: Documento) -> Documento | None:
    """Contactos: solo si publico=true y solo nombre/rol (nunca email/teléfono)."""
    if d.meta.get("tipo") != "contacto":
        return d
    if not d.meta.get("publico", False):
        return None
    texto = f"{d.meta.get('nombre', '')} — {d.meta.get('rol', '')}".strip(" —")
    return Documento(d.ruta, texto, d.meta)


class Indice:
    def __init__(self, docs: list[Documento], embedder: Embedder, cache: Path | None = None):
        # Los documentos no públicos nunca entran al índice.
        limpios = [x for x in (_sanear_contacto(d) for d in docs) if x and x.meta.get("publico", True)]
        self.docs = limpios
        self.embedder = embedder
        self.matriz = self._embeddings(cache)

    def _embeddings(self, cache: Path | None) -> np.ndarray:
        if not self.docs:
            return np.zeros((0, 1), dtype=np.float32)
        clave = hashlib.sha1("\n".join(d.texto for d in self.docs).encode()).hexdigest()[:16]
        if cache:
            archivo = Path(cache) / f"emb_{clave}.npy"
            if archivo.exists():
                return np.load(archivo)
        m = self.embedder([d.texto for d in self.docs])
        m = m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
        if cache:
            Path(cache).mkdir(parents=True, exist_ok=True)
            np.save(archivo, m)
        return m

    def buscar(self, tema: str, filtros: dict | None = None, k: int = 3) -> list[Documento]:
        filtros = filtros or {}
        idx = [i for i, d in enumerate(self.docs) if all(d.meta.get(c) == v for c, v in filtros.items())]
        if not idx:
            return []
        q = self.embedder([tema])[0]
        q = q / max(np.linalg.norm(q), 1e-9)
        puntajes = self.matriz[idx] @ q
        orden = np.argsort(-puntajes)[:k]
        return [self.docs[idx[i]] for i in orden]
