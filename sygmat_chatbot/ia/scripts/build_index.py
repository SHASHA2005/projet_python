#!/usr/bin/env python3
"""
ia/scripts/build_index.py
==========================
Construit l'index FAISS pour le mode RAG du chatbot.

Prérequis :
  pip install sentence-transformers faiss-cpu pdfplumber

Usage :
  python ia/scripts/build_index.py --source ia/data/raw/ --output ia/index/
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def extract_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        try:
            import pdfplumber
            parts = []
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    t = page.extract_text()
                    if t:
                        parts.append(t)
            return "\n".join(parts)
        except ImportError:
            raise RuntimeError("pdfplumber requis : pip install pdfplumber")
    return path.read_text(encoding="utf-8", errors="replace")


def chunk_text(text: str, chunk_size: int = 300, overlap: int = 50) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks, current, size = [], [], 0
    for sent in sentences:
        words = sent.split()
        if size + len(words) > chunk_size and current:
            chunks.append(" ".join(current))
            current = current[-overlap:] if len(current) > overlap else current
            size = len(current)
        current.extend(words)
        size += len(words)
    if current:
        chunks.append(" ".join(current))
    return [c for c in chunks if len(c.strip()) > 60]


def build_index(source_dir: Path, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        import faiss
        import numpy as np
        from sentence_transformers import SentenceTransformer
    except ImportError:
        raise RuntimeError(
            "Installez : pip install faiss-cpu sentence-transformers numpy"
        )

    print("🔍 Encodage avec sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2…")
    encoder = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

    all_chunks: list[dict] = []

    for f in sorted(source_dir.rglob("*")):
        if f.suffix.lower() not in (".pdf", ".txt", ".md"):
            continue
        print(f"  [{f.suffix.upper()[1:]}] {f.name}")
        try:
            text   = extract_text(f)
            chunks = chunk_text(text)
            for chunk in chunks:
                all_chunks.append({"text": chunk, "source": f.name})
        except Exception as e:
            print(f"    ⚠ {e}")

    if not all_chunks:
        print("⚠ Aucun chunk généré — vérifiez le dossier source.")
        return

    print(f"\n📐 Vectorisation de {len(all_chunks)} chunks…")
    texts = [c["text"] for c in all_chunks]
    vectors = encoder.encode(texts, show_progress_bar=True, convert_to_numpy=True)
    vectors = vectors.astype("float32")

    # Normaliser pour cosine similarity
    faiss.normalize_L2(vectors)

    # Construire l'index
    dim = vectors.shape[1]
    index = faiss.IndexFlatIP(dim)   # Inner Product (= cosine après normalisation)
    index.add(vectors)

    # Sauvegarder
    index_file  = output_dir / "index.faiss"
    chunks_file = output_dir / "chunks.json"

    faiss.write_index(index, str(index_file))
    with open(chunks_file, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)

    print(f"\n✅ Index construit :")
    print(f"   {index.ntotal} vecteurs de dimension {dim}")
    print(f"   → {index_file}")
    print(f"   → {chunks_file}")
    print(f"\n   Activez : export CHATBOT_MODE=rag CHATBOT_INDEX_PATH={output_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Construction de l'index FAISS pour RAG — SyGMAT")
    parser.add_argument("--source", default="ia/data/raw",  help="Dossier des documents PDF/TXT")
    parser.add_argument("--output", default="ia/index",     help="Dossier de sortie de l'index")
    args = parser.parse_args()

    build_index(Path(args.source), Path(args.output))
