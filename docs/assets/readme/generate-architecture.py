
"""Build the two editable README architecture SVGs. Use --render for WebP and review PNGs."""
from argparse import ArgumentParser
from html import escape
from pathlib import Path
from math import ceil
import os
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
NAVY, INK, PAPER = "#142e48", "#142e48", "#f8fbfa"
TEAL, BLUE, PURPLE, AMBER = "#008475", "#2458dc", "#7830cc", "#ad650a"
SLATE, RED, INDIGO = "#596d84", "#b63b3f", "#4943ad"
FONT = "Segoe UI, Noto Sans, Arial, sans-serif"


class Diagram:
    def __init__(self, width, height, title):
        self.width, self.height, self.title = width, height, title
        self.layers, self.wires, self.cards, self.labels = [], [], [], []
        self.colors = set()

    @staticmethod
    def text(x, y, value, size, color=INK, weight=400, anchor="start"):
        return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                f'font-weight="{weight}" text-anchor="{anchor}">{escape(value)}</text>')

    def section(self, index, title, x, y, w, h, fill="#f4f7f9", border="#d2dee7", accent=NAVY):
        self.layers.extend([
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="{fill}" stroke="{border}" />',
            f'<rect x="{x+17}" y="{y+12}" width="37" height="29" rx="7" fill="{accent}" />',
            self.text(x+35.5, y+33, index, 16, "#ffffff", 750, "middle"),
            self.text(x+67, y+33, title, 22, weight=750),
        ])

    def lane(self, title, x, y, w, h, accent, tint):
        self.layers.extend([
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="13" fill="{tint}" />',
            f'<rect x="{x+13}" y="{y+9}" width="5" height="22" rx="2" fill="{accent}" />',
            self.text(x+27, y+26, title, 16, accent, 750),
        ])

    def card(self, x, y, w, title, desc, color, height=74, title_size=21):
        lines = (desc,) if isinstance(desc, str) else desc
        header = 35 if height > 55 else height
        radius = 11
        label_y = y + header/2 + title_size*.33
        d = [
            f'<rect x="{x}" y="{y}" width="{w}" height="{height}" rx="{radius}" fill="#fff" stroke="{color}" stroke-width="1.2" />',
            f'<path d="M{x} {y+header}V{y+radius}Q{x} {y} {x+radius} {y}H{x+w-radius}Q{x+w} {y} {x+w} {y+radius}V{y+header}Z" fill="{color}"/>',
            self.text(x+w/2, label_y, title, title_size, "#ffffff", 750, "middle"),
        ]
        if header < height:
            body_y = y + header + (height-header)/2 + 5.5 - (len(lines)-1)*10.5
            d.extend(self.text(x+w/2, body_y+i*21, line, 18, INK, 450, "middle")
                     for i,line in enumerate(lines))
        self.cards.extend(d)

    def wire(self, color, *points, both=False, dash=False):
        if len(points) < 2 or any((a[0] != b[0] and a[1] != b[1]) or a == b
                                  for a,b in zip(points, points[1:])):
            raise ValueError(f"Non-orthogonal or empty segment: {points}")
        self.colors.add(color)
        path = "M" + " L".join(f"{x},{y}" for x,y in points)
        marker = f'a{color[1:]}'
        start = f' marker-start="url(#{marker})"' if both else ""
        dash_attr = ' stroke-dasharray="7 5"' if dash else ""
        self.wires.extend([
            f'<path d="{path}" fill="none" stroke="{PAPER}" stroke-width="6.5" stroke-linejoin="round" />',
            f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.6" stroke-linejoin="round" '
            f'{dash_attr}{start} marker-end="url(#{marker})" />',
        ])

    def label(self, x, y, w, value, color=SLATE):
        self.labels.extend([
            f'<rect x="{x-w/2}" y="{y-14}" width="{w}" height="23" rx="4" fill="{PAPER}" />',
            self.text(x, y+2, value, 14, color, 600, "middle"),
        ])

    def legend(self, x, y, w, title, color):
        self.layers.extend([
            f'<rect x="{x}" y="{y}" width="{w}" height="30" rx="8" fill="#fff" stroke="{color}" />',
            f'<path d="M{x+14} {y+15}h31" stroke="{color}" stroke-width="3.5" />',
            self.text(x+56, y+21, title, 16, weight=720),
        ])

    def save(self, target):
        markers = [
            f'<marker id="a{c[1:]}" viewBox="0 0 10 10" refX="9.6" refY="5" markerWidth="8" '
            f'markerHeight="8" markerUnits="userSpaceOnUse" orient="auto-start-reverse">'
            f'<path d="M0 0L10 5L0 10Z" fill="{c}"/></marker>' for c in sorted(self.colors)
        ]
        out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
            f'width="{self.width}" height="{self.height}" font-family="{FONT}" role="img" aria-labelledby="title">',
            f'<title id="title">{escape(self.title)}</title>',
            '<defs>' + ''.join(markers) + '</defs>',
            f'<rect width="100%" height="100%" fill="{PAPER}"/>',
            self.text(self.width/2, 53, self.title, 36, weight=780, anchor="middle"),
        ]
        target.write_text("\n".join(out+self.layers+self.wires+self.cards+self.labels+["</svg>", ""]),
                          encoding="utf-8", newline="\n")


def overview():
    d = Diagram(1500, 863, "Kiến trúc hệ thống Bé Xanh · GSM-08")
    d.legend(350, 68, 220, "Luồng đặt xe", TEAL)
    d.legend(584, 68, 215, "Luồng thoại AI", BLUE)
    d.legend(813, 68, 337, "Luồng thoại tổng đài viên", PURPLE)
    d.section("01", "Tầng ứng dụng", 39, 109, 1422, 129)
    d.section("02", "Tầng xử lý nghiệp vụ và thoại", 39, 285, 1422, 340, "#fff")
    d.section("03", "Tầng dữ liệu và tích hợp", 39, 686, 1422, 151)
    d.lane("ĐẶT XE", 57, 328, 327, 276, TEAL, "#e6f4f0")
    d.lane("THOẠI AI", 404, 328, 622, 276, BLUE, "#ebf1fe")
    d.lane("THOẠI TỔNG ĐÀI VIÊN", 1047, 328, 395, 276, PURPLE, "#f2ebfc")

    d.card(69, 154, 413, "Giao diện khách hàng và tổng đài viên", "React", NAVY, 71, 19)
    d.card(550, 154, 278, "Nginx · Caddy", "Ingress và phục vụ web", AMBER, 71)
    d.card(965, 154, 464, "FastAPI", "REST · điều phối phiên thoại", NAVY, 71)
    d.card(81, 387, 277, "Nghiệp vụ đặt xe", ("Địa chỉ · tuyến · báo giá", "Xác nhận · tạo chuyến · tra cứu"), TEAL, 92)
    d.card(429, 387, 225, "LiveKit Server", "SFU · WebRTC", BLUE)
    d.card(716, 387, 285, "Voice Agent Worker", ("Silero · ChunkFormer", "VieNeu-TTS · AgentSession"), BLUE, 92)
    d.card(716, 514, 285, "LangGraph Agent", "Ngữ cảnh · gọi công cụ", BLUE)
    d.card(1073, 387, 342, "Relay WebSocket", ("Khách hàng ↔ tổng đài viên", "Sau khi chấp nhận lời mời"), PURPLE, 92)
    d.card(69, 739, 255, "PostgreSQL", "Phiên · báo giá · chuyến", NAVY, 84)
    d.card(365, 739, 273, "VietMap", "Xác minh địa chỉ · tính tuyến", TEAL, 84)
    d.card(680, 739, 321, "DeepSeek · Jev", ("DeepSeek · hiểu ý định", "Jev · xác minh lời đồng ý"), INDIGO, 84)
    d.card(1031, 739, 187, "Redis", "Quản lý OTP", SLATE, 84)
    d.card(1241, 739, 188, "SMTP", "Gửi email xác thực", AMBER, 84)

    d.wire(SLATE, (482,189),(550,189), both=True)
    d.label(516, 170, 54, "HTTPS")
    d.wire(SLATE, (828,189),(965,189), both=True)
    d.label(896, 170, 86, "REST · WSS")
    d.wire(TEAL, (989,225),(989,248),(446,248),(446,332),(289,332),(289,387))
    d.label(672, 248, 91, "Nghiệp vụ", TEAL)
    d.wire(BLUE, (462,225),(462,269),(540,269),(540,387), both=True)
    d.label(502, 269, 69, "WebRTC", BLUE)
    d.wire(BLUE, (654,424),(716,424), both=True)
    d.wire(BLUE, (853,479),(853,514), both=True)
    d.wire(PURPLE, (1264,225),(1264,387), both=True)
    d.label(1264, 270, 160, "Âm thanh hai chiều", PURPLE)
    d.wire(BLUE, (716,550),(311,550),(311,479))
    d.label(534, 550, 90, "Công cụ", BLUE)
    d.wire(TEAL, (124,479),(124,642),(49,642),(49,781),(69,781), both=True)
    d.wire(TEAL, (210,479),(210,656),(497,656),(497,739), both=True)
    d.wire(INDIGO, (856,588),(856,739), both=True)
    d.wire(SLATE, (1429,192),(1450,192),(1450,648),(1124,648),(1124,739))
    d.wire(SLATE, (1335,648),(1335,739))
    d.label(1230, 648, 92, "OTP email")
    return d


def detailed():
    d = Diagram(1720, 1070, "Kiến trúc chi tiết hệ thống Bé Xanh · GSM-08")
    d.legend(377, 72, 245, "Luồng đặt xe", TEAL)
    d.legend(653, 72, 240, "Luồng thoại AI", BLUE)
    d.legend(924, 72, 382, "Luồng thoại tổng đài viên", PURPLE)
    d.section("01", "Tầng ứng dụng và ingress", 42, 121, 1636, 171, "#fcf8f1", "#ecd6b9", AMBER)
    d.section("02", "Tầng xử lý nghiệp vụ và thoại", 42, 340, 1636, 467)
    d.section("03", "Tầng dữ liệu, tích hợp và giám sát", 42, 870, 1636, 170)
    d.lane("ĐẶT XE VÀ PHIÊN WEB", 58, 384, 386, 398, TEAL, "#e6f4f0")
    d.lane("THOẠI AI", 468, 384, 742, 398, BLUE, "#ebf1fe")
    d.lane("THOẠI TỔNG ĐÀI VIÊN", 1233, 384, 429, 398, PURPLE, "#f2ebfc")

    d.text(1633, 154, "Google Cloud · Compute Engine", 19, SLATE, 650, "end")
    d.card(78,174,263,"Khách hàng","",NAVY,47)
    d.card(78,230,263,"Tổng đài viên","",NAVY,47)
    d.card(438,188,322,"Ứng dụng React",("Micro · bản đồ · đặt xe", "Lịch sử · bàn hỗ trợ"),AMBER,87)
    d.card(873,188,300,"Ingress HTTPS",("Nginx định tuyến TLS", "Caddy phục vụ web"),AMBER,87)
    d.card(1283,188,350,"FastAPI",("REST · phiên LiveKit", "Biên nhận phát · vé relay"),NAVY,87)

    d.card(80,440,340,"Đăng nhập và phiên web","OTP email · quyền khách và nhân viên",TEAL,78)
    d.card(80,552,340,"Địa chỉ và báo giá",("Đối chiếu địa chỉ · tính tuyến", "Cước · chọn phương án xe"),TEAL,83)
    d.card(80,681,340,"Giao dịch đặt xe",("Kiểm báo giá và lời đồng ý", "Phân xe · ghi chuyến · chống trùng"),TEAL,83)
    d.card(493,440,235,"LiveKit Server",("SFU chuyển tiếp âm thanh", "qua WebRTC"),BLUE,87)
    d.card(793,440,388,"Voice Agent Worker",("Silero VAD · Endpointing", "AgentSession · Barge-in"),BLUE,87)
    d.card(493,563,299,"ChunkFormer RNNT Large",("CPU · nhận dạng khi chốt lượt",),BLUE,70,19)
    d.card(863,563,318,"VieNeu-TTS v3 Nano",("ONNX CPU · phát theo đoạn",),BLUE,70,19)
    d.card(525,686,527,"LangGraph Agent trong API",("Ngữ cảnh · công cụ địa chỉ, giá và chuyến", "Xác nhận tuyến · đồng ý đặt xe · chuyển tổng đài"),BLUE,78)
    d.card(1260,440,371,"VoiceHost · relay WebSocket",("Khách hàng ↔ tổng đài viên", "Âm thanh hai chiều qua WSS"),PURPLE,87)
    d.card(1260,573,371,"Ca hỗ trợ",("Nhận ca · khách chấp nhận lời mời", "Kết thúc phiên AI khi chuyển ca"),PURPLE,83)
    d.card(1260,686,371,"Nghiệp vụ của tổng đài",("Xem ngữ cảnh · xác nhận bằng lời", "Đặt hộ trên tài khoản khách"),PURPLE,78)

    d.card(75,934,238,"PostgreSQL",("Người dùng · phiên · chuyến", "Báo giá · biên nhận"),NAVY,85)
    d.card(330,934,150,"Redis",("Quản lý OTP", "Giới hạn gửi"),SLATE,85)
    d.card(497,934,151,"SMTP",("Gửi email", "xác thực"),AMBER,85)
    d.card(665,934,278,"VietMap",("Autocomplete · Place · Reverse", "Địa chỉ, vị trí và lộ trình"),TEAL,85)
    d.card(960,934,350,"DeepSeek Flash · Jev",("DeepSeek · hiểu ý định, khớp địa chỉ", "Jev · xác minh lời đồng ý đặt xe"),INDIGO,85)
    d.card(1327,934,320,"OpenTelemetry",("Điểm đo API và Voice Worker", "Sự kiện vận hành"),SLATE,85)

    d.wire(TEAL,(341,197),(389,197),(389,214),(438,214),both=True)
    d.wire(PURPLE,(341,209),(367,209),(367,226),(438,226),both=True)
    d.wire(PURPLE,(341,253),(389,253),(389,246),(438,246),both=True)
    d.wire(AMBER,(760,222),(873,222),both=True)
    d.label(816,209,54,"HTTPS",AMBER)
    d.wire(PURPLE,(760,250),(873,250),both=True)
    d.wire(SLATE,(1173,222),(1283,222),both=True)
    d.wire(PURPLE,(1173,250),(1283,250),both=True)
    d.label(1227,211,47,"REST")
    d.label(1227,264,42,"WSS",PURPLE)
    d.wire(TEAL,(1310,275),(1310,316),(54,316),(54,426),(185,426),(185,440),both=True)
    d.wire(TEAL,(185,426),(431,426),(431,571),(420,571),both=False)
    d.label(1085,316,146,"REST · nghiệp vụ",TEAL)
    d.wire(BLUE,(573,275),(573,440),both=True)
    d.label(596,367,139,"WebRTC media",BLUE)
    d.wire(BLUE,(968,275),(968,330),(694,330),(694,440),both=True,dash=True)
    d.label(854,330,138,"RTC signaling",BLUE)
    d.wire(BLUE,(1377,275),(1377,359),(1130,359),(1130,440),both=True)
    d.label(1241,359,126,"Điều khiển phiên",BLUE)
    d.wire(PURPLE,(1510,275),(1510,440),both=True)
    d.label(1510,358,125,"Thoại hai chiều",PURPLE)
    d.wire(BLUE,(728,483),(793,483),both=True)
    d.wire(BLUE,(832,527),(832,545),(685,545),(685,563),both=True)
    d.wire(BLUE,(1045,527),(1045,563),both=True)
    d.wire(BLUE,(1181,485),(1196,485),(1196,710),(1052,710),both=True)
    d.label(1124,698,140,"Lượt thoại · phản hồi",BLUE)
    d.wire(BLUE,(525,715),(456,715),(456,591),(420,591),both=True)
    d.label(490,735,71,"Công cụ",BLUE)
    d.wire(TEAL,(247,635),(247,681))
    d.wire(PURPLE,(1445,573),(1445,527))
    d.wire(PURPLE,(1445,656),(1445,686))
    d.wire(PURPLE,(1277,686),(1277,675),(438,675),(438,714),(420,714))
    d.label(1138,675,105,"Booking API",PURPLE)

    d.wire(TEAL,(166,764),(166,811),(48,811),(48,975),(75,975),both=True)
    d.wire(SLATE,(80,487),(66,487),(66,829),(649,829),(649,916),(405,916),(405,934),both=True)
    d.wire(SLATE,(573,916),(573,934))
    d.label(365,829,88,"OTP email")
    d.wire(TEAL,(361,635),(361,659),(430,659),(430,852),(781,852),(781,934),both=True)
    d.label(661,852,167,"Địa chỉ và lộ trình",TEAL)
    d.wire(INDIGO,(945,764),(945,829),(1128,829),(1128,934),both=True)
    d.label(1025,829,143,"Hiểu và xác minh",INDIGO)
    d.wire(SLATE,(1181,516),(1220,516),(1220,840),(1470,840),(1470,934),dash=True)
    d.label(1357,840,97,"Telemetry")
    return d


def render(svg, preview):
    from PIL import Image

    candidates = [os.environ.get("CHROME"), shutil.which("chrome"), shutil.which("google-chrome"),
                  r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                  r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
    chrome = next((p for p in candidates if p and Path(p).is_file()), None)
    if chrome is None:
        raise SystemExit("Set CHROME to Chrome, Chromium or Edge.")
    import xml.etree.ElementTree as ET
    element = ET.parse(svg).getroot()
    width, height = (int(element.attrib[key]) for key in ("width", "height"))
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        html = home / "diagram.html"
        png = home / "diagram.png"
        html.write_text(f'<!doctype html><meta charset="utf-8"><style>body{{margin:0}}img{{display:block}}</style>'
                        f'<img src="{svg.as_uri()}">', encoding="utf-8")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        f"--user-data-dir={home}", "--force-device-scale-factor=1.5",
                        f"--window-size={width},{height}", f"--screenshot={png}", html.as_uri()],
                       check=True, capture_output=True)
        with Image.open(png) as image:
            assert image.size == (ceil(width*1.5), ceil(height*1.5)), image.size
            image.save(svg.with_suffix(".webp"), lossless=True, method=6)
        if preview:
            preview.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(png, preview / f"{svg.stem}.png")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--preview-dir", type=Path)
    options = parser.parse_args()
    for stem, build in (("system-architecture", overview), ("system-architecture-detailed", detailed)):
        svg = HERE / f"{stem}.svg"
        build().save(svg)
        if options.render:
            render(svg, options.preview_dir)
        print(svg.name)


if __name__ == "__main__":
    main()
