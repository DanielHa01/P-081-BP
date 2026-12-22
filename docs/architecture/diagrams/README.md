# Sơ đồ kiến trúc GSM-08

[Xem tổng quan](../../assets/readme/system-architecture.webp) · [Xem chi tiết](../../assets/readme/system-architecture-detailed.webp) · [Luồng media, hội thoại và consent](../effective-production-architecture.md)

Hai hình tổng quan và chi tiết mô tả cùng một kiến trúc. Nguồn đang công bố là [SVG tổng quan](../../assets/readme/system-architecture.svg) và [SVG chi tiết](../../assets/readme/system-architecture-detailed.svg). Các SVG bên dưới lưu thiết kế theo mốc, dùng để truy vết hoặc bảo trì. Xem trạng thái hiệu lực trong hồ sơ runtime trước khi dùng nhãn lịch sử cho tài liệu trình bày.

| Sơ đồ | Ảnh PNG | Nguồn SVG |
| --- | --- | --- |
| Hệ thống | [PNG](../../assets/architecture/01-system-overview.png) | [SVG](svg/01-system-overview.svg) |
| Đường thoại thời gian thực | [PNG](../../assets/architecture/02-native-control-audio.png) | [SVG](svg/02-native-control-audio.svg) |
| AI Agent và đặt xe | [PNG](../../assets/architecture/03-langgraph-providers-guardrails.png) | [SVG](svg/03-langgraph-providers-guardrails.svg) |
| Triển khai production | [PNG](../../assets/architecture/05-deploy-observability.png) | [SVG](svg/05-deploy-observability.svg) |

Sơ đồ [quyền sở hữu phiên, phục hồi và chuyển tổng đài](../../assets/architecture/04-ownership-recovery-handoff.png) thuộc [tham chiếu kỹ thuật](../technical-reference.md). Ba sơ đồ ERD nằm trong [tài liệu cơ sở dữ liệu](../../database/DATABASE.md). Các sơ đồ Gate 2 được [lưu theo lịch sử](../../history/gate2/README.md).

## Dựng lại ảnh

Sửa nội dung và bố cục trong [build_diagrams.py](build_diagrams.py). Trình tạo sơ đồ dùng [dia.py](dia.py), còn [render.py](render.py) dùng Chrome hoặc Edge headless để xuất PNG 2×. Có thể đặt `CHROME` khi browser nằm ngoài đường dẫn mặc định.

```bash
python docs/architecture/diagrams/build_diagrams.py
python docs/architecture/diagrams/render.py
```

Khi triển khai thay đổi, kiểm nguồn SVG và ảnh PNG cùng nhau. [Hồ sơ production](../../project/production-runtime.md) là nguồn cho nhãn provider, topology và trạng thái telemetry.
