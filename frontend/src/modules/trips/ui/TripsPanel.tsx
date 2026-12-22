import type { TripSummary } from "../model/trips.types";

const demoTrip: TripSummary = {
  tripId: "DEMO-001",
  pickupLabel: "Điểm đón mẫu A",
  destinationLabel: "Điểm đến mẫu B",
  status: "pending",
};

export function TripsPanel({ demo }: { demo: boolean }) {
  return (
    <section className="panel stack" aria-labelledby="trips-title">
      <div>
        <p className="eyebrow">Tra cứu</p>
        <h2 id="trips-title">Thông tin chuyến</h2>
        <p className="muted">Chỉ hiển thị chuyến thuộc quyền truy cập của tài khoản.</p>
      </div>
      {demo ? (
        <>
          <p className="notice"><strong>Dữ liệu mẫu.</strong> Đây không phải chuyến xe đã đặt.</p>
          <dl className="detail-list">
            <div><dt>Mã mẫu</dt><dd>{demoTrip.tripId}</dd></div>
            <div><dt>Điểm đón mẫu</dt><dd>{demoTrip.pickupLabel}</dd></div>
            <div><dt>Điểm đến mẫu</dt><dd>{demoTrip.destinationLabel}</dd></div>
            <div><dt>Trạng thái minh họa</dt><dd>Chờ xác nhận</dd></div>
          </dl>
        </>
      ) : (
        <p className="notice">Chưa kết nối API tra cứu chuyến. Không có dữ liệu thực để hiển thị.</p>
      )}
    </section>
  );
}
