import type { HandoffTicket } from "../model/handoff.types";

const demoTicket: HandoffTicket = {
  ticketId: "DEMO-HANDOFF-001",
  callId: "DEMO-CALL-001",
  queueId: "DEMO-QUEUE",
  revision: 1,
  state: "waiting",
  ownerOperatorId: null,
  reason: "Khách mẫu cần hỗ trợ xác nhận địa chỉ.",
  summary: "Kịch bản minh họa: đã hỏi điểm đón và điểm đến; chưa có địa chỉ xác minh, báo giá hoặc booking.",
};

export function HandoffPanel({ demo }: { demo: boolean }) {
  return (
    <section className="panel stack" aria-labelledby="handoff-title">
      <div>
        <p className="eyebrow">Tổng đài viên</p>
        <h2 id="handoff-title">Hàng chờ bàn giao</h2>
        <p className="muted">Backend xác nhận quyền tiếp nhận và người đang phụ trách cuộc gọi.</p>
      </div>
      {demo ? (
        <article className="stack">
          <p className="notice"><strong>Hàng chờ mẫu.</strong> Không có khách thật hoặc kết nối âm thanh.</p>
          <dl className="detail-list">
            <div><dt>Mã cuộc gọi mẫu</dt><dd>{demoTicket.callId}</dd></div>
            <div><dt>Lý do chuyển</dt><dd>{demoTicket.reason}</dd></div>
            <div><dt>Ngữ cảnh mẫu</dt><dd>{demoTicket.summary}</dd></div>
          </dl>
        </article>
      ) : (
        <p className="notice">Chưa kết nối API hàng chờ và ngữ cảnh cuộc gọi.</p>
      )}
      <button className="button" type="button" disabled>Nhận bàn giao — chờ tích hợp backend</button>
      <p className="muted">Chỉ báo đã tiếp nhận sau khi backend xác nhận; gửi yêu cầu chưa đồng nghĩa bàn giao thành công.</p>
    </section>
  );
}
