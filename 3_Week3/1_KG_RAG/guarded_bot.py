"""GUARDRAILS - NVIDIA NeMo Guardrails wrapped around step 5 (graph query).

    user message
      -> INPUT RAIL   self check input: blocks off-topic, jailbreak, abusive or personal-data messages
      -> step 5 knowledge-graph RAG writes the answer (registered as NeMo's passthrough_fn)
      -> OUTPUT RAILS self check output: blocks unsafe answers
                      check answer against graph: blocks answers the graph facts don't support

Config lives in the guardrails/ folder (config.yml, prompts.yml, rails.co).

    python guarded_bot.py                 # chat in the terminal
"""
import asyncio
import os

os.environ.setdefault("NEMO_GUARDRAILS_NO_USAGE_STATS", "1")  # don't send usage stats to NVIDIA

from nemoguardrails import LLMRails, RailsConfig  # noqa: E402

from common import ROOT  # noqa: E402  (also loads .env, so OPENAI_API_KEY is set)
from step5_graph_query import SchemeRAG  # noqa: E402


class GuardedSchemeBot:
    def __init__(self, rag: SchemeRAG | None = None, rails_llm=None):
        self.rag = rag or SchemeRAG()
        config = RailsConfig.from_path(str(ROOT / "guardrails"))
        self.rails = LLMRails(config, llm=rails_llm)  # rails_llm is only for tests; normally config.yml's model
        self.rails.passthrough_fn = self._kg_answer
        self._history: list[dict] = []
        self._last: dict | None = None

    async def _kg_answer(self, context: dict | None = None, events=None):
        """Called by NeMo after the input rail allows the message. Returns (answer, facts for fact-checking)."""
        question = (context or {}).get("user_message", "")
        result = await asyncio.to_thread(self.rag.ask, question, self._history)
        self._last = result
        return result["answer"], result["contexts"]

    def ask(self, question: str, history: list[dict] | None = None) -> dict:
        self._history = history or []
        self._last = None
        # The rails check only the current question. Earlier turns (long answers full of links and
        # amounts) made the input rail block normal follow-up questions. Step 5 still gets the
        # history through self._history, so follow-ups like "what about paddy?" keep working.
        reply = self.rails.generate(messages=[{"role": "user", "content": question}])["content"]

        checks = [{"rail": c.task, "verdict": (c.completion or "").strip()[:20]}
                  for c in self.rails.explain().llm_calls]
        if self._last is None:  # the input rail stopped it before step 5 ran
            result = {"plan": {}, "matches": [], "queries": [], "edges": [], "contexts": [], "raw_answer": None}
            blocked_by = "input rail"
        else:
            result = {**self._last, "raw_answer": self._last["answer"]}
            output_blocked = any(c["rail"] == "self_check_output" and c["verdict"].lower().startswith("yes")
                                 for c in checks)
            blocked_by = None if reply == result["raw_answer"] else (
                "output rail" if output_blocked else "fact-check rail")
        result.update(answer=reply, blocked_by=blocked_by, rail_checks=checks)
        return result


if __name__ == "__main__":
    bot = GuardedSchemeBot()
    history: list[dict] = []
    print("Ask about TN Agriculture schemes (empty line to quit).")
    while question := input("\nYou: ").strip():
        out = bot.ask(question, history)
        print(f"Bot: {out['answer']}")
        print(f"     rails: {out['rail_checks']}  blocked by: {out['blocked_by']}")
        history += [{"role": "user", "content": question}, {"role": "assistant", "content": out["answer"]}]