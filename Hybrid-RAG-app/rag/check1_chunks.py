"""Step 7b: Corrective RAG (Check 1). Grade what was found BEFORE the LLM answers.

correct    enough on the page            -> answer from the page
ambiguous  only part of the answer       -> page + web search
incorrect  nothing useful                -> web search only
"""
from typing import Literal

from langsmith import traceable
from pydantic import BaseModel, Field

from rag.llm import ask_json


class Grade(BaseModel):
    relevant_chunks: list[int] = Field(description="Numbers of the chunks that help to answer")
    relevant_facts: list[int] = Field(description="Numbers of the graph facts that help to answer")
    verdict: Literal["correct", "ambiguous", "incorrect"]
    reason: str = Field(description="One short sentence")


PROMPT = """You grade search results for a chatbot about agriculture schemes. Do not answer the question.
Mark a chunk or fact as relevant only if it helps to answer THIS question. If the question is about
an item (such as conoweeder), every scheme that covers the item is relevant.

Verdict:
- correct: the relevant results contain the answer.
- ambiguous: they contain only a part of what is asked.
- incorrect: none of them helps.
The results come from a page with figures of about 2007 to 2011. If the question clearly asks for
today's, the latest, or a later year's figure, the verdict is ambiguous at best."""


@traceable(run_type="chain", name="check1_corrective_rag")
def grade(question, chunks, facts):
    """Returns the kept chunks, the kept facts, the verdict and the reason."""
    if not chunks and not facts:
        return [], [], "incorrect", "Nothing was found."
    shown = "\n\n".join(f"CHUNK {n}\n{c['text']}" for n, c in enumerate(chunks, 1))
    lines = "\n".join(f"FACT {n}: {f['scheme']} | {f['relation']} | {f['value']}" for n, f in enumerate(facts, 1))
    result = ask_json(PROMPT, f"Question: {question}\n\n{shown}\n\n{lines}", Grade)
    good_chunks = [c for n, c in enumerate(chunks, 1) if n in result.relevant_chunks]
    good_facts = [f for n, f in enumerate(facts, 1) if n in result.relevant_facts]
    verdict = result.verdict if good_chunks or good_facts else "incorrect"
    if verdict == "incorrect" and (good_chunks or good_facts):
        verdict = "ambiguous"                    # something useful was kept, so it is not all wrong
    return good_chunks, good_facts, verdict, result.reason
