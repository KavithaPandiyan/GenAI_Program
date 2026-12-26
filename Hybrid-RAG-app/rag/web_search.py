"""Backup search on the web, used only when a check fails. Uses the same OpenAI key."""
import re

from langsmith import traceable

import config
from rag.llm import client

PROMPT = """Search the web for facts that answer this question about Indian agriculture schemes.
Prefer official sites (gov.in, nic.in, tnau.ac.in, pib.gov.in). Give the facts in at most 8 short lines,
with the year of each figure. If you find nothing reliable, reply only: NOT FOUND

Question: """


@traceable(run_type="tool", name="web_search")
def search(question):
    """Returns {'text', 'sources', 'error'}. A failed web search never stops the chatbot."""
    try:
        answer = client().responses.create(
            model=config.WEB_MODEL, input=PROMPT + question, tool_choice="required",
            tools=[{"type": "web_search", "user_location": {"type": "approximate", "country": "IN"}}])
    except Exception as error:                                   # e.g. no access, no internet
        return {"text": "", "sources": [], "error": f"{type(error).__name__}: {error}"[:300]}
    sources = {}
    for item in answer.output:
        for part in getattr(item, "content", None) or []:
            for note in getattr(part, "annotations", None) or []:
                if getattr(note, "type", "") == "url_citation":
                    url = re.sub(r"[?&]utm_source=openai", "", note.url)
                    sources[url] = note.title or url
    text = "" if "NOT FOUND" in answer.output_text or not sources else answer.output_text
    return {"text": text, "sources": [{"title": t, "url": u} for u, t in sources.items()] if text else [],
            "error": ""}
