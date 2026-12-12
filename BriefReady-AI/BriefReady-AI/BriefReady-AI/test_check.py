import time, json, joblib

# ---------- PART A: domain classifier ----------
model = joblib.load("domain_model.pkl")
vec = joblib.load("tfidf_vectorizer.pkl")

domain_tests = [
    ("Build a modern website quickly.", "Web Development"),
    ("I need an online store to sell my clothes with payments.", "Web Development"),
    ("Make an Android app for tracking gym workouts.", "Mobile App Development"),
    ("Design a logo and business cards for my bakery.", "Graphic Design"),
    ("We want more followers and run Facebook ads for our shop.", "Digital Marketing"),
    ("Create wireframes and a prototype for a banking app.", "UI/UX Design"),
    ("Need help with stuff for my company.", "Other / Unclear"),
    ("asdf qwerty", "Other / Unclear"),
]

print("=== PART A: DOMAIN CLASSIFIER ===")
ok = 0
for text, expected in domain_tests:
    X = vec.transform([text])
    pred = model.predict(X)[0]
    conf = model.predict_proba(X).max()
    good = pred == expected
    ok += good
    print(("PASS" if good else "FAIL"), "|", text[:45], "->", pred, f"({conf:.2f})", "| expected:", expected)
print(f"Domain score: {ok}/{len(domain_tests)}\n")

# ---------- PART B: requirement extraction (calls Groq) ----------
from requirement_extraction import extract_requirements

req_tests = [
    ("Web Development", "Build a modern website quickly."),
    ("Web Development", "I need an online store for my clothing brand. Customers should browse products and pay online. The design should be clean and modern. It must work on phones."),
    ("Mobile App Development", "We want a simple app for booking salon appointments, with reminders."),
    ("Graphic Design", "I need a logo and a promotional brochure for my new restaurant. The logo should be simple and modern."),
    ("Web Development", "website"),
    ("Web Development", "मुझे अपनी दुकान के लिए एक वेबसाइट चाहिए, सुंदर और तेज़।"),
]

print("=== PART B: REQUIREMENT EXTRACTION ===")
passed = 0
for i, (domain, text) in enumerate(req_tests, 1):
    print(f"\n--- Case {i}: {text[:60]}")
    try:
        r = extract_requirements(text, detected_domain=domain)
    except Exception as e:
        print("FAIL: crashed ->", e)
        time.sleep(4)
        continue

    problems = []
    for item in r["requirements"]:
        q = item["evidence_quote"]
        if q.lower() not in text.lower():
            problems.append("quote not in request: " + q)
        if item["status"] not in ("stated", "unclear"):
            problems.append("bad status: " + item["status"])
    if not r["missing_information"]:
        problems.append("no missing items found")

    print("requirements:", len(r["requirements"]), "| missing:", len(r["missing_information"]))
    for item in r["requirements"]:
        print("  -", item["status"], "|", item["requirement"], "| quote:", item["evidence_quote"])
    for m in r["missing_information"][:5]:
        print("  missing:", m["topic"])
    if problems:
        print("PROBLEMS:", problems)
    else:
        print("PASS")
        passed += 1
    time.sleep(4)

print(f"\nExtraction score: {passed}/{len(req_tests)}")