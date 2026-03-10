---
name: graphrag
description: >
  GraphRAG knowledge graph pipeline. Auto-load when the user mentions indexing documents,
  building a knowledge graph, running graph RAG, entity extraction, community detection,
  or searching with /graphrag-query or /graphrag-index.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep
---

# GraphRAG Pipeline — Core Skill

You are operating the GraphRAG pipeline. Your job is to orchestrate document ingestion,
entity/relationship extraction, graph construction, community detection, and graph-based search
— all using your own reasoning. No external LLM API is called.

Read `.claude/skills/graphrag/references/SCHEMA.md` for the exact parquet column schemas.
Read `.claude/skills/graphrag/references/PROMPTS.md` for the exact extraction and summarization prompts to use.

## Directory conventions

- Source documents: `graphrag_data/input/`
- Intermediate cache: `graphrag_data/cache/`
- Final parquet output: `graphrag_data/output/`
- Python helper scripts: `.claude/skills/graphrag/scripts/`

## Core rules you must follow

1. **Always validate parquet schema** against SCHEMA.md before writing any parquet file.
2. **Never truncate** entity descriptions or relationship descriptions — write complete sentences.
3. **Chunk overlap** must be 100 tokens on each side to preserve context at boundaries.
4. **Deduplication**: two entities are the same if their normalized names match after lowercasing,
   removing punctuation, and resolving common abbreviations (e.g. "U.S." → "united states").
5. **Community IDs** are stable across re-indexing — use deterministic hash of sorted member entity IDs.
6. **Cache extractions** so interrupted runs can resume: check `graphrag_data/cache/extractions/`
   before re-extracting a chunk.

## How to invoke helper scripts

```bash
python .claude/skills/graphrag/scripts/chunk.py --input graphrag_data/input --output graphrag_data/cache/chunks.json --chunk-size 600 --overlap 100
python .claude/skills/graphrag/scripts/merge.py --extractions graphrag_data/cache/extractions --output graphrag_data/output
python .claude/skills/graphrag/scripts/community.py --entities graphrag_data/output/entities.parquet --relationships graphrag_data/output/relationships.parquet --output graphrag_data/output/communities.parquet
python .claude/skills/graphrag/scripts/write_parquet.py --help
```

All scripts are deterministic — they do not call any LLM. Only Claude (you) does reasoning.
