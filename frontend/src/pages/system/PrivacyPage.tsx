import { Link } from 'react-router-dom';
import './privacy-page.css';

// Each statement must match a running mechanism; evidence for every row is listed in privacy/README.md.
const COLLECTED = [
  ['Email (hoặc số điện thoại nếu bật)', 'Gửi mã đăng nhập và xác minh tài khoản.', 'Lưu cùng tài khoản.'],
  ['Tên hiển thị và ảnh đại diện', 'Hiển thị hồ sơ khi bạn đăng nhập.', 'Tên và liên kết ảnh được lưu cùng tài khoản. Ảnh bạn chọn lưu trên Cloudinary.'],
  ['Giọng nói qua micro', 'Chuyển thành chữ để trợ lý hiểu yêu cầu.', 'Không lưu bản ghi âm.'],
  ['Lời bạn nói và lời trợ lý đáp', 'Hiểu yêu cầu trong lượt nói hiện tại.', 'Không lưu nội dung. Hệ thống chỉ ghi lại đã có một lượt nói, kèm mã băm một chiều của câu để đối chiếu khi có sự cố.'],
  ['Điểm đón, điểm đến, giá, loại xe', 'Báo giá, đọc lại để bạn xác nhận, tạo chuyến.', 'Lưu trong chuyến và lịch sử chuyến của bạn.'],
  ['Vị trí thiết bị (chỉ khi bạn cho phép)', 'Gợi ý điểm đón gần bạn.', 'Chỉ dùng vị trí mới trong 2 phút. Gợi ý địa chỉ bị xóa trong vòng khoảng 15 phút.'],
  ['Kết quả tìm địa chỉ', 'Đưa ra các lựa chọn để bạn chọn.', 'Hết hiệu lực sau 5 phút, tự động xóa trong vòng khoảng 15 phút.'],
] as const;

const PROCESSORS = [
  ['Google Cloud Speech-to-Text', 'Âm thanh lượt nói', 'Singapore (asia-southeast1)'],
  ['Google Cloud Text-to-Speech', 'Câu trả lời của trợ lý', 'Endpoint toàn cầu của Google'],
  ['DeepSeek (mô hình AI hiểu yêu cầu)', 'Lời bạn nói đã chuyển thành chữ và các địa điểm cần chọn. Số điện thoại, email, số CCCD/CMND và số thẻ được che trước khi gửi.', 'Trung Quốc'],
  ['VietMap', 'Chuỗi địa chỉ cần tìm và tọa độ để tính tuyến', 'Việt Nam'],
  ['Nhà cung cấp email (SMTP)', 'Email nhận mã đăng nhập', 'Theo nhà cung cấp'],
  ['Cloudinary', 'Ảnh đại diện sau khi bạn bấm Lưu thay đổi. Ảnh được thu nhỏ và bỏ siêu dữ liệu gốc trên thiết bị.', 'Theo cấu hình tài khoản Cloudinary'],
] as const;

export function PrivacyPage() {
  return <main className="privacy-page" id="main-content">
    <header className="privacy-header">
      <span className="eyebrow">GSM-08 · CHÍNH SÁCH DỮ LIỆU</span>
      <h1>Dữ liệu của bạn được dùng thế nào</h1>
      <p>GSM-08 hỗ trợ đặt chuyến bằng giọng nói và nhập địa chỉ trực tiếp. Trang này giải thích cách ứng dụng xử lý dữ liệu của bạn.</p>
      <p className="privacy-updated">Cập nhật ngày 04/12/2026</p>
    </header>

    <section aria-labelledby="privacy-summary">
      <h2 id="privacy-summary">Tóm tắt</h2>
      <ul className="privacy-points">
        <li><strong>Không lưu giọng nói.</strong> Âm thanh chỉ được xử lý trong lúc bạn nói, nội dung câu nói cũng không được lưu lại.</li>
        <li><strong>Che thông tin định danh trước khi gửi AI.</strong> Số điện thoại, email, số CCCD/CMND và số thẻ được thay bằng ký hiệu trước khi lời nói tới mô hình AI.</li>
        <li><strong>AI không tự đặt xe.</strong> Chuyến chỉ được tạo sau khi trợ lý đọc lại tuyến, giá, loại xe và bạn nói đồng ý với đúng thông tin đó.</li>
        <li><strong>Luôn có người thật.</strong> Bạn có thể yêu cầu gặp tổng đài viên bất cứ lúc nào trong cuộc gọi.</li>
      </ul>
    </section>

    <section aria-labelledby="privacy-collected">
      <h2 id="privacy-collected">Dữ liệu thu thập, mục đích và thời gian lưu</h2>
      <div className="privacy-table-wrap">
        <table className="privacy-table">
          <thead><tr><th scope="col">Dữ liệu</th><th scope="col">Dùng để</th><th scope="col">Lưu bao lâu</th></tr></thead>
          <tbody>{COLLECTED.map(([data, purpose, retention]) => <tr key={data}><th scope="row">{data}</th><td>{purpose}</td><td>{retention}</td></tr>)}</tbody>
        </table>
      </div>
    </section>

    <section aria-labelledby="privacy-processors">
      <h2 id="privacy-processors">Bên xử lý dữ liệu</h2>
      <p>Để trợ lý nghe, hiểu và tìm đường, một phần dữ liệu được gửi tới các dịch vụ sau:</p>
      <div className="privacy-table-wrap">
        <table className="privacy-table">
          <thead><tr><th scope="col">Dịch vụ</th><th scope="col">Nhận gì</th><th scope="col">Nơi xử lý</th></tr></thead>
          <tbody>{PROCESSORS.map(([service, receives, region]) => <tr key={service}><th scope="row">{service}</th><td>{receives}</td><td>{region}</td></tr>)}</tbody>
        </table>
      </div>
      <p className="privacy-note">Địa chỉ đón và đến là thông tin cần để đặt xe nên không được che. Nếu bạn nói tên người trong câu, tên đó cũng có thể đi kèm lời nói gửi tới mô hình AI.</p>
    </section>

    <section aria-labelledby="privacy-booking">
      <h2 id="privacy-booking">Đặt chuyến và dữ liệu thanh toán</h2>
      <ul className="privacy-points">
        <li>GSM-08 ghi nhận yêu cầu đặt chuyến và lưu thông tin xe từ dữ liệu đội xe của hệ thống. Hiện ứng dụng chưa kết nối với hãng vận tải và không thu thập thông tin thanh toán.</li>
        <li>Chưa có nút tự xóa tài khoản hay lịch sử chuyến. Bạn có thể gửi yêu cầu xóa cho nhóm phát triển GSM-08 (đội The MinionsZ, chương trình AI20K).</li>
      </ul>
    </section>

    <footer className="privacy-footer"><Link className="button button-primary" to="/">Về GSM-08</Link></footer>
  </main>;
}
