#!/usr/bin/env python3
"""Deterministic text chunker for GraphRAG.

Splits source documents into overlapping chunks and writes chunks.json.
No LLM calls — fully deterministic.

Usage:
    python chunk.py --input graphrag_data/input --output graphrag_data/cache/chunks.json \
                    --chunk-size 600 --overlap 100
"""

import argparse
import json
import os
import re
import uuid
from pathlib import Path


def approximate_token_count(text: str) -> int:
    """Rough token estimate: ~4 chars per token (GPT-style)."""
    return max(1, len(text) // 4)


def split_into_chunks(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split text into overlapping chunks by approximate token count.

    Strategy:
    1. Split on sentence boundaries (periods, newlines) to avoid mid-sentence cuts
    2. Accumulate sentences until chunk_size tokens reached
    3. Step back by `overlap` tokens for the next chunk start
    """
    # Tokenize into sentences (simple heuristic)
    sentences = re.split(r'(?<=[.!?])\s+|\n{2,}', text.strip())
    sentences = [s.strip() for s in sentences if s.strip()]

    chunks: list[str] = []
    current_sentences: list[str] = []
    current_tokens = 0

    i = 0
    while i < len(sentences):
        sent = sentences[i]
        sent_tokens = approximate_token_count(sent)

        if current_tokens + sent_tokens > chunk_size and current_sentences:
            # Emit current chunk
            chunk_text = " ".join(current_sentences)
            chunks.append(chunk_text)

            # Roll back by overlap tokens to form start of next chunk
            rollback_tokens = 0
            rollback_sentences: list[str] = []
            for s in reversed(current_sentences):
                t = approximate_token_count(s)
                if rollback_tokens + t <= overlap:
                    rollback_sentences.insert(0, s)
                    rollback_tokens += t
                else:
                    break

            current_sentences = rollback_sentences
            current_tokens = rollback_tokens
        else:
            current_sentences.append(sent)
            current_tokens += sent_tokens
            i += 1

    # Emit remaining
    if current_sentences:
        chunks.append(" ".join(current_sentences))

    return chunks


def read_document(path: Path) -> str:
    """Read a document — supports .txt, .md. PDF support requires pdfplumber."""
    suffix = path.suffix.lower()
    if suffix in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="replace")
    elif suffix == ".pdf":
        try:
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                return "\n\n".join(
                    page.extract_text() or "" for page in pdf.pages
                )
        except ImportError:
            print(f"  [WARN] pdfplumber not installed, skipping {path.name}. Run: pip install pdfplumber")
            return ""
    else:
        print(f"  [SKIP] Unsupported file type: {path.name}")
        return ""


def main():
    parser = argparse.ArgumentParser(description="Chunk documents for GraphRAG")
    parser.add_argument("--input", required=True, help="Input directory with source documents")
    parser.add_argument("--output", required=True, help="Output JSON file for chunks")
    parser.add_argument("--chunk-size", type=int, default=600, help="Target tokens per chunk")
    parser.add_argument("--overlap", type=int, default=100, help="Overlap tokens between chunks")
    args = parser.parse_args()

    input_dir = Path(args.input)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    supported = {".txt", ".md", ".pdf"}
    files = sorted([f for f in input_dir.iterdir() if f.suffix.lower() in supported])

    if not files:
        print(f"No supported files found in {input_dir}")
        return

    all_chunks = []
    doc_index = 0

    for file_path in files:
        print(f"[{doc_index}] Chunking: {file_path.name}")
        text = read_document(file_path)
        if not text.strip():
            continue

        doc_id = str(uuid.uuid4())
        chunks = split_into_chunks(text, args.chunk_size, args.overlap)

        for chunk_idx, chunk_text in enumerate(chunks):
            all_chunks.append({
                "chunk_id": str(uuid.uuid4()),
                "doc_id": doc_id,
                "doc_title": file_path.name,
                "chunk_index": chunk_idx,
                "total_chunks": len(chunks),
                "text": chunk_text,
                "n_tokens": approximate_token_count(chunk_text),
            })

        doc_index += 1

    output_path.write_text(json.dumps(all_chunks, indent=2, ensure_ascii=False))
    print(f"\nDone. {len(all_chunks)} chunks from {doc_index} documents → {output_path}")


if __name__ == "__main__":
    main()
