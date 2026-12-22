"""Runs the build steps in order:

    1. Document loader       -> data/documents.json
    2. Entity extraction     -> data/entities.json
    3. Relationship mapping  -> data/schemes.csv, data/relationships.csv
    4. Graph storage         -> Neo4j Aura or data/graph.pkl

    python run_pipeline.py --limit 5        # quick test with 5 schemes
    python run_pipeline.py                  # all schemes
    python run_pipeline.py --skip-download  # reuse data/documents.json (e.g. after editing aliases.json)

Then step 5 (graph query) runs inside the app:  streamlit run app.py
"""
import argparse
import sys

import step1_document_loader
from step2_entity_extraction import extract
from step3_relationship_mapping import map_relationships
from step4_graph_storage import store_graph


def banner(text: str):
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only the first N schemes")
    ap.add_argument("--skip-download", action="store_true", help="skip step 1, reuse data/documents.json")
    ap.add_argument("--refresh", action="store_true", help="step 2: send every document to the LLM again")
    args = ap.parse_args()

    if not args.skip_download:
        banner("STEP 1 - Document loader")
        sys.argv = ["step1_document_loader.py"] + (["--limit", str(args.limit)] if args.limit else [])
        step1_document_loader.main()
    banner("STEP 2 - Entity extraction (LLM)")
    extract(args.refresh)
    banner("STEP 3 - Relationship mapping + entity resolution")
    map_relationships()
    banner("STEP 4 - Graph storage")
    store_graph()
    print("\nDone. Now run:  streamlit run app.py")


if __name__ == "__main__":
    main()
