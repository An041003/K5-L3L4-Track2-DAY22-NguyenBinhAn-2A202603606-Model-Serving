#!/usr/bin/env python3
"""Build guide/index.html from guide/_src/*.html (sorted). Edit the parts, never index.html.

GV numbers come from reference/ at build time (__REF__), and the verify.py transcript is produced by running
verify.py on the reference results with the example report, so the guide never shows a number nobody measured.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

src = Path(__file__).resolve().parent
lab = src.parents[1]
ref = lab / "reference" / "m4air16-qwen3-0.6b"
J = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731

kv, po, qu, sw, sl = (J(ref / f) for f in ("kv.json", "prompt_order.json", "quant.json", "sweep.json", "slots_burst.json"))
probe = J(lab / "reference" / "m4air16-qwen3-8b-probe.json")

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "results").mkdir()
    (d / "submission").mkdir()
    shutil.copy(lab / "verify.py", d)
    for f in ("kv.json", "prompt_order.json", "quant.json", "sweep.json"):
        shutil.copy(ref / f, d / "results" / f)
    shutil.copy(lab / "reference" / "REPORT-example.md", d / "submission" / "REPORT.md")
    verify_out = subprocess.run([sys.executable, str(d / "verify.py")], capture_output=True, text=True).stdout

report = (lab / "reference" / "REPORT-example.md").read_text(encoding="utf-8")
sections = {}
for part in report.split("\n## ")[1:]:
    head, _, body = part.partition("\n")
    body = "\n".join(ln for ln in body.splitlines() if ln.strip() and not ln.startswith(("|", "![")))
    sections[head.strip()] = body.strip()

REF = {
    "kv": {"calc": [{k: r[k] for k in ("config", "layers", "kv_heads", "head_dim", "bytes_per_token_f16")} for r in kv["calc"] if r.get("bytes_per_token_f16")],
           "checks": [{k: c[k] for k in ("cache_type", "ctx", "calc_mib", "server_mib", "diff_pct")} for c in kv["server_checks"]]},
    "po": {"runs": [{"variant": r["variant"], "ttft_ms": round(r["ttft_median_s"] * 1000), "prompt_n": r["prompt_n_median"],
                     "cache_n": r["cache_n_median"], "turns": [round(t["ttft_s"] * 1000) for t in r["turns"]]} for r in po["runs"]],
           "trim": [{"reuse": t["cache_reuse"], "req": t["request"], "ttft_ms": round(t["ttft_s"] * 1000), "cache_n": t["cache_n"]} for t in po["trim_demo"] or []]},
    "quant": {"gate": qu["gate_thresholds"], "rows": [{"model": r["model"].replace(".gguf", ""), "gib": r["size_gib"], "tg": r["tg128_tok_s"], "tg_sd": r["tg128_std"],
              "pp": r["pp512_tok_s"], "kld": r["kld"]["mean_kld"], "top": r["kld"]["same_top_pct"], "vi": r["vi"]["correct"], "n": r["vi"]["n"]} for r in qu["rows"]]},
    "sweep": {"slo": sw["slo"], "rates": sw["rates"], "curves": [{"np": c["np"], "knee": c["knee_rate"], "pts": [
        {"rate": p["rate"], "p95": p["ttft_p95_s"], "itl": p["itl_p50_s"], "good": p["goodput_rps"], "done": p["achieved_rps"], "stable": p.get("stable")}
        for p in c["points"]]} for c in sw["curves"]]},
    "slots": sl, "probe8b": probe, "verify": verify_out, "report": sections,
}

parts = sorted(p for p in src.glob("*.html"))
html = "".join(p.read_text(encoding="utf-8") for p in parts).replace("__REF__", json.dumps(REF, ensure_ascii=False))
out = src.parent / "index.html"
out.write_text(html, encoding="utf-8")
print(f"{out}  ({len(parts)} parts, {len(html) // 1024} KB)")
