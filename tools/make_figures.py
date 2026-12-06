#!/usr/bin/env python3
"""Draw the README figures in assets/ from the GV reference runs in reference/ (never hand-typed numbers).

  python tools/make_figures.py

Every figure carries its own light card background so it reads on GitHub light and dark themes.
"""
from __future__ import annotations

import json
import math
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from servekit import kv  # noqa: E402

REF = ROOT / "reference" / "m4air16-qwen3-0.6b"
OUT = ROOT / "assets"
INK, INK2, INK3, LINE, BG, TINT = "#16171b", "#41454d", "#6b7079", "#dad6cc", "#fdfcf9", "#efede7"
C = {"kv": "#6d3fd1", "kvt": "#ebe3fb", "po": "#c2410c", "pot": "#fbe3d8", "q": "#16794a", "qt": "#daf0e3",
     "k": "#b45309", "kt": "#fbe9d3", "b": "#1f57c8", "bt": "#e0e8fb", "bad": "#b4232f", "ok": "#16794a", "grey": "#8a8f98"}
FONT = "font-family=\"-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif\""
MONO = "font-family=\"ui-monospace,SFMono-Regular,Menlo,Consolas,monospace\""


def load(name: str) -> dict:
    return json.loads((REF / name).read_text(encoding="utf-8"))


def svg(w: int, h: int, body: list[str], title: str, sub: str = "", foot: str = "") -> str:
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" {FONT} font-size="14">',
         f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="{BG}" stroke="{LINE}"/>',
         f'<text x="28" y="40" font-size="19" font-weight="700" fill="{INK}">{escape(title)}</text>']
    if sub:
        o.append(f'<text x="28" y="63" font-size="14" fill="{INK2}">{escape(sub)}</text>')
    o += body
    if foot:
        o.append(f'<text x="28" y="{h - 16}" font-size="12" fill="{INK3}" font-style="italic">{escape(foot)}</text>')
    o.append("</svg>")
    return "\n".join(o)


def t(x, y, s, size=14, fill=INK, weight=400, anchor="start", mono=False, extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}"'
            f'{" " + MONO if mono else ""} {extra}>{escape(str(s))}</text>')


def vn(x: float, d: int = 0) -> str:
    s = f"{x:,.{d}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


# ------------------------------------------------------------------ 1 · the path
def path_fig() -> str:
    w, h = 1000, 330
    b = []
    # left: the prompt every turn
    b.append(f'<rect x="28" y="92" width="210" height="190" rx="12" fill="{TINT}"/>')
    b.append(t(44, 118, "Mỗi lượt của Trợ lý Vận hành", 13, INK2, 600))
    segs = [("08:42:17", C["bad"], 16), ("system + luật · 894", C["b"], 32), ("18 tool · ~2.080", C["kv"], 58), ("câu hỏi", C["grey"], 16)]
    y = 130
    for lab, col, hh in segs:
        b.append(f'<rect x="44" y="{y}" width="178" height="{hh}" rx="4" fill="{col}" opacity=".88"/>')
        b.append(t(52, y + hh / 2 + 4.5, lab, 12, "#fff", 700))
        y += hh + 3
    b.append(t(44, 274, "≈ 3.032 token, Qwen3 tokenizer", 12, INK3))
    # middle: four questions
    qs = [("1", "KV calculator", "byte / token từ config.json, khớp server", C["kv"], C["kvt"], "20′"),
          ("2", "Thứ tự prompt", "giờ ở đầu hay ở cuối: TTFT 20 lượt", C["po"], C["pot"], "25′"),
          ("3", "Quant ladder + gate", "Q4_K_M vs Q8_0: tốc độ, KLD, 30 task VN", C["q"], C["qt"], "35′"),
          ("4", "Open-loop sweep", "-np 1/2/4: p95 TTFT theo rate, knee", C["k"], C["kt"], "25′")]
    for i, (n, name, desc, col, tint, mins) in enumerate(qs):
        y = 92 + i * 48
        b.append(f'<path d="M238 {187} C 270 {187}, 270 {y + 20}, 300 {y + 20}" fill="none" stroke="{LINE}" stroke-width="2"/>')
        b.append(f'<rect x="300" y="{y}" width="390" height="40" rx="10" fill="{tint}"/>')
        b.append(f'<rect x="300" y="{y}" width="40" height="40" rx="10" fill="{col}"/>')
        b.append(t(320, y + 26, n, 17, "#fff", 800, "middle"))
        b.append(t(352, y + 18, name, 15, INK, 700))
        b.append(t(352, y + 34, desc, 12, INK2))
        b.append(t(680, y + 25, mins, 13, col, 700, "end", mono=True))
        b.append(f'<path d="M690 {y + 20} C 720 {y + 20}, 720 187, 748 187" fill="none" stroke="{LINE}" stroke-width="2"/>')
    # right: recommendation card
    b.append(f'<rect x="748" y="92" width="224" height="190" rx="12" fill="#fff" stroke="{C["b"]}" stroke-width="2"/>')
    b.append(t(764, 118, "REPORT · khuyến nghị", 13, C["b"], 700))
    rows = [("engine", "llama.cpp b12977"), ("quant", "qua gate 3 cửa"), ("slot", "-np tại knee"), ("knee", "req/s dưới SLO"), ("prompt", "phần cố định ở đầu")]
    for i, (k, v) in enumerate(rows):
        yy = 146 + i * 26
        b.append(t(764, yy, k, 12, INK3, mono=True))
        b.append(t(828, yy, v, 13, INK, 600))
    b.append(t(764, 272, "+ giới hạn, nói thẳng", 12, INK3, extra='font-style="italic"'))
    return svg(w, h, b, "LAB 22 · bốn số đo, một khuyến nghị", "Đo trên chính laptop của bạn. Số chỉ so với chính máy bạn, cùng điều kiện.",
               "105′ trong buổi · nộp 12:45–13:00 · starter trong steps/ là tuỳ chọn: engine và cách đo khác đều được, miễn đo trung thực.")


# ------------------------------------------------------------------ 2 · KV
def kv_fig() -> str:
    d = load("kv.json")
    order = ["Qwen3-0.6B", "Qwen3-1.7B", "Qwen3-4B", "Qwen3-8B", "Qwen3-14B"]
    rows = sorted([r for r in d["calc"] if r.get("bytes_per_token_f16")], key=lambda r: order.index(r["config"][:-5]))
    w, h = 1000, 380
    b = []
    X0, Y0, BW = 60, 296, 100
    vmax = 165_000
    b.append(t(X0, 96, "bytes / token (f16)  =  2 × layers × kv_heads × head_dim × 2", 14, C["kv"], 700, mono=True))
    top = lambda r: Y0 - r["bytes_per_token_f16"] / vmax * 110  # noqa: E731
    for i, r in enumerate(rows):
        x = X0 + i * (BW + 26)
        hh = r["bytes_per_token_f16"] / vmax * 110
        b.append(f'<rect x="{x}" y="{Y0 - hh:.1f}" width="{BW}" height="{hh:.1f}" rx="6" fill="{C["kv"]}" opacity="{0.5 + 0.1 * i:.2f}"/>')
        b.append(t(x + BW / 2, Y0 - hh - 26, vn(r["bytes_per_token_f16"]), 15, INK, 700, "middle", mono=True))
        b.append(t(x + BW / 2, Y0 - hh - 9, f"{r['layers']}L × {r['kv_heads']} × {r['head_dim']}", 12, INK2, 400, "middle", mono=True))
        b.append(t(x + BW / 2, Y0 + 20, r["config"][:-5].replace("Qwen3-", ""), 15, INK, 700, "middle"))
        b.append(t(x + BW / 2, Y0 + 38, f"{vn(r['mib_at_32k_f16'])} MiB @32k", 12, INK3, 400, "middle"))
    # brackets: same KV
    for a, c_, lab in ((0, 1, "cùng KV/token"), (2, 3, "cùng KV/token")):
        xa, xc = X0 + a * (BW + 26) + 10, X0 + c_ * (BW + 26) + BW - 10
        yy = top(rows[a]) - 50
        b.append(f'<path d="M{xa} {yy + 7} V{yy} H{xc} V{yy + 7}" fill="none" stroke="{INK3}" stroke-width="1.5"/>')
        b.append(t((xa + xc) / 2, yy - 6, lab, 12, INK2, 600, "middle"))
    # right: server check
    sc = d["server_checks"]
    x = 700
    b.append(f'<rect x="{x}" y="110" width="272" height="196" rx="12" fill="{C["kvt"]}"/>')
    b.append(t(x + 16, 136, "Đối chiếu llama-server (đo thật)", 14, INK, 700))
    b.append(t(x + 16, 156, f"Qwen3-0.6B · -c {sc[0]['ctx']} · b12977 · Apple M4", 12, INK2))
    b.append(t(x + 16, 186, "KV", 12, INK3, mono=True))
    b.append(t(x + 120, 186, "tính", 12, INK3, anchor="end", mono=True))
    b.append(t(x + 200, 186, "server", 12, INK3, anchor="end", mono=True))
    b.append(t(x + 256, 186, "lệch", 12, INK3, anchor="end", mono=True))
    for i, c_ in enumerate(sc):
        yy = 212 + i * 26
        b.append(t(x + 16, yy, c_["cache_type"], 14, INK, 700, mono=True))
        b.append(t(x + 120, yy, f"{c_['calc_mib']:.2f}", 14, INK, anchor="end", mono=True))
        b.append(t(x + 200, yy, f"{c_['server_mib']:.2f}", 14, INK, anchor="end", mono=True))
        b.append(t(x + 256, yy, f"{c_['diff_pct']:+.1f}%", 14, C["ok"], 700, "end", mono=True))
    b.append(t(x + 16, 296, "MiB · dòng KV chỉ in khi chạy với -v", 12, INK3))
    return svg(w, h, b, "Task 1 · Model nhỏ hơn chưa chắc có KV nhỏ hơn",
               "Qwen3 dùng GQA với 8 KV head ở mọi cỡ: số layer quyết định KV, không phải số tham số.",
               "Số từ data/configs/*.json (Hugging Face, 06/12/2026) và reference/m4air16-qwen3-0.6b/kv.json.")


# ------------------------------------------------------------------ 3 · prompt order
def prompt_fig() -> str:
    d = load("prompt_order.json")
    runs = {r["variant"]: r for r in d["runs"]}
    w, h = 1000, 400
    b = []
    labels = [("A·reuse 0", "A · khối cố định ở đầu", C["ok"]), ("B·reuse 0", "B · giờ ở đầu", C["po"]), ("B·reuse 256", "B · giờ ở đầu + --cache-reuse 256", C["bad"])]
    # log scale bars 10ms .. 10s
    X0, X1 = 330, 640
    lx = lambda ms: X0 + (math.log10(ms) - 1) / 3 * (X1 - X0)  # noqa: E731
    for v in (10, 100, 1000, 10000):
        b.append(f'<line x1="{lx(v):.1f}" x2="{lx(v):.1f}" y1="96" y2="262" stroke="{LINE}"/>')
        b.append(t(lx(v), 282, {10: "10 ms", 100: "100 ms", 1000: "1 s", 10000: "10 s"}[v], 12, INK3, 400, "middle"))
    for i, (k, lab, col) in enumerate(labels):
        r = runs[k]
        y = 104 + i * 54
        ms = r["ttft_median_s"] * 1000
        b.append(t(28, y + 18, lab, 14, INK, 700))
        b.append(t(28, y + 36, f"cache_n {int(r['cache_n_median'])} · tính lại {int(r['prompt_n_median'])} token", 12, INK2, mono=True))
        b.append(f'<rect x="{X0}" y="{y + 6}" width="{lx(ms) - X0:.1f}" height="28" rx="5" fill="{col}" opacity=".88"/>')
        b.append(t(lx(ms) + 8, y + 26, f"{vn(ms)} ms", 15, INK, 700, mono=True))
    b.append(t(X0, 300, "TTFT trung vị của 20 lượt (thang log)", 12, INK2))
    # right: trim demo
    tr = d.get("trim_demo") or []
    x = 700
    b.append(f'<rect x="{x}" y="92" width="272" height="230" rx="12" fill="{C["pot"]}"/>')
    b.append(t(x + 16, 118, "Vậy --cache-reuse để làm gì?", 14, INK, 700))
    b.append(t(x + 16, 138, "Bỏ một đoạn đầu (không đổi token):", 12, INK2))
    for i, row in enumerate([r for r in tr if r["request"].startswith("new")]):
        yy = 170 + i * 58
        ms = row["ttft_s"] * 1000
        b.append(t(x + 16, yy, f"--cache-reuse {row['cache_reuse']}", 13, INK, 700, mono=True))
        bw = max(4, (math.log10(ms) - 1) / 3 * 150)
        b.append(f'<rect x="{x + 16}" y="{yy + 8}" width="{bw:.1f}" height="20" rx="4" fill="{C["ok"] if row["cache_reuse"] else C["po"]}"/>')
        b.append(t(x + 24 + bw, yy + 23, f"{vn(ms)} ms · cache_n {row['cache_n']}", 12, INK, 600, mono=True))
    b.append(t(x + 16, 296, "Reuse bỏ qua token thừa trong cache,", 12, INK2))
    b.append(t(x + 16, 312, "không bỏ qua token đã đổi trong prompt.", 12, INK2))
    return svg(w, h, b, "Task 2 · Cùng 3.032 token, đổi thứ tự: chữ đầu chậm hơn khoảng 50 lần",
               "Qwen3-0.6B Q4_K_M · llama-server b12977 · -np 1 · MacBook Air M4. Với Qwen3-8B, một lượt B mất 32–44 s trên cùng máy.",
               "reference/m4air16-qwen3-0.6b/prompt_order.json · B·reuse 256 không cứu được B: một token giờ đã đổi chặn mọi khớp phía sau (server-context.cpp, b12977).")


# ------------------------------------------------------------------ 4 · quant
def quant_fig() -> str:
    d = load("quant.json")
    rows = d["rows"]
    g = d["gate_thresholds"]
    w, h = 1000, 380
    b = []
    names = [r["model"].replace("Qwen3-0.6B-", "").replace(".gguf", "") for r in rows]
    panels = [("decode t/s", [r["tg128_tok_s"] for r in rows], [r["tg128_std"] for r in rows], 160, None, "{:.0f}"),
              ("prefill t/s", [r["pp512_tok_s"] for r in rows], None, 2200, None, "{:.0f}"),
              ("trùng token đầu %", [r["kld"]["same_top_pct"] for r in rows], None, 100, g["min_same_top_pct"], "{:.2f}"),
              ("đúng / 30 task VN", [r["vi"]["correct"] for r in rows], None, 30, rows[-1]["vi"]["correct"] - g["max_vi_drop_pts"] * 0.3, "{:.0f}")]
    PW = 222
    for pi, (lab, vals, err, vmax, thr, fmt) in enumerate(panels):
        x0 = 28 + pi * (PW + 14)
        b.append(f'<rect x="{x0}" y="86" width="{PW}" height="236" rx="12" fill="{TINT}"/>')
        b.append(t(x0 + 14, 110, lab, 14, INK, 700))
        for i, v in enumerate(vals):
            bx = x0 + 22 + i * 64
            hh = v / vmax * 150
            ok = rows[i]["gate"]["pass"]
            col = C["q"] if ok else C["bad"]
            b.append(f'<rect x="{bx}" y="{290 - hh:.1f}" width="46" height="{hh:.1f}" rx="5" fill="{col}" opacity=".85"/>')
            b.append(t(bx + 23, 284 - hh, fmt.format(v), 13, INK, 700, "middle", mono=True))
            if err:
                b.append(f'<line x1="{bx + 23}" x2="{bx + 23}" y1="{290 - (v + err[i]) / vmax * 150:.1f}" y2="{290 - max(0, v - err[i]) / vmax * 150:.1f}" stroke="{INK}" stroke-width="1.5"/>')
            b.append(t(bx + 23, 308, names[i], 11, INK2, 600, "middle"))
        if thr is not None:
            yy = 290 - thr / vmax * 150
            b.append(f'<line x1="{x0 + 14}" x2="{x0 + PW - 10}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{C["bad"]}" stroke-dasharray="5 4" stroke-width="1.6"/>')
            b.append(f'<line x1="{x0 + PW - 70}" x2="{x0 + PW - 52}" y1="105" y2="105" stroke="{C["bad"]}" stroke-dasharray="4 3" stroke-width="1.6"/>')
            b.append(t(x0 + PW - 14, 109, "ngưỡng", 11, C["bad"], 700, "end"))
    b.append(f'<rect x="28" y="334" width="12" height="12" rx="3" fill="{C["q"]}"/>')
    b.append(t(46, 345, "qua gate", 12, INK2))
    b.append(f'<rect x="116" y="334" width="12" height="12" rx="3" fill="{C["bad"]}"/>')
    b.append(t(134, 345, f"trượt gate (ngưỡng ghi trước khi đo: KLD ≤ {g['max_mean_kld']}, top-1 ≥ {g['min_same_top_pct']} %, tụt ≤ {g['max_vi_drop_pts']} điểm % so với BF16)", 12, INK2))
    return svg(w, h, b, "Task 3 · Quant làm decode nhanh lên, không làm prefill nhanh lên, và có giá",
               "Qwen3-0.6B · llama-bench ×3 (thanh = ±1 độ lệch chuẩn) · KLD 16 chunk × 512 token · 30 task LogiX tiếng Việt, greedy.",
               "reference/m4air16-qwen3-0.6b/quant.json · Q4_K_M nhanh hơn Q8_0 37 % ở decode, trượt cửa 1 (84,98 % < 85 %) và cửa 3 (16 vs 22 câu).")


# ------------------------------------------------------------------ 5 · knee
def knee_fig() -> str:
    d = load("sweep.json")
    slo = d["slo"]["ttft_p95_s"]
    w, h = 1000, 420
    b = []
    X0, X1, Y0, Y1 = 80, 700, 340, 92
    xmax = max(p["rate"] for c in d["curves"] for p in c["points"]) * 1.04
    ymax = 6.0
    X = lambda r: X0 + r / xmax * (X1 - X0)  # noqa: E731
    Y = lambda s: Y0 - min(s, ymax) / ymax * (Y0 - Y1)  # noqa: E731
    for v in range(0, 7):
        b.append(f'<line x1="{X0}" x2="{X1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{LINE}"/>')
        b.append(t(X0 - 8, Y(v) + 4, f"{v} s", 12, INK3, anchor="end"))
    for r in sorted({p["rate"] for c in d["curves"] for p in c["points"]}):
        b.append(t(X(r), Y0 + 20, f"{r:.1f}", 12, INK3, anchor="middle"))
    b.append(t((X0 + X1) / 2, Y0 + 40, "request / giây đến (Poisson, open-loop)", 13, INK2, anchor="middle"))
    b.append(t(24, (Y0 + Y1) / 2, "p95 TTFT", 13, INK2, anchor="middle", extra=f'transform="rotate(-90 24 {(Y0 + Y1) / 2})"'))
    b.append(f'<line x1="{X0}" x2="{X1}" y1="{Y(slo):.1f}" y2="{Y(slo):.1f}" stroke="{C["bad"]}" stroke-dasharray="7 5" stroke-width="2"/>')
    b.append(t(X1 - 4, Y(slo) - 7, f"SLO {slo:g} s", 13, C["bad"], 700, "end"))
    cols = {1: "#94a3b8", 2: "#2563eb", 4: C["k"], 8: C["bad"]}
    best = max((c for c in d["curves"] if c["knee_rate"] is not None), key=lambda c: (c["knee_rate"], -c["np"]), default={"np": None})["np"]
    for c in d["curves"]:
        col = cols.get(c["np"], INK2)
        pts = [(X(p["rate"]), Y(p["ttft_p95_s"])) for p in c["points"]]
        b.append(f'<path d="{" ".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pts))}" fill="none" stroke="{col}" stroke-width="{3.4 if c["np"] == best else 2.2}" stroke-linejoin="round"/>')
        b += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="{col if p_.get("stable") is not False else "#ffffff"}" stroke="{col}" stroke-width="1.6"/>' for (x, y), p_ in zip(pts, c["points"])]
        for p_ in c["points"]:
            if p_["ttft_p95_s"] > ymax:
                b.append(t(X(p_["rate"]) - 8, Y(ymax) + 4, f"{vn(p_['ttft_p95_s'], 1)} s ↑", 12, col, 700, "end"))
        if c["knee_rate"] is not None:
            kp = next(p for p in c["points"] if p["rate"] == c["knee_rate"])
            b.append(f'<circle cx="{X(kp["rate"]):.1f}" cy="{Y(kp["ttft_p95_s"]):.1f}" r="8" fill="none" stroke="{col}" stroke-width="2.2"/>')
    # legend / table
    x = 730
    b.append(f'<rect x="{x}" y="92" width="242" height="248" rx="12" fill="{C["kt"]}"/>')
    b.append(t(x + 16, 118, "-np", 12, INK3, mono=True))
    b.append(t(x + 104, 118, "knee", 12, INK3, anchor="end", mono=True))
    b.append(t(x + 166, 118, "goodput", 12, INK3, anchor="end", mono=True))
    b.append(t(x + 226, 118, "ITL", 12, INK3, anchor="end", mono=True))
    for i, c in enumerate(d["curves"]):
        yy = 146 + i * 30
        col = cols.get(c["np"], INK2)
        gp = max(p["goodput_rps"] or 0 for p in c["points"])
        itl = c["points"][-1]["itl_p50_s"] * 1000
        b.append(f'<rect x="{x + 16}" y="{yy - 11}" width="14" height="14" rx="3" fill="{col}"/>')
        b.append(t(x + 38, yy, str(c["np"]), 14, INK, 700, mono=True))
        b.append(t(x + 104, yy, f"{c['knee_rate']:.2f}" if c["knee_rate"] else "–", 14, INK, 700 if c["np"] == best else 400, "end", mono=True))
        b.append(t(x + 166, yy, f"{gp:.2f}", 14, INK, anchor="end", mono=True))
        b.append(t(x + 226, yy, f"{itl:.0f}ms", 13, INK2, anchor="end", mono=True))
    b.append(t(x + 16, 280, "knee, goodput: req/s · ITL p50 ở rate", 12, INK2))
    b.append(t(x + 16, 296, "cao nhất. -np 8: mỗi bước decode chậm", 12, INK2))
    b.append(t(x + 16, 312, "đi nhiều, hàng chờ dài ra sớm hơn:", 12, INK2))
    b.append(t(x + 16, 328, "thêm slot có giá.", 12, INK2, 700))
    return svg(w, h, b, "Task 4 · Knee: tải tăng tới khi p95 TTFT vượt SLO",
               "Qwen3-0.6B Q4_K_M · 20 request mỗi mức · cùng một chuỗi đến cho mọi mức · prefix 3k token đã nằm trong cache mọi slot.",
               "reference/m4air16-qwen3-0.6b/sweep.json · Với Qwen3-8B trên cùng máy: một request mất ~3 s, -np 1/2/4 mất ~16 phút.")


# ------------------------------------------------------------------ 6 · time budget (8B)
def time_fig() -> str:
    p = json.loads((ROOT / "reference" / "m4air16-qwen3-8b-probe.json").read_text(encoding="utf-8"))
    e = p["estimates_min"]
    w, h = 1000, 300
    b = []
    rows = [("1 · KV", 20, 3, "1 lần khởi động server -v, không prefill"),
            ("2 · Prompt (20 lượt, A + B + B256)", 25, e["task2_20_turns_A_B_B256"], "mỗi lượt B: prefill lại 3k token, 32–44 s"),
            ("2 · Prompt (10 lượt, A + B)", 25, e["task2_10_turns_A_B"], "cách khớp giờ: ghi rõ trong REPORT"),
            ("3 · Quant (Q4_K_M + Q8_0)", 35, e["task3_two_quants"], "llama-bench ×5, KLD 8 chunk, 30 task"),
            ("4 · Sweep -np 1 2 4", 25, e["task4_np_1_2_4"], "+ -np 8 nếu còn giờ: ~10 phút")]
    X0, SC = 340, 16
    for i, (lab, box, est, note) in enumerate(rows):
        y = 90 + i * 38
        over = est > box
        tight = not over and est > 0.8 * box
        b.append(t(28, y + 18, lab, 13, INK, 700))
        b.append(f'<rect x="{X0}" y="{y + 4}" width="{box * SC * 0.6:.1f}" height="22" rx="5" fill="none" stroke="{INK3}" stroke-dasharray="4 3"/>')
        col = C["bad"] if over else C["k"] if tight else C["q"]
        b.append(f'<rect x="{X0}" y="{y + 8}" width="{est * SC * 0.6:.1f}" height="14" rx="4" fill="{col}" opacity=".85"/>')
        b.append(t(X0 + max(box, est) * SC * 0.6 + 10, y + 20, f"~{est}′ / {box}′ · {note}" + (" · sát giờ" if tight else ""), 12,
                   col if (over or tight) else INK2, 600 if (over or tight) else 400))
    return svg(w, h, b, "Qwen3-8B trên MacBook Air 16 GB: thời gian ước tính từ số đo thật",
               "Khung nét đứt = phút outline cho task; thanh = ước tính. Prefill 8B đo được 68–93 t/s (máy đã nóng), decode 12,8–13,6 t/s.",
               "reference/m4air16-qwen3-8b-probe.json · ước tính, không phải lượt chạy trọn. Laptop có quạt hoặc GPU rời sẽ nhanh hơn.")


def main():
    OUT.mkdir(exist_ok=True)
    for name, fn in (("lab22-path", path_fig), ("lab22-kv", kv_fig), ("lab22-prompt", prompt_fig), ("lab22-quant", quant_fig),
                     ("lab22-knee", knee_fig), ("lab22-time", time_fig)):
        (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8")
        print("→", f"assets/{name}.svg")


if __name__ == "__main__":
    main()
