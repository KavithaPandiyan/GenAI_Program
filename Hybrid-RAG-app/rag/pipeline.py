"""Steps 7, 8 and 9: the full flow for one question.

    python -m rag.pipeline "What is the subsidy for a conoweeder?"
    python -m rag.pipeline --no-kg  "..."     RAG only
    python -m rag.pipeline --no-rag "..."     knowledge graph only
Other switches: --no-check1  --no-check2  --no-web

Guardrail -> Self-RAG -> RAG + KG RAG -> Check 1 (Corrective RAG) -> web search if needed
-> LLM answer -> Check 2 (score out of 10) -> below 8: write again, then web search
-> Guardrail -> output
"""
import sys

from langsmith import traceable

import config
from rag import check1_chunks, check2_answer, generator, guardrails, kg_retriever, retriever, self_rag, translate, web_search

OFF_TOPIC = {
    "English": "I can only help with agriculture schemes: subsidies, eligibility, loans, insurance and "
               "officers to contact. Please ask me about one of these.",
    "Tamil": "நான் வேளாண்மைத் திட்டங்கள் பற்றி மட்டுமே உதவ முடியும்: மானியம், தகுதி, கடன், காப்பீடு, "
             "தொடர்பு கொள்ள வேண்டிய அலுவலர்கள். இவற்றைப் பற்றி கேளுங்கள்.",
    "Tanglish": "Naan agriculture schemes pathi mattum dhaan help panna mudiyum: subsidy, eligibility, loan, "
                "insurance, officer contact. Idha pathi kelunga.",
}
NOT_FOUND = {
    "English": "I could not find this in the TNAU schemes page or on the web. Please ask your local "
               "Agricultural Officer.",
    "Tamil": "இந்தத் தகவல் TNAU பக்கத்திலும் இணையத்திலும் கிடைக்கவில்லை. உங்கள் பகுதி வேளாண்மை "
             "அலுவலரைக் கேளுங்கள்.",
    "Tanglish": "Indha details TNAU page-layum web-layum kidaikala. Unga area Agricultural Officer-a kelunga.",
}
NOT_TRANSLATED = "Some lines could not be translated safely, so they are in English."
NOT_SURE = "I am not fully sure about this answer. Please confirm it with the officer."
FROM_WEB = "Some figures are from the web: see the sources."
OLD_DATA = ("Figures from the TNAU page are from about 2007 to 2011 and may have changed. "
            "Please confirm with the officer before you apply.")


def result(question, answer, route, plan, **more):
    base = {"question": question, "answer": answer, "route": route, "plan": plan.model_dump(), "note": "",
            "chunks": [], "facts": [], "search": {}, "matched": [], "guardrails": [], "check1": None, "check2": None, "web": None, "sources": []}
    return {**base, **more}


def in_language(draft, found, language):
    """The checked answer as text, in the language of the user."""
    new, failed = translate.translate(draft, language)
    text = generator.compose(new, found, language)
    return f"{text}\n\n_{NOT_TRANSLATED}_" if failed else text


def answer_checked(question, language, chunks, facts, web, use_check2, use_web, must=()):
    """Steps: write -> score -> (write again) -> (web search) -> keep the best answer."""
    found = generator.evidence(chunks, facts, web["text"] if web else "", must)
    tries, feedback = [], ""
    for attempt in range(config.MAX_RETRY + 2):                # last round is the web search round
        if attempt > config.MAX_RETRY:
            if web is not None or not use_web:
                break
            web = web_search.search(question)
            if not web["text"]:
                break
            found = generator.evidence(chunks, facts, web["text"], must)
        information = generator.as_prompt(found)
        if not information:
            continue
        draft = generator.answer(question, found, feedback)
        if not use_check2:
            return in_language(draft, found, language), None, web, information
        grade = check2_answer.grade(question, "English", found, draft, must)
        tries.append({"draft": draft, "found": found, "score": grade["score"], "problem": grade["problem"],
                      "information": information,
                      "points": grade["points"], "step": "first answer" if attempt == 0 else
                      "written again" if attempt <= config.MAX_RETRY else "with web search"})
        if grade["score"] >= config.PASS_SCORE:
            break
        feedback = grade["problem"]
    if not tries:
        return NOT_FOUND[language], None, web, ""
    best = max(tries, key=lambda t: t["score"])
    check2 = {"score": best["score"], "unsure": best["score"] < config.PASS_SCORE,
              "tries": [{k: t[k] for k in ("step", "score", "points", "problem")} for t in tries]}
    if best["score"] < 5:                                      # too weak to show to a farmer
        return NOT_FOUND[language], {**check2, "unsure": False}, web, best["information"]
    return in_language(best["draft"], best["found"], language), check2, web, best["information"]


@traceable(run_type="chain", name="hybrid_rag_pipeline")
def _run(question, history=(), use_rag=True, use_kg=True, use_check1=True, use_check2=True, use_web=True,
        regions=None):
    # 0. Guardrail: abuse or distress
    state = guardrails.moderate(question)
    # 1. Self-RAG: is retrieval needed? (also finds unsafe and off-topic questions)
    plan = self_rag.plan(question, history)
    if "distress" in (state, plan.action):
        return result(question, guardrails.DISTRESS[plan.language], "distress", plan, guardrails=["distress"])
    if state == "blocked" or plan.action == "unsafe":
        return result(question, guardrails.BLOCKED[plan.language], "blocked", plan, guardrails=["unsafe question"])
    if plan.action == "off_topic":
        return result(question, OFF_TOPIC[plan.language], "off_topic", plan)
    if plan.action == "direct":
        return result(question, generator.direct(question, plan.language), "direct", plan)

    # 2. Hybrid retrieval: RAG + knowledge graph
    ask, where = plan.english_question, self_rag.regions_for(plan, regions)
    search = retriever.retrieve(ask, where) if use_rag else {"chunks": []}
    graph = kg_retriever.retrieve(ask, where) if use_kg else {"facts": [], "matched": [], "must": []}
    chunks, facts = search["chunks"], graph["facts"]

    # 3. Check 1: keep only what helps
    if use_check1:
        found = (len(chunks), len(facts))
        chunks, facts, verdict, reason = check1_chunks.grade(ask, chunks, facts)
        check1 = {"verdict": verdict, "reason": reason, "chunks": f"{len(chunks)} of {found[0]}",
                  "facts": f"{len(facts)} of {found[1]}"}
    else:
        verdict, check1 = ("correct" if chunks or facts else "incorrect"), None

    # The graph knows which schemes have to be in the answer: keep their facts, and with RAG on also
    # their best chunk. So the graph makes the answer complete and RAG gives the details.
    if verdict != "incorrect" and graph["must"]:
        facts += [f for f in graph["facts"] if f["scheme"] in graph["must"] and f not in facts
                  and (use_check1 and f["relation"] in ("COVERS_ITEM", "GIVES_BENEFIT", "CONTACT_OFFICER"))]
        if use_rag:
            have = {c["scheme"] for c in chunks}
            extra = [retriever.best_chunk(s, ask) for s in graph["must"] if s not in have]
            chunks = chunks + [c for c in extra if c][:4]

    # 4. Web search only if the page is not enough
    web = web_search.search(ask) if use_web and verdict != "correct" else None

    # 5. Answer, and Check 2: score it, write it again or search the web if it is weak
    text, check2, web, information = answer_checked(
        ask, plan.language, chunks, facts, web, use_check2, use_web, graph["must"])
    # 6. Guardrail on the answer
    safe, found = guardrails.check_answer(text, information)
    if safe is None:
        return result(question, guardrails.BLOCKED[plan.language], "blocked", plan, guardrails=found)
    text = safe
    if text in NOT_FOUND.values():
        chunks, facts = [], []                               # no sources under "could not find"
    page = generator.as_prompt(generator.evidence(chunks, facts))
    from_web = bool(web and web["text"]) and "=== WEB" in information and bool(
        not page or check2_answer.numbers(text) - check2_answer.numbers(page))
    sources = [{"title": f"TNAU: {name}", "url": url} for name, url in dict.fromkeys(
        [(c["scheme"], c["source"]) for c in chunks] + [(f["scheme"], f["source"]) for f in facts])]
    return result(question, text, "retrieve", plan, chunks=chunks, facts=facts, search=search,
                  matched=graph["matched"], check1=check1, web=web, information=information, regions=where,
                  check2=check2, note=" ".join(n for n in (
                      NOT_SURE if check2 and check2["unsure"] else "",
                      FROM_WEB if from_web else "",
                      OLD_DATA if chunks or facts else "") if n),
                  guardrails=[f"{name} removed from the answer" for name in found],
                  sources=sources + (web["sources"] if from_web else []))


def run(question, history=(), **options):
    """Personal numbers are removed first, so they never reach OpenAI or LangSmith."""
    question, removed = guardrails.remove_personal(question.strip())
    history = [{**m, "content": guardrails.remove_personal(m["content"])[0]} for m in history]
    if len(question) > config.MAX_QUESTION:
        question = question[:config.MAX_QUESTION]
        removed.append("extra text")
    r = _run(question, history, **options)
    r["guardrails"] = [f"{name} removed from the question" for name in removed] + r["guardrails"]
    return r


def show(r):
    plan, line = r["plan"], "-" * 70
    print(f"\nQuestion : {r['question']}\n{line}")
    print(f"SELF-RAG : {plan['action']} | {plan['language']} | {plan['english_question']}")
    print(f"GUARDRAIL: {', '.join(r['guardrails']) or 'nothing found'}")
    if r["route"] == "retrieve":
        print(f"REGIONS  : {', '.join(r['regions'])}")
        if r["check1"]:
            c = r["check1"]
            print(f"CHECK 1  : {c['verdict']} | kept chunks {c['chunks']}, graph facts {c['facts']} | {c['reason']}")
        else:
            print(f"CHECK 1  : off | chunks {len(r['chunks'])}, graph facts {len(r['facts'])}")
        web = r["web"]
        print("WEB      :", "not needed" if web is None else
              f"failed - {web['error']}" if web["error"] else f"used, {len(web['sources'])} sources")
        for t in (r["check2"] or {}).get("tries", []):
            print(f"CHECK 2  : {t['score']}/10 | {t['step']} | {t['problem'] or 'no problem found'}")
    print(f"{line}\n{r['answer']}")
    if r["note"]:
        print(f"\nNote: {r['note']}")
    for s in r["sources"]:
        print(f"  - {s['title']} | {s['url']}")


def main():
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    question = " ".join(a for a in sys.argv[1:] if not a.startswith("--"))
    show(run(question or "What is the subsidy for a conoweeder?",
             use_rag="--no-rag" not in flags, use_kg="--no-kg" not in flags,
             use_check1="--no-check1" not in flags,
             use_check2="--no-check2" not in flags, use_web="--no-web" not in flags))


if __name__ == "__main__":
    main()
