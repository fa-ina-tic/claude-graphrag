#!/usr/bin/env python3
"""Merge extracted entity/relationship JSON files into deduplicated parquet.

Reads all graphrag_data/cache/extractions/chunk_*.json files (written by the
extractor subagent), deduplicates entities and relationships, and writes
entities.parquet and relationships.parquet.

No LLM calls — fully deterministic deduplication.

Usage:
    python merge.py --extractions graphrag_data/cache/extractions \
                    --output graphrag_data/output \
                    --chunks graphrag_data/cache/chunks.json
"""

import argparse
import json
import re
import uuid
from collections import defaultdict
from pathlib import Path


def normalize_name(name: str) -> str:
    """Canonical form for deduplication: lowercase, strip punctuation, collapse spaces."""
    name = name.lower()
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def deterministic_uuid(*parts: str) -> str:
    """UUID v5 based on a namespace + joined parts — stable across runs."""
    import hashlib
    key = "|".join(parts)
    digest = hashlib.sha256(key.encode()).hexdigest()
    # Format as UUID v4 shape (pseudo-deterministic)
    return f"{digest[0:8]}-{digest[8:12]}-4{digest[13:16]}-{digest[16:20]}-{digest[20:32]}"


def load_extractions(extractions_dir: Path) -> list[dict]:
    """Load all chunk_*.json files from the extractions directory."""
    files = sorted(extractions_dir.glob("chunk_*.json"))
    if not files:
        print(f"[WARN] No extraction files found in {extractions_dir}")
        return []
    results = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            results.append(data)
        except Exception as e:
            print(f"[WARN] Could not read {f.name}: {e}")
    return results


def merge_entities(extractions: list[dict]) -> tuple[list[dict], dict[str, str]]:
    """Deduplicate entities. Returns (entity_list, normalized_name→id map)."""
    # Group by normalized name
    groups: dict[str, list[dict]] = defaultdict(list)
    for extraction in extractions:
        chunk_id = extraction.get("chunk_id", "")
        doc_id = extraction.get("doc_id", "")
        for ent in extraction.get("entities", []):
            key = normalize_name(ent["name"])
            groups[key].append({**ent, "chunk_id": chunk_id, "doc_id": doc_id})

    entities = []
    name_to_id: dict[str, str] = {}
    human_id = 0

    for norm_key, occurrences in sorted(groups.items()):
        # Pick the most common / longest canonical name
        name_counts: dict[str, int] = defaultdict(int)
        for occ in occurrences:
            name_counts[occ["name"]] += 1
        canonical_name = max(name_counts, key=lambda n: (name_counts[n], len(n)))

        # Merge descriptions
        descriptions = list(dict.fromkeys(  # deduplicate preserving order
            occ["description"] for occ in occurrences if occ.get("description")
        ))
        merged_description = " ".join(descriptions)

        # Collect types — take most common
        type_counts: dict[str, int] = defaultdict(int)
        for occ in occurrences:
            type_counts[occ.get("type", "OTHER")] += 1
        entity_type = max(type_counts, key=lambda t: type_counts[t])

        # Collect chunk and doc IDs
        chunk_ids = list(dict.fromkeys(occ["chunk_id"] for occ in occurrences if occ.get("chunk_id")))
        doc_ids = list(dict.fromkeys(occ["doc_id"] for occ in occurrences if occ.get("doc_id")))

        entity_id = deterministic_uuid("entity", norm_key)
        name_to_id[norm_key] = entity_id
        # Also map canonical name
        name_to_id[normalize_name(canonical_name)] = entity_id

        entities.append({
            "id": entity_id,
            "human_readable_id": human_id,
            "title": canonical_name,
            "type": entity_type,
            "description": merged_description,
            "text_unit_ids": chunk_ids,
            "document_ids": doc_ids,
        })
        human_id += 1

    print(f"  Entities: {len(groups)} unique (from raw extractions)")
    return entities, name_to_id


def merge_relationships(extractions: list[dict], name_to_id: dict[str, str]) -> list[dict]:
    """Deduplicate relationships by (source_norm, target_norm) key."""
    groups: dict[tuple, list[dict]] = defaultdict(list)

    for extraction in extractions:
        chunk_id = extraction.get("chunk_id", "")
        doc_id = extraction.get("doc_id", "")
        for rel in extraction.get("relationships", []):
            src_norm = normalize_name(rel.get("source", ""))
            tgt_norm = normalize_name(rel.get("target", ""))

            # Skip if either endpoint not in known entities
            if src_norm not in name_to_id or tgt_norm not in name_to_id:
                continue

            # Normalize direction: always sort so (A→B) == (B→A) are separate
            key = (src_norm, tgt_norm)
            groups[key].append({**rel, "chunk_id": chunk_id, "doc_id": doc_id})

    relationships = []
    human_id = 0

    for (src_norm, tgt_norm), occurrences in sorted(groups.items()):
        # Canonical source/target names
        src_id = name_to_id[src_norm]
        tgt_id = name_to_id[tgt_norm]

        # Merge descriptions
        descriptions = list(dict.fromkeys(
            occ["description"] for occ in occurrences if occ.get("description")
        ))
        merged_description = " ".join(descriptions)

        # Weight = sum of individual weights (capped at 10), or count of mentions
        total_weight = min(10.0, sum(
            float(occ.get("weight", 1)) for occ in occurrences
        ))

        chunk_ids = list(dict.fromkeys(occ["chunk_id"] for occ in occurrences if occ.get("chunk_id")))
        doc_ids = list(dict.fromkeys(occ["doc_id"] for occ in occurrences if occ.get("doc_id")))

        rel_id = deterministic_uuid("relationship", src_norm, tgt_norm)

        relationships.append({
            "id": rel_id,
            "human_readable_id": human_id,
            "source": occurrences[0]["source"],   # original casing
            "target": occurrences[0]["target"],
            "description": merged_description,
            "weight": round(total_weight, 2),
            "text_unit_ids": chunk_ids,
            "document_ids": doc_ids,
        })
        human_id += 1

    print(f"  Relationships: {len(groups)} unique")
    return relationships


def write_parquet(data: list[dict], path: Path):
    """Write list of dicts to parquet using pandas+pyarrow."""
    try:
        import pandas as pd
    except ImportError:
        raise ImportError("pandas is required: pip install pandas pyarrow")

    df = pd.DataFrame(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, compression="snappy", index=False)
    print(f"  Written: {path} ({len(df)} rows)")


def main():
    parser = argparse.ArgumentParser(description="Merge GraphRAG extractions into parquet")
    parser.add_argument("--extractions", required=True, help="Dir with chunk_*.json files")
    parser.add_argument("--output", required=True, help="Output dir for parquet files")
    parser.add_argument("--chunks", required=True, help="Path to chunks.json (for text_units)")
    args = parser.parse_args()

    extractions_dir = Path(args.extractions)
    output_dir = Path(args.output)
    chunks_path = Path(args.chunks)

    print("Loading extractions...")
    extractions = load_extractions(extractions_dir)
    if not extractions:
        print("Nothing to merge.")
        return

    print("Merging entities...")
    entities, name_to_id = merge_entities(extractions)

    print("Merging relationships...")
    relationships = merge_relationships(extractions, name_to_id)

    print("Writing parquet files...")
    write_parquet(entities, output_dir / "entities.parquet")
    write_parquet(relationships, output_dir / "relationships.parquet")

    # Write text_units.parquet from chunks.json
    if chunks_path.exists():
        chunks = json.loads(chunks_path.read_text())
        text_units = [{
            "id": c["chunk_id"],
            "human_readable_id": i,
            "text": c["text"],
            "n_tokens": c["n_tokens"],
            "document_ids": [c["doc_id"]],
            "entity_ids": None,
            "relationship_ids": None,
        } for i, c in enumerate(chunks)]
        write_parquet(text_units, output_dir / "text_units.parquet")

    print("\nMerge complete.")
    print(f"  {len(entities)} entities, {len(relationships)} relationships")


if __name__ == "__main__":
    main()
