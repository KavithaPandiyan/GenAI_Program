"""Step 10d: the checked English answer -> Tamil or Tanglish.

    python -m rag.translate           demo

The answer is written and scored in English first. Then every line is translated with a farming word list,
and the code compares each line with the English one: same numbers, right words, right script. A line that
fails twice stays in English, because a wrong word is worse than an English one.
"""
import re

from langsmith import traceable
from pydantic import BaseModel

from rag.llm import ask_json

# English word: (Tamil word for the LLM, letters that must be in the Tamil line)
WORDS = {
    r"paddy|rice": ("நெல்", "நெல் நெற் அரிசி"),
    r"seeds?": ("விதை", "விதை"),
    r"certified": ("சான்று பெற்ற", "சான்"),
    r"foundation seeds?": ("ஆதார விதை", "ஆதார"),
    r"hybrid": ("வீரிய ஒட்டு", "வீரிய ஒட்டு கலப்பின"),
    r"subsid(?:y|ies)": ("மானியம்", "மானிய"),
    r"incentives?|premium": ("ஊக்கத்தொகை", "ஊக்க"),
    r"whichever is less": ("எது குறைவோ அது", "குறை"),
    r"free of cost": ("இலவசமாக", "இலவச"),
    r"farmers?": ("விவசாயி", "விவசாய உழவ"),
    r"small": ("சிறு", "சிறு"),
    r"marginal": ("குறு", "குறு"),
    r"women": ("பெண்கள்", "பெண் மகளிர்"),
    r"self help groups?": ("சுய உதவிக் குழு", "உதவி"),
    r"demonstrations?": ("செயல்விளக்கம்", "செயல்"),
    r"training": ("பயிற்சி", "பயிற்சி"),
    r"eligible|eligibility": ("தகுதி", "தகுதி"),
    r"preference": ("முன்னுரிமை", "முன்னுரிமை"),
    r"loans?": ("கடன்", "கடன்"),
    r"insurance": ("காப்பீடு", "காப்பீ"),
    r"districts?": ("மாவட்டம்", "மாவட்ட"),
    r"per kg": ("ஒரு கிலோவுக்கு", "கிலோ"),
    r"per (?:ha|hectare)": ("ஒரு ஹெக்டேருக்கு", "ஹெக்டே எக்டே"),
    r"qtl|quintals?": ("குவிண்டால்", "குவிண்"),
    r"storage bins?": ("சேமிப்புக் கலன்", "சேமிப்பு"),
    r"conoweeders?": ("கோனோவீடர்", "கோனோ"),
    r"markers?": ("மார்க்கர்", "மார்க்"),
}


class Lines(BaseModel):
    lines: list[str]


PROMPT = """Translate each numbered line of an answer about farming schemes for a Tamil Nadu farmer.
Return exactly the same number of lines, in the same order, without the numbers in front.

- {style}
- Keep every number, amount and % exactly. Keep "Rs." as it is.
- Translate the meaning, not word by word. "Paddy" is the crop நெல் (nel). "30% flow to SC/ST" means 30% is
  reserved for SC/ST farmers.
- Keep officer titles, scheme names and short forms such as SRI, SC/ST and NFSM in English.
- Add nothing and leave nothing out."""

STYLE = {
    "Tamil": "Write simple, correct Tamil in Tamil script. No Hindi or other scripts. Use these words:\n  "
             + "; ".join(f"{re.sub(r'[?:()]', '', k).split('|')[0]} = {tamil}" for k, (tamil, _) in WORDS.items()),
    "Tanglish": "Write Tanglish: simple spoken Tamil in English letters, the way people text on WhatsApp, for example "
                "'Oru conoweeder-ku Rs.3000 illa vilaila 50%, edhu kammiyo adhu kidaikum'. Common English words such as "
                "subsidy, seed, farmer and officer can stay. No Tamil script.",
}


def digits(text):
    return sorted(re.findall(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d)", "", text)))


def problem(english, line, language):
    """What is wrong with one translated line? Empty = fine."""
    if digits(english) != digits(line):
        return f"the numbers must be {', '.join(digits(english)) or 'none'}"
    if re.search(r"[\u0900-\u0B7F\u0C00-\u0DFF]", line):
        return "it has letters of another language"
    tamil = bool(re.search(r"[\u0B80-\u0BFF]", line))
    if language == "Tanglish":
        return "no Tamil script" if tamil else "it is still the English line" if (
            line.strip().lower() == english.strip().lower() and len(english.split()) > 6) else ""
    if not tamil:
        return "write it in Tamil script"
    for word, (translation, letters) in WORDS.items():
        found = re.search(rf"\b(?:{word})\b", english, re.I)
        if found and not any(part in line for part in letters.split()) and found[0].lower() not in line.lower():
            return f"'{found[0]}' must be {translation}"
    if "பாதி" in line and not re.search(r"half|50|affected", english, re.I):
        return "பாதி means 'half', paddy is நெல்"
    return ""


@traceable(run_type="chain", name="translate_answer")
def translate(draft, language):
    """Returns the translated draft and the number of lines that stayed in English."""
    if language == "English":
        return draft, 0
    places = [("opening", None, None)] + [("parts", n, i) for n, lines in draft["parts"].items()
                                          for i in range(len(lines))] + [("ending", None, None)]
    read = lambda p: draft["parts"][p[1]][p[2]] if p[0] == "parts" else draft[p[0]]
    todo = {p: read(p) for p in places if read(p)}
    done, notes = {}, {}
    for _ in range(2):
        left = [p for p in todo if p not in done]
        if not left:
            break
        text = "\n".join(f"{i}. {todo[p]}" + (f"   (last time wrong: {notes[p]})" if p in notes else "")
                         for i, p in enumerate(left, 1))
        lines = ask_json(PROMPT.format(style=STYLE[language]), text, Lines).lines
        for p, line in zip(left, lines):
            line = re.sub(r"^\s*\d+\.\s+", "", line).strip()
            notes[p] = problem(todo[p], line, language)
            if not notes[p]:
                done[p] = line
    say = lambda *p: done.get(p, todo.get(p, ""))
    new = {"opening": say("opening", None, None), "ending": say("ending", None, None),
           "parts": {n: [say("parts", n, i) for i in range(len(lines))] for n, lines in draft["parts"].items()}}
    return new, len(todo) - len(done)


def main():
    draft = {"opening": "These schemes give a subsidy for paddy seeds:", "ending": "", "parts": {
        1: ["Rs.5 per kg of paddy seeds or 50% of the cost, whichever is less. Small and marginal women farmers get preference."],
        2: ["Rs.2 per kg premium for producing certified seeds."],
        3: ["Hybrid rice seeds: Rs.2000 per quintal or 50% of the cost, whichever is less."]}}
    for language in ("Tamil", "Tanglish"):
        new, failed = translate(draft, language)
        print(f"\n{language} ({failed} lines stayed in English)\n  {new['opening']}")
        for lines in new["parts"].values():
            print("  -", lines[0])


if __name__ == "__main__":
    main()
