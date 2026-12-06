"""Every prompt the starter sends, in one place. Raw ChatML text (the Qwen chat format), sent to
/completion, so the exact bytes, and therefore the exact cached prefix, are under our control.

Two layouts of the same agent turn (task 2):

  A  stable first:   [system + rules + 18 tools] [time + question]
  B  time first:     [time] [system + rules + 18 tools] [question]

Same tokens, different order. A prefix cache keys on the *beginning* of the prompt, so only the
order decides whether the 3k-token block can be reused on the next turn.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "logix"
NO_THINK = "<think>\n\n</think>\n\n"  # Qwen3: an empty think block = answer directly (thinking off)


def load_jsonl(name: str) -> list[dict]:
    return [json.loads(x) for x in (DATA / name).read_text(encoding="utf-8").splitlines() if x.strip()]


def agent_block() -> str:
    """System rules + tool schemas, the ~3k-token block every turn repeats."""
    system = (DATA / "system.md").read_text(encoding="utf-8").strip()
    tools = json.loads((DATA / "tools.json").read_text(encoding="utf-8"))
    lines = "\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in tools)
    return (f"{system}\n\n# Tools\n\nBạn có thể gọi các công cụ sau. Mỗi công cụ là một dòng JSON trong <tools></tools>:\n"
            f"<tools>\n{lines}\n</tools>\n\nKhi gọi công cụ, trả về JSON trong <tool_call></tool_call>.")


def clock(turn: int, start: str = "06/12/2026 08:42:17") -> str:
    t = datetime.strptime(start, "%d/%m/%Y %H:%M:%S") + timedelta(seconds=37 * turn)
    return t.strftime("%H:%M:%S ngày %d/%m/%Y")


def turn_prompt(layout: str, turn: int, question: str) -> str:
    block = agent_block()
    now = f"Thời điểm hiện tại: {clock(turn)}."
    if layout == "A":
        sys = block
        user = f"{now}\n{question}"
    elif layout == "B":
        sys = f"{now}\n\n{block}"
        user = question
    else:
        raise ValueError("layout must be A or B")
    return f"<|im_start|>system\n{sys}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n{NO_THINK}"


def gate_prompt(task: dict) -> str:
    """One Vietnamese quality-gate task: a short note and one question with a checkable answer."""
    sys = "Bạn là trợ lý vận hành. Trả lời bằng tiếng Việt, chỉ ghi đáp án trên một dòng, không giải thích."
    return (f"<|im_start|>system\n{sys}<|im_end|>\n<|im_start|>user\n{task['note']}\n\n{task['question']}<|im_end|>\n"
            f"<|im_start|>assistant\n{NO_THINK}")


def load_prompt(i: int) -> str:
    """Request i of the open-loop sweep: the shared agent block (a real workload has one) + a different question."""
    qs = load_jsonl("questions.jsonl")
    return turn_prompt("A", i, qs[i % len(qs)]["text"])


STATUSES = ["chờ lấy hàng", "đang vận chuyển", "đã tới kho", "đang giao", "đã giao", "giao thất bại", "đã huỷ"]
_YES, _NO = {"có", "co", "yes"}, {"không", "khong", "no"}


def _norm(s: str) -> str:
    s = s.lower().replace("**", "").replace("hủy", "huỷ")
    return " ".join(s.split()).strip(" .。:")


def extract(kind: str, output: str) -> str | None:
    """Pull the one value a task asks for out of a free-form answer. A model that writes
    "Biển số: 51C-205.66" or "364 + 368 + 178 = 910 kg." is right; "15:15 + 90 phút = 21:05" is wrong
    because the LAST value is what it concluded."""
    text = next((ln for ln in output.splitlines() if ln.strip()), "")
    t = _norm(text)
    if kind in ("cod_rule", "overload", "medical"):
        w = re.findall(r"[a-zà-ỹđ]+", t)
        return ("có" if w[0] in _YES else "không" if w[0] in _NO else None) if w else None
    if kind == "time_add":
        m = re.findall(r"\b(\d{1,2})[:h](\d{2})\b", t)
        return f"{int(m[-1][0]):02d}:{m[-1][1]}" if m else None
    if kind == "plate":
        m = re.findall(r"\b\d{2}[a-z]-\d{3}\.\d{2}\b", t)
        return m[-1].upper() if m else None
    if kind in ("weight_sum", "count", "phone3"):
        m = re.findall(r"\d[\d.]*", t)
        if not m:
            return None
        v = m[-1].rstrip(".")
        return v if kind == "phone3" else v.replace(".", "")
    if kind == "status":
        found = [st for st in STATUSES if st in t]
        found = [st for st in found if not any(st != o and st in o for o in found)]  # "đã giao" inside "giao thất bại"? keep the longest
        return found[0] if len(found) == 1 else None
    if kind == "depot_city":
        return text.strip(" .")
    return text.strip()


def gate_correct(task: dict, output: str) -> bool:
    got = extract(task["kind"], output)
    if got is None:
        return False
    if task["kind"] == "depot_city":
        g = _norm(got)
        return any(_norm(a) in g for a in task["accept"]) and sum(_norm(c) in g for c in _CITIES) == 1
    return any(_norm(got) == _norm(a) for a in task["accept"])


_CITIES = ["Hà Nội", "Hải Phòng", "Đà Nẵng", "TP. Hồ Chí Minh", "Cần Thơ"]
