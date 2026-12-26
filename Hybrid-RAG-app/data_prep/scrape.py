"""Step 3 + 4: scrape the TNAU paddy schemes page into clean Markdown.

    python data_prep\\scrape.py              scrape from the open Chrome (Kavitha P)
    python data_prep\\scrape.py --from-raw   clean the saved page again, no Chrome needed

Output:  data/raw/schemes.html     the page as it was scraped
         data/state_schemes.md     Tamil Nadu, Kerala, Karnataka
         data/central_schemes.md   Central schemes
         data/schemes.md           both together (Deliverable 1)
"""
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString

PROFILE = "Profile 1"          # Kavitha P
PAGE = "paddy/Schemes.html"
URL = "https://agritech.tnau.ac.in/expert_system/paddy/Schemes.html"
DATA = Path(__file__).resolve().parent.parent / "data"
RAW = DATA / "raw" / "schemes.html"

# Every scheme on the page, in page order: (region, category, text to find, clean title)
AGRI, MECH = "Agriculture", "Farm Mechanization"
SCHEMES = [
    ("Tamil Nadu", AGRI, r"1\.\s*Assistance to the farmers for quality seed production", "Seed Multiplication Scheme of Paddy (Quality Seed Production)"),
    ("Tamil Nadu", AGRI, r"2\.\s*Assistance to farmers for increasing the crop productivity", "Cereals Development Programme - Paddy"),
    ("Tamil Nadu", AGRI, r"3\.\s*Tamil Nadu Agricultural Modernization.*?\(\s*IAMWARM\s*\)", "Tamil Nadu Agricultural Modernization and Water Bodies Restoration Management (IAMWARM)"),
    ("Tamil Nadu", AGRI, r"4\.\s*Seed Village Scheme", "Seed Village Scheme"),
    ("Tamil Nadu", AGRI, r"5\.\s*(?=National food security mission)", "National Food Security Mission - Rice (NFSM)"),
    ("Tamil Nadu", MECH, r"1\.\s*Agricultural Mechanisation Programme", "Agricultural Mechanisation Programme"),
    ("Tamil Nadu", MECH, r"2\.\s*Land Development Scheme( Area of operation)?", "Land Development Scheme"),
    ("Tamil Nadu", MECH, r"3\.\s*National Agriculture Development Programme \(NADP\)", "National Agriculture Development Programme (NADP)"),
    ("Tamil Nadu", MECH, r"4\.\s*(?=Rain Water Harvesting)", "Rain Water Harvesting and Runoff Management Programme (including NABARD assisted)"),
    ("Tamil Nadu", MECH, r"5\.\s*Replacement of old Pumpsets with new Pumpsets\.?", "Replacement of Old Pumpsets with New Pumpsets"),
    ("Tamil Nadu", MECH, r"(?=Promoting SRI in)", "Promoting SRI (System of Rice Intensification) and Conoweeder Distribution to Women Groups"),
    ("Kerala", AGRI, r"1\.\s*Crop Insurance Scheme\s*:\s*Kerala", "Crop Insurance Scheme"),
    ("Kerala", AGRI, r"2\.\s*National Agricultural Insurance Scheme.*?Kerala", "National Agricultural Insurance Scheme (NAIS)"),
    ("Kerala", AGRI, r"3\.\s*Schemes for Integrated Pest Management System\s*:\s*Kerala", "Schemes for Integrated Pest Management System"),
    ("Kerala", AGRI, r"4\.\s*Sustainable Development of Rice Based Farming System\s*:\s*Kerala", "Sustainable Development of Rice Based Farming System"),
    ("Kerala", AGRI, r"5\.\s*Rashtriya Krishi Vikas Yojana.*?Kerala", "Rashtriya Krishi Vikas Yojana (RKVY)"),
    ("Kerala", AGRI, r"6\.\s*Schemes under Mar?co Management Rice development", "Schemes under Macro Management - Rice Development"),
    ("Karnataka", AGRI, r"Name of the Scheme: Rashtriya Krishi.*", "Rashtriya Krishi Vikas Yojana (RKVY)"),
    ("Karnataka", AGRI, r"Name of the Scheme: National Agricultural.*", "National Agricultural Insurance Scheme (NAIS)"),
    ("Karnataka", AGRI, r"Name of the Scheme: Minikit.*", "Minikit Programme for Rice"),
    ("Karnataka", AGRI, r"Name of the Scheme: Promotion of Integrated.*", "Promotion of Integrated Pest Management"),
    ("Karnataka", AGRI, r"Name of the Scheme: Gramin.*", "Gramin Bhandaran Yojna"),
    ("Karnataka", AGRI, r"Name of the Scheme: Pledge.*", "Pledge Loan Scheme"),
    ("Central", AGRI, r"1\.\s*Institutional Credit Facilities", "Institutional Credit Facilities"),
    ("Central", AGRI, r"2\.\s*Integrated Cereal Development Programme \(ICDP\)\s*-\s*Rice", "Integrated Cereal Development Programme (ICDP) - Rice"),
    ("Central", AGRI, r"3\.\s*Minikit Programme for Rice\s*:\s*Ministry of Agriculture", "Minikit Programme for Rice"),
    ("Central", AGRI, r"4\.\s*Minimum support price scheme", "Minimum Support Price Scheme (MSP)"),
    ("Central", AGRI, r"5\.\s*National Agricult-?\s*ural Insurance Scheme \(NAIS\)", "National Agricultural Insurance Scheme (NAIS)"),
]

# Spelling slips on the page that would hurt keyword search
FIXES = {
    "itsbenefits": "its benefits", "bythem": "by them", "otherFarm": "other Farm",
    "Certifiedseeds": "Certified seeds", "CropLoan": "Crop Loan", "or50%": "or 50%",
    "agricultural1": "agricultural", "Agricult-ural": "Agricultural", "&amp;": "&",
    "pinepaple": "pineapple", "Honororium": "Honorarium", "5 HP &above": "5 HP & above",
}
SKIP = {
    "top", "tamil nadu", "kerala", "karnataka", "schemes", "state level schemes",
    "central schemes", "benefits", "i. agriculture schemes", "ii. farm mechanization schemes",
    "cereals development programme - paddy", "a. seed multiplication scheme of paddy",
}
LABELS = re.compile(
    r"^(Sponsored by|Funding Pattern|Ministry/Department|Description|Eligibility criteria|"
    r"Beneficiaries|Details|How to Avail|Objectives/facilities)[\s:-]*$", re.I)
BLOCKS = {"p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "hr", "br", "td", "th", "tr", "table"}


def tidy(text):
    text = re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()
    for wrong, right in FIXES.items():
        text = text.replace(wrong, right)
    return re.sub(r"\s+", " ", text).strip()


def cell_text(cell):
    """Text of one table cell. List items are joined with ';' and repeats removed."""
    items = [tidy(li.get_text()) for li in cell.find_all("li")]
    buf = []
    for node in cell.descendants:
        if getattr(node, "name", None) == "p":
            buf.append(" ")
        elif (isinstance(node, NavigableString) and not isinstance(node, Comment)
              and not node.find_parent("li")):
            buf.append(str(node))
    parts = list(dict.fromkeys(i for i in items if i))
    rest = tidy("".join(buf))
    return " ".join(x for x in ("; ".join(parts), rest) if x).rstrip(",")


def column_name(text):
    low = text.lower()
    if "component" in low and "benefit" in low:
        return "Benefits"
    if low.startswith("eligib"):
        return "Eligibility"
    if low.startswith("officer"):
        return "Officer to be contacted"
    return text


def table_lines(table):
    """Turn one data table into readable 'Label: value' lines."""
    lines, header, kind = [], None, None
    for br in table.find_all("br"):
        br.replace_with(" ")
    for row in table.find_all("tr"):
        cells = []
        for td in row.find_all(["td", "th"], recursive=False):
            span = td.get("colspan", "1")
            cells.append((cell_text(td), int(span) if span.isdigit() else 1))
        texts = [t for t, _ in cells]
        filled = [t for t in texts if t]
        if not filled or texts == ["Particulars", "Description"]:
            continue

        if len(cells) == 1:                                    # heading row
            if not filled[0].startswith("Details of "):
                lines.append(filled[0])
        elif len(cells) == 2 and header is None:               # label | value
            lines.append(f"- {texts[0]}: {texts[1]}".rstrip())
        elif ":" in texts or kind == "pairs":                  # label | : | value
            kind = "pairs"
            words = [t for t in texts if t and t != ":"]
            lines.append(f"- {words[0].rstrip(' :')}: {' '.join(words[1:])}".rstrip())
        elif header is None:                                   # column names
            header = [column_name(t) for t in texts]
        else:                                                  # normal row
            # same number of cells as columns: match by position. Fewer: a cell covers several columns
            wide = texts if len(texts) == len(header) else [
                t for t, span in cells for _ in range(span)]
            pairs = [(h, t) for h, t in zip(header, wide)
                     if t and not h.lower().replace(" ", "").startswith("sl")]
            if any(h == "How To Apply" for h in header):       # Karnataka: one scheme per row
                lines += [f"- {h}: {t}" for h, t in pairs]
                continue
            main = [f"{h}: {t}" for h, t in pairs if h != "Officer to be contacted"]
            if main:
                lines.append("- " + " | ".join(main))
            lines += [f"- {h}: {t}" for h, t in pairs if h == "Officer to be contacted"]
    return lines


def page_lines(root):
    """Read the page from top to bottom as a list of text lines."""
    lines, buf = [], []

    def flush():
        text = tidy("".join(buf))
        buf.clear()
        if text:
            lines.append(text)

    def walk(node):
        for child in node.children:
            if isinstance(child, NavigableString):
                if not isinstance(child, Comment):
                    buf.append(str(child))
                continue
            if child.name in ("script", "style"):
                continue
            if child.name == "table" and not child.find("table"):
                flush()
                lines.extend(table_lines(child))
                continue
            if child.name in ("strong", "b") and LABELS.match(tidy(child.get_text())):
                flush()
                lines.append("- " + tidy(child.get_text()).rstrip(" :-") + ":")
                continue
            block = child.name in BLOCKS
            if block:
                flush()
            if child.name == "li":
                buf.append("- ")
            walk(child)
            if block:
                flush()

    walk(root)
    flush()

    # join "5." with its title, and "- Label:" with its value
    joined = []
    for line in lines:
        prev = joined[-1] if joined else ""
        is_label = prev.startswith("- ") and LABELS.match(prev[2:])
        if re.fullmatch(r"\d+\.", prev) or re.search(r" (through|and)$", prev):
            joined[-1] = f"{prev} {line}"
        elif is_label and not LABELS.match(line.lstrip("- ")) and "facilities" not in prev:
            joined[-1] = f"{prev} {line.lstrip('- ')}"
        else:
            joined.append(line)
    return joined


def split_schemes(lines):
    """Cut the lines into schemes, using the known order of titles on the page."""
    starts, missing, pos = [], [], 0
    for region, category, pattern, title in SCHEMES:
        for i in range(pos, len(lines)):
            match = re.search(pattern, lines[i], re.I)
            if match:
                starts.append((i, match, region, category, title))
                pos = i + 1
                break
        else:
            missing.append(f"{region}: {title}")

    schemes = []
    for n, (i, match, region, category, title) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        body = [lines[i][match.end():].strip(" :-")] + lines[i + 1:end]
        body = [b for b in body if b and b.lower() not in SKIP
                and not b.lower().startswith("ii. farm mechanization") and "Copyright" not in b
                and not re.fullmatch(r"- Name of (the )?Scheme:[^|]*", b)]
        body = list(dict.fromkeys(body))
        officers = [b for b in body if b.startswith("- Officer to be contacted")]
        body = [b for b in body if b not in officers] + officers
        schemes.append(dict(region=region, category=category, title=title, body=body))
    return schemes, missing


def to_markdown(schemes):
    out = []
    for s in schemes:
        level = "Central" if s["region"] == "Central" else "State"
        out += [f"## {s['title']} ({s['region']})", "",
                f"- Level: {level}", f"- Region: {s['region']}",
                f"- Category: {s['category']}", f"- Source: {URL}", ""]
        for line in s["body"]:
            if line.startswith("- "):
                out.append(line)
            else:
                out += ["", line, ""]
        out.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() + "\n"


def scrape():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        print("Connecting... go to Chrome, select the Schemes tab and click Allow.")
        browser = p.chromium.connect_over_cdp(
            f"extension://chrome/{PROFILE}", no_defaults=True, timeout=120_000)
        tabs = [t for c in browser.contexts for t in c.pages]
        page = next((t for t in tabs if PAGE in t.url), None)
        if page is None:
            sys.exit("The Schemes tab was not shared. Run again and select it.")
        html = page.content()
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_text(html, encoding="utf-8")
    print(f"Saved raw page : {RAW.relative_to(DATA.parent)} ({len(html):,} characters)")


def main():
    if "--from-raw" not in sys.argv:
        scrape()
    if not RAW.exists():
        sys.exit("No saved page yet. Run without --from-raw first.")

    soup = BeautifulSoup(RAW.read_text(encoding="utf-8"), "html.parser")
    schemes, missing = split_schemes(page_lines(soup.body or soup))

    state = to_markdown([s for s in schemes if s["region"] != "Central"])
    central = to_markdown([s for s in schemes if s["region"] == "Central"])
    files = {"state_schemes.md": "# State Level Schemes\n\n" + state,
             "central_schemes.md": "# Central Schemes\n\n" + central,
             "schemes.md": "# TNAU Paddy Schemes\n\n" + state + "\n" + central}
    for name, text in files.items():
        (DATA / name).write_text(text, encoding="utf-8")
        print(f"Saved          : data/{name} ({text.count(chr(10) + '## ')} schemes)")

    print("\nSchemes found:")
    for region in ("Tamil Nadu", "Kerala", "Karnataka", "Central"):
        print(f"  {region:<11}: {sum(s['region'] == region for s in schemes)}")
    print(f"  {'Total':<11}: {len(schemes)} of {len(SCHEMES)}")
    thin = [f"{s['region']}: {s['title']}" for s in schemes if len(" ".join(s["body"])) < 60]

    # every figure of 3+ digits on the page must also be in the Markdown
    figures = lambda text: set(re.findall(r"\d{3,}", text))
    lost = sorted(figures(soup.get_text(" ")) - figures(files["schemes.md"]))
    print(f"  Figures lost: {', '.join(lost) if lost else 'none'}")
    # an officer line must name an officer, otherwise a column was mixed up
    mixed = [f"{s['region']}: {s['title']}" for s in schemes for b in s["body"]
             if b.startswith("- Officer") and not re.search(r"officer|director|engineer", b[25:], re.I)]
    print(f"  Officer lines wrong: {len(mixed) or 'none'}")
    for label, items in (("NOT FOUND", missing), ("ALMOST EMPTY", thin), ("WRONG OFFICER", mixed)):
        for item in items:
            print(f"  {label}: {item}")


if __name__ == "__main__":
    main()
