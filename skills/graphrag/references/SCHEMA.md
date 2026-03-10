# GraphRAG v3 Parquet Schema Reference

All parquet files use snappy compression. String columns are UTF-8. All ID columns are UUID v4 strings.

---

## documents.parquet

| column | dtype | description |
|---|---|---|
| id | string | UUID for this document |
| human_readable_id | int64 | Sequential integer (0-based) |
| title | string | Filename or document title |
| text | string | Full raw text of the document |
| text_unit_ids | list[string] | IDs of all text_units derived from this doc |

---

## text_units.parquet

| column | dtype | description |
|---|---|---|
| id | string | UUID for this chunk |
| human_readable_id | int64 | Sequential integer (0-based) |
| text | string | The chunk text |
| n_tokens | int64 | Approximate token count |
| document_ids | list[string] | Source document IDs |
| entity_ids | list[string] | Entity IDs extracted from this chunk (may be null) |
| relationship_ids | list[string] | Relationship IDs extracted from this chunk (may be null) |

---

## entities.parquet

| column | dtype | description |
|---|---|---|
| id | string | UUID for this entity |
| human_readable_id | int64 | Sequential integer (0-based) |
| title | string | Canonical entity name (Title Case) |
| type | string | One of: PERSON, ORGANIZATION, LOCATION, EVENT, CONCEPT, PRODUCT, OTHER |
| description | string | Full description merging all evidence across chunks |
| text_unit_ids | list[string] | All chunk IDs where this entity appears |
| document_ids | list[string] | All document IDs where this entity appears |
| attributes | map[string,string] | Optional extra attributes (may be null) |

---

## relationships.parquet

| column | dtype | description |
|---|---|---|
| id | string | UUID for this relationship |
| human_readable_id | int64 | Sequential integer (0-based) |
| source | string | Source entity title (must exist in entities.parquet) |
| target | string | Target entity title (must exist in entities.parquet) |
| description | string | Description of the relationship |
| weight | float64 | Relationship strength 0.0–10.0 (how many chunks mention it) |
| text_unit_ids | list[string] | Chunk IDs where this relationship appears |
| document_ids | list[string] | Document IDs where this relationship appears |
| attributes | map[string,string] | Optional extra attributes (may be null) |

---

## communities.parquet

| column | dtype | description |
|---|---|---|
| id | string | Deterministic UUID (hash of sorted member entity IDs) |
| human_readable_id | int64 | Sequential integer (0-based) |
| community | int64 | Community index assigned by Leiden algorithm |
| level | int64 | Hierarchy level (0 = finest grain) |
| title | string | Auto-generated: "Community {community}" |
| entity_ids | list[string] | Entity IDs in this community |
| relationship_ids | list[string] | Relationship IDs internal to this community |
| text_unit_ids | list[string] | All chunk IDs covered by this community |

---

## community_reports.parquet

| column | dtype | description |
|---|---|---|
| id | string | UUID (same as communities.parquet id) |
| human_readable_id | int64 | Sequential integer (0-based) |
| community | int64 | Community index |
| level | int64 | Hierarchy level |
| title | string | Descriptive title Claude writes (not "Community N") |
| summary | string | 2-4 sentence executive summary |
| full_content | string | Full structured report (see PROMPTS.md for format) |
| rank | float64 | Importance score 0.0–10.0 (Claude assigns) |
| rank_explanation | string | One sentence explaining the rank |
| findings | list[map[string,string]] | List of {summary, explanation} finding objects |

---

## index_meta.json

```json
{
  "version": "3.0",
  "indexed_at": "<ISO8601 timestamp>",
  "document_count": 0,
  "chunk_count": 0,
  "entity_count": 0,
  "relationship_count": 0,
  "community_count": 0,
  "input_files": ["list of filenames"],
  "chunk_size": 600,
  "overlap": 100
}
```
