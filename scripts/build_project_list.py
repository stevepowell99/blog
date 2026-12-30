#!/usr/bin/env python3
"""Build the public projects-and-clients page for pogol.net (Quartz).

Reads the three canonical project lists held in the JobCat repo and produces a
single grouped, searchable Quartz markdown page. Regenerate whenever the source
lists change.

Sources (single source of truth, do not invent projects):
  - steve_powell_projects.csv   Steve's personal / pre-2019 consultancy record
  - causal_map_projects.csv     Causal Map Ltd company projects (2019 on)
  - promenteprojectsSteve.xlsx  proMENTE-era work before Causal Map

The source directory defaults to the JobCat project_lists folder but can be
overridden with --source-dir (or the JOBCAT_PROJECT_LISTS env var) so the script
is not hard-tied to one machine.

Outputs:
  - content/projects.md (published; draft:false). It is a public page at
    pogol.net/projects.
  - with --clients-out, JobCat's profiles/clients.md: one row per client, split
    into Causal Map Ltd, independent consultancy and proMENTE, which is where
    every bid takes its client list from. JobCat's run_weekly.ps1 rebuilds it.

Usage:
  python scripts/build_project_list.py
  python scripts/build_project_list.py --source-dir "D:/path/to/project_lists"
  python scripts/build_project_list.py --no-page --clients-out "<JobCat>/profiles/clients.md"
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

try:
    import openpyxl
except ImportError:
    sys.exit("openpyxl is required: pip install openpyxl")

DEFAULT_SOURCE_DIR = os.environ.get(
    "JOBCAT_PROJECT_LISTS",
    r"C:\Users\Zoom\My Drive (hello@causalmap.app)\Causal Map"
    r"\20-29 Platforms and Documentation\20 all platforms\JobCat\project_lists",
)

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = REPO_ROOT / "content" / "projects.md"

# --- Source bucket labels -------------------------------------------------
BUCKET_PROMENTE = "proMENTE"
BUCKET_INDEP = "Independent consultancy"
BUCKET_CM = "Causal Map Ltd"

# --- Client canonicalisation ---------------------------------------------
# Map raw client-name variants to one canonical, acronyms spelled out except
# household names and names that are just names (PAX, SoCha, proMENTE, BBC...).
# Joint clients ("A / B") are split, each part mapped, then rejoined.

CANON = {
    # Red Cross / Red Crescent family
    "ifrc": "International Federation of Red Cross and Red Crescent Societies",
    "ifrc east africa": "International Federation of Red Cross and Red Crescent Societies",
    "ifrc, geneva": "International Federation of Red Cross and Red Crescent Societies",
    "icrc": "International Committee of the Red Cross",
    "international committee for the red cross": "International Committee of the Red Cross",
    "international committee for the": "International Committee of the Red Cross",
    "arc": "American Red Cross",
    "arc, s & se asia": "American Red Cross",
    # UN family
    "unicef": "United Nations Children's Fund",
    "unicef b&h": "United Nations Children's Fund",
    "unicef innocenti": "UNICEF Innocenti",
    "unicef office of research": "UNICEF Innocenti",
    "un women": "UN Women",
    "unv": "United Nations Volunteers",
    "united nations volunteers (unv)": "United Nations Volunteers",
    "united nations volunteers": "United Nations Volunteers",
    "unep": "United Nations Environment Programme",
    "undp chile": "United Nations Development Programme Chile",
    # Governance / rights
    "ndi": "National Democratic Institute",
    "icmp": "International Commission on Missing Persons",
    "international commission for missing persons": "International Commission on Missing Persons",
    "international commission for mis": "International Commission on Missing Persons",
    "international commission on missing persons": "International Commission on Missing Persons",
    "osce mission": "Organization for Security and Co-operation in Europe",
    "osce mission in bosnia and herze": "Organization for Security and Co-operation in Europe",
    "osce mission in bosnia and herzegovina": "Organization for Security and Co-operation in Europe",
    # Open Society family
    "osi": "Open Society Foundations",
    "open society institute": "Open Society Foundations",
    "open society fund bosnia": "Open Society Foundations",
    "open society foundations": "Open Society Foundations",
    "open society foundations - educa": "Open Society Foundations",
    "open society foundations - education support programme": "Open Society Foundations",
    # Catholic Relief Services family
    "crs": "Catholic Relief Services",
    "crs b&h": "Catholic Relief Services",
    "crs serbia": "Catholic Relief Services",
    "catholic relief services (crs)": "Catholic Relief Services",
    "catholic relief services (crs) b&h": "Catholic Relief Services",
    "catholic relief services (crs) b": "Catholic Relief Services",
    # Save the Children family
    "save the children": "Save the Children",
    "save the children uk": "Save the Children",
    "save the children norway": "Save the Children",
    "save the children norway and sav": "Save the Children",
    "save the children zimbabwe": "Save the Children",
    # German development agency
    "giz": "Deutsche Gesellschaft für Internationale Zusammenarbeit (GIZ)",
    "gtz": "Deutsche Gesellschaft für Internationale Zusammenarbeit (GIZ)",
    "deutsche gesellschaft fur internationale zusammenarbeit": "Deutsche Gesellschaft für Internationale Zusammenarbeit (GIZ)",
    "deutsche gesellschaft für internationale zusammenarbeit": "Deutsche Gesellschaft für Internationale Zusammenarbeit (GIZ)",
    # Bilateral donors
    "sida": "Swedish International Development Cooperation Agency (Sida)",
    "usaid": "United States Agency for International Development",
    "fco": "UK Foreign, Commonwealth and Development Office",
    "grant from uk fco": "UK Foreign, Commonwealth and Development Office",
    "uk fco": "UK Foreign, Commonwealth and Development Office",
    "grant from eu-cards": "EU CARDS programme",
    # Conservation / agriculture
    "iucn": "International Union for Conservation of Nature",
    "ifad": "International Fund for Agricultural Development",
    # NGO training
    "intrac": "International NGO Training and Research Centre",
    "opm": "Oxford Policy Management",
    # Universities
    "university of bath": "University of Bath",
    "university of bath (sps)": "University of Bath",
    "university of bath (ipr)": "University of Bath",
    "the universities of bath": "University of Bath",
    "universities of bath": "University of Bath",
    "university of munich": "University of Munich (LMU)",
    "lmu munich": "University of Munich (LMU)",
    "london school of economics": "London School of Economics",
    "kings college": "King's College London",
    "cardiff": "Cardiff University",
    "notre dame": "University of Notre Dame",
    # Balkans NGOs
    "mozaik community development": "Mozaik Foundation",
    "fondacija za razvoj zajednica \"mozaik\"": "Mozaik Foundation",
    "fondacija za razvoj zajednica \"m": "Mozaik Foundation",
    "seeyn": "South-East European Youth Network",
    "south-east european youth network (seeyn)": "South-East European Youth Network",
    "south-east european youth networ": "South-East European Youth Network",
    "tpo": "Transcultural Psychosocial Organisation (TPO)",
    "transkulturna psihosocijalna obr": "Transcultural Psychosocial Organisation (TPO)",
    "rgdts": "Roma-Gadje Dialogue Through Service",
    "roma-gadje dialogue through serv": "Roma-Gadje Dialogue Through Service",
    "nepc": "Network of Education Policy Centres",
    "network of education policy cent": "Network of Education Policy Centres",
    "network of education policy centres (nepc)": "Network of Education Policy Centres",
    "bihpep": "BIH Pension and Employment Project (BIHPEP)",
    "avso": "Association of Voluntary Service Organisations (AVSO)",
    "unv/see": "United Nations Volunteers",
    # Firms / partners kept close to source
    "tear fund": "Tearfund",
    "tearfund": "Tearfund",
    "socha llc": "SoCha",
    "60 decibels": "60 Decibels",
    "expertise france": "Expertise France",
    "bsdr": "Bath Social Development Research",
    "bath sdr": "Bath Social Development Research",
    "sgain/bathsdr": "Bath Social Development Research",
    "church of jesus christ": "Church of Jesus Christ",
    "agency for clinical innovation": "Agency for Clinical Innovation",
    "agency for clinical innovation (20": "Agency for Clinical Innovation",
    "chartered management institute": "Chartered Management Institute",
    "the chartered management institute": "Chartered Management Institute",
    "cmi": "Chartered Management Institute",
    "abt associates": "Abt Global",
    "world vision russian federation": "World Vision",
    "world vision netherlands": "World Vision",
    "medica zenica": "Medica Zenica",
    "unicef / medica": "United Nations Children's Fund / Medica",
    "handicap international": "Handicap International",
    "council of europe": "Council of Europe",
    "federal employment institute": "Federal Employment Institute, B&H",
    "federal employment institute, bo": "Federal Employment Institute, B&H",
    "federal administration for geode": "Federal Administration for Geodetic and Real Property Affairs (RERP)",
    "federal administration for geodetic and real property affairs  (rerp)": "Federal Administration for Geodetic and Real Property Affairs (RERP)",
    "dogs trust bh": "Dogs Trust",
    "dogs trust": "Dogs Trust",
    # Second spellings of clients above, and offices mapped to their organisation
    "unicef ecaro": "United Nations Children's Fund",
    "unodc": "United Nations Office on Drugs and Crime",
    "international commission on missing persons (icmp)": "International Commission on Missing Persons",
    "international committee for the red cross (icrc)": "International Committee of the Red Cross",
    "action against hunger, nepal": "Action Against Hunger",
    "agency for clinical innovation (2025)": "Agency for Clinical Innovation",
    "bathsdr": "Bath Social Development Research",
    "sgain": "Bath Social Development Research",  # SGAIN is a project at Bath SDR, not a client
    "walton foundation": "Walton Family Foundation",
    "open society foundations - education support program": "Open Society Foundations",
    "open society fund bih": "Open Society Foundations",
    "roma-gadje dialogue through service initiative": "Roma-Gadje Dialogue Through Service",
    "save the children norway and save the children alliance": "Save the Children",
    "transkulturna psihosocijalna obrazovna fondacija (tpo)": "Transcultural Psychosocial Organisation (TPO)",
    "caritas biskupske konferencije": "Caritas Biskupske Konferencije B&H",
    "medica": "Medica Zenica",
    "opportunity international canada (oic)": "Opportunity International Canada",
    "menasp": "MENA Social Policy Network",
    "wildeganzen": "Wilde Ganzen",
}

# Household acronyms / names left as-is (never expanded).
KEEP_ASIS = {"bbc", "pax", "socha", "promente", "sage", "aims-einstein", "unesco"}

# --- Client kinds ---------------------------------------------------------
# What kind of organisation each client is, for the grouped list which a CV
# copies from JobCat's profiles/clients.md. The kinds are data: one row per
# client in JobCat's project_lists/client_types.csv (columns: client, kind).
KIND_HEADINGS = [  # kind -> the group's heading, in the order the groups are written
    ("international", "UN and international organisations"),
    ("government", "Government donors and agencies"),
    ("ngo", "INGOs and NGOs"),
    ("research", "Universities and research bodies"),
    ("foundation-firm", "Foundations and firms"),
    ("other", "Other organisations"),
]
KIND_OMIT = "omit"  # a person, a project's name or Steve's own organisation: never listed
KIND_CODES = {code for code, _ in KIND_HEADINGS} | {KIND_OMIT}
KINDS_FILE = "client_types.csv"


def client_key(name: str) -> str:
    """The one spelling in which client names are compared with the kinds file."""
    return re.sub(r"\s+", " ", name or "").strip().lower()


def kind_code(value: str) -> str:
    """The one spelling in which kinds are compared."""
    return (value or "").strip().lower()


def load_kinds(path):
    """client_types.csv -> {client_key: kind}. A kind outside KIND_CODES stops the build."""
    kinds = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            name, kind = client_key(row.get("client")), kind_code(row.get("kind"))
            if not name:
                continue
            if kind not in KIND_CODES:
                sys.exit(f"{path}, line {n}: kind {row.get('kind')!r} for {row.get('client')!r} "
                         f"is not one of: {', '.join(sorted(KIND_CODES))}")
            kinds[name] = kind
    return kinds


def _strip_junk(s: str) -> str:
    """Remove extraction artifacts: control/replacement chars, [](url) fragments."""
    s = (s or "").replace("\x9e", "").replace("�", "").replace("\xa0", " ")
    s = LINK_RE.sub(lambda m: m.group(1), s)      # [label](url) -> label
    s = re.sub(r"\[\]\([^)]*\)", "", s)           # []() -> ""
    s = re.sub(r"\[[^\]]*$", "", s)               # dangling "[..." with no close
    return re.sub(r"\s{2,}", " ", s).strip()


def canon_client(raw: str) -> str:
    raw = _strip_junk(raw).strip()
    if not raw:
        return ""
    # a client field that is really a leading date is a mis-parse: drop it
    if re.match(r"^((jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*)?"
                r"(19|20)\d{2}\b", raw, re.I):
        return ""
    # split joint clients on ' / '
    parts = re.split(r"\s*/\s*", raw)
    out = []
    for p in parts:
        p = p.strip().rstrip(".,")
        key = p.lower()
        if key in CANON:
            out.append(CANON[key])
        else:
            out.append(p)
    # dedupe while preserving order
    seen = []
    for o in out:
        if o and o not in seen:
            seen.append(o)
    return " / ".join(seen)


# --- Noise detection ------------------------------------------------------
NOISE_CLIENTS = {
    "", "consultant", "global", "internal", "xy",
    "projects conducted by staff members",
    "mayors for children", "quality & usability of result",
    "grants for conservation, w&c a",
    "impact of academic support",
    "education in bosnia and herzeg",
}
DATE_RE = re.compile(
    r"^\s*((jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*)?"
    r"(\d{4}|\d{1,2})",
    re.I,
)
MONTH_ONLY_RE = re.compile(
    r"^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I
)


def is_noise_client(raw: str) -> bool:
    c = (raw or "").strip().lower().rstrip(".")
    if c in NOISE_CLIENTS:
        return True
    if MONTH_ONLY_RE.match(c):  # "feb 2020", "mar-apr 2017"
        return True
    if re.fullmatch(r"[\d\s\-–—]+", c):  # pure numbers/dashes
        return True
    return False


# --- Title / work cleaning ------------------------------------------------
LINK_RE = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+|//[^)\s]+)\)")
LEADING_DATE_RE = re.compile(
    r"^\s*((jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[\s\-–—]*)?"
    r"\d{4}[a-z\s\-–—]*?(\d{4})?[\.\-–—]\s*",
    re.I,
)


def extract_url(*texts: str) -> str:
    for t in texts:
        if not t:
            continue
        m = re.search(r"https?://[^\s)\]\x9e�]+", t)
        if m:
            url = m.group(0).rstrip(".,;�\x9e")
            # reject obviously truncated fragments
            if len(url) > 15 and " " not in url:
                return url
    return ""


def clean_work(title: str, client_raw: str, location: str) -> str:
    w = _strip_junk(title or "")
    w = re.sub(r"https?://[^\s)\]]+", "", w)      # drop bare URLs from visible text; link is added separately
    w = w.replace("$$", "").replace("–", "-").replace("—", "-").strip()  # house style: no en/em dashes
    # strip leading "Month Year - Month Year." date prefixes
    prev = None
    while prev != w:
        prev = w
        w = LEADING_DATE_RE.sub("", w).strip()
    # strip a leading "Client, Loc." or "Client." prefix
    segs = re.split(r"\.\s+", w, maxsplit=3)
    lead_tokens = set()
    for tok in re.split(r"[,/]", (client_raw or "")):
        lead_tokens.add(tok.strip().lower())
    for tok in re.split(r"[,/]", (location or "")):
        lead_tokens.add(tok.strip().lower())
    lead_tokens.discard("")
    while segs:
        first = segs[0].strip().lower().rstrip(".")
        first_norm = re.sub(r"\s*\([^)]*\)", "", first).strip()
        matched = (
            first in lead_tokens
            or first_norm in lead_tokens
            or any(first.startswith(t) and len(t) > 3 for t in lead_tokens)
            or re.fullmatch(r"[a-z&\s]{1,18}", first) and first in lead_tokens
        )
        # also drop a bare location word
        if matched and len(segs) > 1:
            segs = segs[1:]
        else:
            break
    w = ". ".join(s for s in segs).strip()
    w = re.sub(r"\s{2,}", " ", w).strip(" .;,-–—")
    # tidy quotes
    w = w.replace("“", '"').replace("”", '"').replace("’", "'")
    if w:
        w = w[0].upper() + w[1:]
    return w


# --- Theme assignment -----------------------------------------------------
SECTOR_THEMES = [
    ("Red Cross / Red Crescent", [
        "red cross", "red crescent", "ifrc", "icrc", "american red cross",
        "everyone counts", "fdrs",
    ]),
    ("Humanitarian", [
        "disaster", "tsunami", "earthquake", "ebola", "cholera", "haiti",
        "resilience", "early warning", "humanitarian",
        "mine risk", "collective centers", "collective centre", "relief",
        "emergency", "covid",
    ]),
    ("Peacebuilding and governance", [
        "peace", "reconcil", "governance", "democracy", "democratic",
        "political party", "trafficking", "human rights", "justice",
        "missing persons", "missing family", "osce", "civil society",
        "election", "anti-narcotic", "intelligence", "legal", "citizen",
        "ombuds", "activism",
    ]),
    ("Education", [
        "education", "teacher", "school", "student", "careers advice",
        "learning experience", "doctoral", "academic support", "literacy",
        "step-by-step", "teach our children", "higher education",
    ]),
    ("Health and psychosocial", [
        "health", "psychosocial", "ptsd", "hiv", "aids", "trauma",
        "gynaecolog", "gynecolog", "clinical", "mental", "war-trauma",
        "post-traumatic",
    ]),
    ("Conservation and environment", [
        "conservation", "iucn", "nature", "climate", "environment",
        "forest", "wildlife", "biodiversity", "polycrisis",
    ]),
    ("Social and community development", [
        "community development", "community empowerment", "youth", "philanthropy",
        "disabilit", "social capital", "women", "gender", "employment",
        "livelihood", "volunteer", "voluntary service", "giving for change",
        "roma", "poverty",
    ]),
    ("Research and academia", [
        "research", "survey", "study", "follow-up", "meta-analysis",
        "statistical report", "baseline", "feasibility", "validation",
    ]),
]
METHOD_THEMES = [
    ("evaluation", ["evaluat", "meta-evaluation", "review", "assessment", "impact evaluation"]),
    ("causal mapping", ["causal map", "causal pathway", "causal analysis", "causal qda"]),
    ("AI and LLM", ["ai-assist", "ai assist", "ai to", "ai interview", "qualia", " llm", "using ai"]),
    ("training and facilitation", ["training", "trainer", "facilitat", "workshop", "masterclass", "teambuilding", "coaching"]),
    ("survey and statistics", ["survey", "statistic", "questionnaire", "kap", "baseline", "endline", "data analysis", "focus group", "sms"]),
]


def assign_themes(text: str):
    t = text.lower()
    sectors = [name for name, kws in SECTOR_THEMES if any(k in t for k in kws)]
    methods = [name for name, kws in METHOD_THEMES if any(k in t for k in kws)]
    return sectors, methods


# --- Loading --------------------------------------------------------------
class Project:
    __slots__ = ("client", "work", "years", "source", "sectors", "methods", "url")

    def __init__(self, client, work, years, source, sectors, methods, url):
        self.client = client
        self.work = work
        self.years = years
        self.source = source
        self.sectors = sectors
        self.methods = methods
        self.url = url


def year_str(start, end):
    s = (str(start).strip() if start else "").split(".")[0]
    e = (str(end).strip() if end else "").split(".")[0]
    if s and e and e != s:
        return f"{s}-{e}"
    return s or e or ""


def dedupe_key(client, work):
    w = re.sub(r"[^a-z0-9 ]", "", (work or "").lower())
    w = " ".join(w.split()[:6])
    return (client.lower(), w)


# Every row of a source file that a loader leaves out because its client or its
# title is empty or unusable, as (file name, row). clients.md names them, so that a
# row with a malformed column is seen there and its project is not lost unnoticed.
# Rows left out on purpose (talks and in-house work, in load_cm) are not listed.
LEFT_OUT = []


def leave_out(path, row):
    LEFT_OUT.append((Path(path).name, str(row)))


def load_steve(path):
    promente, indep = [], []
    with open(path, encoding="utf-8") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            typ = row.get("type", "")
            client_raw = row.get("client", "")
            client = "" if is_noise_client(client_raw) else canon_client(client_raw)
            work = clean_work(row.get("title", ""), client_raw, row.get("location", ""))
            if not client or len(work) < 4:
                leave_out(path, row.get("id") or f"row {n}")
                continue
            years = year_str(row.get("start_year"), row.get("end_year"))
            url = extract_url(row.get("urls", ""), row.get("title", ""), row.get("raw_text", ""))
            sectors, methods = assign_themes(f"{client} {work} {row.get('location','')}")
            bucket = BUCKET_PROMENTE if typ == "project" else BUCKET_INDEP
            proj = Project(client, work, years, bucket, sectors, methods, url)
            (promente if typ == "project" else indep).append(proj)
    return promente, indep


def load_promente_xlsx(path):
    out = []
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb.active
    if ws is None:
        return out
    for n, row in enumerate(ws.iter_rows(values_only=True), start=1):
        year, client_raw, title, location = row[2], row[4], row[5], row[7]
        if n == 1 and not re.search(r"\d", str(year or "")):
            continue  # a header row: its year column holds a label
        if not client_raw and not title:
            continue  # a blank row
        client = "" if is_noise_client(str(client_raw or "")) else canon_client(str(client_raw or ""))
        work = clean_work(str(title or ""), str(client_raw or ""), str(location or ""))
        if not client or len(work) < 4:
            leave_out(path, f"row {n}")
            continue
        years = year_str(year, None)
        sectors, methods = assign_themes(f"{client} {work} {location or ''}")
        out.append(Project(client, work, years, BUCKET_PROMENTE, sectors, methods, ""))
    return out


def load_cm(path):
    out = []
    # Talks and training rows, not client projects; formal talks are on pogol.net/publications.
    talk_clients = {
        "ees", "aea 2024 (indianapolis): introduct", "causal pathways initiative",
        "uk evaluation society webinars", "uk development studies association",
    }
    with open(path, encoding="utf-8") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            client_raw = (row.get("client") or "").strip()
            title = (row.get("title") or "").strip()
            desc = (row.get("description") or "").strip()
            if not client_raw and not title:
                continue  # a blank row, or a row of notes about the file
            low = client_raw.lower()
            if low in ("internal",) or low in talk_clients:
                continue  # in-house R&D, talks and training: not client work
            work =clean_work(title or desc, client_raw, "")
            if not work:
                work = "Causal mapping"
            years = year_str(row.get("start_year"), row.get("end_year"))
            blob = f"{client_raw} {title} {desc}"
            sectors, methods = assign_themes(blob)
            if "causal mapping" not in methods:
                methods.append("causal mapping")
            client = canon_client(client_raw)
            if not client:
                leave_out(path, f"row {n}")
                continue
            out.append(Project(client, work, years, BUCKET_CM, sectors, methods,
                               extract_url(desc, title, row.get("urls", ""))))
    return out


def dedupe(projects):
    seen = {}
    out = []
    for p in projects:
        k = dedupe_key(p.client, p.work)
        if k in seen:
            # keep the one with a URL / longer work
            prev = seen[k]
            if (len(p.work) > len(prev.work)) or (p.url and not prev.url):
                idx = out.index(prev)
                out[idx] = p
                seen[k] = p
            continue
        seen[k] = p
        out.append(p)
    return out


# Same project worded differently across the CSV and the xlsx: exact-key dedupe
# misses these, so collapse by client plus content-word overlap.
_FUZZY_STOP = set(
    "the a an of for and to in on with by at from into within evaluation "
    "evaluations project projects programme program report review training "
    "external final impact assessment consultant work".split()
)


def _content_tokens(work, client):
    toks = re.findall(r"[a-z0-9]+", (work or "").lower())
    ctoks = set(re.findall(r"[a-z0-9]+", (client or "").lower()))
    return {t for t in toks if len(t) > 2 and t not in _FUZZY_STOP and t not in ctoks}


def _better(a, b):
    """pick the richer of two near-duplicate projects."""
    if (a.url and not b.url):
        return a
    if (b.url and not a.url):
        return b
    return a if len(a.work) >= len(b.work) else b


def fuzzy_dedupe(projects, threshold=0.5):
    kept = []
    tokens = []
    for p in projects:
        pt = _content_tokens(p.work, p.client)
        merged = False
        for i, q in enumerate(kept):
            if q.client.lower() != p.client.lower():
                continue
            qt = tokens[i]
            if not pt or not qt:
                continue
            inter = len(pt & qt)
            union = len(pt | qt)
            smaller = pt if len(pt) <= len(qt) else qt
            subset_dupe = len(smaller) >= 2 and smaller <= (pt | qt) and (pt <= qt or qt <= pt)
            if (union and inter / union >= threshold) or subset_dupe:
                best = _better(p, q)
                kept[i] = best
                tokens[i] = _content_tokens(best.work, best.client)
                merged = True
                break
        if not merged:
            kept.append(p)
            tokens.append(pt)
    return kept


# --- Rendering ------------------------------------------------------------
CM_METHOD_SECTOR = "Causal mapping consultancy"
SECTOR_ORDER = [name for name, _ in SECTOR_THEMES] + [CM_METHOD_SECTOR, "Other work"]


def primary_sector(p):
    if p.sectors:
        return p.sectors[0]
    # cross-sector Causal Map Ltd contracts whose work is causal mapping itself
    if p.source == BUCKET_CM and "causal mapping" in p.methods:
        return CM_METHOD_SECTOR
    return "Other work"


def sort_year_desc(p):
    m = re.search(r"(\d{4})", p.years or "")
    return -(int(m.group(1)) if m else 0)


def esc(s):
    return (s or "").replace("|", "\\|")


def render(all_projects):
    by_sector = defaultdict(list)
    for p in all_projects:
        by_sector[primary_sector(p)].append(p)

    n_projects = len(all_projects)
    n_clients = len({p.client for p in all_projects})

    lines = []
    lines.append("---")
    lines.append("title: Projects and clients")
    lines.append("draft: false")
    lines.append("date: 2026-07-09")
    lines.append("description: >-")
    lines.append("  A browsable list of evaluation and research projects across proMENTE, Steve")
    lines.append("  Powell's independent consultancy and Causal Map Ltd.")
    lines.append("---")
    lines.append("")
    lines.append(
        "<!-- GENERATED FILE. Do not edit by hand. Rebuild with: "
        "python scripts/build_project_list.py\n"
        "     Source of truth (JobCat repo, project_lists/): steve_powell_projects.csv, "
        "causal_map_projects.csv, promenteprojectsSteve.xlsx.\n"
        "     To change a project, edit the source CSV/xlsx in JobCat and re-run the script; "
        "do not edit this page. -->"
    )
    lines.append("")
    lines.append(
        "Over about 30 years I have worked on evaluation and applied social research in "
        "some 35 countries, first with proMENTE social research in Sarajevo, then in my own "
        "independent consultancy, and since 2019 through Causal Map Ltd. This page lists that "
        "work. Filter it below by theme or organisation, or type to search across client, "
        "project, country, year and method."
    )
    lines.append("")
    lines.append(
        "Work before 2019, and the IFRC Everyone Counts reports, was carried out by Steve "
        "personally. Projects marked Causal Map Ltd are company contracts from 2019 onward."
    )
    lines.append("")
    # Filter bar. Behaviour and styling come from quartz/components/ProjectFilter.tsx,
    # which wires this up on every page load and SPA navigation.
    lines.append(
        '<div id="project-filter">\n'
        '  <input id="project-search" type="search" autocomplete="off"\n'
        '    placeholder="Search client, project, country, year or method"'
        ' aria-label="Search projects">\n'
        '  <select id="project-theme" aria-label="Filter by theme">\n'
        '    <option value="">All themes</option>\n'
        "  </select>\n"
        '  <select id="project-source" aria-label="Filter by organisation">\n'
        '    <option value="">All organisations</option>\n'
        f'    <option value="{BUCKET_CM}">{BUCKET_CM}</option>\n'
        f'    <option value="{BUCKET_INDEP}">{BUCKET_INDEP}</option>\n'
        f'    <option value="{BUCKET_PROMENTE}">{BUCKET_PROMENTE}</option>\n'
        "  </select>\n"
        '  <button id="project-reset" type="button" hidden>Clear</button>\n'
        f'  <p id="project-count">{n_projects} projects</p>\n'
        "</div>"
    )
    lines.append("")

    for sector in SECTOR_ORDER:
        rows = by_sector.get(sector)
        if not rows:
            continue
        rows.sort(key=sort_year_desc)
        lines.append(f"## {sector}")
        lines.append("")
        lines.append("| Client | Work | Years | Source |")
        lines.append("| --- | --- | --- | --- |")
        for p in rows:
            work = esc(p.work)
            if p.url:
                work = f"[{work}]({p.url})"
            tags = ", ".join(p.methods)
            if tags:
                work = f"{work} <br><small>{esc(tags)}</small>"
            lines.append(f"| {esc(p.client)} | {work} | {p.years} | {p.source} |")
        lines.append("")

    return "\n".join(lines) + "\n", n_projects, n_clients, by_sector


def render_client_groups(projects, kinds):
    """The grouped list a CV copies: every client organisation by kind, most recent work first."""
    heading = "## Selected clients, grouped for a CV"
    if kinds is None:
        return [heading, "", f"`project_lists/{KINDS_FILE}` was not found, so the groups were not written.", ""]
    names, latest = {}, {}
    for p in projects:
        year = max((int(y) for y in re.findall(r"\d{4}", p.years or "")), default=0)
        for part in re.split(r"\s*/\s*", p.client):
            key = client_key(part)
            if key:
                names.setdefault(key, part.strip())
                latest[key] = max(latest.get(key, 0), year)
    ordered = sorted(names, key=lambda k: (-latest[k], k))
    lines = [
        heading, "",
        "Every organisation in the three tables above, by kind, with the most recent work first. "
        "A joint client is listed under each of its organisations; individuals and Steve's own "
        "organisation are left out. A CV for Steve copies its Selected clients section from here: "
        "the groups and the names as they are, in this order unless the call gives a reason for "
        "another, without the organisations that do not suit the call. A list for "
        "Causal Map Ltd alone takes only names from the first table. The kind of each client is in "
        f"`project_lists/{KINDS_FILE}`.",
        "",
    ]
    for code, title in KIND_HEADINGS:
        group = [names[k] for k in ordered if kinds.get(k) == code]
        if group:
            lines.append(f"- **{title}:** {'; '.join(group)}.")
    lines.append("")
    untyped = [names[k] for k in ordered if k not in kinds]
    if untyped:
        lines += [f"Not yet given a kind in `project_lists/{KINDS_FILE}`, so missing from the groups "
                  f"({len(untyped)}): {'; '.join(untyped)}.", ""]
        print(f"{KINDS_FILE}: {len(untyped)} client(s) without a kind: {'; '.join(untyped)}", file=sys.stderr)
    unmatched = sorted(k for k in kinds if k not in names)
    if unmatched:
        print(f"{KINDS_FILE}: {len(unmatched)} row(s) match no client in the lists: {'; '.join(unmatched)}",
              file=sys.stderr)
    return lines


def render_clients(promente, indep, cm, kinds=None):
    """JobCat's profiles/clients.md: one row per client within each bucket, newest first."""
    sections = [
        (cm, "Causal Map Ltd, 2019 on",
         "Company contracts, training and pro bono work. A bid may say \"we\" or \"Causal Map Ltd\" for these."),
        (indep, "Steve Powell, independent consultancy",
         "Steve's own contracts, the IFRC Everyone Counts reports included. Attribute these to Steve, "
         "never to \"we\" or Causal Map Ltd."),
        (promente, "Steve Powell with proMENTE, before 2019",
         "Attribute these to Steve, never to \"we\" or Causal Map Ltd. These projects are read from two "
         "files, the P rows of `steve_powell_projects.csv` and `promenteprojectsSteve.xlsx`, which are "
         "matched by the wording of their titles. Where the two files word one project very differently "
         "it is counted twice, so check a count from this table against the rows before a bid uses it."),
    ]
    lines = [
        "<!-- GENERATED FILE. Do not edit by hand. Rebuild with: python "
        "C:\\dev\\blog-pogol\\scripts\\build_project_list.py --no-page --clients-out profiles/clients.md\n"
        "     (run_weekly.ps1 does this on every weekly scan). Source: project_lists/. To change a client, "
        "edit the source list and rebuild. -->",
        "",
        "# Clients",
        "",
        "Every organisation here has a contract, training or pro bono record in `project_lists/`. "
        "This file is the only source for a Selected clients section and for any claim to have "
        "worked for an organisation. A folder under `projects/` is a bid, won or lost, and is never "
        "evidence of work: a bid we win appears here once its row is added to "
        "`causal_map_projects.csv`. Talks and conference sessions are left out.",
        "",
    ]
    for projects, heading, note in sections:
        by_client = defaultdict(list)
        for p in projects:
            by_client[p.client].append(p)
        rows = []
        for client, ps in by_client.items():
            yrs = sorted({int(y) for p in ps for y in re.findall(r"\d{4}", p.years or "")})
            span = (f"{yrs[0]}-{yrs[-1]}" if yrs[0] != yrs[-1] else str(yrs[0])) if yrs else ""
            latest = min(ps, key=sort_year_desc)
            rows.append((yrs[-1] if yrs else 0, client, span, len(ps), latest.work))
        rows.sort(key=lambda r: (-r[0], r[1].lower()))
        lines += [f"## {heading}", "", note, "",
                  "| Client | Years | Projects | Most recent work |", "| --- | --- | --- | --- |"]
        lines += [f"| {esc(c)} | {span} | {n} | {esc(w)} |" for _, c, span, n, w in rows]
        lines.append("")
    left = defaultdict(list)
    for file, row in LEFT_OUT:
        left[file].append(row)
    lines += ["Rows of the source files left out of the tables because their client or their title "
              "is empty or unusable: "
              + ("; ".join(f"`{file}` {', '.join(rows)}" for file, rows in left.items()) or "none") + ".", ""]
    lines += render_client_groups(cm + indep + promente, kinds)
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", default=DEFAULT_SOURCE_DIR)
    ap.add_argument("--out", default=str(OUT_PATH))
    ap.add_argument("--no-page", action="store_true", help="Do not write the public page.")
    ap.add_argument("--clients-out", help="Also write JobCat's profiles/clients.md here.")
    args = ap.parse_args()

    src = Path(args.source_dir)
    steve_csv = src / "steve_powell_projects.csv"
    cm_csv = src / "causal_map_projects.csv"
    xlsx = src / "promenteprojectsSteve.xlsx"
    for p in (steve_csv, cm_csv, xlsx):
        if not p.exists():
            sys.exit(f"Source file missing: {p}")

    promente_a, indep = load_steve(steve_csv)
    promente_b = load_promente_xlsx(xlsx)
    cm = load_cm(cm_csv)

    # The proMENTE list is read from two files which share no key, so its rows are matched
    # by the wording of their titles. That can miss a project the two files word very
    # differently, and can join two rows of one file; clients.md says so above its table.
    promente = fuzzy_dedupe(dedupe(promente_a + promente_b))
    # The independent list has one source file, so two rows with similar titles there
    # are two projects (two editions of a report, two phases of a study), never one
    # project worded twice: only the exact-key check applies.
    indep = dedupe(indep)
    cm = dedupe(cm)

    all_projects = promente + indep + cm
    text, n_projects, n_clients, by_sector = render(all_projects)

    if args.clients_out:
        clients_out = Path(args.clients_out)
        kinds_csv = src / KINDS_FILE
        kinds = load_kinds(kinds_csv) if kinds_csv.exists() else None
        clients_out.write_text(render_clients(promente, indep, cm, kinds), encoding="utf-8")
        print(f"Wrote {clients_out}", file=sys.stderr)
    if args.no_page:
        return
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")

    # summary to stderr
    print(f"Wrote {out}", file=sys.stderr)
    print(f"Projects: {n_projects}  Unique clients: {n_clients}", file=sys.stderr)
    print(f"  proMENTE: {len(promente)}  Independent: {len(indep)}  Causal Map Ltd: {len(cm)}", file=sys.stderr)
    print("Theme (primary sector) breakdown:", file=sys.stderr)
    for s in SECTOR_ORDER:
        if by_sector.get(s):
            print(f"  {len(by_sector[s]):3d}  {s}", file=sys.stderr)


if __name__ == "__main__":
    main()
