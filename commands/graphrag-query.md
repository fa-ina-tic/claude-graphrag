---
description: >
  Search the GraphRAG knowledge graph. Supports three modes:
  --method global (thematic, uses community reports),
  --method local (entity-focused, uses graph neighborhood),
  --method drift (iterative hypothesis-driven deep search).
  Usage: /graphrag-query "your question" [--method global|local|drift] [--level N]
allowed-tools: Read, Write, Bash, Grep
---

# GraphRAG Query

Arguments: $ARGUMENTS

Parse the arguments:
- Everything before the first `--` flag is the QUERY string (strip surrounding quotes)
- `--method` : one of `global`, `local`, `drift` (default: `global`)
- `--level`  : community level for global search (default: 0 = finest grain, higher = broader)

Load the GraphRAG skill: read `.claude/skills/graphrag/SKILL.md`

---

## Pre-flight

Verify the index exists:
```bash
test -f graphrag_data/output/index_meta.json && cat graphrag_data/output/index_meta.json
```
If missing, tell the user to run `/graphrag-index` first and stop.

---

## METHOD: global

Use when the query asks about broad themes, patterns, or aggregate insights.

1. Read all community reports, filtered to `--level` (default 0):
   ```bash
   python .claude/skills/graphrag/scripts/write_parquet.py \
     --read --input graphrag_data/output/community_reports.parquet --full
   ```

2. Sort by `rank` descending. Take the top 20 reports for the map phase.

3. Apply the **Global Search Map Prompt** from PROMPTS.md to the top 20 reports.
   Produce 1-sentence insight bullets (one per report).

4. Apply the **Global Search Reduce Prompt** from PROMPTS.md:
   Synthesize all bullets into a final comprehensive answer.

5. Print the answer with provenance (which community reports contributed).

---

## METHOD: local

Use when the query asks about specific people, places, events, or named entities.

1. Read all entities:
   ```bash
   python .claude/skills/graphrag/scripts/write_parquet.py \
     --read --input graphrag_data/output/entities.parquet --full
   ```

2. Find the most relevant entities to the query:
   - Score each entity by reading its `title` and `description`
   - Select top 10 by relevance

3. For each selected entity, expand its 1-hop neighborhood:
   - Read relationships where `source` or `target` matches the entity title
   - Add the neighboring entities

4. Retrieve the source text chunks:
   - Collect all `text_unit_ids` from the selected entities and relationships
   - Read `text_units.parquet` and extract the matching rows:
     ```bash
     python .claude/skills/graphrag/scripts/write_parquet.py \
       --read --input graphrag_data/output/text_units.parquet --full
     ```

5. Apply the **Local Search Prompt** from PROMPTS.md with the gathered context.

6. Print the answer, citing specific entities and source text excerpts.

---

## METHOD: drift

Use for open-ended investigative questions requiring iterative exploration.

1. Read the top 5 community reports by rank (global context):
   ```bash
   python .claude/skills/graphrag/scripts/write_parquet.py \
     --read --input graphrag_data/output/community_reports.parquet --full
   ```

2. Apply **DRIFT Step 1** (hypothesis generation) from PROMPTS.md.
   Generate 3 focused sub-questions.

3. For each hypothesis, run a **local search** (as above) scoped to that sub-question.
   Do this sequentially (subagents cannot spawn subagents).

4. Apply **DRIFT Step 3** (synthesis) from PROMPTS.md:
   Integrate all hypothesis findings into a final answer.

5. Print the answer with:
   - Which hypotheses were explored
   - What each one found
   - The integrated conclusion

---

## Output format

Always end with:
```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Query  : <the query>
Method : <global|local|drift>
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
<answer>
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```
