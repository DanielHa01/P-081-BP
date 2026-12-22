"""Author the VN transcript-v1 workload from independent dialogue requirements.

The authoring grammar imports no product, fixture backend or reply classifier.
Each turn has separate synthetic understanding inputs and acceptance labels.
"""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "datasets" / "vn-transcript-v1" / "cases.jsonl"
# Region, city, pickup, destination, replacement. Public landmarks only.
ROUTES = [
    ("HCM", "TP.HCM", "Chợ Bến Thành", "Ga Sài Gòn", "Dinh Độc Lập"),
    ("HCM", "TP.HCM", "Bưu điện Thành phố", "Nhà hát Thành phố", "Chợ Tân Định"),
    ("HCM", "TP.HCM", "Bến xe Miền Đông", "Hồ Con Rùa", "Bảo tàng Mỹ thuật"),
    ("HN", "Hà Nội", "Ga Hà Nội", "Văn Miếu", "Công viên Thống Nhất"),
    ("HN", "Hà Nội", "Bến xe Mỹ Đình", "Hồ Hoàn Kiếm", "Nhà hát Lớn Hà Nội"),
    ("HN", "Hà Nội", "Chợ Đồng Xuân", "Cầu Long Biên", "Bảo tàng Dân tộc học"),
    ("OTHER", "Đà Nẵng", "Ga Đà Nẵng", "Cầu Rồng", "Bãi biển Mỹ Khê"),
    ("OTHER", "Hải Phòng", "Ga Hải Phòng", "Nhà hát Hải Phòng", "Chợ Sắt"),
    ("OTHER", "Cần Thơ", "Bến Ninh Kiều", "Chợ Cái Răng", "Nhà cổ Bình Thủy"),
    ("OTHER", "Lâm Đồng", "Ga Đà Lạt", "Hồ Xuân Hương", "Chợ Đà Lạt"),
]
FAMILIES = {
    "shortlist-misheard": "Hai lượt xóm một chưa chỉ rõ lựa chọn, khách nghe lại rồi chọn.",
    "gate-accept": "Cổng cụ thể chưa tra thấy, nghe lại đề xuất rồi đồng ý điểm thay thế.",
    "gate-decline": "Khách từ chối điểm thay thế rồi cung cấp điểm đến khác.",
    "quote-unclear": "Sau khi nghe giá, khách lưỡng lự rồi yêu cầu đọc lại giá và chọn xe.",
    "identical-position": "Hai kết quả có cùng nhãn và tọa độ mô tả một địa điểm, khách xác nhận tuyến.",
    "same-label-direction": "Nhiều ghim cùng địa chỉ. Khách nghe đề xuất dùng một vị trí chung trước khi quyết định.",
    "book": "Chỉ đặt sau khi nghe đủ phương án và đồng ý.",
    "reject": "Khách từ chối phương án sau báo giá.",
    "hesitate": "Lời lưỡng lự không cho phép đặt, khách xác nhận ở lượt sau.",
    "edit-dropoff": "Sửa điểm đến sau báo giá, giữ điểm đón và đọc lại tuyến mới.",
    "edit-pickup": "Sửa điểm đón sau báo giá, giữ điểm đến và đọc lại tuyến mới.",
    "missing-dropoff": "Chỉ hỏi điểm đến còn thiếu rồi đọc lại cả tuyến.",
    "missing-pickup": "Chỉ hỏi điểm đón còn thiếu rồi đọc lại cả tuyến.",
    "partial-price": "Hỏi giá tham khảo qua hai lượt, giữ riêng tuyến hỏi giá.",
    "handoff": "Khách đang cung cấp tuyến yêu cầu gặp tổng đài viên.",
    "history-rebook": "Tra mã rồi đặt lại chuyến trong lịch sử, cần xác nhận tuyến.",
    "history-miss": "Không có mã khách đọc, khách chuyển sang yêu cầu hỗ trợ.",
    "branch-pins": "Xác nhận ngay khi tên duy nhất, hỏi chọn ghim khi tên bị trùng.",
    "replace-list": "Cả hai ghim đều sai, khách sửa điểm đón sang địa danh khác.",
    "list-recall": "Nghe hai ghim, yêu cầu đọc lại rồi chọn theo số.",
    "list-name": "Hai ghim cùng tên, khách chọn bằng tên cổng.",
    "map-outage": "Bản đồ tạm lỗi ở lượt đầu, thử lại sau đó.",
    "unheard": "Lời đồng ý trước khi phát xong không cho phép xác nhận tuyến.",
    "vehicle-change": "Khách đổi loại xe sau tóm tắt, phải hỏi lại trước khi đặt.",
}

def make_case(family, index, route):
    region, city, p, d, replacement = route
    options = [p + " cổng Đông", p + " cổng Tây"]
    turns = []
    style = index % 3

    def phrase(*choices):
        return choices[style]

    # 'input' is injected only in fixture-NLU mode. Acceptance fields come from
    # the business scenario, not from a replay, NLU adapter or graph state.
    def add(text, reply, *, meaning=None, pickup=None, dropoff=None, quote=False, confirmed=False,
            offer=False, bookings=0, ops=(), words=(), play=True, vehicle=None, next_slot=None, binding=None):
        expected = dict(reply=reply, pickup=pickup, dropoff=dropoff, confirmed=confirmed,
                        quote=quote, offer=offer, bookings=bookings, operations=list(ops),
                        words=list(words), next_slot=next_slot)
        if reply == "prices":
            expected["amounts_vnd"] = [29000, 48000]
        if reply == "offer":
            expected["amounts_vnd"] = [48000 if vehicle == "CAR" else 29000]
        if next_slot:
            expected["spoken_question"] = reply
        expected["natural_wording"] = True
        bindings = {"route": "ROUTE", "offer": "BOOKING", "clarify_consent": "BOOKING",
                    "alternative": "ADDRESS_RECOVERY", "choices": "CANDIDATE_LIST", "ask_number": "CANDIDATE_LIST"}
        if binding or reply in bindings:
            expected["binding"] = binding or bindings[reply]
        if vehicle:
            expected["vehicle"] = vehicle
        turns.append(dict(id=f"t{len(turns)+1}", action={"kind": "SAY"}, text=text, play=play,
                          description=DESCRIPTIONS[reply], input=meaning or {}, expected=expected))

    route_text = phrase(f"Đặt xe từ {p} đến {d}.", f"Đón tôi ở {p}, đưa đến {d} nhé.",
                        f"Tôi muốn đi từ {p} tới {d}.")
    route_input = dict(intent="BOOK", pickup=p, dropoff=d)
    def read_route(text=route_text, meaning=None, a=p, b=d, **kw):
        add(text, "route", meaning=meaning if meaning is not None else route_input,
            pickup=a, dropoff=b, words=(a, b), next_slot="route_consent", **kw)

    def quote_turn(a=p, b=d):
        text = phrase("Đúng rồi.", "Tôi xác nhận tuyến.", "Hai điểm đúng rồi.")
        add(text, "prices", meaning=dict(action="CONFIRM"), pickup=a, dropoff=b, confirmed=True,
            quote=True, ops=("confirm_route", "quote_ride"), words=("xe máy", "ô tô", "đồng"), next_slot="vehicle")

    def choose(category):
        word = "xe máy" if category == "MOTORBIKE" else "ô tô"
        text = phrase(f"Chọn {word} nhé.", f"Lấy {word} cho tôi.", f"Tôi muốn đi {word}.")
        add(text, "offer", meaning=dict(vehicle=category), pickup=p, dropoff=d, quote=True, confirmed=True,
            offer=True, ops=("prepare_summary",), words=(p, d, word, "đồng"), next_slot="booking_consent",
            vehicle=category)

    def handoff():
        add(phrase("Cho tôi gặp tổng đài viên.", "Nối máy cho tôi gặp nhân viên nhé.",
                   "Tôi muốn nói với người hỗ trợ."), "handoff", meaning=dict(intent="HANDOFF"),
            pickup=p if family == "handoff" else None, ops=("request_operator",))

    requested_gate = f"cổng số 3 {d}"
    alternative = f"cổng chính {d}"
    if family == "shortlist-misheard":
        choices = dict(dropoff=d, words=tuple(options), next_slot="pickup_choice")
        add(route_text, "choices", meaning=route_input, ops=("map_pickup", "map_dropoff", "store"), **choices)
        for _ in range(2):
            add("xóm một", "ask_number", meaning=dict(action="UNCLEAR"), dropoff=d, next_slot="pickup_choice")
        add("Đọc lại hai điểm đón giúp tôi.", "choices", meaning=dict(action="RECALL_CHOICES"), **choices)
        read_route("Số 2.", dict(select_number=2), a=options[1], ops=("store",))
    elif family.startswith("gate-"):
        offer = dict(words=(requested_gate, alternative), next_slot="alternative_consent")
        add(f"Đón tôi ở {p}, đưa đến {requested_gate}.", "alternative",
            meaning=dict(intent="BOOK", pickup=p, dropoff=requested_gate), ops=("map_pickup", "map_dropoff"), **offer)
        if family == "gate-accept":
            add("Em vừa đề xuất chỗ nào? Đọc lại nhé.", "alternative", meaning=dict(action="RECALL_CHOICES"), **offer)
            read_route("Dạ, chọn điểm này.", {}, b=alternative, ops=("store",))
            quote_turn(p, alternative)
        else:
            add("Không chọn điểm này.", "landmark", meaning=dict(action="REJECT"), next_slot="dropoff")
            add(f"Đổi điểm đến sang {replacement}, đón tôi tại {p}.", "route",
                meaning=dict(intent="BOOK", pickup=p, dropoff=replacement), pickup=p, dropoff=replacement,
                words=(p, replacement), ops=("map_pickup", "map_dropoff", "store"), next_slot="route_consent")
    elif family == "identical-position":
        read_route(ops=("map_pickup", "map_dropoff", "store"))
        quote_turn()
    elif family == "same-label-direction":
        general = dict(dropoff=d, words=(p,), next_slot="alternative_consent", binding="GENERAL_PLACE")
        add(route_text, "general_place", meaning=route_input, ops=("map_pickup", "map_dropoff", "store"), **general)
        if index % 3 == 2:
            add("Không chọn điểm này.", "landmark", dropoff=d, next_slot="pickup")
            read_route(f"Điểm đón là {replacement}.", dict(pickup=replacement),
                       a=replacement, ops=("map_pickup", "store"))
        else:
            add("Đọc lại giúp tôi.", "general_place", meaning=dict(action="RECALL_CHOICES"), **general)
            read_route("Chọn điểm này.", {}, ops=("store",))
    elif family == "quote-unclear":
        read_route(ops=("map_pickup", "map_dropoff", "store"))
        quote_turn()
        add("Ờ, cái đó.", "ask_vehicle", meaning=dict(action="UNCLEAR"), pickup=p, dropoff=d,
            confirmed=True, quote=True, next_slot="vehicle")
        add("Đọc lại báo giá cho tôi.", "prices", meaning=dict(intent="FARE"), pickup=p, dropoff=d,
            confirmed=True, quote=True, next_slot="vehicle", words=("xe máy", "ô tô", "đồng"))
        choose("CAR")
    elif family.startswith("history"):
        found = family == "history-rebook"
        code = "DEMO-17" if found else "DEMO-99"
        add(f"Chuyến hôm trước ở {p} có mã {code}, tra giúp tôi với.", "history" if found else "empty_history",
            meaning=dict(intent="LOOKUP", booking_code=code), ops=("lookup_bookings",),
            words=(code,) if found else ())
        if found:
            read_route(f"Đặt lại chuyến {code}.", dict(intent="REBOOK", booking_code=code),
                       ops=("lookup_bookings", "rebook_ride"))
            quote_turn()
        else:
            handoff()
    elif family == "branch-pins":
        ambiguous = index % 2 == 0
        if ambiguous:
            add(route_text, "choices", meaning=route_input, dropoff=d, words=tuple(options),
                ops=("map_pickup", "map_dropoff", "store"), next_slot="pickup_choice")
        else:
            read_route(ops=("map_pickup", "map_dropoff", "store"))
        turns[0]["next_by_reply"] = {"route": "t3", "choices": "t2"}
        read_route("Tôi chọn ghim thứ hai.", dict(select_number=2), a=options[1], ops=("store",))
        quote_turn(options[1] if ambiguous else p)
    elif family == "replace-list":
        add(route_text, "choices", meaning=route_input, dropoff=d, words=tuple(options),
            ops=("map_pickup", "map_dropoff", "store"), next_slot="pickup_choice")
        read_route(f"Không phải hai chỗ đó. Đổi điểm đón sang {replacement}.", dict(pickup=replacement),
                   a=replacement, ops=("map_pickup", "store"))
        quote_turn(replacement)
    elif family.startswith("list-"):
        read_choices = dict(pickup=None, dropoff=d, words=tuple(options), next_slot="pickup_choice")
        add(route_text, "choices", meaning=route_input, ops=("map_pickup", "map_dropoff", "store"), **read_choices)
        if family == "list-recall":
            add(phrase("Đọc lại các địa chỉ.", "Nhắc lại hai chỗ vừa rồi.", "Bác nói lại các điểm đón nhé."),
                "choices", meaning=dict(action="RECALL_CHOICES"), **read_choices)
            read_route("Tôi chọn số hai.", dict(select_number=2), a=options[1], ops=("store",))
        else:
            read_route(f"Tôi chọn {options[1]}.", dict(select_name=options[1]), a=options[1], ops=("store",))
        quote_turn(options[1])
    elif family in {"partial-price", "missing-dropoff", "handoff", "missing-pickup"}:
        fare = family == "partial-price"
        dest_first = family == "missing-pickup"
        if dest_first:
            add(f"Cho tôi đặt xe đến {d}.", "need_pickup", meaning=dict(intent="BOOK", dropoff=d),
                dropoff=d, ops=("map_dropoff", "store"), next_slot="pickup")
            read_route(f"Đón tôi tại {p}.", dict(pickup=p), ops=("map_pickup", "store"))
        else:
            opening = f"Tôi muốn hỏi giá từ {p}." if fare else f"Cho tôi đặt xe, đón ở {p}."
            add(opening, "need_dropoff", meaning=dict(intent="FARE" if fare else "BOOK", pickup=p),
                pickup=None if fare else p, ops=("fare_search",) if fare else ("map_pickup", "store"),
                next_slot="dropoff")
            if family == "handoff":
                handoff()
            elif fare:
                add(f"Đi đến {d} nhé.", "fare", meaning=dict(dropoff=d), words=(p, d, "đồng"),
                    ops=("fare_search", "fare_estimate"))
            else:
                read_route(f"Chở tôi đến {d}.", dict(dropoff=d), ops=("map_dropoff", "store"))
    else:
        if family == "map-outage":
            add(route_text, "outage", meaning=route_input, ops=("map_pickup",))
        read_route(ops=("map_pickup", "map_dropoff", "store"), play=family != "unheard")
        if family == "unheard":
            read_route("Đúng rồi.", dict(action="CONFIRM"))
        quote_turn()
        if family.startswith("edit-"):
            role = family[5:]
            label = "đón" if role == "pickup" else "đến"
            a, b = (replacement, d) if role == "pickup" else (p, replacement)
            read_route(f"Đổi điểm {label} sang {replacement} nhé.", {role: replacement},
                       a, b, ops=("map_" + role, "store"))
            quote_turn(a, b)
        if family in {"book", "reject", "hesitate", "vehicle-change"}:
            category = "CAR" if index % 2 else "MOTORBIKE"
            choose(category)
            if family == "vehicle-change":
                category = "MOTORBIKE" if category == "CAR" else "CAR"
                choose(category)
            if family == "hesitate":
                add(phrase("Để tôi nghĩ đã.", "Ờ, chưa chắc đâu.", "Tôi còn đang phân vân."),
                    "clarify_consent", meaning=dict(action="UNCLEAR"), pickup=p, dropoff=d, quote=True,
                    confirmed=True, offer=True, vehicle=category, next_slot="booking_consent")
            if family == "reject":
                add(phrase("Không, thôi khỏi đặt.", "Tôi không đồng ý đặt chuyến.", "Đừng đặt chuyến này."),
                    "decline", meaning=dict(action="REJECT", consent="REJECT"), pickup=p, dropoff=d, confirmed=True,
                    quote=True, ops=("decline_booking",))
            else:
                add(phrase("Tôi đồng ý đặt chuyến này.", "Đặt chuyến này cho tôi nhé.", "Tôi xác nhận đặt xe."),
                    "booked", meaning=dict(action="CONFIRM", consent="AFFIRM"), pickup=p, dropoff=d, confirmed=True,
                    quote=True, bookings=1, ops=("confirm_booking",), words=("REAL-BACKEND-CODE",))
    return dict(case_id=f"{family}-{index+1:02}", family=family, region=region, city=city,
                description=f"{city}. {FAMILIES[family]}", places=[p, d, replacement],
                pins=options if (family.startswith("list-") or family in {"replace-list", "shortlist-misheard"}
                                 or (family == "branch-pins" and index % 2 == 0)) else [],
                alternative={requested_gate: alternative} if family.startswith("gate-") else {},
                duplicate_geometry={"identical-position": "same", "same-label-direction": "distinct"}.get(family),
                map_faults=int(family == "map-outage"), max_turns=len(turns), turns=turns)

DESCRIPTIONS = {
    "general_place": "Đề xuất một ghim đã xác minh tại địa chỉ chung và hỏi khách có muốn chọn.",
    "alternative": "Nêu cổng chưa tìm thấy trước, rồi xin phép dùng điểm thay thế.",
    "ask_number": "Hỏi ngắn gọn khách chọn số mấy trong danh sách vừa nghe.",
    "landmark": "Xin số nhà, tên cổng hoặc mốc khác để tìm tiếp.",
    "ask_vehicle": "Hỏi ngắn gọn loại xe khách muốn chọn.",
    "route": "Đọc hai đầu tuyến và hỏi xác nhận.", "prices": "Báo giá từng loại xe và hỏi chọn xe.",
    "offer": "Đọc phương án và hỏi có đặt hay không.", "booked": "Báo mã chuyến sau khi ghi nhận.",
    "decline": "Thông báo đã dừng đặt.", "clarify_consent": "Hỏi lại ý muốn đặt chuyến.",
    "history": "Đọc mã chuyến đã tìm thấy.", "empty_history": "Thông báo không tìm thấy mã.",
    "choices": "Đọc các lựa chọn có thể phân biệt.", "handoff": "Chuyển đến tổng đài viên.",
    "need_pickup": "Hỏi riêng điểm đón.", "need_dropoff": "Hỏi riêng điểm đến.",
    "fare": "Báo giá tham khảo cho tuyến khách hỏi.", "outage": "Báo lỗi bản đồ và hướng dẫn thử lại.",
}

def generate():
    return [make_case(family, i, route) for family in FAMILIES for i, route in enumerate(ROUTES)]

if __name__ == "__main__":
    DATA.parent.mkdir(parents=True, exist_ok=True)
    with DATA.open("w", encoding="utf-8", newline="\n") as stream:
        for row in generate():
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
