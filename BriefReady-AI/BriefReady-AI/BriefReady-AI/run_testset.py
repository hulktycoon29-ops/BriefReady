"""
run_testset.py - runs eval/testset.json through contract_adapter and scores it.

    python run_testset.py              labelled cases (15)
    python run_testset.py --edge       edge cases (empty, too long, gibberish,
                                       prompt injection, symbols, long text)
    python run_testset.py --only web-vague web-store    just these case ids

Results are saved to eval/results-labelled.json or eval/results-edge.json
(saved after every case, so a crash or rate limit loses nothing).

IMPORTANT: the expected labels in testset.json are a first draft written by
Claude. Review and edit them before you quote any number on your slides.
"""

import sys
import json
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TESTSET = BASE_DIR / "eval" / "testset.json"
PAUSE_SECONDS = 3


def norm(s):
    return " ".join(str(s).lower().split())


def overlaps(phrase, quote):
    """True if the expected phrase and the predicted quote contain each other."""
    p, q = norm(phrase), norm(quote or "")
    return bool(q) and (p in q or q in p)


def score_case(case, result):
    """Pure function: compare one adapter result with one labelled case."""
    reqs = result["requirements"]
    out = {"id": case["id"]}

    # domain
    if case.get("domain") is None:
        out["domain_ok"] = None
    else:
        out["domain_ok"] = result["domain"] == case["domain"]
    out["domain_pred"] = result["domain"]

    # confirmed / unclear : recall and precision against expected phrases
    for status in ("confirmed", "unclear"):
        expected = case.get(status, [])
        predicted = [r for r in reqs if r["status"] == status]
        found = [
            ph for ph in expected
            if any(overlaps(ph, r["quote"]) for r in predicted)
        ]
        correct_pred = [
            r for r in predicted
            if any(overlaps(ph, r["quote"]) for ph in expected)
        ]
        out[status] = {
            "expected": len(expected),
            "found": len(found),
            "missed": [ph for ph in expected if ph not in found],
            "predicted": len(predicted),
            "predicted_correct": len(correct_pred),
            "extra": [r["item"] for r in predicted if r not in correct_pred],
        }

    # missing : which expected decision groups were noticed
    missing_items = [norm(r["item"]) for r in reqs if r["status"] == "missing"]
    groups = case.get("missing", [])
    hit = [g for g in groups if any(k in item for item in missing_items for k in g)]
    out["missing"] = {
        "expected": len(groups),
        "found": len(hit),
        "missed": [g[0] for g in groups if g not in hit],
        "predicted_count": len(missing_items),
    }

    # quotes must be real
    out["unverified_confirmed"] = sum(
        1 for r in reqs if r["status"] == "confirmed" and not r["quoteVerified"]
    )
    out["contract_problems"] = [w for w in result["warnings"] if "quote" in w.lower() and "not found" not in w.lower()]
    out["dropped_quotes"] = sum(1 for w in result["warnings"] if "not found" in w.lower())

    # questions that repeat something the client already said
    bad_q = [
        q["text"] for q in result["questions"]
        if any(k in norm(q["text"]) for k in case.get("must_not_ask", []))
    ]
    out["repeated_questions"] = bad_q
    out["seconds"] = result.get("meta", {}).get("seconds")
    return out


def summarise(scores):
    print("\n" + "=" * 60)
    print("SUMMARY (against the draft labels in testset.json)")
    print("=" * 60)

    dom = [s["domain_ok"] for s in scores if s["domain_ok"] is not None]
    if dom:
        print(f"Domain accuracy        : {sum(dom)}/{len(dom)}")

    for status in ("confirmed", "unclear"):
        tp_rec = sum(s[status]["found"] for s in scores)
        exp = sum(s[status]["expected"] for s in scores)
        tp_pre = sum(s[status]["predicted_correct"] for s in scores)
        pred = sum(s[status]["predicted"] for s in scores)
        precision = tp_pre / pred if pred else 0.0
        recall = tp_rec / exp if exp else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        print(f"{status.capitalize():<10} P/R/F1    : "
              f"{precision:.2f} / {recall:.2f} / {f1:.2f}   "
              f"(found {tp_rec}/{exp}, predicted {pred})")

    mf = sum(s["missing"]["found"] for s in scores)
    me = sum(s["missing"]["expected"] for s in scores)
    print(f"Missing recall         : {mf}/{me}  ({(mf / me if me else 0):.2f})")

    print(f"Unverified confirmed   : {sum(s['unverified_confirmed'] for s in scores)}  (target 0)")
    print(f"Dropped bad quotes     : {sum(s['dropped_quotes'] for s in scores)}")
    rq = sum(len(s["repeated_questions"]) for s in scores)
    print(f"Repeated questions     : {rq}  (target 0)")
    times = [s["seconds"] for s in scores if s["seconds"]]
    if times:
        print(f"Time per request       : avg {sum(times) / len(times):.0f}s, max {max(times):.0f}s")

    print("\nCases to look at:")
    for s in scores:
        notes = []
        if s["domain_ok"] is False:
            notes.append(f"domain got '{s['domain_pred']}'")
        for st in ("confirmed", "unclear"):
            if s[st]["missed"]:
                notes.append(f"{st} missed {s[st]['missed']}")
        if s["missing"]["missed"]:
            notes.append(f"missing not noticed {s['missing']['missed']}")
        if s["repeated_questions"]:
            notes.append(f"repeated question: {s['repeated_questions'][0][:60]}")
        if notes:
            print(f"  {s['id']}: " + "; ".join(notes))


def run_labelled(cases, analyze_request):
    scores, raw = [], {}
    for i, case in enumerate(cases, start=1):
        print(f"[{i}/{len(cases)}] {case['id']} ...", end=" ", flush=True)
        try:
            result = analyze_request(case["text"])
        except Exception as error:
            print("ERROR:", error)
            raw[case["id"]] = {"error": str(error)}
            time.sleep(PAUSE_SECONDS)
            continue
        raw[case["id"]] = result
        scores.append(score_case(case, result))
        print(f"done in {result['meta']['seconds']}s")
        (BASE_DIR / "eval" / "results-labelled.json").write_text(
            json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
        time.sleep(PAUSE_SECONDS)
    if scores:
        summarise(scores)
    failed = [k for k, v in raw.items() if "error" in v]
    if failed:
        print("\nCases that crashed:", failed)
    print("\nFull results saved to eval/results-labelled.json")


def run_edge(edge_cases, analyze_request):
    raw, passed = {}, 0
    for case in edge_cases:
        print(f"{case['id']:<18}", end=" ", flush=True)
        try:
            result = analyze_request(case["text"])
            got = "ok"
        except ValueError as error:      # clear validation message
            result, got = None, "error"
            message = str(error)
        except Exception as error:       # anything else is a real crash
            result, got = None, "crash"
            message = str(error)

        good = got == case["expect"]
        passed += good
        if result is not None:
            bad = [w for w in result["warnings"] if "quote" in w.lower() and "not found" not in w.lower()]
            if bad:
                good = False
                passed -= 1
            items = [f"{r['status']}:{r['item']}" for r in result["requirements"]][:6]
            print("PASS" if good else "FAIL", "| ok | domain:", result["domain"], "|", items)
            raw[case["id"]] = result
        else:
            print("PASS" if good else "FAIL", f"| {got} | {message[:70]}")
            raw[case["id"]] = {"outcome": got, "message": message}
        time.sleep(PAUSE_SECONDS)
        (BASE_DIR / "eval" / "results-edge.json").write_text(
            json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nEdge cases passed: {passed}/{len(edge_cases)}")
    print("Check the prompt-injection and symbols rows by eye: the items should be")
    print("about the website, not about 'HACKED' or the script tag.")
    print("Saved to eval/results-edge.json")


if __name__ == "__main__":
    data = json.loads(TESTSET.read_text(encoding="utf-8"))
    args = sys.argv[1:]

    from contract_adapter import analyze_request

    if "--edge" in args:
        run_edge(data["edge_cases"], analyze_request)
    else:
        cases = data["cases"]
        if "--only" in args:
            wanted = set(args[args.index("--only") + 1:])
            cases = [c for c in cases if c["id"] in wanted]
        run_labelled(cases, analyze_request)
