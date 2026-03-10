#!/usr/bin/env python3
"""Community detection for GraphRAG using the Leiden algorithm.

Reads entities.parquet and relationships.parquet, runs Leiden community detection
at multiple resolution levels, writes communities.parquet.

No LLM calls — fully deterministic.

Usage:
    python community.py --entities graphrag_data/output/entities.parquet \
                        --relationships graphrag_data/output/relationships.parquet \
                        --output graphrag_data/output/communities.parquet
"""

import argparse
import hashlib
import json
import uuid
from pathlib import Path


def deterministic_uuid(*parts: str) -> str:
    key = "|".join(sorted(parts))
    digest = hashlib.sha256(key.encode()).hexdigest()
    return f"{digest[0:8]}-{digest[8:12]}-4{digest[13:16]}-{digest[16:20]}-{digest[20:32]}"


def run_leiden(entities_path: Path, relationships_path: Path) -> list[dict]:
    """Run Leiden community detection. Falls back to connected-components if graspologic unavailable."""
    try:
        import pandas as pd
    except ImportError:
        raise ImportError("pandas required: pip install pandas pyarrow")

    entities_df = pd.read_parquet(entities_path)
    rels_df = pd.read_parquet(relationships_path)

    entity_ids = entities_df["id"].tolist()
    entity_id_set = set(entity_ids)

    # Build edge list — filter to known entities
    edges = []
    for _, row in rels_df.iterrows():
        src = row["source"]
        tgt = row["target"]
        # Look up by title
        src_rows = entities_df[entities_df["title"] == src]["id"]
        tgt_rows = entities_df[entities_df["title"] == tgt]["id"]
        if not src_rows.empty and not tgt_rows.empty:
            edges.append((src_rows.iloc[0], tgt_rows.iloc[0], float(row.get("weight", 1.0))))

    # Try graspologic (Microsoft's graph library, used by original GraphRAG)
    try:
        import graspologic.partition as gp
        import networkx as nx

        G = nx.Graph()
        G.add_nodes_from(entity_ids)
        for src, tgt, w in edges:
            G.add_edge(src, tgt, weight=w)

        # Run at two resolution levels for hierarchy
        communities_by_level = []
        for level, resolution in enumerate([1.0, 0.5]):
            partition = gp.leiden(G, resolution=resolution, random_seed=42)
            communities_by_level.append((level, partition))

        print(f"  Used graspologic Leiden algorithm")

    except ImportError:
        # Fallback: simple connected components as community 0
        print(f"  [WARN] graspologic not installed. Using connected components fallback.")
        print(f"  Install for real Leiden: pip install graspologic")
        import networkx as nx

        G = nx.Graph()
        G.add_nodes_from(entity_ids)
        for src, tgt, w in edges:
            G.add_edge(src, tgt, weight=w)

        partition = {}
        for community_id, component in enumerate(nx.connected_components(G)):
            for node in component:
                partition[node] = community_id

        communities_by_level = [(0, partition)]

    # Build community rows
    all_communities = []
    human_id = 0

    for level, partition in communities_by_level:
        # Group entities by community
        community_members: dict[int, list[str]] = {}
        for entity_id, community_idx in partition.items():
            if entity_id not in entity_id_set:
                continue
            community_members.setdefault(community_idx, []).append(entity_id)

        for community_idx, member_ids in sorted(community_members.items()):
            # Find relationships internal to this community
            member_set = set(member_ids)
            internal_rels = []
            chunk_ids: set[str] = set()

            for _, row in rels_df.iterrows():
                src_rows = entities_df[entities_df["title"] == row["source"]]["id"]
                tgt_rows = entities_df[entities_df["title"] == row["target"]]["id"]
                if not src_rows.empty and not tgt_rows.empty:
                    if src_rows.iloc[0] in member_set and tgt_rows.iloc[0] in member_set:
                        internal_rels.append(row["id"])
                        _tids = row.get("text_unit_ids")
                        for cid in (_tids if _tids is not None else []):
                            chunk_ids.add(cid)

            # Collect text units from member entities
            for _, ent_row in entities_df[entities_df["id"].isin(member_ids)].iterrows():
                _etids = ent_row.get("text_unit_ids")
                for cid in (_etids if _etids is not None else []):
                    chunk_ids.add(cid)

            comm_id = deterministic_uuid("community", str(level), *sorted(member_ids))

            all_communities.append({
                "id": comm_id,
                "human_readable_id": human_id,
                "community": community_idx,
                "level": level,
                "title": f"Community {community_idx}",
                "entity_ids": sorted(member_ids),
                "relationship_ids": sorted(internal_rels),
                "text_unit_ids": sorted(chunk_ids),
            })
            human_id += 1

    return all_communities


def main():
    parser = argparse.ArgumentParser(description="Run community detection for GraphRAG")
    parser.add_argument("--entities", required=True)
    parser.add_argument("--relationships", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    entities_path = Path(args.entities)
    relationships_path = Path(args.relationships)
    output_path = Path(args.output)

    print("Running community detection...")
    communities = run_leiden(entities_path, relationships_path)

    import pandas as pd
    df = pd.DataFrame(communities)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, compression="snappy", index=False)
    print(f"Written: {output_path} ({len(df)} communities across {df['level'].nunique()} levels)")


if __name__ == "__main__":
    main()
