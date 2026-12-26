"""Step 11: compare RAG, KG RAG and Hybrid RAG on the same questions.

    python -m evaluation.evaluate                 all 10 questions
    python -m evaluation.evaluate --questions 2   a short test
    python -m evaluation.evaluate --refresh       forget saved results and start again

Two kinds of scores, from 0 to 1:
  Facts found        by code: how many of the known facts (taken from the TNAU page) are in the answer
  DeepEval metrics   by an LLM: Faithfulness, Answer relevancy, Contextual recall
Web search is off, so that only the retrieval is compared. Finished results are saved, so a stopped run
goes on where it ended.
"""
import csv
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")
os.environ.setdefault("DEEPEVAL_DISABLE_DOTENV", "1")

from deepeval.metrics import AnswerRelevancyMetric, ContextualRecallMetric, FaithfulnessMetric
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase

import config
from rag import generator, llm
from rag.pipeline import run

HERE = Path(__file__).resolve().parent
SAVED, TABLE, SUMMARY = HERE / "results.json", HERE / "results.csv", HERE / "summary.md"
MODES = {"RAG only": (True, False), "KG RAG only": (False, True), "Hybrid RAG": (True, True)}
METRICS = {"Faithfulness": FaithfulnessMetric, "Answer relevancy": AnswerRelevancyMetric,
           "Contextual recall": ContextualRecallMetric}
COLUMNS = ["Facts found", *METRICS]
LOCK = Lock()


class Judge(DeepEvalBaseLLM):
    """Lets DeepEval use the same OpenAI model and settings as the chatbot."""

    def load_model(self, *args, **kwargs):
        return None

    def get_model_name(self, *args, **kwargs):
        return config.OPENAI_MODEL

    def generate(self, prompt, schema=None, **kwargs):
        system = "Follow the instructions exactly. If JSON is asked, return only JSON."
        if schema is not None:
            try:
                return llm.ask_json(system, prompt, schema)
            except Exception:                              # schema not accepted: plain JSON text instead
                pass
        return llm.ask_text(system, prompt)

    async def a_generate(self, prompt, schema=None, **kwargs):
        return self.generate(prompt, schema)


def facts_found(answer, facts):
    """Share of the known facts in the answer, and the missing ones."""
    text = re.sub(r"(?<=\d),(?=\d)", "", answer)
    missing = [f for f in facts if not re.search(f, text, re.I)]
    return 1 - len(missing) / len(facts), missing


def test(item, mode):
    use_rag, use_kg = MODES[mode]
    start = time.time()
    r = run(item["question"], use_rag=use_rag, use_kg=use_kg, use_web=False)
    seconds = time.time() - start
    share, missing = facts_found(r["answer"], item["facts"])
    row = {"id": item["id"], "question": item["question"], "mode": mode, "Facts found": share,
           "missing": "; ".join(missing), "check2": (r["check2"] or {}).get("score"), "seconds": round(seconds, 1),
           "answer": r["answer"], "problems": []}
    found = generator.evidence(r["chunks"], r["facts"])["schemes"]
    case = LLMTestCase(input=item["question"], actual_output=r["answer"], expected_output=item["expected"],
                       retrieval_context=[f"{s['name']}\n{s['text']}" for s in found] or ["(nothing found)"])
    for name, metric in METRICS.items():
        try:
            m = metric(threshold=0.7, model=Judge(), async_mode=False, include_reason=False)
            row[name] = m.measure(case, _show_indicator=False)
        except Exception as error:                         # one failed metric does not stop the run
            row[name] = None
            row["problems"].append(f"{name}: {type(error).__name__}: {error}"[:200])
    return row


def average(rows, column):
    values = [r[column] for r in rows if r.get(column) is not None]
    return sum(values) / len(values) if values else None


def show(value):
    return "-" if value is None else f"{value:.2f}"


def report(rows, asked):
    by_mode = {mode: [r for r in rows if r["mode"] == mode] for mode in MODES}
    head = ["Mode", *COLUMNS, "Check 2 (of 10)", "Seconds"]
    table = [[mode, *(show(average(rs, c)) for c in COLUMNS),
              "-" if average(rs, "check2") is None else f"{average(rs, 'check2'):.1f}",
              f"{average(rs, 'seconds'):.0f}"] for mode, rs in by_mode.items() if rs]
    width = [max(len(str(line[i])) for line in [head, *table]) for i in range(len(head))]
    print("\nAVERAGE SCORES (0 to 1)")
    for line in [head, *table]:
        print("  " + "  ".join(str(cell).ljust(w) for cell, w in zip(line, width)))
    print("\nFACTS FOUND, question by question")
    print(f"  {'':<62}" + "".join(f"{m:<13}" for m in MODES))
    for item in asked:
        cells = {r["mode"]: r for r in rows if r["id"] == item["id"]}
        print(f"  {item['id']:>2}. {item['question'][:56]:<58}" + "".join(
            f"{show(cells[m]['Facts found']) if m in cells else '-':<13}" for m in MODES))
    for r in rows:
        if r["missing"]:
            print(f"  Missing in question {r['id']}, {r['mode']}: {r['missing']}")
    for r in rows:
        for p in r["problems"]:
            print(f"  Metric failed in question {r['id']}, {r['mode']}: {p}")

    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + [
        "| " + " | ".join(map(str, line)) + " |" for line in table]
    SUMMARY.write_text(f"Questions: {len(asked)}. Model and judge: {config.OPENAI_MODEL}. Web search off.\n\n"
                       + "\n".join(lines) + "\n", encoding="utf-8")
    with TABLE.open("w", newline="", encoding="utf-8-sig") as file:       # utf-8-sig: Excel shows Tamil correctly
        writer = csv.DictWriter(file, ["id", "question", "mode", *COLUMNS, "missing", "check2", "seconds", "answer"],
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print("\nSaved evaluation/results.csv and evaluation/summary.md")


def main():
    asked = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    if "--questions" in sys.argv:
        asked = asked[:int(sys.argv[sys.argv.index("--questions") + 1])]
    saved = {}
    if SAVED.exists() and "--refresh" not in sys.argv:
        saved = json.loads(SAVED.read_text(encoding="utf-8"))
    name = lambda item, mode: f"{config.OPENAI_MODEL}|{mode}|{item['question']}"
    todo = [(i, m) for i in asked for m in MODES if name(i, m) not in saved]
    print(f"{len(asked)} questions x {len(MODES)} modes. To do: {len(todo)}, already saved: "
          f"{len(asked) * len(MODES) - len(todo)}")

    def work(job):
        item, mode = job
        try:
            row = test(item, mode)
        except Exception as error:
            print(f"  FAILED question {item['id']}, {mode}: {type(error).__name__}: {str(error)[:150]}\n", end="")
            return
        with LOCK:
            if not row["problems"]:                        # rows with a failed metric are tried again next time
                saved[name(item, mode)] = row
                SAVED.write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")
            else:
                extra.append(row)
            print(f"  question {item['id']:>2}, {mode:<12} facts {show(row['Facts found'])}  {row['seconds']} s\n", end="")

    extra = []
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(work, todo))
    order = list(MODES)
    rows = [saved[name(i, m)] for i in asked for m in MODES if name(i, m) in saved] + extra
    if not rows:
        sys.exit("No results. Check the error lines above.")
    report(sorted(rows, key=lambda r: (r["id"], order.index(r["mode"]))), asked)


if __name__ == "__main__":
    main()
