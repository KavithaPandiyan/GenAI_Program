"""STEP 5 - GRAPH QUERY
Answers a question from the knowledge graph:
  a. Plan     - the LLM maps the question to node names that exist in the graph (crops, beneficiaries...)
  b. Query    - Cypher follows the links from those nodes to schemes; they are ranked,
                and the best BM25 keyword matches are added too (hybrid retrieval)
  c. Answer   - the LLM writes the reply using only the facts of the chosen schemes

    python step5_graph_query.py "Which schemes help paddy farmers?"
"""
import re
from collections import defaultdict

from pydantic import BaseModel, Field
from rank_bm25 import BM25Okapi

from common import LINKS, BenefitType, get_llm, norm
from graph_store import get_store

REFUSAL = ("I can only help with Tamil Nadu Agriculture and Farmers Welfare schemes. "
           "Ask me about a crop, a subsidy, free items, training or how to apply.")


class QueryPlan(BaseModel):
    on_topic: bool = Field(description="True if the question is about government schemes, farming support, "
                                       "subsidies, eligibility or applying. Greetings also count as true.")
    question_en: str = Field(description="The question as a standalone English question (use the chat history "
                                         "for follow-ups like 'what about paddy?').")
    schemes: list[str] = Field(description="Scheme names from the list that the question names or clearly means.")
    departments: list[str]
    beneficiaries: list[str]
    crops: list[str]
    items: list[str]
    offices: list[str]
    benefit_types: list[BenefitType]


PLAN_SYSTEM = """You turn a user's question into a search plan for a knowledge graph of Tamil Nadu government schemes.
The user may write in English or Tamil.
Pick values ONLY from the lists below and copy them exactly. Leave a list empty when nothing fits.
Include closely related names (for "pulses" also pick Black gram, Green gram, Red gram if they are listed;
for "poor farmers" pick Small and marginal farmers if listed).

Schemes: {Scheme}
Departments: {Department}
Beneficiaries: {Beneficiary}
Crops: {Crop}
Items: {Item}
Offices: {Office}

Recent chat:
{history}"""

ANSWER_SYSTEM = """You are a helpful assistant for Tamil Nadu Agriculture - Farmers Welfare schemes.
Rules:
- Answer ONLY from the scheme facts below. Do not use outside knowledge or invent amounts.
- The schemes below were found as possibly relevant. If a scheme is related to the question even when
  the wording differs (e.g. the user asks for "seeds" and a scheme produces or subsidises seeds),
  explain what that scheme offers and who it is for, and say clearly what the page does not state.
- Only if none of the schemes below is related, say you could not find it in the scheme pages and
  suggest asking the local Agriculture office.
- Name every scheme you use and give its link. Use short bullet points.
- Reply in the same language as the user's question (Tamil or English). In Tamil replies, keep
  scheme names, office names, links and amounts exactly as written in English; translate only the explanation.
- End with one line: please confirm details on tn.gov.in or at the Agriculture office, as scheme terms can change.

Scheme facts:
{context}"""

FIELD_TO_LABEL = {"departments": "Department", "beneficiaries": "Beneficiary", "crops": "Crop",
                  "items": "Item", "offices": "Office", "benefit_types": "BenefitType"}


def tokens(text: str) -> list[str]:
    """Lower-case words with a simple plural cut, so 'seeds' matches 'seed'."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words]


def history_text(history: list[dict]) -> str:
    last = [f"{m['role']}: {m['content'][:300]}" for m in history[-4:]]
    return "\n".join(last) or "(none)"


class SchemeRAG:
    def __init__(self, store=None, llm=None, max_schemes: int = 6):
        self.store = store or get_store()
        self.llm = llm or get_llm()
        self.max_schemes = max_schemes
        self.schemes = self.store.all_schemes()
        if not self.schemes:
            raise RuntimeError("The graph is empty. Run: python run_pipeline.py")
        self.names = {label: self.store.names(label) for label in ["Scheme", *LINKS]}
        self.by_key = {norm(s["name"]): s["name"] for s in self.schemes}
        docs = [tokens(f"{s['name']} {s['name']} {s.get('summary', '')} "
                       f"{' '.join(s.get('benefits', []))} {s.get('text', '')[:2000]}") for s in self.schemes]
        self.bm25 = BM25Okapi(docs)

    def plan(self, question: str, history: list[dict]) -> QueryPlan:
        lists = {k: "; ".join(v) or "(none)" for k, v in self.names.items()}
        return self.llm.with_structured_output(QueryPlan).invoke([
            ("system", PLAN_SYSTEM.format(history=history_text(history), **lists)),
            ("human", question),
        ])

    def retrieve(self, plan: QueryPlan) -> list[dict]:
        """Score = 10 if the scheme is named + 1 for every filter group it matches. Keyword score breaks ties."""
        score, reasons = defaultdict(int), defaultdict(list)
        for name in plan.schemes:
            if norm(name) in self.by_key:
                real = self.by_key[norm(name)]
                score[real] += 10
                reasons[real].append("named in the question")
        for field, label in FIELD_TO_LABEL.items():
            values = getattr(plan, field)
            if values:
                for scheme in self.store.schemes_linked(label, values):
                    score[scheme] += 1
                    reasons[scheme].append(f"{LINKS[label]} {label}")

        keyword = dict(zip((s["name"] for s in self.schemes), self.bm25.get_scores(tokens(plan.question_en))))
        ranked = sorted(score, key=lambda s: (score[s], keyword.get(s, 0)), reverse=True)
        if ranked:
            top = score[ranked[0]]
            # keep schemes that match as many filters as the best one (intersection first)
            ranked = [s for s in ranked if score[s] >= min(top, 10)]
        # Hybrid: also add the best keyword (BM25) matches, so a scheme whose page says "seeds"
        # is found even when the LLM didn't map "seeds" to a graph node.
        by_keyword = sorted(keyword.items(), key=lambda kv: kv[1], reverse=True)
        best = by_keyword[0][1] if by_keyword else 0
        extra = [s for s, v in by_keyword[:3] if v > 0 and v >= 0.5 * best and s not in ranked]
        extra = extra[: 4 if not ranked else 2]
        for s in extra:
            reasons[s].append("keyword search")
        ranked = ranked[: self.max_schemes - len(extra)] + extra
        return [{"name": s, "score": score.get(s, 0), "keyword": round(keyword.get(s, 0), 2),
                 "matched": ", ".join(dict.fromkeys(reasons[s]))} for s in ranked[: self.max_schemes]]

    def context(self, matches: list[dict]) -> tuple[list[str], list[tuple]]:
        blocks, edges = [], []
        for m in matches:
            d = self.store.scheme(m["name"])
            if not d:
                continue
            links = d.get("links", {})
            lines = [f"### {d['name']}", f"Link: {d['url']}"]
            if d.get("summary"):
                lines.append(f"Summary: {d['summary']}")
            for label, items in links.items():
                lines.append(f"{label}: {', '.join(items)}")
                edges += [(d["name"], LINKS[label], item, label) for item in items]
            for field in ["benefits", "eligibility", "how_to_apply"]:
                if d.get(field):
                    lines.append(f"{field.replace('_', ' ').title()}: " + "; ".join(d[field]))
            lines.append(f"Page text (extract): {d.get('text', '')[:2500]}")
            blocks.append("\n".join(lines))
        return blocks, edges

    def ask(self, question: str, history: list[dict] | None = None) -> dict:
        history = history or []
        self.store.queries.clear()
        plan = self.plan(question, history)
        if not plan.on_topic:
            return {"answer": REFUSAL, "plan": plan.model_dump(), "matches": [], "queries": [], "edges": [],
                    "contexts": []}
        matches = self.retrieve(plan)
        if not matches:
            answer = ("I couldn't find a matching scheme in the pages I have. "
                      "Try naming a crop or a benefit, or ask your local Agriculture office.")
            return {"answer": answer, "plan": plan.model_dump(), "matches": [], "queries": list(self.store.queries),
                    "edges": [], "contexts": []}
        contexts, edges = self.context(matches)
        messages = [("system", ANSWER_SYSTEM.format(context="\n\n".join(contexts)))]
        messages += [(m["role"], m["content"]) for m in history[-4:]]
        messages.append(("human", question))
        answer = self.llm.invoke(messages).content
        return {"answer": answer, "plan": plan.model_dump(), "matches": matches,
                "queries": list(self.store.queries), "edges": edges, "contexts": contexts}


def graph_html(edges: list[tuple], height: int = 430) -> str:
    """Small interactive picture of the facts used for one answer. Tooltips are escaped because they show page text."""
    from html import escape

    from pyvis.network import Network

    colours = {"Scheme": "#1D9E75", "Department": "#888780", "Beneficiary": "#D4537E", "Crop": "#639922",
               "Item": "#BA7517", "BenefitType": "#7F77DD", "Office": "#378ADD", "Funding": "#D85A30"}
    net = Network(height=f"{height}px", width="100%", directed=True, cdn_resources="remote")
    for scheme, rel, item, label in edges:
        net.add_node(f"Scheme:{scheme}", label=scheme[:28], title=escape(scheme), color=colours["Scheme"], shape="box",
                     font={"color": "white"})
        net.add_node(f"{label}:{item}", label=item[:24], title=escape(f"{label}: {item}"), color=colours.get(label, "#999"))
        net.add_edge(f"Scheme:{scheme}", f"{label}:{item}", title=rel, label=rel, font={"size": 9})
    net.set_options('{"physics": {"barnesHut": {"springLength": 140}}, "edges": {"arrows": {"to": {"scaleFactor": 0.5}}}}')
    return net.generate_html()


if __name__ == "__main__":
    import sys

    rag = SchemeRAG()
    result = rag.ask(" ".join(sys.argv[1:]) or "Which schemes help paddy farmers?")
    print("\n".join(result["queries"]), "\n")
    print("Schemes:", [m["name"] for m in result["matches"]], "\n")
    print(result["answer"])
    rag.store.close()