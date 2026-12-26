# Hybrid RAG chatbot: Tamil Nadu and Central paddy schemes

A Streamlit chatbot that answers questions about paddy schemes (subsidies, eligibility, officers to contact) in
**English, Tamil and Tanglish**. It combines document search (**RAG**) with a **knowledge graph (KG RAG)** and checks every
answer before showing it.

Source: [TNAU Agritech Portal, paddy schemes](https://agritech.tnau.ac.in/expert_system/paddy/Schemes.html#cs)

![The chatbot](screenshots/hybrid.png)

## How it works

```mermaid
flowchart TD
    Q[Question] --> G1[Guardrail: remove personal numbers, block abuse]
    G1 --> S[Self-RAG: is a search needed? Translate to English]
    S --> R[RAG: vector search + BM25, merge, rerank]
    S --> K[KG RAG: facts from the graph]
    R --> C1{Check 1: is it relevant?}
    K --> C1
    C1 -->|yes| L[LLM writes one part per scheme]
    C1 -->|not enough| W[Web search] --> L
    L --> C2{Check 2: score out of 10}
    C2 -->|below 8| L
    C2 -->|8 or more| T[Translate to Tamil or Tanglish]
    T --> G2[Guardrail] --> A[Answer + sources]
```

| Part | What I used |
|---|---|
| Scraping | Playwright, connected to my open Chrome through the Playwright Extension |
| Vector DB | FAISS with OpenAI `text-embedding-3-small`, 42 chunks |
| Keyword search and rerank | BM25, then FlashRank `ms-marco-MiniLM-L-12-v2` |
| Knowledge graph | NetworkX, 310 nodes and 498 relationships from 28 schemes |
| LLM | OpenAI `gpt-6-luna` |
| Check 1 (Corrective RAG) | Grades the chunks and facts **before** the LLM answers |
| Check 2 (Self-RAG style) | Scores the answer **after** the LLM, with a proof for every sentence |
| Tracing and evaluation | LangSmith, DeepEval |

In the sidebar, RAG, KG RAG, both checks and web search can be switched on and off. "How this answer was made" shows every
step, the chunks, a picture of the graph facts and the sources.

## Results

10 questions, 3 modes, web search off. Scores from 0 to 1. The judge for the DeepEval scores is also `gpt-6-luna`.

| Mode | Facts found | Faithfulness | Answer relevancy | Contextual recall | Seconds |
|---|---|---|---|---|---|
| RAG only | 0.95 | 1.00 | **0.95** | 0.97 | 12 |
| KG RAG only | 0.90 | 0.97 | 0.93 | 0.74 | **11** |
| **Hybrid RAG** | **0.98** | 1.00 | 0.90 | **1.00** | 13 |

"Facts found" is checked by code: how many known facts from the TNAU page are in the answer.

**What I learned from it**

- **RAG only** missed a whole scheme (NFSM hybrid seeds) when the question needed four schemes.
- **KG RAG only** missed details that were never stored in the graph, such as the validity of the Kisan Credit Card.
- **Hybrid** had both: the graph lists the schemes that must be in the answer, and RAG brings the details.
- Hybrid had the lowest answer relevancy, so it is not the best on every score.
- All three modes left out the Rs.1500 subsidy for the electrical panel in the pumpset question.

This is a small test. I used some of these questions while building the chatbot, so new questions may score lower.

## Problems I found and fixed

| Problem | Fix |
|---|---|
| An LLM judge gave 10/10 to an answer with an invented officer | Each sentence needs a proof copied from the source, and code checks that it is there |
| Hybrid gave one scheme the subsidy of another scheme | The answer is written one scheme at a time, and the proof must come from the same scheme |
| Tamil answers had wrong words ("half seeds" for paddy seeds) | Check the answer in English, then translate it with a farming word list and compare the numbers |
| The officer column was mixed up while scraping | Table cells are matched by column, with a check for officer names |

## Run it

Python 3.13 on Windows, in Command Prompt:

```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

Create a file named `.env`:

```
OPENAI_API_KEY=your-key
OPENAI_MODEL=gpt-6-luna
EMBED_MODEL=text-embedding-3-small
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your-key
LANGSMITH_PROJECT=tnau-hybrid-rag
```

The data, vector DB and graph are in the `data` folder, so the app can start straight away:

```bat
python -m streamlit run app.py
```

To build everything again:

```bat
python data_prep\scrape.py
python -m indexing.build_rag
python -m indexing.build_kg
```

`scrape.py` needs the Playwright Extension in Chrome and the schemes page open. Change `PROFILE` in the file to your own Chrome
profile folder.

Demos and evaluation:

```bat
python -m rag.check2_answer
python -m rag.guardrails
python -m rag.translate
python -m pip install deepeval
python -m evaluation.evaluate
```

## Folders

```
app.py            Streamlit chatbot
config.py         settings
data_prep/        scrape the page and clean it into Markdown
indexing/         build the vector DB and the knowledge graph
rag/              the pipeline: self_rag, retriever, kg_retriever, check1_chunks, generator,
                  check2_answer, translate, guardrails, web_search, pipeline
evaluation/       questions, DeepEval script, results
data/schemes.md   the cleaned schemes
```

## Limits

- Figures on the TNAU page are from about 2007 to 2011. The chatbot says so under its answers. Please confirm with the
  officer before applying.
- The knowledge graph was filled by an LLM, so it can miss facts.
- Each question needs several LLM calls and takes about 13 seconds.
