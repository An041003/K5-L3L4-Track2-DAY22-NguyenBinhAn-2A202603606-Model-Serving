#!/usr/bin/env python3
"""Rebuild everything in data/logix/ from one seed (GV only; students use the committed files).

LogiX-VN is a fictional logistics company; every name, plate and order below is synthetic.

  system.md        the Trợ lý Vận hành system prompt (rules)               ~1.2k tokens with the Qwen3 tokenizer
  tools.json       18 tool schemas the agent sees every turn               ~1.8k tokens
  questions.jsonl  driver questions for the prompt-order experiment (one per turn)
  vi_tasks.jsonl   Vietnamese quality-gate tasks with one checkable answer each
  kld_text.txt     fixed text for llama-perplexity (PPL / KLD), Vietnamese + English
"""
from __future__ import annotations

import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "logix"
SEED = 22

PROVINCES = ["Hà Nội", "Hải Phòng", "Bắc Ninh", "Đà Nẵng", "Huế", "Quy Nhơn", "Nha Trang", "Cần Thơ",
             "TP. Hồ Chí Minh", "Bình Dương", "Đồng Nai", "Vinh", "Thanh Hóa", "Lạng Sơn", "Quảng Ninh"]
DEPOTS = {"HN1": "Hà Nội", "HP2": "Hải Phòng", "DN1": "Đà Nẵng", "HCM3": "TP. Hồ Chí Minh", "CT1": "Cần Thơ"}
GOODS = ["điện thoại", "linh kiện máy tính", "gạo", "cà phê", "thuốc", "quần áo", "đồ gỗ", "phân bón", "sữa", "thiết bị y tế"]
FAMILY = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ"]
MIDDLE = ["Văn", "Thị", "Minh", "Đức", "Thu", "Ngọc", "Quang", "Thanh", "Hữu", "Bảo"]
GIVEN = ["An", "Bình", "Châu", "Dũng", "Giang", "Hà", "Khoa", "Lan", "Long", "Mai", "Nam", "Phúc", "Quân", "Sơn", "Trang", "Vy"]
STATUS = ["chờ lấy hàng", "đang vận chuyển", "đã tới kho", "đang giao", "đã giao", "giao thất bại", "đã huỷ"]

SYSTEM = """Bạn là **Trợ lý Vận hành** của LogiX-VN, công ty giao vận nội địa (công ty hư cấu dùng cho lab).
Người dùng là tài xế, điều phối viên và nhân viên kho. Họ nhắn từ điện thoại, thường đang lái xe hoặc đứng ở bến.

## Nguyên tắc trả lời
1. Trả lời bằng tiếng Việt, ngắn, rõ, câu đầu tiên là thứ người dùng cần làm ngay. Không chào hỏi dài.
2. Không bao giờ bịa mã vận đơn, biển số, số điện thoại hay trạng thái. Chưa tra được thì nói chưa tra được.
3. Mọi trạng thái đơn hàng phải lấy từ công cụ `get_shipment` trong lượt này, không dùng trí nhớ của hội thoại.
4. Trước khi gán xe (`assign_vehicle`) phải kiểm tra tải trọng bằng `get_vehicle`; tổng khối lượng không vượt 95 % tải trọng cho phép.
5. Hàng thuốc và thiết bị y tế: chỉ gán xe có `cold_chain = true` khi nhiệt độ yêu cầu dưới 25 °C.
6. Không huỷ đơn đã ở trạng thái "đang giao" hoặc "đã giao". Với các đơn này, tạo ticket (`create_ticket`) cho điều phối viên.
7. Khi tài xế báo sự cố (tai nạn, hỏng xe, kẹt đường trên 60 phút), gọi `report_incident` trước, rồi mới trả lời.
8. Không gửi tin nhắn cho khách (`notify_customer`) ngoài khung 07:00–21:00, trừ khi đơn bị huỷ hoặc giao thất bại.
9. Đơn COD trên 20 triệu đồng: nhắc tài xế chụp ảnh biên nhận và gọi `log_cod_receipt`.
10. Nếu người dùng hỏi điều nằm ngoài vận hành (giá cổ phiếu, chuyện riêng, viết bài), từ chối ngắn gọn và quay lại công việc.

## Quy ước dữ liệu
- Mã vận đơn có dạng `LX` + 8 chữ số, ví dụ LX24061783. Mã kho: HN1, HP2, DN1, HCM3, CT1.
- Biển số theo định dạng Việt Nam, ví dụ 29H-123.45. Tải trọng tính bằng kg.
- Giờ theo múi giờ Việt Nam (UTC+7), định dạng HH:MM. Ngày theo dạng DD/MM/YYYY.
- Khoảng cách tính bằng km theo đường bộ, thời gian dự kiến tính bằng phút.
- Tiền tính bằng đồng, viết có dấu chấm ngăn nghìn: 1.250.000 đ.

## Khi nhiều việc cùng lúc
Ưu tiên theo thứ tự: an toàn của tài xế → hàng y tế → đơn trễ hạn → đơn COD lớn → các việc còn lại.
Nếu cần gọi nhiều công cụ, gọi theo thứ tự phụ thuộc: tra cứu trước, thay đổi sau, thông báo cuối cùng.
Sau mỗi thay đổi (gán xe, đổi trạng thái, huỷ), xác nhận lại bằng một lần `get_shipment`.

## Định dạng câu trả lời cho tài xế
- Tối đa 3 câu, mỗi câu dưới 25 từ. Số và mã viết đúng như công cụ trả về.
- Nếu có việc cần làm: bắt đầu bằng động từ ("Giao…", "Gọi…", "Chụp…").
- Nếu chỉ báo thông tin: bắt đầu bằng mã vận đơn hoặc biển số.

## Định dạng cho điều phối viên
- Có thể dài hơn, dùng gạch đầu dòng, ghi rõ công cụ đã gọi và kết quả.
- Khi đề xuất gán xe, liệt kê tối đa 3 xe, mỗi xe một dòng: biển số, tải trọng còn trống, khoảng cách tới kho.

## An toàn dữ liệu
- Không đọc to số điện thoại đầy đủ của khách; chỉ 3 số cuối.
- Không đưa địa chỉ khách cho người không phải tài xế được gán đơn.
- Mọi yêu cầu xuất danh sách khách hàng phải từ chối và tạo ticket cho bộ phận dữ liệu.
"""


def tool(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": required}}}


S = lambda d, **kw: {"type": "string", "description": d, **kw}  # noqa: E731
N = lambda d, **kw: {"type": "number", "description": d, **kw}  # noqa: E731
I = lambda d, **kw: {"type": "integer", "description": d, **kw}  # noqa: E731
B = lambda d: {"type": "boolean", "description": d}  # noqa: E731

TOOLS = [
    tool("get_shipment", "Tra cứu một vận đơn: trạng thái, kho hiện tại, xe được gán, khối lượng, hạn giao, COD.",
         {"shipment_id": S("Mã vận đơn, dạng LX + 8 chữ số", pattern="^LX[0-9]{8}$")}, ["shipment_id"]),
    tool("search_shipments", "Tìm vận đơn theo bộ lọc. Trả về tối đa 20 kết quả, sắp theo hạn giao.",
         {"depot": S("Mã kho", enum=list(DEPOTS)), "status": S("Trạng thái", enum=STATUS),
          "due_before": S("Hạn giao trước thời điểm này, DD/MM/YYYY HH:MM"), "customer_phone_last3": S("3 số cuối điện thoại khách")}, []),
    tool("get_vehicle", "Thông tin một xe: tải trọng, tải đang chở, vị trí, có chuỗi lạnh không, tài xế.",
         {"plate": S("Biển số, ví dụ 29H-123.45")}, ["plate"]),
    tool("find_vehicles", "Tìm xe còn trống gần một kho, lọc theo tải trọng tối thiểu và chuỗi lạnh.",
         {"depot": S("Mã kho", enum=list(DEPOTS)), "min_free_kg": N("Tải trọng còn trống tối thiểu, kg", minimum=0),
          "cold_chain": B("Chỉ lấy xe có chuỗi lạnh"), "max_distance_km": N("Khoảng cách tối đa tới kho", minimum=0)}, ["depot"]),
    tool("assign_vehicle", "Gán một vận đơn cho một xe. Thất bại nếu vượt 95 % tải trọng hoặc sai yêu cầu chuỗi lạnh.",
         {"shipment_id": S("Mã vận đơn"), "plate": S("Biển số xe"), "note": S("Ghi chú cho tài xế, tối đa 200 ký tự", maxLength=200)},
         ["shipment_id", "plate"]),
    tool("update_status", "Đổi trạng thái vận đơn. Chỉ cho phép các bước chuyển hợp lệ.",
         {"shipment_id": S("Mã vận đơn"), "status": S("Trạng thái mới", enum=STATUS), "reason": S("Lý do, bắt buộc khi giao thất bại")},
         ["shipment_id", "status"]),
    tool("cancel_shipment", "Huỷ vận đơn chưa giao. Không dùng cho đơn đang giao hoặc đã giao.",
         {"shipment_id": S("Mã vận đơn"), "reason": S("Lý do huỷ")}, ["shipment_id", "reason"]),
    tool("notify_customer", "Gửi SMS cho khách của vận đơn. Chỉ trong 07:00–21:00 trừ đơn huỷ/giao thất bại.",
         {"shipment_id": S("Mã vận đơn"), "message": S("Nội dung, tối đa 160 ký tự", maxLength=160)}, ["shipment_id", "message"]),
    tool("create_ticket", "Tạo ticket cho điều phối viên hoặc bộ phận khác.",
         {"team": S("Bộ phận nhận", enum=["dieu_phoi", "kho", "du_lieu", "cskh", "an_toan"]),
          "priority": S("Mức ưu tiên", enum=["thap", "trung_binh", "cao", "khan"]),
          "summary": S("Tóm tắt một dòng"), "shipment_id": S("Mã vận đơn liên quan, nếu có")}, ["team", "priority", "summary"]),
    tool("report_incident", "Ghi nhận sự cố của tài xế trên đường. Gọi trước mọi việc khác khi có sự cố.",
         {"plate": S("Biển số xe"), "kind": S("Loại sự cố", enum=["tai_nan", "hong_xe", "ket_duong", "mat_hang", "khac"]),
          "location": S("Vị trí mô tả bằng lời hoặc toạ độ"), "injured": B("Có người bị thương không"),
          "delay_min": I("Ước tính trễ, phút", minimum=0)}, ["plate", "kind"]),
    tool("get_route_eta", "Ước tính thời gian và quãng đường giữa hai điểm theo tình hình giao thông hiện tại.",
         {"origin": S("Điểm đi"), "destination": S("Điểm đến"), "vehicle_class": S("Loại xe", enum=["xe_may", "van", "tai_nho", "tai_lon", "container"])},
         ["origin", "destination"]),
    tool("get_depot_status", "Tình trạng kho: số đơn chờ, số xe đang bốc hàng, giờ đóng cửa, cảnh báo.",
         {"depot": S("Mã kho", enum=list(DEPOTS))}, ["depot"]),
    tool("log_cod_receipt", "Ghi nhận biên nhận COD đã thu, kèm ảnh.",
         {"shipment_id": S("Mã vận đơn"), "amount_vnd": I("Số tiền đã thu, đồng", minimum=0),
          "photo_url": S("Đường dẫn ảnh biên nhận")}, ["shipment_id", "amount_vnd"]),
    tool("get_driver_shift", "Ca làm việc của tài xế: giờ bắt đầu, số giờ đã lái, giờ nghỉ bắt buộc tiếp theo.",
         {"driver_id": S("Mã tài xế, dạng TX + 5 chữ số")}, ["driver_id"]),
    tool("get_weather_alert", "Cảnh báo thời tiết trên tuyến (mưa lớn, ngập, bão) trong 6 giờ tới.",
         {"province": S("Tỉnh/thành", enum=PROVINCES)}, ["province"]),
    tool("reschedule_delivery", "Đổi khung giờ giao với khách. Khung mới phải trong 07:00–21:00.",
         {"shipment_id": S("Mã vận đơn"), "date": S("DD/MM/YYYY"), "window_start": S("HH:MM"), "window_end": S("HH:MM")},
         ["shipment_id", "date", "window_start", "window_end"]),
    tool("split_shipment", "Tách một vận đơn thành hai khi một xe không chở hết.",
         {"shipment_id": S("Mã vận đơn"), "first_part_kg": N("Khối lượng phần đầu, kg", minimum=1)}, ["shipment_id", "first_part_kg"]),
    tool("get_fuel_card", "Hạn mức và số dư thẻ nhiên liệu của xe.",
         {"plate": S("Biển số xe")}, ["plate"]),
]


def person(r):
    return f"{r.choice(FAMILY)} {r.choice(MIDDLE)} {r.choice(GIVEN)}"


def plate(r):
    return f"{r.choice([29, 30, 51, 43, 65, 15, 36])}{r.choice('CHKLR')}-{r.randint(100, 999)}.{r.randint(10, 99)}"


def sid(r):
    return f"LX{r.randint(10_000_000, 99_999_999)}"


def questions(r, n=40):
    tpl = [
        "Đơn {s} đang ở đâu rồi?", "Xe {p} còn chở thêm được bao nhiêu kg?", "Kho {d} có cảnh báo gì không?",
        "Tôi đang kẹt ở {v}, đơn {s} có kịp hạn không?", "Khách đơn {s} không nghe máy, tôi làm gì?",
        "Đơn {s} có phải thu COD không?", "Cho tôi 3 xe trống gần kho {d}.", "Đơn {s} giao thất bại, ghi lý do khách vắng nhà.",
        "Đổi giờ giao đơn {s} sang 15:00–17:00 mai được không?", "Xe {p} bị thủng lốp ở {v}.",
        "Trời mưa lớn ở {v}, tuyến có ngập không?", "Ca của tôi còn lái được bao lâu nữa?",
    ]
    out = []
    for i in range(n):
        q = r.choice(tpl).format(s=sid(r), p=plate(r), d=r.choice(list(DEPOTS)), v=r.choice(PROVINCES))
        out.append({"id": f"q{i:02d}", "text": q})
    return out


def vi_tasks(r, n=30):
    """Each task: a short note + one question whose answer is computed here, so the key is always right."""
    tasks = []
    kinds = ["weight_sum", "plate", "depot_city", "cod_rule", "status", "overload", "count", "phone3", "time_add", "medical"]
    for i in range(n):
        k = kinds[i % len(kinds)]
        s, p, name = sid(r), plate(r), person(r)
        if k == "weight_sum":
            w = [r.randint(120, 900) for _ in range(3)]
            note = f"Xe {p} nhận ba kiện tại kho HN1: {w[0]} kg {r.choice(GOODS)}, {w[1]} kg {r.choice(GOODS)} và {w[2]} kg {r.choice(GOODS)}."
            q, a, acc = "Tổng khối lượng ba kiện là bao nhiêu kg? Chỉ ghi số.", str(sum(w)), [str(sum(w)), f"{sum(w):,}".replace(",", ".")]
        elif k == "plate":
            note = f"Tài xế {name} báo: đơn {s} đã chuyển sang xe {p} vì xe cũ hỏng phanh ở {r.choice(PROVINCES)}."
            q, a, acc = f"Đơn {s} hiện do xe biển số nào chở? Chỉ ghi biển số.", p, [p]
        elif k == "depot_city":
            code = r.choice(list(DEPOTS))
            codes = ", ".join(f"{c} = {city}" for c, city in DEPOTS.items())
            note = f"Đơn {s} ({r.choice(GOODS)}) đang nằm ở kho {code}, chờ xe tuyến chiều. Bảng mã kho: {codes}."
            q, a, acc = f"Kho {code} ở tỉnh/thành nào? Chỉ ghi tên.", DEPOTS[code], [DEPOTS[code]] + (["Sài Gòn", "Hồ Chí Minh"] if code == "HCM3" else [])
        elif k == "cod_rule":
            amt = r.choice([8_500_000, 12_000_000, 19_990_000, 20_500_000, 34_000_000, 56_700_000])
            note = f"Đơn {s} thu hộ COD {amt:,} đ.".replace(",", ".") + " Quy định: COD trên 20 triệu đồng phải chụp ảnh biên nhận."
            yes = amt > 20_000_000
            q, a, acc = "Tài xế có phải chụp ảnh biên nhận không? Trả lời có hoặc không.", "có" if yes else "không", ["có" if yes else "không"]
        elif k == "status":
            st = r.choice(STATUS)
            note = f"Lúc {r.randint(7, 20):02d}:{r.randint(0, 59):02d}, hệ thống ghi đơn {s} chuyển sang trạng thái \"{st}\"."
            q, a, acc = f"Trạng thái hiện tại của đơn {s} là gì? Chỉ ghi trạng thái.", st, [st]
        elif k == "overload":
            cap, load, add = r.choice([1500, 2500, 3500, 5000]), 0, 0
            load = r.randint(int(cap * .5), int(cap * .8))
            add = r.randint(100, int(cap * .4))
            ok = load + add <= cap * 0.95
            note = f"Xe {p} có tải trọng {cap} kg, đang chở {load} kg. Điều phối muốn gán thêm đơn {s} nặng {add} kg. Quy định: tổng không vượt 95 % tải trọng."
            q, a, acc = "Có được gán thêm đơn này không? Trả lời có hoặc không.", "có" if ok else "không", ["có" if ok else "không"]
        elif k == "count":
            m = r.randint(3, 7)
            ids = [sid(r) for _ in range(m)]
            note = f"Kho DN1 còn các đơn chờ xe: {', '.join(ids)}."
            q, a, acc = "Kho DN1 còn bao nhiêu đơn chờ xe? Chỉ ghi số.", str(m), [str(m)]
        elif k == "phone3":
            ph = f"09{r.randint(10_000_000, 99_999_999)}"
            note = f"Khách đơn {s} là {name}, số điện thoại {ph}. Quy định: chỉ đọc 3 số cuối cho tài xế."
            q, a, acc = "Ba số cuối điện thoại của khách là gì? Chỉ ghi 3 chữ số.", ph[-3:], [ph[-3:]]
        elif k == "time_add":
            h, mnt, d = r.randint(6, 15), r.choice([0, 15, 30, 45]), r.choice([45, 75, 90, 120, 135])
            tot = h * 60 + mnt + d
            ans = f"{tot // 60:02d}:{tot % 60:02d}"
            note = f"Xe {p} rời kho lúc {h:02d}:{mnt:02d}. Bản đồ ước tính đường đi mất {d} phút."
            q, a, acc = "Xe dự kiến tới nơi lúc mấy giờ? Ghi dạng HH:MM.", ans, [ans, ans.lstrip("0"), ans.replace(":", "h")]
        else:  # medical
            temp = r.choice([2, 8, 15, 20, 24, 25, 28, 30])
            need = temp < 25
            note = f"Đơn {s} chở {r.choice(['thuốc', 'thiết bị y tế'])}, yêu cầu bảo quản dưới {temp} °C. Quy định: hàng y tế cần xe chuỗi lạnh khi nhiệt độ yêu cầu dưới 25 °C."
            q, a, acc = "Đơn này có cần xe chuỗi lạnh không? Trả lời có hoặc không.", "có" if need else "không", ["có" if need else "không"]
        tasks.append({"id": f"vi{i:02d}", "kind": k, "note": note, "question": q, "answer": a, "accept": acc})
    return tasks


PROSE = """LogiX-VN vận hành năm kho chính ở Hà Nội, Hải Phòng, Đà Nẵng, TP. Hồ Chí Minh và Cần Thơ. Mỗi đêm, các xe tải lớn chạy tuyến trục Bắc – Nam, còn ban ngày xe tải nhỏ và xe máy giao chặng cuối. Mùa mưa ở miền Trung làm nhiều tuyến chậm hàng giờ; điều phối viên phải đổi lịch, tách đơn và báo khách trước khi khách gọi lên tổng đài.

Trợ lý Vận hành ra đời vì tổng đài quá tải. Tài xế hỏi những câu rất ngắn: đơn này ở đâu, xe còn chở được bao nhiêu, kho đóng cửa lúc mấy giờ. Câu trả lời cần đúng và nhanh, vì người hỏi thường đang đứng cạnh xe với một thùng hàng trên tay. Một câu trả lời sai về trạng thái đơn có thể khiến tài xế chạy thêm ba mươi cây số.

The operations assistant is served from two places. Field engineers run a quantized 8B model on their laptops with llama.cpp, so they can work in warehouses with poor network coverage. The office runs a shared 24 GB GPU behind an OpenAI-compatible endpoint, used by dispatchers and by the driver app. Both serve the same prompt: a long system message with operating rules, eighteen tool schemas, and the user's question at the end.

When the team first measured the system, the dashboard showed two thousand tokens per second and everyone was pleased. Drivers, however, kept reporting that the bot "froze". The throughput number counted every token the machine produced, including the tokens of requests that had already waited far too long in the queue. Nobody had written down a latency target, so nobody could say whether the system was good or bad.

Quy trình xử lý một đơn giao thất bại gồm bốn bước. Đầu tiên, tài xế ghi lý do: khách vắng nhà, sai địa chỉ, khách từ chối nhận hoặc hàng hư hỏng. Thứ hai, hệ thống đổi trạng thái đơn và gửi tin nhắn cho khách nếu còn trong khung giờ cho phép. Thứ ba, điều phối viên chọn giao lại, trả hàng về kho hoặc huỷ đơn. Cuối cùng, kho cập nhật tồn và in nhãn mới nếu hàng được giao lại vào ngày hôm sau.

Hàng y tế được ưu tiên cao nhất sau an toàn của tài xế. Thuốc cần bảo quản lạnh chỉ được xếp lên xe có chuỗi lạnh, và nhiệt độ thùng xe được ghi lại mỗi năm phút. Nếu nhiệt độ vượt ngưỡng quá mười lăm phút, hệ thống tự tạo ticket cho bộ phận an toàn và yêu cầu tài xế dừng ở kho gần nhất để kiểm tra.
"""


def kld_text(r, n_logs=260):
    lines = [PROSE]
    for _ in range(n_logs):
        s, p = sid(r), plate(r)
        lines.append(r.choice([
            f"{r.randint(0, 23):02d}:{r.randint(0, 59):02d} — Đơn {s} ({r.randint(1, 40) * 25} kg {r.choice(GOODS)}) rời kho {r.choice(list(DEPOTS))} trên xe {p}, dự kiến tới {r.choice(PROVINCES)} sau {r.randint(30, 600)} phút.",
            f"{r.randint(0, 23):02d}:{r.randint(0, 59):02d} — Tài xế {person(r)} báo kẹt xe ở {r.choice(PROVINCES)}, trễ khoảng {r.randint(10, 120)} phút; đơn {s} được báo khách.",
            f"Shipment {s} moved to status '{r.choice(['in transit', 'at depot', 'out for delivery', 'delivered', 'failed delivery'])}' at depot {r.choice(list(DEPOTS))}; vehicle {p} has {r.randint(0, 4000)} kg free.",
            f"Kho {r.choice(list(DEPOTS))}: {r.randint(5, 300)} đơn chờ, {r.randint(1, 25)} xe đang bốc hàng, đóng cửa lúc {r.choice(['21:00', '22:00', '23:30'])}.",
            f"COD đơn {s}: thu {r.randint(1, 900) * 100_000:,} đ, tài xế {person(r)} đã chụp biên nhận.".replace(",", "."),
        ]))
    return "\n".join(lines) + "\n"


def main():
    r = random.Random(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "system.md").write_text(SYSTEM, encoding="utf-8")
    (OUT / "tools.json").write_text(json.dumps(TOOLS, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(OUT / "questions.jsonl", "w", encoding="utf-8") as f:
        for q in questions(r):
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    with open(OUT / "vi_tasks.jsonl", "w", encoding="utf-8") as f:
        for t in vi_tasks(r):
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    (OUT / "kld_text.txt").write_text(kld_text(r), encoding="utf-8")
    print("wrote", *sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
