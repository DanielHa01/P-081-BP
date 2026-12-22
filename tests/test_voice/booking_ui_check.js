// Chạy bằng Playwright browser_run_code trên HTTP fixture offline của test_booking_http.
async (page) => {
  const config = await (await page.request.get(new URL('/api/config', page.url()).href)).json();
  const seeded = config.booking_address_source === 'seed';
  const request = seeded ? 'Từ chợ Bến Thành đến bưu điện trung tâm Sài Gòn bằng xe bảy chỗ' : 'Từ ga A đến hồ B, xe bảy chỗ';
  const locations = seeded ? ['Chợ Bến Thành', 'Bưu điện trung tâm', 'Danh mục seed'] : ['ga A', 'hồ B'];
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  let hold = false, release, calls = 0;
  let gate;
  await page.route('**/api/booking/tts', async route => {
    calls++;
    if (hold) await gate;
    await route.fulfill({status:502,contentType:'application/json',body:JSON.stringify({error:'TTS simulated failure'})});
  });
  const ready = () => page.locator('#booking-start:not([disabled])').waitFor();
  const say = async text => {
    await page.locator('#sentence').fill(text);
    await page.locator('#run-text').click();
    await ready();
  };
  await page.locator('#booking-start').click();
  await ready();
  await page.locator('#tab-text').click();
  await say(request);
  const firstTrace=await page.locator('#booking-trace-list article').first().innerText();
  if(!firstTrace.includes('LLM + validator')||!firstTrace.includes('updates'))throw Error('Missing structured understanding trace');
  if(!firstTrace.includes(seeded?'bưu điện trung tâm':'hồ B'))throw Error('Missing extracted destination in trace');
  const draft = (await page.locator('#booking-slots').innerText()).toLowerCase();
  if (!draft.includes(seeded?'bưu điện trung tâm':'hồ b')) throw Error('Current destination is not shown');
  if (await page.locator('#booking-result').innerText()) throw Error('Success shown before save');
  await say('Dạ, đúng rồi ạ');
  await say('Vâng, chính xác ạ');
  hold = true;
  gate = new Promise(resolve => { release = resolve; });
  await page.locator('#sentence').fill('Dạ tôi đồng ý nhé');
  await page.locator('#run-text').click();
  await page.locator('#booking-result h3').waitFor();
  const result = await page.locator('#booking-result').innerText();
  for (const text of ['REQ-', ...locations, '7 chỗ', 'RECEIVED', 'Thời gian tạo']) {
    if (!result.includes(text)) throw Error('Missing booking field: '+text);
  }
  if (!(await page.locator('#booking-start').isDisabled())) throw Error('TTS not pending during result assertion');
  release(); hold = false;
  await ready();
  if ((await page.locator('#booking-result').innerText()) !== result) throw Error('TTS failure erased booking');
  if (!(await page.locator('#status').innerText()).includes('Lỗi audio')) throw Error('Missing audio error');
  const savedTrace=await page.locator('#booking-trace-list article').first().innerText();
  if(!savedTrace.includes('Lưu booking — Xong')||!savedTrace.includes('TTS → audio — Lỗi'))throw Error('Booking/TTS trace states incorrect');
  await page.setViewportSize({width:375,height:812});
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw Error('Mobile overflow');
  await page.locator('#booking-start').click();
  await ready();
  await say(request.replace('bảy chỗ', 'bốn chỗ'));
  await say('Đúng');
  await say('Đúng');
  await say('Không đặt nữa');
  if (await page.locator('#booking-result').innerText()) throw Error('Rejection displayed booking');
  if (!(await page.locator('#booking-question').innerText()).includes('Chưa tạo')) throw Error('Missing rejection response');
  if (errors.length) throw Error(errors.join('; '));
  if(await page.locator('#booking-trace-list article').count()>5)throw Error('Trace history exceeded bound');
  await page.route('**/api/booking/text',async route=>{
    const payload=route.request().postDataJSON();
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({session_id:payload.session_id,reply_id:'quota-test',phase:'collect',transcript:payload.text,text:'Provider giới hạn tốc độ',slots:{},booking:null,error:'NLU: http_429',trace:[{stage:'understanding',status:'error',code:'http_429',latency_ms:1},{stage:'workflow',status:'error',phase:'collect',waiting_for:'pickup',latency_ms:2}]})});
  });
  await say('<img src=x onerror=alert(1)>');
  const quotaTrace=await page.locator('#booking-trace-list article').first().innerText();
  if(!quotaTrace.includes('LLM + validator → cập nhật slot — Lỗi')||!quotaTrace.includes('http_429'))throw Error('Quota failure is not visible in trace');
  if(await page.locator('#booking-trace-list img').count())throw Error('Trace interpreted user text as HTML');
  await page.unroute('**/api/booking/text');
  await page.unroute('**/api/booking/tts');
  return {booking_before_tts:true,booking_survives_tts_error:true,rejection_has_no_booking:true,trace_updates_and_errors:true,quota_trace:true,trace_text_safe:true,trace_history_bounded:true,mobile_overflow:false,tts_calls:calls,page_errors:errors};
}
