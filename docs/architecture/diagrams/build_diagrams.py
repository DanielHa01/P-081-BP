"""Deterministic diagram specs -> svg/*.svg.  Usage: python build_diagrams.py [name-prefix]
Edit specs here, never the SVG."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dia import Diagram, PAL, INK, est

HERE = Path(__file__).resolve().parent
BUILDERS = {}


def diagram(fn):
    BUILDERS[fn.__name__] = fn
    return fn


def panel(d, y, cols, h=120):
    d.front.append(f'<rect x="30" y="{y}" width="{d.w-60}" height="{h}" rx="14" fill="{INK}"/>')
    cw = (d.w - 60) / len(cols)
    for i, (t, ls) in enumerate(cols):
        x = 30 + i * cw + 24
        d.front.append(f'<text x="{x}" y="{y+30}" font-size="14.5" font-weight="700" fill="#9ee6d4">{t}</text>')
        for j, s in enumerate(ls):
            d.front.append(f'<text x="{x}" y="{y+54+j*20}" font-size="12.2" fill="#e6edf5">{s}</text>')






@diagram
def d04_ownership_recovery_handoff():
    d = Diagram("04-ownership-recovery-handoff", 1800, 1005, "Sở hữu phiên thoại · khôi phục · chuyển tổng đài viên",
                "Mỗi cuộc gọi có tối đa một owner transport; thu hồi owner luôn tăng audio_epoch")
    d.lane(30, 90, 1740, 290, "1 · Owner transport của cuộc gọi (call_voice_owners, khóa chính call_id)", "teal")
    d.node("s0", 60, 150, 230, "Chưa có owner", ["call ACTIVE", "chưa join LiveKit"], "slate", h=95)
    d.node("s1", 340, 150, 300, "join · PENDING → SENDING", ["owner generation+1 · audio_epoch+1", "SENDING commit trước khi gọi SFU"], "teal", h=95)
    d.node("s2", 690, 150, 290, "READY · LIVEKIT", ["lease 45 s · browser heartbeat 10 s", "worker mất grant > 0,5 s thì tự dừng"], "amber", dashed=True, h=95)
    d.node("s3", 1030, 150, 320, "Thu hồi owner", ["active=false · CLOSED · epoch+1", "phòng vào voice_room_cleanup"], "red", h=95)
    d.node("ws", 1400, 150, 350, "Owner WS (opt-in)", ["chỉ khi GSM_LIVEKIT_ENABLED, call LIVE,", "người gọi là khách, vé không phải relay", "cờ tắt thì không có hàng owner nào"], "blue", h=95)
    d.node("un", 340, 275, 300, "Kết quả dispatch không rõ", ["503 VOICE_DISPATCH_UNCERTAIN", "không gửi lại · join request_id mới"], "red")
    d.path([(290, 197), (340, 197)], "teal", "join")
    d.path([(640, 197), (690, 197)], "teal", "ready")
    d.path([(980, 197), (1030, 197)], "red")
    d.text(700, 270, "Lease hết hạn · release · call không ACTIVE", 11.5, "#d24c46")
    d.text(700, 288, "Handoff đổi trạng thái · join mới (compare-and-swap)", 11.5, "#d24c46")
    d.vlink("s1", "un", 490, "red", "không rõ")
    d.path([(640, 330), (1190, 330), (1190, 245)], "red", "thu hồi, uncertain=true", lx=915, ly=330)
    d.lane(30, 400, 1740, 290, "2 · Dọn phòng SFU (reconciler trong tiến trình API, không nằm trong giao dịch)", "amber")
    d.node("q0", 60, 450, 240, "Xếp hàng", ["voice_room_cleanup", "cùng giao dịch với thu hồi"], "navy", h=95)
    d.node("q1", 360, 450, 230, "Claim 60 s", ["gọi SFU xóa phòng", "lease sweep 0,5 s, 64 cuộc/lượt"], "amber", h=95)
    d.node("q2", 650, 450, 250, "Đã xóa (không uncertain)", ["thành công: dòng bị gỡ khỏi bảng", "absence_verified"], "teal", h=95)
    d.node("q3", 360, 588, 420, "Thất bại hoặc phòng uncertain", ["FAILED: lùi 60 s × 2ⁿ, tối đa 900 s", "uncertain: giữ phòng, last_outcome REMOVED, kiểm lại", "cùng ngân sách 8 lần tự động"], "red", h=95)
    d.node("q4", 960, 450, 300, "Quarantine", ["sau 8 lần tự động (MAX_CLEANUP_ATTEMPTS)", "chi tiết nén sau 30 ngày"], "red", h=95)
    d.node("q5", 1310, 450, 440, "Kiểm tay", ["python -m src.gsm.livekit_sessions", "recheck · metrics · resolve (resolve → RESOLVED)"], "purple", h=95, mono=False)
    d.path([(300, 497), (360, 497)], "amber")
    d.path([(590, 497), (650, 497)], "teal")
    d.vlink("q1", "q3", 420, "red", "lỗi / uncertain")
    d.path([(540, 588), (540, 545)], "amber", "đến hạn")
    d.path([(780, 636), (1110, 636), (1110, 545)], "red", "chạm 8 lần", lx=940, ly=636)
    d.path([(1260, 497), (1310, 497)], "purple")
    d.lane(30, 710, 1740, 175, "3 · Chuyển tổng đài viên và quay lại AI (src/gsm/tickets.py, operator_workspace.py)", "purple")
    d.node("h0", 60, 760, 230, "ACTIVE · AI", ["owner LiveKit hoặc WS", "khách nói với trợ lý"], "blue", h=95)
    d.node("h1", 340, 760, 300, "request_operator", ["handoff_requests = WAITING", "call → WAITING_HUMAN · revoke() trước"], "purple", h=95)
    d.node("h2", 690, 760, 300, "Nhân viên nhận ca", ["CLAIMED bởi OPERATOR hoạt động", "lời mời thoại ACCEPTED đúng khách"], "purple", h=95)
    d.node("h3", 1040, 760, 350, "HUMAN_ACTIVE · relay", ["vé WS mang invitation_id", "require_ws: owner LiveKit active=false", "HUMAN_AUDIO qua WebSocket, không qua SFU"], "purple", h=95)
    d.node("h4", 1440, 760, 310, "Quay lại AI", ["join mới + bản trình bày mới", "rồi mới được đồng ý đặt"], "blue", h=95)
    for a, b in [(290, 340), (640, 690), (990, 1040), (1390, 1440)]:
        d.path([(a, 807), (b, 807)], "purple")
    panel(d, 905, [("Nguồn mã", ["src/gsm/livekit_sessions.py · livekit_api.py", "src/gsm/migrations/019, 020, 021"]),
                   ("Phạm vi chứng minh", ["Đã đọc mã và SQL; không chạy phòng thật trong lần này.", "Xem ledger trong hồ sơ production."])], 80)
    return d


CAT = json.loads((HERE.parents[1] / "database" / "tools" / "catalog.json").read_text(encoding="utf-8"))
COLX = [30, 480, 930, 1380]


def entity_lines(t):
    """PK/FK lines come straight from the PostgreSQL catalog (docs/database/tools/catalog.json)."""
    v = CAT["tables"][t]
    pk = v["pk"]["columns"]
    fk = {f["columns"][0]: f for f in v["fks"]}
    out = []
    for c in pk:
        out.append(f"PK {c}" + (f" → {fk[c]['ref']}" if c in fk else ""))
    for f in v["fks"]:
        c = f["columns"][0]
        if c not in pk:
            out.append(f"FK {c} → {f['ref']}" + (" (+)" if len(f["columns"]) > 1 else ""))
    out.append(f"{len(v['columns'])} cột · {len(v['checks'])} check · {len(v['indexes'])} index/unique")
    return out


def erd(name, title, subtitle, rows, edges, color, notes=None):
    """rows: list of {column_index: table}. Edges are parent -> child; labels only on vertical edges (same-row gaps are too narrow)."""
    d = Diagram(name, 1800, 100, title, subtitle)
    y = 100
    for row in rows:
        hs = {ci: 30 + 17 * len(entity_lines(t)) + 14 for ci, t in row.items()}
        for ci, t in row.items():
            d.node(t, COLX[ci], y, 390, t, entity_lines(t), color.get(t, "teal"), h=hs[ci])
        y += max(hs.values()) + 70
    d.h = y + (140 if notes else 20)
    for a, b, col, label, kw in edges:
        a_, b_ = d.nodes[a], d.nodes[b]
        if a_[0] == b_[0]:  # same column: vertical
            x = a_[0] + 195
            ya = a_[1] + (a_[3] if a_[1] < b_[1] else 0)
            yb = b_[1] + (0 if a_[1] < b_[1] else b_[3])
            d.path([(x, ya), (x, yb)], col, label, **kw)
        elif abs(a_[1] - b_[1]) < 60:  # same row: horizontal, no label
            ya = min(a_[1] + 50, a_[1] + a_[3] - 20)
            xa, xb = (a_[0] + a_[2], b_[0]) if a_[0] < b_[0] else (a_[0], b_[0] + b_[2])
            d.path([(xa, ya), (xb, ya)], col, "", **kw)
        else:
            d.edge(a, "b" if a_[1] < b_[1] else "t", b, "l" if a_[0] < b_[0] else "r", col, label, **kw)
    if notes:
        panel(d, y - 10, notes, 110)
    return d


@diagram
def d07a_erd_booking():
    rows = [{0: "users", 1: "call_sessions", 2: "conversation_messages", 3: "call_events"},
            {1: "quotes", 2: "service_types", 3: "pricing_policies"},
            {0: "idempotency_records", 1: "quote_options", 2: "agent_tool_calls"},
            {1: "confirmation_requests", 2: "bookings", 3: "fleet_vehicles"}]
    # parent -> child, exactly as the foreign keys in SQL point (child column references parent)
    edges = [("users", "call_sessions", "teal", "", {}), ("call_sessions", "conversation_messages", "teal", "", {}),
             ("conversation_messages", "call_events", "teal", "", {}), ("call_sessions", "quotes", "teal", "call_session_id", {}),
             ("quotes", "quote_options", "teal", "quote_id", {}), ("quote_options", "confirmation_requests", "teal", "selected_option_id", {}),
             ("confirmation_requests", "bookings", "teal", "", {}), ("fleet_vehicles", "bookings", "amber", "", {}),
             ("users", "idempotency_records", "slate", "actor_id", {}), ("service_types", "pricing_policies", "slate", "", {})]
    return erd("07a-erd-booking-core", "ERD · lõi báo giá, đồng ý và booking",
               "Nhìn gọn từ SQL migration 001–021 (23 bảng). Mọi FK nằm trong hộp (cột → bảng đích) · mũi tên đi từ bảng cha tới bảng con, chỉ vẽ trục chính · (+) là FK ghép nhiều cột",
               rows, edges, {"users": "navy", "call_sessions": "navy", "bookings": "teal", "fleet_vehicles": "amber", "idempotency_records": "slate", "service_types": "slate", "pricing_policies": "slate", "agent_tool_calls": "slate"},
               [("Bảo đảm trong schema", ["booking → confirmation_request → quote_option → quote cùng một khách và cuộc gọi (FK ghép).", "Mỗi cuộc gọi một booking PENDING_DISPATCH/CONFIRMED: unique một phần active_booking_per_call."]),
                ("Nguồn", ["docs/database/GSM08_MVP_ERD.dbml (đầy đủ 245 cột)", "docs/database/tools/catalog.json từ PostgreSQL thật"])])


@diagram
def d07b_erd_identity_handoff():
    rows = [{0: "users", 1: "call_sessions", 2: "call_events"},
            {0: "web_sessions", 1: "handoff_requests", 2: "operator_verbal_consents"},
            {0: "phone_otp_challenges", 1: "operator_handoff_notes", 2: "confirmation_requests"}]
    edges = [("users", "call_sessions", "teal", "", {}), ("users", "web_sessions", "slate", "user_id", {}),
             ("call_sessions", "handoff_requests", "purple", "call_session_id", {}), ("handoff_requests", "operator_handoff_notes", "purple", "handoff_id", {}),
             ("handoff_requests", "operator_verbal_consents", "purple", "", {}), ("call_events", "operator_verbal_consents", "purple", "event_id", {}),
             ("confirmation_requests", "operator_verbal_consents", "purple", "BOOKING", {})]
    return erd("07b-erd-identity-handoff", "ERD · danh tính, chuyển tổng đài viên và consent bằng lời",
               "SQL migration 004, 006, 007, 010–012, 014, 015 · mũi tên cha → con · phone_otp_challenges không có FK (chỉ lưu hash)", rows, edges,
               {"users": "navy", "web_sessions": "slate", "phone_otp_challenges": "slate", "call_sessions": "navy", "call_events": "navy", "confirmation_requests": "navy"},
               [("Consent bằng lời", ["operator_verbal_consents gắn một call_events, một ca handoff, tổng đài viên, khách.", "purpose ROUTE hoặc BOOKING; BOOKING gắn confirmation_request_id (unique)."]),
                ("Phạm vi", ["Chỉ mô tả schema. Quyền và luồng nằm ở tickets.py, operator_workspace.py.", "Hộp navy là bảng thuộc lõi, xem 07a."])])


@diagram
def d07c_erd_voice_transport():
    rows = [{0: "users", 1: "call_sessions", 2: "voice_session_ids"},
            {1: "call_voice_owners", 2: "voice_room_cleanup", 3: "voice_cleanup_counters"}]
    edges = [("users", "call_sessions", "teal", "", {}), ("call_sessions", "voice_session_ids", "amber", "", {}),
             ("call_sessions", "call_voice_owners", "amber", "call_id (PK = FK)", {}),
             ("call_voice_owners", "voice_room_cleanup", "red", "", {"dashed": True})]
    return erd("07c-erd-voice-transport", "ERD · sở hữu transport thoại và dọn phòng (019–021)",
               "SQL migration 019–021 · chỉ thêm bảng/cột · mũi tên cha → con · nét đứt: call_voice_owners.room_name ⇢ voice_room_cleanup.room_name là liên kết logic, không có FK", rows, edges,
               {"users": "navy", "call_sessions": "navy", "call_voice_owners": "amber", "voice_session_ids": "amber", "voice_room_cleanup": "red", "voice_cleanup_counters": "red"},
               [("Ràng buộc đáng chú ý", ["call_voice_owners: transport WS|LIVEKIT, transport=LIVEKIT khi và chỉ khi có room_name.", "dispatch_state: PENDING, SENDING, READY, UNKNOWN, CLOSED."]),
                ("Ledger migration", ["Production đã áp dụng 019–021, đối chiếu trên PostgreSQL.", "Bảng gsm_migrations do bộ chạy migration quản lý."])])


def card(d, key, x, y, width, title, detail, color="blue", height=72):
    accent, tint = PAL[color]
    d.nodes[key] = (x, y, width, height)
    d.mid.append(
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="13" '
        f'fill="{tint}" stroke="{accent}" stroke-width="1.5"/>'
    )
    d.text(x + width / 2, y + 30, title, 18, INK, "middle", 700)
    d.text(x + width / 2, y + 53, detail, 15, INK, "middle")
    for text, size in ((title, 18), (detail, 15)):
        if est(text, size) > width - 18:
            d.warnings.append(f"{d.name}:{key} text too wide: {text}")


def note(d, y, string, color="slate"):
    d.text(d.w / 2, y, string, 16, PAL[color][0], "middle", 600)


@diagram
def d01_system_overview():
    d = Diagram("01-system-overview", 1040, 480, "Kiến trúc hệ thống",
                "Khách và tổng đài viên dùng chung dịch vụ điều phối chuyến")
    card(d, "customer", 44, 115, 220, "Ứng dụng khách", "Nói hoặc nhập chuyến", "navy")
    card(d, "sfu", 322, 115, 200, "LiveKit SFU", "WebRTC hai chiều", "teal")
    card(d, "worker", 580, 115, 200, "Voice Worker", "Nhận dạng · tổng hợp", "teal")
    card(d, "agent", 838, 115, 158, "AI Agent", "LangGraph", "blue")
    card(d, "operator", 44, 275, 220, "Ứng dụng tổng đài", "Nhận ca · hỗ trợ khách", "purple")
    card(d, "backend", 375, 275, 385, "Backend & dịch vụ đặt xe", "Địa chỉ · báo giá · chuyến · relay", "blue")
    card(d, "external", 823, 275, 173, "Nhà cung cấp", "VietMap · AI", "amber")
    card(d, "data", 375, 388, 385, "Dữ liệu", "PostgreSQL · Redis", "slate")
    for left, right in (("customer", "sfu"), ("sfu", "worker"), ("worker", "agent")):
        d.edge(left, "r", right, "l", "teal" if right != "agent" else "blue", both=True, width=2.2)
    d.path([(917, 187), (917, 248), (685, 248), (685, 275)], "blue", both=True, width=2.2)
    d.path([(154, 187), (154, 248), (451, 248), (451, 275)], "blue", both=True, width=2.2)
    d.edge("operator", "r", "backend", "l", "purple", both=True, width=2.2)
    d.edge("backend", "r", "external", "l", "amber", both=True, width=2.2)
    d.edge("backend", "b", "data", "t", both=True, width=2.2)
    return d


@diagram
def d02_native_planes():
    d = Diagram("02-native-control-audio", 1040, 448, "Đường thoại thời gian thực",
                "Âm thanh đi qua LiveKit; Voice Worker chốt lượt và phát phản hồi")
    card(d, "mic", 42, 116, 194, "Micro", "Xử lý đầu vào", "navy")
    card(d, "rtc", 292, 116, 178, "WebRTC", "LiveKit SFU", "teal")
    card(d, "vad", 526, 116, 200, "Chốt lượt nói", "Silero VAD", "teal")
    card(d, "stt", 782, 116, 216, "Nhận dạng", "ChunkFormer · CPU", "teal")
    card(d, "agent", 782, 274, 216, "AI Agent", "Ngữ cảnh · công cụ", "blue")
    card(d, "tts", 526, 274, 200, "Tổng hợp", "VieNeu-TTS · CPU", "teal")
    card(d, "out", 292, 274, 178, "WebRTC", "LiveKit SFU", "teal")
    card(d, "speaker", 42, 274, 194, "Loa", "Phát từng đoạn", "navy")
    for a, b in (("mic", "rtc"), ("rtc", "vad"), ("vad", "stt")):
        d.edge(a, "r", b, "l", "teal", width=2.2)
    d.edge("stt", "b", "agent", "t", "blue", width=2.2)
    for a, b in (("agent", "tts"), ("tts", "out"), ("out", "speaker")):
        d.edge(a, "l", b, "r", "teal", width=2.2)
    d.path([(626,188), (626,230), (381,230), (381,274)], "purple", width=2)
    d.text(502, 221, "Barge-in · ngắt phát", 15, PAL["purple"][0], "middle", 700)
    note(d, 405, "Âm thanh vào liên tục · nhận dạng khi chốt lượt · tổng hợp và phát theo đoạn", "teal")
    return d


@diagram
def d03_graph_providers_guardrails():
    d = Diagram("03-langgraph-providers-guardrails", 1040, 474, "AI Agent và luồng đặt xe",
                "LangGraph giữ ngữ cảnh và chuyển yêu cầu tới dịch vụ phù hợp")
    card(d, "intent", 396, 106, 248, "Hiểu yêu cầu", "Ý định và ngữ cảnh", "blue")
    card(d, "trip", 54, 221, 226, "Tra cứu chuyến", "Theo quyền của khách", "slate")
    card(d, "addr", 396, 221, 248, "Xác minh địa chỉ", "Hỏi lại khi chưa rõ", "blue")
    card(d, "human", 760, 221, 226, "Chuyển tổng đài", "Tiếp tục ca hỗ trợ", "purple")
    card(d, "quote", 102, 361, 232, "Tuyến và báo giá", "Chọn xe phù hợp", "blue")
    card(d, "consent", 404, 361, 232, "Đồng ý đặt xe", "Biên nhận · lời đồng ý", "amber")
    card(d, "book", 706, 361, 232, "Tạo chuyến", "Kiểm giá · chống trùng", "teal")
    for key, x in (("trip",167), ("addr",520), ("human",873)):
        d.path([(520,178),(520,199),(x,199),(x,221)] if x != 520 else [(520,178),(520,221)],
               "purple" if key == "human" else "blue", width=2.2)
    d.path([(520,293),(520,319),(218,319),(218,361)], "blue", width=2.2)
    d.edge("quote", "r", "consent", "l", "blue", width=2.2)
    d.edge("consent", "r", "book", "l", "teal", width=2.2)
    return d


@diagram
def d05_deploy_observability():
    d = Diagram("05-deploy-observability", 1040, 491, "Triển khai production",
                "Ứng dụng, media và xử lý giọng nói chạy trên Google Cloud")
    d.lane(220, 95, 610, 365, "Google Cloud · VM Singapore", "teal")
    card(d, "web", 32, 148, 156, "Trình duyệt", "Khách · hỗ trợ", "navy")
    card(d, "edge", 249, 148, 195, "HTTPS ingress", "Nginx · Caddy", "navy")
    card(d, "api", 557, 148, 240, "API & Agent", "FastAPI · LangGraph", "blue")
    card(d, "sfu", 249, 258, 195, "LiveKit SFU", "WebRTC media", "teal")
    card(d, "worker", 557, 258, 240, "Voice Worker", "STT · TTS cục bộ", "teal")
    card(d, "data", 249, 369, 195, "Lưu trữ", "PostgreSQL · Redis", "slate")
    card(d, "otel", 557, 369, 240, "OpenTelemetry", "Sự kiện tại VM", "slate")
    card(d, "ext", 866, 148, 142, "Tích hợp", "Bản đồ · AI", "amber")
    card(d, "cloud", 866, 369, 142, "Giám sát", "Xuất qua relay", "amber")
    d.edge("web","r","edge","l","navy",both=True,width=2.2)
    d.edge("edge","r","api","l","blue",both=True,width=2.2)
    d.edge("api","r","ext","l","amber",both=True,width=2.2)
    d.path([(110,220),(110,294),(249,294)],"teal",both=True,width=2.2)
    d.edge("sfu","r","worker","l","teal",both=True,width=2.2)
    d.edge("worker","t","api","b","blue",both=True,width=2.2)
    d.path([(557,199),(506,199),(506,405),(444,405)],"slate",width=2)
    d.path([(755,220),(755,240),(815,240),(815,405),(797,405)],"slate",width=2)
    d.edge("worker","b","otel","t","slate",width=2)
    d.edge("otel","r","cloud","l","amber",dashed=True,width=2)
    return d


def main():
    want = sys.argv[1:]
    (HERE / "svg").mkdir(exist_ok=True)
    bad = 0
    for name, fn in BUILDERS.items():
        d = fn()
        if want and not any(d.name.startswith(w) for w in want):
            continue
        (HERE / "svg" / f"{d.name}.svg").write_text(d.svg(), encoding="utf-8", newline="\n")
        for w in d.warnings:
            print("WARN", w)
            bad += 1
        print("wrote", d.name)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
