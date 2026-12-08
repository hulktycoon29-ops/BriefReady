import json, time, traceback
from requirement_extraction import extract_requirements
from gap_analysis import analyze_gaps
from question_generation import generate_questions
from deliverables_generation import generate_deliverables
from brief_generation import generate_brief

text = "I need an online store for my clothing brand. Customers should browse products and pay online. The design should be clean and modern. It must work on phones."
domain = "Web Development"

steps = {}
def run(name, fn):
    t = time.time()
    try:
        out = fn()
        steps[name] = out
        keys = list(out.keys()) if isinstance(out, dict) else type(out).__name__
        print(f"PASS {name} ({time.time()-t:.1f}s) keys: {keys}")
        return out
    except Exception as e:
        print(f"FAIL {name}: {e}")
        traceback.print_exc()
        return None
    finally:
        time.sleep(4)

ext = run("extract", lambda: extract_requirements(text, detected_domain=domain))
gap = ext and run("gaps", lambda: analyze_gaps(ext, text))
qs = gap and run("questions", lambda: generate_questions(text, ext, gap, detected_domain=domain))
dl = qs and run("deliverables", lambda: generate_deliverables(text, ext, gap, qs, detected_domain=domain))
br = dl and run("brief", lambda: generate_brief(text, ext, gap, qs, dl, detected_domain=domain))

with open("chain_output.json", "w", encoding="utf-8") as f:
    json.dump(steps, f, indent=2, ensure_ascii=False)
print("\nSaved full output to chain_output.json")