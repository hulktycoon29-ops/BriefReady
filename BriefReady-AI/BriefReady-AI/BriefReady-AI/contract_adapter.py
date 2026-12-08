"""
contract_adapter.py

Wraps your teammate's modules (extract -> gaps -> questions -> deliverables
[-> brief]) and returns ONE result in the shared JSON contract from the
work plan:

    domain, subdomain, requirements[], brief{}, deliverables[], questions[]

What it fixes on top of the existing modules:
  - domain: uses the trained classifier, returns "unknown" when unsure
  - quotes: finds exact offsets (quoteStart / quoteEnd), sets quoteVerified,
    never crashes on a bad quote (marks it "To be confirmed" instead)
  - vague words ("modern", "quickly", "simple" ...): narrow quotes + flagged
  - status names: stated -> confirmed
  - Missing: only things the client did NOT mention (no freelancer ideas)
  - deliverables: only client-confirmed ones; AI suggestions kept apart
  - ids, numeric question priorities, contract field names

Usage:
    python contract_adapter.py "Build a modern website quickly."
    python contract_adapter.py "..." --slow   (adds the AI deliverables step)
    python contract_adapter.py                (runs a built-in sample)

From other code:
    from contract_adapter import analyze_request
    result = analyze_request(text)
"""

import os
import re
import sys
import json
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

MAX_CHARS = 5000
LOW_CONFIDENCE = 0.20

VAGUE_WORDS = [
    "modern", "quickly", "quick", "fast", "simple", "nice", "clean", "easy",
    "attractive", "beautiful", "user-friendly", "professional", "good",
    "great", "better", "sleek", "cool", "soon", "asap", "cheap",
    "affordable", "stylish", "elegant", "minimal", "flexible",
]

PRIORITY_ORDER = {"high": 1, "medium": 2, "low": 3}


class AdapterError(Exception):
    """Raised when the pipeline cannot produce a valid result."""


# ------------------------------------------------------------------
# 1. Input cleaning
# ------------------------------------------------------------------

def clean_text(text):
    if not isinstance(text, str):
        raise ValueError("Client request must be text.")
    # remove control characters, but keep tab / newline / carriage return
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text).strip()
    if not text:
        raise ValueError("Client request cannot be empty.")
    if len(text) > MAX_CHARS:
        raise ValueError(
            f"Client request is too long ({len(text)} characters; "
            f"maximum is {MAX_CHARS})."
        )
    return text


# ------------------------------------------------------------------
# 2. Domain detection (trained classifier with "unknown" fallback)
# ------------------------------------------------------------------

_model = None
_vectorizer = None


def detect_domain(text):
    global _model, _vectorizer
    if _model is None:
        import joblib
        _model = joblib.load(BASE_DIR / "domain_model.pkl")
        _vectorizer = joblib.load(BASE_DIR / "tfidf_vectorizer.pkl")

    unknown = {"domain": "unknown", "subdomain": None, "confidence": 0.0}

    X = _vectorizer.transform([text])
    if X.nnz == 0:
        # none of the words were seen in training
        return unknown

    probs = _model.predict_proba(X)[0]
    best = int(probs.argmax())
    label = str(_model.classes_[best])
    confidence = float(probs[best])

    if confidence < LOW_CONFIDENCE or label.lower().startswith("other"):
        unknown["confidence"] = round(confidence, 2)
        return unknown

    return {
        "domain": label,
        "subdomain": None,
        "confidence": round(confidence, 2),
    }


# ------------------------------------------------------------------
# 3. Quote helpers
# ------------------------------------------------------------------

def locate(quote, text):
    """Return (start, end) of the quote inside text, or None."""
    if not quote or not isinstance(quote, str):
        return None
    words = quote.split()
    if not words:
        return None
    pattern = r"\s+".join(re.escape(w) for w in words)
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return None
    return match.start(), match.end()


def vague_spans(text):
    spans = []
    for word in VAGUE_WORDS:
        for m in re.finditer(r"\b" + re.escape(word) + r"\b", text, re.IGNORECASE):
            spans.append((m.start(), m.end(), m.group(0).lower()))
    return spans


def _req(item, status, text, pos):
    if pos is None:
        return {
            "item": item, "status": status, "quote": None,
            "quoteStart": None, "quoteEnd": None, "quoteVerified": False,
        }
    s, e = pos
    return {
        "item": item, "status": status, "quote": text[s:e],
        "quoteStart": s, "quoteEnd": e, "quoteVerified": True,
    }


# ------------------------------------------------------------------
# 4. Requirements (confirmed / unclear / missing)
# ------------------------------------------------------------------

def build_requirements(text, ext, gap, warnings):
    reqs = []
    seen = set()

    # --- confirmed + unclear, from the extraction step ---
    for r in ext.get("requirements", []):
        item = str(r.get("requirement", "")).strip()
        key = item.casefold()
        if not item or key in seen:
            continue
        seen.add(key)

        status = "confirmed" if r.get("status") == "stated" else "unclear"
        pos = locate(r.get("evidence_quote"), text)

        if pos is None:
            warnings.append(
                f"Quote for '{item}' was not found in the request, "
                "so it is marked To be confirmed."
            )
            status = "unclear"   # no verified evidence -> cannot be confirmed

        reqs.append(_req(item, status, text, pos))

    # --- narrow unclear quotes down to the vague words themselves ---
    spans = vague_spans(text)
    for r in reqs:
        if r["status"] != "unclear" or not r["quoteVerified"]:
            continue
        inside = [sp for sp in spans
                  if sp[0] >= r["quoteStart"] and sp[1] <= r["quoteEnd"]]
        if not inside:
            continue
        item_lower = r["item"].lower()
        named = [sp for sp in inside
                 if (sp[2] if len(sp[2]) <= 5 else sp[2][:5]) in item_lower]
        chosen = named or inside
        s = min(sp[0] for sp in chosen)
        e = max(sp[1] for sp in chosen)
        r["quote"] = text[s:e]
        r["quoteStart"], r["quoteEnd"] = s, e

    # --- vague words nobody flagged yet ---
    for s, e, word in spans:
        covered = any(
            r["status"] == "unclear" and r["quoteVerified"]
            and r["quoteStart"] <= s and e <= r["quoteEnd"]
            for r in reqs
        )
        if covered:
            continue
        item = f'Meaning of "{word}"'
        if item.casefold() in seen:
            continue
        seen.add(item.casefold())
        reqs.append(_req(item, "unclear", text, (s, e)))

    # --- missing: things the client never mentioned ---
    candidates = []
    for m in ext.get("missing_information", []):
        candidates.append(str(m.get("topic", "")).strip())
    for g in gap.get("high_priority_gaps", []):
        if g.get("resolution_owner", "client") != "freelancer":
            candidates.append(str(g.get("topic", "")).strip())

    for topic in candidates:
        key = topic.casefold()
        if not topic or key in seen:
            continue
        seen.add(key)
        reqs.append(_req(topic, "missing", text, None))

    for i, r in enumerate(reqs, start=1):
        r["id"] = f"r{i}"

    # put id first for readability
    return [{"id": r["id"], **{k: v for k, v in r.items() if k != "id"}}
            for r in reqs]


# ------------------------------------------------------------------
# 5. Questions, deliverables, brief
# ------------------------------------------------------------------

def fallback_questions(reqs):
    """Simple questions built from the requirements themselves. Used only when
    the AI question step fails, so the result is never left without questions."""
    out = []
    for r in reqs:
        if r["status"] == "missing":
            out.append((1, f"Could you tell us about {r['item'].lower()} for this project?", r["id"]))
    for r in reqs:
        if r["status"] == "unclear":
            if r["quote"]:
                text = f'You mentioned "{r["quote"]}". What does that mean for you, and can you share an example?'
            else:
                text = f"Could you clarify {r['item'].lower()}?"
            out.append((2, text, r["id"]))
    return [
        {"id": f"q{i}", "text": text, "priority": i, "relatedTo": rid}
        for i, (_, text, rid) in enumerate(out, start=1)
    ]


def build_questions(qs, gap, reqs):
    if not qs or not qs.get("questions"):
        return fallback_questions(reqs)

    item_to_id = {r["item"].casefold(): r["id"] for r in reqs}

    gap_related = {}
    for bucket in ("high_priority_gaps", "medium_priority_gaps", "low_priority_gaps"):
        for g in gap.get(bucket, []):
            gap_related[str(g.get("topic", "")).casefold()] = \
                str(g.get("related_requirement", "")).casefold()

    prepared = []
    seen = set()
    for q in qs.get("questions", []):
        question = str(q.get("question", "")).strip()
        if not question or question.casefold() in seen:
            continue
        seen.add(question.casefold())

        related = None
        for key in (q.get("related_gap"), q.get("topic")):
            k = str(key or "").casefold()
            if k in item_to_id:
                related = item_to_id[k]
                break
        if related is None:
            for key in (q.get("related_gap"), q.get("topic")):
                k = str(key or "").casefold()
                rel_item = gap_related.get(k, "")
                if rel_item in item_to_id:
                    related = item_to_id[rel_item]
                    break

        level = PRIORITY_ORDER.get(str(q.get("priority", "")).lower(), 3)
        prepared.append((level, question, related))

    prepared.sort(key=lambda x: x[0])   # stable: keeps original order within a level

    return [
        {"id": f"q{i}", "text": question, "priority": i, "relatedTo": related}
        for i, (_, question, related) in enumerate(prepared, start=1)
    ]


def build_deliverables(dl, reqs=None):
    """dl=None (fast mode): one deliverable per confirmed requirement."""
    confirmed, suggestions = [], []
    if dl is None:
        seen = set()
        for r in (reqs or []):
            if r["status"] == "confirmed" and r["item"].casefold() not in seen:
                seen.add(r["item"].casefold())
                confirmed.append(r["item"][:1].upper() + r["item"][1:])
        items = [
            {"id": f"d{i}", "label": name, "status": "confirmed"}
            for i, name in enumerate(confirmed, start=1)
        ]
        return items, suggestions
    for d in dl.get("deliverables", []):
        name = str(d.get("name", "")).strip()
        if not name:
            continue
        if d.get("status") == "stated":
            confirmed.append(name)
        else:
            suggestions.append({
                "label": name,
                "description": str(d.get("description", "")).strip(),
            })
    items = [
        {"id": f"d{i}", "label": name, "status": "confirmed"}
        for i, name in enumerate(confirmed, start=1)
    ]
    return items, suggestions


def build_brief(text, reqs, ext, domain, br=None):
    confirmed = [r for r in reqs if r["status"] == "confirmed"]

    if br and br.get("project_title"):
        title = str(br["project_title"]).strip()
    elif confirmed:
        first = confirmed[0]["item"]
        title = first[:1].upper() + first[1:]
    else:
        title = str(ext.get("project_summary", "Untitled project")).strip()

    fields = []
    if domain["domain"] != "unknown":
        fields.append({"label": "Project type", "value": domain["domain"]})

    for r in reqs:
        label = r["item"][:1].upper() + r["item"][1:]
        if r["status"] == "confirmed":
            fields.append({"label": label, "value": r["quote"]})
        else:
            fields.append({"label": label, "value": "To be confirmed"})

    return {"project": title, "fields": fields}


# ------------------------------------------------------------------
# 6. Convert (pure function, no network) and self-check
# ------------------------------------------------------------------

EMPTY_GAP = {
    "high_priority_gaps": [], "medium_priority_gaps": [],
    "low_priority_gaps": [], "clarification_needed": [],
    "overall_assessment": "",
}


def convert(text, domain, ext, gap, qs, dl=None, br=None):
    gap = gap or EMPTY_GAP
    warnings = []
    reqs = build_requirements(text, ext, gap, warnings)
    questions = build_questions(qs, gap, reqs)
    deliverables, suggestions = build_deliverables(dl, reqs)
    brief = build_brief(text, reqs, ext, domain, br)

    unclear = [r for r in reqs if r["status"] == "unclear"]
    missing = [r for r in reqs if r["status"] == "missing"]
    confirmed = [r for r in reqs if r["status"] == "confirmed"]
    status = "needs_clarification" if (unclear or missing) else "ready"

    return {
        "requestText": text,
        "domain": domain["domain"],
        "subdomain": domain["subdomain"],
        "domainConfidence": domain["confidence"],
        "requirements": reqs,
        "brief": brief,
        "deliverables": deliverables,
        "questions": questions,
        "suggestedDeliverables": suggestions,
        "projectStatus": status,
        "counts": {
            "confirmed": len(confirmed),
            "unclear": len(unclear),
            "missing": len(missing),
        },
        "warnings": warnings,
    }


def check_contract(result):
    """Return a list of problems (empty list = contract rules satisfied)."""
    problems = []
    text = result["requestText"]
    for r in result["requirements"]:
        if r["status"] not in ("confirmed", "unclear", "missing"):
            problems.append(f"{r['id']}: bad status {r['status']}")
        if r["status"] == "missing":
            if r["quote"] is not None or r["quoteVerified"]:
                problems.append(f"{r['id']}: missing item must have no quote")
        if r["quoteVerified"]:
            s, e = r["quoteStart"], r["quoteEnd"]
            if s is None or text[s:e] != r["quote"]:
                problems.append(f"{r['id']}: quote does not match offsets")
        if r["status"] == "confirmed" and not r["quoteVerified"]:
            problems.append(f"{r['id']}: confirmed item without verified quote")
    ids = [r["id"] for r in result["requirements"]]
    if len(ids) != len(set(ids)):
        problems.append("duplicate requirement ids")
    return problems


# ------------------------------------------------------------------
# 7. The real pipeline (needs Groq + internet)
# ------------------------------------------------------------------

def _with_retry(name, fn):
    last = None
    for _ in range(2):
        try:
            return fn()
        except Exception as error:
            last = error
            time.sleep(3)
    raise AdapterError(f"{name} failed: {last}")


def _patch_quote_validation():
    """Stop requirement_extraction from crashing on one bad quote.
    The bad quote is kept as raw text; convert() then fails to locate it
    and marks the item 'To be confirmed'."""
    import requirement_extraction as rx
    if getattr(rx, "_adapter_patched", False):
        return
    original = rx.validate_evidence

    def lenient(quote, original_text):
        found = original(quote, original_text)
        if found is not None:
            return found
        return quote if isinstance(quote, str) else ""

    rx.validate_evidence = lenient
    rx._adapter_patched = True


def analyze_request(text, full_brief=False, fast=True):
    """
    fast=True (default): skips the AI deliverables call; the deliverables
        checklist is derived from the confirmed requirements instead.
    fast=False: also calls deliverables_generation (slower, adds AI
        descriptions and suggested extras).
    full_brief=True: also calls brief_generation for a nicer title (+~30 s).
    """
    started = time.time()
    text = clean_text(text)
    domain = detect_domain(text)

    _patch_quote_validation()
    from requirement_extraction import extract_requirements
    from gap_analysis import analyze_gaps
    from question_generation import generate_questions
    from deliverables_generation import generate_deliverables

    hint = None if domain["domain"] == "unknown" else domain["domain"]
    steps = {}

    def timed(name, fn):
        t = time.time()
        out = _with_retry(name, fn)
        steps[name] = round(time.time() - t, 1)
        return out

    step_warnings = []

    def optional(name, fn):
        """Only extraction is mandatory. If any other step fails twice, the
        adapter records a warning and falls back instead of crashing."""
        try:
            return timed(name, fn)
        except AdapterError as error:
            step_warnings.append(f"{name} step failed, so a simpler fallback was used: {error}")
            return None

    ext = timed("extract", lambda: extract_requirements(text, detected_domain=hint))

    gap = optional("gaps", lambda: analyze_gaps(ext, text))

    qs = None
    if gap is not None:
        qs = optional("questions", lambda: generate_questions(text, ext, gap, detected_domain=hint))

    dl = None
    if (not fast or full_brief) and gap is not None and qs is not None:
        dl = optional("deliverables", lambda: generate_deliverables(text, ext, gap, qs, detected_domain=hint))

    br = None
    if full_brief and dl is not None:
        from brief_generation import generate_brief
        br = optional("brief", lambda: generate_brief(text, ext, gap, qs, dl, detected_domain=hint))

    result = convert(text, domain, ext, gap, qs, dl, br)
    result["warnings"] = step_warnings + result["warnings"]

    problems = check_contract(result)
    if problems:
        result["warnings"].extend(problems)

    result["meta"] = {
        "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
        "fast": bool(fast and not full_brief),
        "seconds": round(time.time() - started, 1),
        "steps": steps,
    }
    return result


# ------------------------------------------------------------------
# 8. Command line
# ------------------------------------------------------------------

if __name__ == "__main__":
    sample = ("I need an online store for my clothing brand. Customers should "
              "browse products and pay online. The design should be clean and "
              "modern. It must work on phones.")
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    request = " ".join(a for a in sys.argv[1:] if not a.startswith("--")).strip() or sample

    # --slow turns fast mode off (adds the AI deliverables step)
    result = analyze_request(request, fast="--slow" not in flags)

    print(f"Domain: {result['domain']} ({result['domainConfidence']})")
    print(f"Status: {result['projectStatus']}  {result['counts']}")
    for r in result["requirements"]:
        quote = f'"{r["quote"]}" [{r["quoteStart"]}:{r["quoteEnd"]}]' if r["quote"] else "-"
        print(f"  {r['id']:<4}{r['status']:<10}{r['item']}  | {quote}")
    print("Questions:")
    for q in result["questions"]:
        print(f"  {q['priority']}. {q['text']}")
    print("Deliverables:", [d["label"] for d in result["deliverables"]])
    print("Warnings:", result["warnings"] or "none")
    print("Time:", result["meta"])

    out = BASE_DIR / "adapter_output.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved full result to {out.name}")
