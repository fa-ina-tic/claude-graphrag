---
description: >
  Build a GraphRAG knowledge graph from documents in graphrag_data/input/.
  Runs the full pipeline: chunk → extract entities/relationships (parallel subagents)
  → merge → community detection → summarize → write parquet.
  Usage: /graphrag-index [--resume] [--batch-size N]
allowed-tools: Read, Write, Edit, Bash, Glob, Grep
---

# GraphRAG Index Pipeline

You are orchestrating the full GraphRAG indexing pipeline. Work through every stage
in order. Use subagents for parallelizable work. Do NOT skip stages.

Arguments: $ARGUMENTS
(Supported: --resume to skip already-completed chunks, --batch-size N for extractor batches, default 10)

---

## Pre-flight checks

1. Verify `graphrag_data/input/` exists and contains at least one file.
   If empty, tell the user and stop.
2. Create required directories:
   ```bash
   mkdir -p graphrag_data/output graphrag_data/cache/extractions graphrag_data/cache/reports
   ```
3. Load the GraphRAG skill: read `.claude/skills/graphrag/SKILL.md`

---

## Stage 1 — Chunk documents

Run the deterministic chunker:
```bash
python .claude/skills/graphrag/scripts/chunk.py \
  --input graphrag_data/input \
  --output graphrag_data/cache/chunks.json \
  --chunk-size 600 --overlap 100
```

Report: "Stage 1 complete: N chunks from M documents"

---

## Stage 2 — Extract entities and relationships (parallel subagents)

Read `graphrag_data/cache/chunks.json`. Split chunks into batches of BATCH_SIZE (default 10).

For each batch:
1. Write `graphrag_data/cache/chunks_batch_N.json` with that batch's chunks
2. Delegate to the **graphrag-extractor** subagent in parallel:
   ```
   Use the graphrag-extractor subagent with:
   BATCH_FILE: graphrag_data/cache/chunks_batch_N.json
   OUTPUT_DIR: graphrag_data/cache/extractions/
   ```

Wait for ALL extractor subagents to complete before proceeding.

If --resume flag is set, pass it to each extractor (skip already-extracted chunks).

Report: "Stage 2 complete: N chunks extracted across M batches"

---

## Stage 3 — Merge entities and relationships

Run the deterministic merger:
```bash
python .claude/skills/graphrag/scripts/merge.py \
  --extractions graphrag_data/cache/extractions \
  --output graphrag_data/output \
  --chunks graphrag_data/cache/chunks.json
```

This writes:
- `graphrag_data/output/entities.parquet`
- `graphrag_data/output/relationships.parquet`
- `graphrag_data/output/text_units.parquet`

Report: "Stage 3 complete: N entities, M relationships"

---

## Stage 4 — Community detection

Run Leiden algorithm:
```bash
python .claude/skills/graphrag/scripts/community.py \
  --entities graphrag_data/output/entities.parquet \
  --relationships graphrag_data/output/relationships.parquet \
  --output graphrag_data/output/communities.parquet
```

Report: "Stage 4 complete: N communities at M levels"

---

## Stage 5 — Generate community reports (parallel subagents)

Read `graphrag_data/output/communities.parquet`:
```bash
python .claude/skills/graphrag/scripts/write_parquet.py \
  --read --input graphrag_data/output/communities.parquet --full
```

Split communities into batches of 5. For each batch:
1. Write `graphrag_data/cache/communities_batch_N.json`
2. Delegate to the **graphrag-summarizer** subagent in parallel:
   ```
   Use the graphrag-summarizer subagent with:
   COMMUNITIES_FILE: graphrag_data/cache/communities_batch_N.json
   ENTITIES_FILE: graphrag_data/output/entities.parquet
   RELATIONSHIPS_FILE: graphrag_data/output/relationships.parquet
   OUTPUT_FILE: graphrag_data/cache/reports/batch_N.json
   ```

Wait for ALL summarizer subagents to complete.

Merge all `graphrag_data/cache/reports/batch_*.json` into a single list, then write:
```bash
# Write merged reports JSON to a temp file, then convert to parquet
python .claude/skills/graphrag/scripts/write_parquet.py \
  --write \
  --input graphrag_data/cache/reports/merged_reports.json \
  --output graphrag_data/output/community_reports.parquet
```

Report: "Stage 5 complete: N community reports written"

---

## Stage 6 — Write documents parquet and index metadata

Build `documents.parquet` from `chunks.json` (group by doc_id):
Write a JSON file `graphrag_data/cache/documents.json` containing one row per unique doc_id,
then convert:
```bash
python .claude/skills/graphrag/scripts/write_parquet.py \
  --write \
  --input graphrag_data/cache/documents.json \
  --output graphrag_data/output/documents.parquet
```

Write `graphrag_data/output/index_meta.json`:
```json
{
  "version": "3.0",
  "indexed_at": "<current ISO8601 timestamp>",
  "document_count": N,
  "chunk_count": N,
  "entity_count": N,
  "relationship_count": N,
  "community_count": N,
  "input_files": ["..."],
  "chunk_size": 600,
  "overlap": 100
}
```

---

## Final report

Print a summary table:
```
╔══════════════════════════════════╗
║   GraphRAG Index Complete        ║
╠══════════════════════════════════╣
║ Documents      : N               ║
║ Chunks         : N               ║
║ Entities       : N               ║
║ Relationships  : N               ║
║ Communities    : N               ║
║ Reports        : N               ║
║ Output dir     : graphrag_data/output/  ║
╚══════════════════════════════════╝
```
