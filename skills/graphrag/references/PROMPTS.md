# GraphRAG Extraction & Summarization Prompts

These are the exact prompts you (Claude) must follow at each pipeline stage.

---

## Stage 2: Entity & Relationship Extraction (per chunk)

For each text chunk, reason through it and produce a JSON object with this exact structure.
Do NOT add commentary outside the JSON.

```
Given the following text, extract all named entities and the relationships between them.

TEXT:
{chunk_text}

Rules:
- Entity types: PERSON, ORGANIZATION, LOCATION, EVENT, CONCEPT, PRODUCT, OTHER
- Entity name: canonical Title Case name (e.g. "United States", "Apple Inc.", "World War II")
- Entity description: 1-3 sentences summarizing what this entity is, based only on the text
- Relationship description: one sentence describing how source relates to target
- Relationship weight: integer 1-10 reflecting how strongly/explicitly the relationship is stated
- Extract ALL entities mentioned, even briefly
- Extract ALL relationships between ANY two extracted entities
- Do not invent information not present in the text

Respond with ONLY this JSON (no markdown fences):
{
  "entities": [
    {"name": "...", "type": "...", "description": "..."},
    ...
  ],
  "relationships": [
    {"source": "...", "target": "...", "description": "...", "weight": N},
    ...
  ]
}
```

---

## Stage 3: Entity Deduplication & Merging

When two entities are likely the same (same normalized name, or strong alias evidence),
merge them by:
1. Keeping the most complete/canonical name as `title`
2. Concatenating descriptions from all chunks, then rewriting as a single coherent description
3. Merging all `text_unit_ids` and `document_ids` from both

---

## Stage 5: Community Report Generation (per community)

For each community, you will receive the list of entities and relationships it contains.
Write a structured report following this exact format:

```
Given the following knowledge graph community, write a comprehensive report.

ENTITIES:
{entity_list: name | type | description, one per line}

RELATIONSHIPS:
{relationship_list: source → target | description | weight, one per line}

Write a report with these exact sections:

TITLE: <A descriptive title for this community (not just "Community N")>

SUMMARY: <2-4 sentences: who/what are the main entities, what is the central theme>

FINDINGS:
- FINDING 1 SUMMARY: <one sentence>
  FINDING 1 EXPLANATION: <2-3 sentences with evidence from the entity/relationship data>
- FINDING 2 SUMMARY: <one sentence>
  FINDING 2 EXPLANATION: <2-3 sentences>
[continue for up to 5 findings]

RANK: <integer 1-10, where 10 = critical/highly connected hub, 1 = isolated/minor>
RANK EXPLANATION: <one sentence justifying the rank>
```

---

## Stage 6 (Query): Global Search Map Prompt

Used when running `/graphrag-query --method global`. Applied to each community report batch:

```
You are analyzing a collection of community reports from a knowledge graph.
Answer the question below by synthesizing insights across all reports.
Focus on high-level themes and patterns. Cite specific communities when relevant.

QUESTION: {query}

COMMUNITY REPORTS:
{reports}

Provide a comprehensive answer. Structure your response with:
1. Direct answer to the question
2. Key themes or patterns observed
3. Supporting evidence from specific communities
4. Any important caveats or gaps in the data
```

---

## Stage 6 (Query): Local Search Prompt

Used when running `/graphrag-query --method local`. Applied after retrieving the entity neighborhood:

```
You are answering a question using specific entities and relationships from a knowledge graph,
plus the original text chunks where those entities appear.

QUESTION: {query}

RELEVANT ENTITIES:
{entity_descriptions}

RELEVANT RELATIONSHIPS:
{relationship_descriptions}

SOURCE TEXT EXCERPTS:
{text_unit_excerpts}

Answer the question using only the provided context. Be specific and cite entities by name.
If the context does not contain enough information, say so explicitly.
```

---

## Stage 6 (Query): DRIFT Search Prompt

DRIFT (Dynamic Reasoning and Inference over Fuzzy Topics) — iterative hypothesis-driven search.

**Step 1 — Hypothesis generation:**
```
Given the question below and the global community summaries, generate 3 specific hypotheses
or sub-questions that would help answer it. Order them by relevance.

QUESTION: {query}
COMMUNITY SUMMARIES (top 5 by rank): {summaries}

Respond as JSON: {"hypotheses": ["...", "...", "..."]}
```

**Step 2 — Per-hypothesis local search:** (repeat local search prompt for each hypothesis)

**Step 3 — Synthesis:**
```
You investigated the following question by exploring {N} hypotheses.
Synthesize the findings into a final answer.

ORIGINAL QUESTION: {query}

HYPOTHESIS FINDINGS:
{hypothesis_results}

Write a comprehensive final answer that:
- Directly addresses the original question
- Integrates evidence from all hypotheses
- Notes any contradictions or uncertainties
- Ranks confidence in different parts of the answer
```
