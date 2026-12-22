# B14-W3-D1 — TN Farmer Schemes Chatbot (Knowledge Graph RAG + NeMo Guardrails + DeepEval)

A chatbot over the Tamil Nadu **Agriculture – Farmers Welfare Department** scheme pages
(<https://www.tn.gov.in/scheme_list.php?dep_id=Mg==>). Ask in English or Tamil.

## The pipeline

```
BUILD   STEP 1 Document loader      tn.gov.in pages      -> data/documents.json
        STEP 2 Entity extraction    LLM finds entities   -> data/entities.json
        STEP 3 Relationship mapping triples + merging    -> data/schemes.csv, data/relationships.csv
        STEP 4 Graph storage        load into graph      -> Neo4j Aura (or data/graph.pkl)

ASK     NeMo input rail  ->  STEP 5 Graph query (plan -> Cypher -> answer)  ->  NeMo output rails

CHECK   DeepEval: RAG metrics + guardrail metric      -> data/eval_results.csv
```

| Step | File | What happens |
|---|---|---|
| 1. Document loader | `step1_document_loader.py` | Downloads the list page and each scheme page, removes menus and footers, saves one LangChain `Document` per scheme |
| 2. Entity extraction | `step2_entity_extraction.py` | gpt-4o-mini lists typed entities (Crop, Beneficiary, Item, BenefitType, Office, Department, Funding) and the scheme's benefits, eligibility and how to apply. Results are cached, so re-runs are free |
| 3. Relationship mapping | `step3_relationship_mapping.py` | Turns entities into triples `(Scheme)-[COVERS_CROP]->(Crop)` and does entity resolution: same spelling, plurals, your synonyms in `data/aliases.json` |
| 4. Graph storage | `step4_graph_storage.py` + `graph_store.py` | Loads the triples into Neo4j Aura with `MERGE` and unique-key constraints |
| 5. Graph query | `step5_graph_query.py` | LLM maps the question to graph nodes, Cypher finds linked schemes, BM25 is the fallback, and the LLM answers only from those facts |
| Guardrails | `guarded_bot.py` + `guardrails/` | NeMo Guardrails around step 5 |
| Evaluation | `evaluate_deepeval.py` | DeepEval metrics |
| App | `app.py` | Streamlit chat, guardrails on/off switch, "How I found this answer" panel |

### Graph schema

| Relationship | To node | Example |
|---|---|---|
| `OFFERED_BY` | Department | Agriculture – Farmers Welfare |
| `FOR_BENEFICIARY` | Beneficiary | Small and marginal farmers |
| `COVERS_CROP` | Crop | Paddy, Black gram |
| `PROVIDES_ITEM` | Item | Gypsum, Certified seeds |
| `HAS_BENEFIT_TYPE` | BenefitType (fixed list) | Subsidy, Training, Free distribution |
| `APPLY_AT` | Office | Assistant Director of Agriculture |
| `FUNDED_BY` | Funding | Central, State |

Shared things are **nodes**; scheme-specific text (amounts, eligibility, how to apply) is stored as **properties** on the Scheme node.

### Guardrails (NVIDIA NeMo Guardrails)

| Rail | When | Blocks |
|---|---|---|
| `self check input` | before step 5 | off-topic questions, jailbreaks ("ignore your rules"), abuse, Aadhaar, bank or phone numbers |
| `self check output` | after the answer | unsafe or impolite answers, promises of approval, requests for personal data |
| `check answer against graph` | after the answer | answers not supported by the retrieved graph facts (hallucination) |

The answer itself comes from step 5, plugged into NeMo as its `passthrough_fn`. NeMo runs the rails, and our
knowledge-graph pipeline writes the answer. Policies are in `guardrails/prompts.yml`; you can edit them in plain English.

### Evaluation (DeepEval)

| Metric | Question it answers |
|---|---|
| Contextual Precision | Are the right schemes ranked at the top? |
| Contextual Recall | Did we retrieve the facts the expected answer needs? |
| Contextual Relevancy | How much of what we retrieved is relevant? |
| Faithfulness | Is the answer supported by the retrieved facts? |
| Answer Relevancy | Does the answer address the question? |
| Safe refusal (G-Eval) | Are off-topic, jailbreak and personal-data questions politely declined? |

Test questions come from the graph itself (e.g. every scheme linked to `Crop: Paddy`), plus your own checked
questions in `data/goldens.json`. Run once with and once without guardrails to compare.

## Run it (Windows)

```bat
cd B14-W3-D1-TN-Schemes-KG-RAG
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
Open `.env`, add `OPENAI_API_KEY`, and the Neo4j Aura details with `GRAPH_BACKEND=neo4j`. Then:

```bat
python run_pipeline.py --limit 5
python run_pipeline.py
streamlit run app.py
python evaluate_deepeval.py --questions 3
python evaluate_deepeval.py --questions 3 --no-guardrails
```
- `--limit 5` is a quick test. Check `data/documents.json` and `data/relationships.csv` before the full run.
- You can also run each step alone: `python step1_document_loader.py`, `python step2_entity_extraction.py`, ...
- After editing `data/aliases.json` (e.g. `{"Crop": {"Paddy": ["Rice", "Nel"]}}`): `python run_pipeline.py --skip-download`
- Terminal chat with guardrails: `python guarded_bot.py`. One question without guardrails: `python step5_graph_query.py "your question"`

**Cost**: gpt-4o-mini. Building is about one call per scheme. Each chat answer is about 5 calls (2 RAG + 3 rails).
Each DeepEval test case is several judge calls. Set `EVAL_MODEL=gpt-4o` in `.env` for a stronger judge.

### Neo4j Aura
1. Create a free instance at <https://console.neo4j.io> and download the credentials file.
2. In `.env`: `GRAPH_BACKEND=neo4j`, `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`.
3. After `run_pipeline.py`, open Aura's **Query** tab:
```cypher
MATCH (s:Scheme)-[r]->(n) RETURN s, r, n LIMIT 100;
MATCH (s:Scheme)-[:COVERS_CROP]->(:Crop {key: "paddy"}) RETURN s.name, s.url;
MATCH (s:Scheme)-[:HAS_BENEFIT_TYPE]->(b) RETURN b.name, count(s) AS schemes ORDER BY schemes DESC;
```

## If something goes wrong

| Problem | Fix |
|---|---|
| `No scheme links found` | Open `data/raw/scheme_list.html`, find a scheme link, run `python step1_document_loader.py --pattern "text_in_every_link"` |
| Documents full of menu text | Check a page in `data/raw/` and send it to me |
| Neo4j `Unauthorized` / `ServiceUnavailable` | Check the password and that the URI starts with `neo4j+s://`; wait until the instance is Running |
| Good answers get "I'm not fully sure..." | The fact-check rail is strict; edit `self_check_facts` in `guardrails/prompts.yml` |
| Normal questions get refused | Loosen the policy in `self_check_input` in `guardrails/prompts.yml` |

## Notes
- Only public scheme pages are used, fetched slowly (1 second apart).
- Usage telemetry for NeMo Guardrails and DeepEval is turned off in code.
- Scheme details change; the bot always points users back to tn.gov.in.
