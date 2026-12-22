/**
 * Tạo Google Form "Phiếu cảm nhận sau buổi thử GSM-08" từ docs/pilot/feedback.md,
 * kèm một Google Sheet nhận câu trả lời.
 *
 * Cách chạy:
 *   1. Mở https://script.google.com → Dự án mới.
 *   2. Xoá nội dung mẫu, dán toàn bộ file này, bấm Lưu.
 *   3. Chọn hàm createPilotFeedbackForm → Chạy → cấp quyền cho tài khoản Google của nhóm.
 *   4. Mở Nhật ký thực thi (Execution log) để lấy link sửa form, link gửi người tham gia và link Sheet.
 *
 * Mỗi lần chạy tạo một form MỚI. Nếu sửa nội dung, sửa feedback.md trước rồi cập nhật file này
 * để hai bản không lệch nhau.
 */
function createPilotFeedbackForm() {
  var form = FormApp.create('Phiếu cảm nhận sau buổi thử GSM-08');
  form.setDescription(
    'Xin anh/chị chấm thật lòng. Điểm thấp giúp nhóm sửa sản phẩm tốt hơn.\n' +
    'Phiếu chỉ lưu theo mã người tham gia, không ghi họ tên, email hay số điện thoại.'
  );
  form.setCollectEmail(false);
  form.setAllowResponseEdits(false);
  form.setProgressBar(true);
  form.setShowLinkToRespondAgain(false);
  form.setConfirmationMessage(
    'Cảm ơn anh/chị. Phiếu được lưu dưới mã người tham gia, không kèm họ tên.'
  );

  // Mã người tham gia: người điều phối điền trước khi đưa máy, dạng P01, P02, ...
  var idValidation = FormApp.createTextValidation()
    .setHelpText('Nhập mã dạng P01, P02, ... (người điều phối điền giúp).')
    .requireTextMatchesPattern('^P[0-9]{2}$')
    .build();
  form.addTextItem()
    .setTitle('Mã người tham gia')
    .setHelpText('Người điều phối điền, ví dụ P01. Không ghi họ tên.')
    .setRequired(true)
    .setValidation(idValidation);

  // A. Từng việc vừa làm: không bắt buộc, vì có thể người tham gia không làm việc đó.
  form.addPageBreakItem()
    .setTitle('A. Từng việc anh/chị vừa làm')
    .setHelpText('1 = rất khó, 5 = rất dễ. Bỏ trống nếu anh/chị không làm việc đó.');
  [
    '1. Đăng nhập bằng email',
    '2. Đặt xe từ Ga Hà Nội đến Nhà hát Lớn',
    '3. Đổi loại xe giữa chừng',
    '4. Xin gặp nhân viên tổng đài'
  ].forEach(function (title) {
    form.addScaleItem().setTitle(title).setBounds(1, 5)
      .setLabels('Rất khó', 'Rất dễ').setRequired(false);
  });

  // B. Cảm nhận chung.
  form.addPageBreakItem()
    .setTitle('B. Cảm nhận chung')
    .setHelpText('1 = hoàn toàn không đồng ý, 5 = hoàn toàn đồng ý.');
  [
    '5. Trợ lý hiểu đúng điều tôi nói',
    '6. Tôi nghe rõ và hiểu điều trợ lý nói',
    '7. Trợ lý đọc địa chỉ đúng và dễ hiểu',
    '8. Trợ lý trả lời đủ nhanh',
    '9. Tôi yên tâm là trợ lý chỉ đặt xe khi tôi đã đồng ý'
  ].forEach(function (title) {
    form.addScaleItem().setTitle(title).setBounds(1, 5)
      .setLabels('Hoàn toàn không đồng ý', 'Hoàn toàn đồng ý').setRequired(true);
  });

  // C. Mức hài lòng.
  form.addPageBreakItem().setTitle('C. Mức hài lòng');
  form.addMultipleChoiceItem()
    .setTitle('10. Nhìn chung, anh/chị hài lòng thế nào với trợ lý đặt xe này?')
    .setChoiceValues(['1 Rất không hài lòng', '2 Không hài lòng', '3 Bình thường',
                      '4 Hài lòng', '5 Rất hài lòng'])
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('11. So với gọi tổng đài viên người thật hoặc dùng ứng dụng đặt xe, anh/chị muốn dùng cách nào?')
    .setChoiceValues(['Trợ lý giọng nói này', 'Tổng đài viên người thật',
                      'Ứng dụng đặt xe', 'Tùy lúc'])
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('12. Nếu có sẵn, anh/chị có dùng trợ lý này để đặt xe không?')
    .setChoiceValues(['Chắc chắn có', 'Có thể', 'Chưa chắc', 'Có thể không', 'Chắc chắn không'])
    .setRequired(true);

  // D. Góp ý tự do.
  form.addPageBreakItem()
    .setTitle('D. Góp ý')
    .setHelpText('Xin đừng ghi họ tên, số điện thoại hay địa chỉ nhà.');
  [
    '13. Lúc nào anh/chị thấy khó chịu hoặc bối rối nhất?',
    '14. Anh/chị muốn nhóm sửa điều gì đầu tiên?',
    '15. Điều gì anh/chị thấy tốt, nên giữ lại?'
  ].forEach(function (title) {
    form.addParagraphTextItem().setTitle(title).setRequired(false);
  });

  // E. Thông tin chung, không bắt buộc.
  form.addPageBreakItem().setTitle('E. Thông tin chung (không bắt buộc)');
  form.addMultipleChoiceItem()
    .setTitle('Anh/chị đã từng gọi tổng đài để đặt xe chưa?')
    .setChoiceValues(['Thường xuyên', 'Thỉnh thoảng', 'Chưa bao giờ'])
    .setRequired(false);
  form.addMultipleChoiceItem()
    .setTitle('Anh/chị có dùng ứng dụng đặt xe trên điện thoại không?')
    .setChoiceValues(['Thường xuyên', 'Thỉnh thoảng', 'Không'])
    .setRequired(false);

  // Sheet nhận câu trả lời, để tổng hợp vào docs/pilot/results.md.
  var sheet = SpreadsheetApp.create('Phiếu cảm nhận GSM-08 (câu trả lời)');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());

  Logger.log('Link sửa form:        ' + form.getEditUrl());
  Logger.log('Link gửi người tham gia: ' + form.getPublishedUrl());
  Logger.log('Link Sheet câu trả lời: ' + sheet.getUrl());
}
