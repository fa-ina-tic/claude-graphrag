# GraphRAG Skill for Claude Code

This project contains a full GraphRAG (Graph-based Retrieval-Augmented Generation) pipeline
implemented as Claude Code skills and commands, based on [microsoft/graphrag](https://github.com/microsoft/graphrag).

## What's available

| Command | What it does |
|---|---|
| `/graphrag-index` | Parse documents → extract entities/relationships → build graph → write parquet |
| `/graphrag-query` | Search the knowledge graph (global / local / drift modes) |

## Data layout

All graph data lives in `./graphrag_data/` using GraphRAG's native parquet format:

```
graphrag_data/
├── input/                  ← Put your .txt / .md / .pdf source documents here
├── output/
│   ├── documents.parquet
│   ├── text_units.parquet
│   ├── entities.parquet
│   ├── relationships.parquet
│   ├── communities.parquet
│   ├── community_reports.parquet
│   └── index_meta.json     ← Tracks last index run, chunk count, etc.
└── cache/                  ← Intermediate chunk extractions (JSON, one file per chunk)
```

## Skills

- `skills/graphrag/` — The core GraphRAG skill. Claude auto-loads it when
  you run `/graphrag-index` or `/graphrag-query`.

## Pipeline stages (how /graphrag-index works internally)

1. **Chunker subagent** — reads every file in `graphrag_data/input/`, splits into ~600-token
   overlapping chunks, writes `graphrag_data/cache/chunks.json`
2. **Extractor subagents** (parallel, one per batch of chunks) — for each chunk, Claude
   extracts entities (name, type, description) and relationships (source→target, description).
   Writes `graphrag_data/cache/extractions/chunk_<N>.json`
3. **Merger** — deduplicates entities across all extractions, resolves aliases, merges
   relationship evidence. Writes `entities.parquet` and `relationships.parquet`
4. **Community detection** — runs Leiden algorithm via Python script, writes `communities.parquet`
5. **Summarizer subagent** — for each community, Claude writes a natural-language summary.
   Writes `community_reports.parquet`
6. **Indexer** — writes `documents.parquet`, `text_units.parquet`, `index_meta.json`

## Parquet schema (matches microsoft/graphrag v3 output format)

See `skills/graphrag/references/SCHEMA.md` for full column definitions.
