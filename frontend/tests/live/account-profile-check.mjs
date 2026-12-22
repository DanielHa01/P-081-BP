import assert from 'node:assert/strict';

// FastAPI, OTP, cookies and PostgreSQL are real in this harness. Only Cloudinary is intercepted.
export async function checkAccountProfile(page, reloadWorkspace, setProfileAvailable) {
  const account = page.locator('.account-menu summary');
  const dialog = page.getByRole('dialog', { name: 'Thông tin cá nhân' });
  async function openDialog() {
    await account.click();
    await page.getByRole('button', { name: 'Thông tin cá nhân' }).click();
  }
  async function open() {
    await openDialog();
    await dialog.getByLabel('Tên hiển thị').waitFor();
  }
  const png = Buffer.from(await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 12;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#148c91';
    ctx.fillRect(0, 0, 12, 12);
    return canvas.toDataURL('image/png').split(',')[1];
  }), 'base64');
  const url = 'https://res.cloudinary.com/gsm-profile-test/image/upload/v123/profiles/avatar.webp';
  let attempts = 0;
  await page.route(url, route => route.fulfill({ contentType: 'image/png', body: png }));
  await page.route('https://api.cloudinary.com/**', async route => {
    attempts++;
    const request = route.request();
    assert.equal(request.url(), 'https://api.cloudinary.com/v1_1/gsm-profile-test/image/upload');
    assert.equal(request.method(), 'POST');
    assert(!request.headers().authorization);
    const data = request.postDataBuffer().toString('latin1');
    assert.match(data, /name="upload_preset"\r\n\r\nprofile-test/);
    assert.match(data, /name="folder"\r\n\r\nprofiles/);
    assert(!data.includes('chosen-image.png'));
    return route.fulfill({ headers: { 'Access-Control-Allow-Origin': '*' },
      status: attempts === 1 ? 503 : 200, json: attempts === 1 ? {} : { secure_url: url } });
  });
  // An older API does not implement this route. The next read still goes to the real API.
  await setProfileAvailable(false);
  await openDialog();
  await dialog.getByText('Phiên bản máy chủ hiện tại chưa hỗ trợ hồ sơ cá nhân.', { exact: true }).waitFor();
  assert.equal(await dialog.getByRole('link').count(), 0);
  await setProfileAvailable(true);
  await dialog.getByRole('button', { name: 'Thử lại' }).click();
  await dialog.getByText('web-customer@example.test', { exact: true }).waitFor();
  await dialog.getByRole('link', { name: '0 chuyến đã đặt' }).waitFor();
  const file = dialog.getByLabel('Ảnh đại diện', { exact: true });
  await file.setInputFiles({ name: 'invalid.txt', mimeType: 'text/plain', buffer: Buffer.from('fixture') });
  await dialog.getByText('Hãy chọn ảnh JPG, PNG hoặc WebP.').waitFor();
  await file.setInputFiles({ name: 'chosen-image.png', mimeType: 'image/png', buffer: png });
  await dialog.getByLabel('Tên hiển thị').fill('Minh An');
  assert.equal(attempts, 0);
  const save = dialog.getByRole('button', { name: 'Lưu thay đổi' });
  await save.click();
  await dialog.getByText('Chưa tải được ảnh lên. Kiểm tra kết nối và thử lại.').waitFor();
  await save.click();
  await dialog.waitFor({ state: 'hidden' });
  assert.equal(attempts, 2);
  await account.locator('img').waitFor();
  await reloadWorkspace('/customer/call', 'restores edited profile');
  assert.equal(await account.locator('img').getAttribute('src'), url);
  await page.getByRole('button', { name: 'Tối', exact: true }).click();
  await open();
  assert.equal(await dialog.getByLabel('Tên hiển thị').inputValue(), 'Minh An');
  await dialog.getByRole('link', { name: '0 chuyến đã đặt' }).click();
  await page.waitForURL('**/customer/trips');
  await dialog.waitFor({ state: 'hidden' });
  await page.getByRole('button', { name: 'Sáng', exact: true }).click();
}
