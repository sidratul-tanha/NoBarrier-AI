"""Real integration check against live Ollama (and Gemini, if a key is set and --cloud is passed).

Usage:  .venv\\Scripts\\python.exe tests\\integration_check.py [--cloud]
Prints actual outputs, latency and payload metrics. Results are NOT fabricated: if a
service is unavailable, the error is printed and the case is marked FAILED.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

from services import ServiceError, simplification, translation  # noqa: E402

CASES = [
    ("TC3 Telecom SMS (local)", lambda: simplification.simplify(
        "Your 5GB internet package has been activated for BDT 149 with a validity of 7 days. "
        "Auto-renewal is enabled.", "general", "bn")),
    ("TC4 Emergency (local)", lambda: simplification.simplify(
        "Due to continuous heavy rainfall and rising water levels, residents of Ward 5 are instructed to "
        "evacuate to the designated cyclone shelter before 6 PM. Avoid the flooded main road.", "emergency", "bn")),
    ("TC5 Translation (local)", lambda: translation.translate(
        "Your internet balance will expire tomorrow.", "simple", "local")),
]
if "--cloud" in sys.argv:
    CASES.append(("TC5 Translation (cloud)", lambda: translation.translate(
        "Your internet balance will expire tomorrow.", "simple", "cloud")))

passed = 0
for name, fn in CASES:
    t0 = time.perf_counter()
    try:
        r = fn()
        dt = time.perf_counter() - t0
        passed += 1
        print(f"\n=== {name}: OK in {dt:.1f}s")
        print(json.dumps({k: r[k] for k in r if k in ("output", "translation", "fields", "fact_check", "quality_issues", "retried")}, ensure_ascii=False, indent=2))
        m = r.get("metrics")
        if m:
            print(f"payload: {m['original_bytes']} -> {m['output_bytes']} bytes ({m['reduction_percent']}%, {m['label']})")
    except ServiceError as e:
        print(f"\n=== {name}: FAILED ({e.code}) {e.message}")
print(f"\n{passed}/{len(CASES)} cases returned a result. Check outputs manually for correctness.")
