const { execFileSync } = require('child_process');
const path = require('path');
const { chromium, expect } = require(path.resolve(process.env.GSM_REPO,'frontend/node_modules/@playwright/test'));
const assert = require('assert/strict');
const { randomUUID } = require('crypto');
const mode = process.env.GSM_INTEGRATION_MODE;
const pilot = mode !== 'fixture';
const realProvider = mode === 'pilot-provider';
const manualLabel = 'Nhập bằng tay';
const endpoint = 'http://127.0.0.1:58081/api/v1';
const ui = process.env.GSM_INTEGRATION_UI || 'http://127.0.0.1:5173';
const btn = (p, name) => p.getByRole('button', { name, exact: typeof name === 'string' });
const exec = (args) => execFileSync(process.env.GSM_PY, args, { cwd: process.env.GSM_REPO, encoding: 'utf8' }).trim();
const ctrl = (...args) => exec(['-m', 'scripts.gsm_integration.control', ...args]);
const mark = (s) => console.log('PASS ' + s);
const reliabilityMark = (s) => mark(`${new Date().toISOString()} ${s}`);
const keys = () => ({ 'Idempotency-Key': randomUUID() });
const response = (p, tail, method='POST') => {
  const result = p.waitForResponse(r => r.url().startsWith(endpoint) && new URL(r.url()).pathname.endsWith(tail) && r.request().method() === method);
  void result.catch(() => {});
  return result;
};
const tap = async (p, name, tail, status, control=btn(p,name)) => {
  const [r] = await Promise.all([response(p,tail), control.click()]);
  const value = await r.json();
  assert.equal(r.status(),status, JSON.stringify({tail,status:r.status(),error:value.error?.code}));
  return { data:value.data, error:value.error, request:r.request() };
};
const claimButton=(page,id) => btn(page.getByRole('row').filter({hasText:'#'+id.slice(0,8)}),'Nhận hỗ trợ');
const claim=(page,id) => tap(page,'Nhận hỗ trợ','/operator/handoffs/'+id+'/claim',200,claimButton(page,id));
const refreshQueue=(page) => btn(page,/^(Tải lại hàng chờ|Có ca mới)$/).click();
function watchRideWrites(page) {
  const writes=[];
  page.on('request', request => {
    if (request.method() !== 'GET' && request.url().startsWith(endpoint) &&
      /\/(?:address-candidates|booking-context|route-draft|route-confirmations|quotes|confirmation-requests|presentations|bookings)(?:\/|$)/.test(new URL(request.url()).pathname)) {
      writes.push(new URL(request.url()).pathname);
    }
  });
  return writes;
}
async function expectPassiveSupport(page,writes) {
  await expect(page.getByRole('button',{name:/Xác nhận hai điểm|Xác nhận đặt xe|Xác nhận hành trình|Khách đã đồng ý.*Đặt xe/i})).toHaveCount(0);
  await expect(page.locator('.human-wait-context').getByRole('radio')).toHaveCount(0);
  assert.deepEqual(writes,[]);
}
async function saveOperatorStop(page, slot, query, index=0) {
  const name=slot==='PICKUP'?'Điểm đón':'Điểm đến';
  const field=page.getByRole('combobox',{name,exact:true});
  const options=page.getByRole('listbox',{name:'Gợi ý '+name.toLowerCase()}).getByRole('option');
  await field.fill(query);
  let before,saved;
  if (slot==='PICKUP') {
    await expect(options.first()).toBeVisible({timeout:15000});
    const resolved=response(page,'/address-candidates');
    saved=response(page,'/route-draft');
    await field.press('ArrowDown');
    await field.press('Enter');
    const result=await resolved;
    assert.equal(result.status(),200);
    before={request:result.request(),data:(await result.json()).data};
    assert.ok(before.request.postDataJSON().suggestion_token);
  } else {
    before=await tap(page,'Tìm '+name.toLowerCase(),'/address-candidates',200);
    await expect(options).toHaveText(before.data.candidates.map(item => item.label));
    saved=response(page,'/route-draft');
    await options.nth(index).click();
  }
  const candidate=before.data.candidates[index];
  assert.ok(candidate);
  assert.equal(before.request.postDataJSON().slot,slot);
  const receipt=await saved;
  assert.equal(receipt.status(),200);
  assert.deepEqual(receipt.request().postDataJSON(),{
    slot,candidate_id:candidate.candidate_id,expected_context_revision:before.data.context_revision,
  });
  const {data}=await receipt.json();
  await expect(field).toHaveValue(candidate.label);
  return {candidate,revision:data.context_revision};
}
async function login(p, type, browserRole) {
  const destination = browserRole === 'OPERATOR' ? /\/operator\/queue$/ : /\/customer\/call$/;
  await p.goto(ui+'/dev/login');
  await p.getByLabel('Email').fill(process.env['GSM_SEED_'+type+'_EMAIL']);
  await p.getByLabel('Mật khẩu').fill(process.env['GSM_SEED_'+type+'_PASSWORD']);
  const result = await tap(p,'Đăng nhập','/auth/login',200);
  assert.equal(result.data.user.role,browserRole);
  await expect(p).toHaveURL(destination);
  return { Authorization:'Bearer '+result.data.access_token };
}
async function start(p, fallback=true) {
  const res=await tap(p,'Bắt đầu cuộc gọi','/calls',201);
  const call=res.data.call_session_id;
  assert.equal(res.data.voice_mode,'LIVE');
  if (pilot) {
    assert.equal(res.data.state_snapshot.fallback.manual_input_policy, 'NONVOICE_PILOT');
    assert.equal(res.data.state_snapshot.fallback.manual_input_allowed, true);
    if (fallback) await expect(btn(p,manualLabel)).toBeVisible();
    return call;
  }
  assert.equal(res.data.state_snapshot.fallback.manual_input_allowed,false);
  await expect(btn(p,manualLabel)).toBeDisabled();
  if (fallback) {
    ctrl('grant',call);
    const refreshed=response(p,'/calls/'+call,'GET');
    assert.equal((await (await refreshed).json()).data.state_snapshot.fallback.manual_input_allowed,true);
    await expect(btn(p,manualLabel)).toBeEnabled();
  }
  return call;
}
async function candidates(p, drop=realProvider ? process.env.GSM_PILOT_DROPOFF : 'Diem B') {
  const pickup = p.getByRole('combobox',{name:'Điểm đón',exact:true});
  if (!await pickup.isVisible()) await btn(p,manualLabel).click();
  for (const [label,query] of [['Điểm đón',realProvider ? process.env.GSM_PILOT_PICKUP : 'Diem A'],['Điểm đến',drop]]) {
    await p.getByLabel(label,{exact:true}).fill(query);
    const result=await tap(p,'Tìm '+label.toLowerCase(),'/address-candidates',200);
    if (!realProvider) assert.equal(result.data.candidates.length,1);
    const first = result.data.candidates[0];
    assert.ok(first, 'Provider must return at least one candidate for the test landmark');
    assert.equal(first.address.provider, 'VIETMAP');
    await p.getByRole('option',{name:first.label,exact:true}).click();
    await expect(p.getByRole('combobox',{name:label,exact:true})).toHaveValue(first.label);
  }
}
async function quote(p,status=201) {
  const route=response(p,'/route-confirmations');
  const got=await tap(p,'Xác nhận hành trình & xem giá','/quotes',status);
  assert.equal((await route).status(),200);
  if (status===201) assert.equal(got.data.options[0].fare_basis,'PROJECT_DEMO');
  return got;
}
async function selectOption(p) {
  await p.getByRole('group',{name:'Chọn phương án'}).getByRole('radio').first().check();
  const receipt=response(p,'/presentations');
  const confirmation=await tap(p,/^Tiếp tục/,'/confirmation-requests',201);
  const r=await receipt;
  assert.equal(r.status(),201);
  const proof=(await r.json()).data;
  assert.equal(proof.channel,'SCREEN');
  assert.equal(confirmation.data.fare_basis,'PROJECT_DEMO');
  assert.ok(confirmation.data.pricing_policy_version);
  assert.equal(proof.confirmation_request_id, confirmation.data.confirmation_request_id);
  assert.equal(proof.summary_hash,confirmation.data.summary_hash);
  await expect(btn(p,'Xác nhận đặt xe')).toBeEnabled();
  return confirmation.data;
}
async function main() {
  const browser=await chromium.launch({headless:true});
  const fresh = async (record = false) => {
    const page = await browser.newPage({
      viewport:{width:1440,height:900},
      ...(record ? { recordVideo:{dir:process.env.GSM_INTEGRATION_OUTPUT,size:{width:1440,height:900}} } : {}),
    });
    if (mode === 'pilot-fixture' && process.env.GSM_INTEGRATION_FIXTURE_MAP_STYLE === '1') {
      await page.route('https://maps.vietmap.vn/maps/styles/**/style.json*', route => {
        const dark=new URL(route.request().url()).pathname.includes('/dm/');
        const line=coordinates => ({ type:'Feature', properties:{}, geometry:{ type:'LineString', coordinates } });
        const roads={
          type:'FeatureCollection',
          features:Array.from({length:30}, (_,index)=>{
            const lat=21.020+index*0.00065, lng=105.835+index*0.0008;
            return [
              line([[105.830,lat],[105.844,lat-0.001],[105.866,lat+0.0015]]),
              line([[lng,21.013],[lng-0.001,21.025],[lng+0.002,21.047]]),
            ];
          }).flat(),
        };
        return route.fulfill({
          json: {
            version:8,
            sources: { roads:{type:'geojson',data:roads} },
            layers: [
              {id:'synthetic-land',type:'background',paint:{'background-color':dark?'#1e2d32':'#e1e9e6'}},
              {id:'synthetic-roads',type:'line',source:'roads',paint:{'line-color':dark?'#36484f':'#f9faf9','line-width':2}},
            ],
          },
          headers: { 'Access-Control-Allow-Origin': '*' },
        });
      });
    }
    return page;
  };
  let failures=0;
  async function scenario(name, fn) {
    if (process.env.GSM_INTEGRATION_SCENARIO && !process.env.GSM_INTEGRATION_SCENARIO.split(',').includes(name)) return;
    const p=await fresh(['quote-four','booking','handoff-review'].includes(name) && process.env.GSM_INTEGRATION_RECORD === '1');
    try { await fn(p); }
    catch(e) {
      failures++;
      console.log('FAIL '+name+' '+String(e).split('\n').slice(0,9).join(' '));
      await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'fail-'+name+'.png')}).catch(()=>{});
    } finally {
      const capture=p.video();
      await p.unrouteAll({behavior:'ignoreErrors'});
      await p.close();
      if (capture && name === 'handoff-review') await capture.saveAs(path.join(process.env.GSM_INTEGRATION_OUTPUT,'handoff-customer.webm'));
    }
  }
  try {
    if (realProvider) await scenario('provider-smoke',async p=>{
      await p.emulateMedia({reducedMotion:'reduce'});
      const ready = await p.request.get('http://127.0.0.1:58081/ready');
      assert.equal(ready.status(),200);
      const {capabilities} = await ready.json();
      assert.equal(capabilities.map_provider,'VIETMAP');
      assert.equal(capabilities.maps_configured,true);
      await login(p,'CUSTOMER','CUSTOMER');
      const id = await start(p);
      await btn(p,manualLabel).click();
      // Browser-provided public coordinate exercises the live Reverse API.
      await p.context().grantPermissions(['geolocation']);
      await p.context().setGeolocation({latitude:21.02337,longitude:105.85155,accuracy:15});
      const gps = await tap(p,'Dùng vị trí hiện tại','/location-candidates',200);
      assert.equal(gps.data.candidates[0].address.provider,'VIETMAP');
      assert.deepEqual(gps.data.candidates[0].address.location,{lat:21.02337,lng:105.85155});
      mark('VietMap Reverse from a browser coordinate override');
      for (const [field, query] of [['Điểm đón',process.env.GSM_PILOT_PICKUP],['Điểm đến',process.env.GSM_PILOT_DROPOFF]]) {
        const input = p.getByRole('combobox',{name:field,exact:true});
        await input.fill(query);
        const option = p.getByRole('option').first();
        await expect(option).toBeVisible();
        const resolved = response(p,'/address-candidates');
        await option.click();
        const result = await resolved;
        const value = await result.json();
        assert.equal(result.status(),200);
        assert.ok(result.request().postDataJSON().suggestion_token);
        assert.equal(value.data.candidates.length,1);
        assert.equal(value.data.candidates[0].address.provider,'VIETMAP');
        await expect(input).toHaveValue(value.data.candidates[0].label);
      }
      const map = p.getByRole('region',{name:'Bản đồ VietMap',exact:true});
      const checkMap = async (profile, theme) => {
        await expect(map).toHaveAttribute('data-route',profile,{timeout:20000});
        await expect(map.locator('.vietmapgl-canvas')).toBeVisible({timeout:20000});
        await expect(map.locator('.vietmapgl-ctrl-attrib-inner')).toContainText(/VIETMAP/i);
        await expect(map.getByRole('img',{name:/^Điểm (đón|đến):/})).toHaveCount(2);
        await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,`vietmap-${theme}.png`),animations:'disabled'});
      };
      await checkMap('vietmap/car','street-car');
      await btn(p,'Tối').click();
      await checkMap('vietmap/car','dark-car');
      const preview = response(p,'/route-preview');
      await btn(p,'Xe máy').click();
      const bike = (await (await preview).json()).data;
      assert.equal(bike.map_route.provider,'VIETMAP');
      assert.equal(bike.route.travel_mode,'TWO_WHEELER');
      await checkMap('vietmap/motorcycle','dark-bike');
      let quotePosts = 0;
      p.on('request', request => {
        if (request.method() === 'POST' && new URL(request.url()).pathname.endsWith('/quotes')) quotePosts++;
      });
      const result = await quote(p);
      assert.deepEqual(new Set(result.data.options.map(option => option.vehicle_category)), new Set(['CAR', 'MOTORBIKE']));
      assert.ok(result.data.options.every(option => option.route.provider === 'VIETMAP'));
      const fare = p.locator('[data-frame="C4"]');
      const fareMap = fare.getByRole('region',{name:'Bản đồ hành trình',exact:true});
      for (const [tab, profile] of [['Ô tô','vietmap/car'],['Xe máy','vietmap/motorcycle']]) {
        await btn(fare,tab).click();
        await expect(fareMap).toHaveAttribute('data-route',profile,{timeout:20000});
        await expect(fareMap.getByRole('img',{name:/^Điểm (đón|đến):/})).toHaveCount(2,{timeout:20000});
      }
      await btn(fare,'Ô tô').click();
      await expect(fareMap).toHaveAttribute('data-route','vietmap/car');
      // Let the SDK worker render the changed GeoJSON before capturing evidence.
      await p.waitForTimeout(350);
      await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'vietmap-desktop-quote-car.png'),animations:'disabled'});
      await btn(fare,'Xe máy').click();
      await expect(fareMap).toHaveAttribute('data-route','vietmap/motorcycle');
      await p.waitForTimeout(350);
      await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'vietmap-desktop-quote-bike.png'),animations:'disabled'});
      const quotes = result.data.options.map(({vehicle_category,route}) => ({
        vehicle_category, provider:route.provider, distance_m:route.distance_m, duration_s:route.duration_s,
      }));
      for (const option of quotes) {
        assert.ok(option.distance_m > 0 && option.duration_s > 0);
        console.log(JSON.stringify({...option, profile:option.vehicle_category === 'CAR' ? 'vietmap/car' : 'vietmap/motorcycle'}));
      }
      await btn(fare,'Chỉ xem giá').click();
      await expect(p.locator('[data-frame="C2"]')).toBeVisible();
      assert.equal(quotePosts,1);
      assert.equal(ctrl('count',id),'0');
      mark('VietMap Autocomplete/Place, Street/Dark with attribution, both live route profiles and a single quote across tabs');
    });
    if (mode === 'pilot-fixture') await scenario('address-identity',async p=>{
      await p.emulateMedia({reducedMotion:'reduce'});
      const auth = await login(p,'CUSTOMER','CUSTOMER');
      const id = await start(p);
      const searchAddress = endpoint+'/calls/'+id+'/address-candidates';
      // Reproduce the unresolved candidate snapshot that search_address supplies during a voice turn.
      const staged = await p.request.post(searchAddress, { headers: { ...auth, ...keys() },
        data: { slot: 'PICKUP', query: 'Cho trung ten', expected_context_revision: 0 } });
      assert.equal(staged.status(),200);
      const sync = response(p,'/calls/'+id,'GET');
      await p.evaluate(() => window.dispatchEvent(new Event('online')));
      assert.equal((await sync).status(),200);
      await expect(p.locator('.extracted-trip-card')).toContainText('Cần làm rõ điểm đón');
      await expect(p.getByRole('radio',{name:'Chợ thử nghiệm, 12 Phố A, Hà Nội'})).toBeVisible();
      await expect(p.getByRole('radio',{name:'Chợ thử nghiệm, 24 Phố B, Hà Nội'})).toBeVisible();
      await expect(p.getByRole('radio',{checked:true})).toHaveCount(0);
      await expect(p.locator('.map-point-label.pickup')).toHaveCount(0);
      const firstCandidate = (await staged.json()).data.candidates[0];
      await btn(p,manualLabel).click();
      const pickup = p.getByRole('combobox',{name:'Điểm đón',exact:true});
      const options = p.getByRole('listbox',{name:'Gợi ý điểm đón'}).getByRole('option');
      let official;
      let removeSecond = false;
      const reorder = async route => {
        if (route.request().method() !== 'POST' || route.request().postDataJSON()?.query !== 'Cho trung ten') return route.continue();
        const token = route.request().postDataJSON().suggestion_token;
        const result = await route.fetch();
        const data = await result.json();
        if (token) {
          assert.equal(data.data.candidates.length, 1);
          if (!removeSecond) return route.fulfill({response:result});
          data.data.candidates = [firstCandidate];
          return route.fulfill({response:result,json:data});
        }
        official = data.data.candidates[1];
        data.data.candidates.reverse();
        await route.fulfill({response:result,json:data});
      };
      await p.route(searchAddress,reorder);
      await pickup.fill('Cho trung ten');
      await expect(options).toHaveText(['Chợ thử nghiệm, 12 Phố A, Hà Nội','Chợ thử nghiệm, 24 Phố B, Hà Nội']);
      const issued = response(p,'/address-candidates');
      await pickup.press('Enter');
      await issued;
      await expect(options).toHaveCount(2);
      const write = response(p,'/route-draft');
      await pickup.press('ArrowDown');
      await pickup.press('Enter');
      const saved = await write;
      assert.equal(saved.request().postDataJSON().candidate_id,official.candidate_id);
      assert.equal(saved.status(),200);
      await expect(pickup).toHaveValue(official.label);
      if (process.env.GSM_VERIFY_MAP_CANVAS==='1') {
        await expect(p.getByRole('img',{name:'Điểm đón: '+official.label,exact:true})).toBeVisible();
      }
      const dropoff = p.getByRole('combobox',{name:'Điểm đến',exact:true});
      await dropoff.fill('Diem B');
      const routePreview = response(p,'/route-preview');
      await p.getByRole('option',{name:'Diem B (fixture)'}).click();
      const preview = await (await routePreview).json();
      assert.deepEqual(preview.data.map_route.geometry.coordinates[0],[official.address.location.lng,official.address.location.lat]);
      const snapshot = (await (await p.request.get(endpoint+'/calls/'+id,{headers:auth})).json()).data.state_snapshot;
      assert.equal(snapshot.route.pickup.place_ref,official.address.place_ref);
      removeSecond = true;
      await pickup.fill('Cho trung ten');
      await options.nth(1).click();
      await expect(p.locator('.planner-field-status[role=alert]')).toHaveText('Gợi ý đã thay đổi. Hãy chọn trong danh sách mới.');
      await expect(options).toHaveText(['Chợ thử nghiệm, 12 Phố A, Hà Nội']);
      await expect(pickup).toHaveValue('Cho trung ten');
      await expect(dropoff).toHaveValue('Diem B (fixture)');
      assert.equal(ctrl('count',id),'0');
      mark('same-name choices preserve place_ref after reordering; removed choice requires reselecting');
    });
    if (mode === 'pilot-fixture') await scenario('address-intent',async p=>{
      const auth = await login(p,'CUSTOMER','CUSTOMER');
      const id = await start(p);
      await btn(p,manualLabel).click();
      const pickup = p.getByRole('combobox',{ name: 'Điểm đón', exact: true });
      const dropoff = p.getByRole('combobox',{ name: 'Điểm đến', exact: true });
      const getCall = async () => (await (await p.request.get(`${endpoint}/calls/${id}`, { headers:auth })).json()).data;
      await pickup.fill('02 Lê Văn Thêm');
      const streetSearch = btn(p,'Tìm theo tên đường');
      await expect(streetSearch).toBeVisible();
      await streetSearch.click();
      await expect(pickup).toHaveValue('Lê Văn Thêm');
      await expect(pickup).toBeFocused();
      await pickup.fill('02 Lê Văn Thêm');
      await pickup.press('Enter');
      await expect(p.locator('.call-toast-region')).toContainText('Chưa xác minh được số nhà');
      await expect(pickup).toBeFocused();
      await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'c3-house-number.png'),animations:'disabled'});
      assert.equal((await getCall()).state_snapshot.route.pickup,null);
      for (let index = 0; index < 3; index++) await p.keyboard.press('Tab');
      await expect(streetSearch).toBeFocused();
      await streetSearch.press('Enter');
      await expect(pickup).toHaveValue('Lê Văn Thêm');
      await expect(pickup).toBeFocused();
      await p.getByRole('option',{ name:'Lê Văn Thêm (fixture)',exact:true }).click();
      await expect(pickup).toHaveValue('Lê Văn Thêm (fixture)');
      const url = `${endpoint}/calls/${id}/route-draft`;
      let staleResult, release;
      const gate = new Promise(resolve => { release = resolve; });
      const holdDraft = async route => {
        const body = route.request().postDataJSON();
        if (staleResult || body.slot !== 'PICKUP' || !body.candidate_id) return route.continue();
        const result = await route.fetch();
        staleResult = result.status();
        await gate;
        await route.fulfill({response:result});
      };
      await p.route(url,holdDraft);
      try {
        await pickup.fill('Diem A');
        await p.getByRole('option',{name:'Diem A (fixture)',exact:true}).click();
        await expect.poll(() => staleResult).toBe(200);
        await pickup.fill('Bảo tàng Đà Nẵng');
        await p.getByRole('option',{name:'Bảo tàng Đà Nẵng (fixture)',exact:true}).click();
        await dropoff.fill('Cầu Rồng');
        await p.getByRole('option',{name:'Cầu Rồng (fixture)',exact:true}).click();
        await expect(dropoff).toBeFocused();
        await expect(btn(p,'Xác nhận hành trình & xem giá')).toBeDisabled();
      } finally { release(); }
      await expect(pickup).toHaveValue('Bảo tàng Đà Nẵng (fixture)');
      await expect(dropoff).toHaveValue('Cầu Rồng (fixture)');
      await expect(dropoff).toBeFocused();
      await expect(p.locator('.call-toast-region')).not.toContainText(/Hành trình vừa thay đổi|Chưa thể lưu/);
      const saved = (await getCall()).state_snapshot.route;
      assert.equal(saved.pickup.location.lng,108.2222);
      assert.equal(saved.dropoff.location.lng,108.2275);
      await expect(p.getByRole('img',{name:'Điểm đón: Bảo tàng Đà Nẵng (fixture)',exact:true})).toBeVisible();
      const quoteResult = await quote(p);
      assert.equal(quoteResult.data.pickup.place_ref,saved.pickup.place_ref);
      assert.equal(quoteResult.data.dropoff.place_ref,saved.dropoff.place_ref);
      await expect(p.locator('[data-frame=C4]')).toBeVisible();
      await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'c4-latest-addresses.png'),animations:'disabled'});
      await p.unroute(url,holdDraft);
      mark('C3 first click, unverified number and manual street selection; stale saved pin loses to two newer intents before C4');
    });
    if (mode === 'pilot-fixture') await scenario('route-preview',async p=>{
      await p.emulateMedia({reducedMotion:'reduce'});
      await p.addInitScript(() => {
        window.locationReads = 0;
        const current = navigator.geolocation.getCurrentPosition.bind(navigator.geolocation);
        navigator.geolocation.getCurrentPosition = (...args) => { window.locationReads++; current(...args); };
      });
      await login(p,'CUSTOMER','CUSTOMER');
      const canvas = p.getByRole('region',{name:'Bản đồ VietMap',exact:true});
      const verifyCanvas = process.env.GSM_VERIFY_MAP_CANVAS === '1';
      const capture = async (frame, markers, profile) => {
        for (const [label,theme] of [['Sáng','light'],['Tối','dark']]) {
          await btn(p,label).click();
          await expect(p.locator('html')).toHaveAttribute('data-theme',theme);
          if (verifyCanvas) {
            await expect(canvas.locator('.vietmapgl-canvas')).toBeVisible();
            await expect(p.locator('.map-loading')).toHaveCount(0,{timeout:20000});
            await expect(p.locator('.map-point-label')).toHaveCount(markers);
            if (profile) await expect(canvas).toHaveAttribute('data-route',profile);
          }
          await p.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
          await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,frame+'-'+theme+'.png'),animations:'disabled'});
        }
      };
      await capture('C1',0);
      await expect(btn(p,'Dùng vị trí hiện tại')).toBeVisible();
      await expect.poll(() => p.evaluate(() => window.locationReads)).toBe(1);
      await expect(p.locator('.map-point-label')).toHaveCount(0);
      const id = await start(p);
      await btn(p,manualLabel).click();
      await expect(p.locator('.call-main')).toBeHidden();
      const choose = async (field, query) => {
        const input = p.getByRole('combobox',{name:field,exact:true});
        await input.fill(query);
        await expect(p.getByRole('option',{name:query+' (fixture)',exact:true})).toBeVisible();
        await input.press('ArrowDown');
        await input.press('Enter');
        await expect(input).toHaveValue(query+' (fixture)');
      };
      await choose('Điểm đón','Diem A');
      if (verifyCanvas) await expect(p.locator('.map-point-label')).toHaveCount(1);
      const previewEndpoint = endpoint+'/calls/'+id+'/route-preview';
      async function replaceWhileLoading(trigger, field, query, beforeDistance, afterDistance) {
        let previous, release, completed;
        const gate = new Promise(resolve => { release = resolve; });
        const done = new Promise(resolve => { completed = resolve; });
        let first = true;
        const delay = async route => {
          if (!first || route.request().method() !== 'POST') return route.continue();
          first = false;
          try {
            const result = await route.fetch();
            previous = await result.json();
            await gate;
            await route.fulfill({response:result}).catch(() => {});
          } finally { completed(); }
        };
        await p.route(previewEndpoint,delay);
        try {
          await trigger();
          await expect.poll(() => !!previous).toBe(true);
          assert.equal(previous.data.route.distance_m,beforeDistance);
          await expect(p.locator('.planner-map-header').getByText(/Đang tìm tuyến/)).toBeVisible();
          if (verifyCanvas) await expect(canvas).not.toHaveAttribute('data-route');
          const input = p.getByRole('combobox',{name:field,exact:true});
          await input.click();
          await expect(input).toBeEditable();
          await choose(field,query);
          await expect(p.locator('.planner-map-header b')).toHaveText(afterDistance);
        } finally {
          release();
          if (!first) await done;
          await p.unroute(previewEndpoint,delay);
        }
        await expect(p.locator('.planner-map-header b')).toHaveText(afterDistance);
      }
      await replaceWhileLoading(() => choose('Điểm đến','Diem B'),'Điểm đón','Diem xa',3100,'50 km');
      await expect(p.getByRole('combobox',{name:'Điểm đến',exact:true})).toHaveValue('Diem B (fixture)');
      await btn(p,'Đổi điểm đón và điểm đến').click();
      await expect(p.getByRole('combobox',{name:'Điểm đến',exact:true})).toHaveValue('Diem xa (fixture)');
      await replaceWhileLoading(() => btn(p,'Xe máy').click(),'Điểm đến','Diem A',50000,'2,7 km');
      await expect(p.getByRole('combobox',{name:'Điểm đón',exact:true})).toHaveValue('Diem B (fixture)');
      await btn(p,'Ô tô').click();
      if (verifyCanvas) {
        await expect(p.locator('.map-point-label')).toHaveCount(2);
        await expect(canvas).toHaveAttribute('data-route','vietmap/car');
      }
      await expect(p.getByText('Tuyến xem trước · ô tô')).toBeVisible();
      let failure = 'NO_ROUTE';
      await p.route('**/route-preview', async route => {
        if (!failure || route.request().postDataJSON()?.vehicle_category !== 'MOTORBIKE') return route.continue();
        const code = failure;
        failure = code === 'NO_ROUTE' ? 'PROVIDER_TIMEOUT' : code === 'PROVIDER_TIMEOUT' ? 'ROUTING_ENGINE_UNREACHABLE' : '';
        await route.fulfill({status:code === 'NO_ROUTE' ? 422 : 503,headers:{'Access-Control-Allow-Origin':ui},json:{error:{code}}});
      });
      await btn(p,'Xe máy').click();
      await expect(p.getByText('Không tìm thấy tuyến cho xe máy',{exact:true})).toBeVisible();
      await expect(p.locator('.call-toast-region')).toContainText('Hãy chọn điểm đón hoặc điểm đến khác.');
      if (verifyCanvas) {
        await expect(canvas).not.toHaveAttribute('data-route');
        await expect(p.locator('.map-point-label')).toHaveCount(2);
      }
      await btn(p,'Thử lại').click();
      await expect(p.getByText('Dịch vụ định tuyến phản hồi quá lâu',{exact:true})).toBeVisible();
      await expect(p.locator('.call-toast-region')).toContainText('bấm Thử lại.');
      await btn(p,'Thử lại').click();
      await expect(p.getByText('Chưa kết nối được dịch vụ định tuyến xe máy',{exact:true})).toBeVisible();
      await btn(p,'Thử lại').click();
      await expect(p.getByText('Tuyến xem trước · xe máy')).toBeVisible();
      if (verifyCanvas) await expect(canvas).toHaveAttribute('data-route','vietmap/motorcycle');
      await capture('C3',2,'vietmap/motorcycle');
      const draftEndpoint = endpoint+'/calls/'+id+'/route-draft';
      let draftArrived, releaseDraft;
      const draftGate = new Promise(resolve => { releaseDraft = resolve; });
      const draftDelay = async route => {
        if (route.request().method() !== 'POST' || !route.request().postDataJSON()?.candidate_id) return route.continue();
        const result = await route.fetch();
        draftArrived = result.status();
        await draftGate;
        await route.fulfill({response:result});
      };
      await p.route(draftEndpoint,draftDelay);
      const pickupField = p.getByRole('combobox',{name:'Điểm đón',exact:true});
      try {
        await pickupField.fill('Diem A');
        await p.getByRole('option',{name:'Diem A (fixture)',exact:true}).click();
        await expect.poll(() => draftArrived).toBe(200);
        await expect(pickupField).toBeEditable();
        await pickupField.fill('Diem xa');
      } finally { releaseDraft(); await p.unroute(draftEndpoint,draftDelay); }
      await expect(pickupField).toHaveValue('Diem xa');
      await choose('Điểm đón','Diem xa');
      await expect(p.getByRole('combobox',{name:'Điểm đến',exact:true})).toHaveValue('Diem A (fixture)');
      await btn(p,'Đổi điểm đón và điểm đến').click();
      await expect(p.getByRole('combobox',{name:'Điểm đón',exact:true})).toHaveValue('Diem A (fixture)');
      await expect(p.getByRole('combobox',{name:'Điểm đến',exact:true})).toHaveValue('Diem xa (fixture)');
      await btn(p,'Quay lại trợ lý giọng nói').click();
      await expect(p.locator('.extracted-trip-card')).toContainText('Diem A (fixture)');
      await expect(p.locator('.extracted-trip-card')).toContainText('Diem xa (fixture)');
      assert.equal(ctrl('count',id),'0');
      await expect(btn(p,'Cập nhật phiên')).toHaveCount(0);
      await btn(p,manualLabel).click();
      await p.setViewportSize({width:720,height:450});
      await p.getByRole('combobox',{name:'Điểm đến',exact:true}).fill('Địa chỉ thử nghiệm rất dài tại khu vực phục vụ, kiểm tra khi phóng to hai trăm phần trăm. '.repeat(2));
      assert.equal(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),true);
      await expect(p.getByRole('combobox',{name:'Điểm đón',exact:true})).toHaveValue('Diem A (fixture)');
      await choose('Điểm đến','Diem B');
      await quote(p);
      await btn(p,'Chỉ xem giá').click();
      await expect(p.locator('[data-frame="C2"]')).toBeVisible();
      assert.equal(ctrl('count',id),'0');
      mark('C1 map before session; C3 edits during two delayed previews, both vehicle profiles, no route, timeout, retry, swap, same draft in C2');
    });
    if (mode === 'pilot-fixture' && process.env.GSM_INTEGRATION_SCENARIO) {
      for (const [name, fleet, codes] of [['quote-four', 'all', ['ECO','CAR5','CAR7','BIKE']], ['quote-one', 'one', ['ECO']]]) {
        await scenario(name, async p => {
          const restore = fleet === 'one' ? ctrl('quote-fleet') : null;
          try {
            await login(p,'CUSTOMER','CUSTOMER');
            await start(p);
            await candidates(p);
            const shots = async frame => {
              for (const [theme, label] of [['light','Sáng'], ['dark','Tối']]) {
                await btn(p,label).click();
                await expect(btn(p,label)).toHaveAttribute('aria-pressed','true');
                if (frame.startsWith('c4') && process.env.GSM_VERIFY_MAP_CANVAS==='1') {
                  const map = p.getByRole('region',{name:'Bản đồ VietMap'});
                  await expect(map.locator('.vietmapgl-canvas')).toBeVisible({timeout:20000});
                  await expect(map.locator('.map-point-label')).toHaveCount(2,{timeout:20000});
                  await p.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
                }
                await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,`${name}-${frame}-${theme}.png`), animations:'disabled'});
              }
            };
            let posts = 0;
            p.on('request', req => { if (req.method() === 'POST' && req.url().endsWith('/quotes')) posts++; });
            if (fleet === 'all') await shots('c3');
            const {data} = await quote(p);
            assert.deepEqual(data.options.map(o => o.service_type_code).sort(), [...codes].sort());
            for(const option of data.options) {
              if (codes.length > 1) await btn(p,option.vehicle_category === 'CAR' ? 'Ô tô' : 'Xe máy').click();
              const radio = p.getByRole('radio').and(p.locator(`[value="${option.option_id}"]`));
              await radio.check();
              const card = radio.locator('..');
              await expect(card).toContainText(option.service_name);
              await expect(card).toContainText(`${option.fare_vnd.toLocaleString('vi-VN')} đ`);
              await expect(card).toContainText(`Đón trong ~${Math.ceil(option.eta_s / 60)} phút`);
              const distance = option.route.distance_m;
              await expect(card).toContainText(distance < 1000 ? `${distance} m` : `${(distance/1000).toLocaleString('vi-VN',{maximumFractionDigits:1})} km`);
              await expect(p.getByRole('region',{name:'Bản đồ hành trình'})).toHaveAttribute('data-route',option.vehicle_category === 'CAR' ? 'vietmap/car' : 'vietmap/motorcycle');
              if (process.env.GSM_VERIFY_MAP_CANVAS==='1') {
                const map = p.getByRole('region',{name:'Bản đồ VietMap'});
                await expect(map.locator('.vietmapgl-canvas')).toBeVisible({timeout:20000});
                await expect(map.locator('.map-point-label')).toHaveCount(2,{timeout:20000});
              }
              await expect(btn(p,/^Tiếp tục/)).toBeInViewport();
              await expect(btn(p,/^Tiếp tục/)).toBeEnabled();
            }
            if (codes.length > 1) {
              await btn(p,'Ô tô').click();
              const eco = data.options.find(option => option.service_type_code === 'ECO');
              await p.getByRole('radio').and(p.locator(`[value="${eco.option_id}"]`)).check();
            }
            await shots('c4');
            if (fleet === 'all' && process.env.GSM_VERIFY_MAP_CANVAS==='1') {
              await btn(p,'Xe máy').click();
              await p.getByRole('radio',{name:/Xe máy điện/}).check();
              await shots('c4-bike');
            }
            assert.equal(posts,1);
            mark(name + ' ' + codes.join('/') + ' via FastAPI and disposable PostgreSQL, one quote POST');
          } finally {
            if (restore) ctrl('restore-fleet',restore);
          }
        });
      }
    }
    if (!realProvider && process.env.GSM_INTEGRATION_SCENARIO?.split(',').includes('booking-cancellation')) {
      await scenario('booking-cancellation', async p => {
        await p.setViewportSize({ width: 1366, height: 768 });
        const auth = await login(p, 'CUSTOMER', 'CUSTOMER');
        const out = process.env.GSM_INTEGRATION_OUTPUT;
        for (const [entry, theme] of [['receipt', 'Sáng'], ['detail', 'Tối']]) {
          const call = await start(p);
          await candidates(p);
          await quote(p);
          await selectOption(p);
          const { data } = await tap(p, 'Xác nhận đặt xe', '/bookings', 201);
          const receipt = p.locator('[data-frame="C55b"] .found-vehicle-modal');
          await receipt.getByRole('button', { name: 'Xem thông tin chuyến' }).click();
          await btn(p, theme).click();
          await expect(p.locator('html')).toHaveAttribute('data-theme', theme === 'Sáng' ? 'light' : 'dark');
          await expect(p.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
          const receiptTrigger = p.locator('[data-frame="C6"]').getByRole('button', { name: 'Hủy chuyến', exact: true });
          const tripDetail = p.getByRole('link', { name: 'Xem chi tiết chuyến' });
          const newTrip = btn(p, 'Đặt chuyến mới');
          await p.mouse.move(2, 2);
          for (const action of [tripDetail, newTrip, receiptTrigger]) await expect(action).toBeInViewport({ ratio: 1 });
          await expect(receiptTrigger).not.toHaveCSS('color', await newTrip.evaluate(el => getComputedStyle(el).color));
          await receiptTrigger.hover();
          await expect(receiptTrigger).toHaveCSS('background-image', /linear-gradient/);
          if (entry === 'detail') {
            await p.mouse.move(2, 2);
            await p.screenshot({ path: path.join(out, 'cancellation-receipt-page-dark.png'), animations: 'disabled' });
            await tripDetail.click();
            await expect(p.getByRole('heading', { name: data.booking_code, exact: true })).toBeVisible();
          }
          const trigger = entry === 'receipt' ? receiptTrigger
            : p.getByRole('article', { name: 'Chi tiết booking' }).getByRole('button', { name: 'Hủy chuyến', exact: true });
          await p.mouse.move(2, 2);
          await expect(trigger).toContainText(/Hủy chuyến · \d\d:\d\d/);
          await trigger.scrollIntoViewIfNeeded();
          await p.screenshot({ path: path.join(out, `cancellation-${entry}-page.png`), animations: 'disabled' });
          await trigger.click();
          const dialog = p.getByRole('dialog', { name: 'Hủy chuyến này?' });
          await expect(dialog.getByRole('button', { name: 'Giữ chuyến' })).toBeFocused();
          await p.screenshot({ path: path.join(out, `cancellation-${entry}-dialog.png`), animations: 'disabled' });
          const cancellation = p.waitForResponse(r => r.url().endsWith(`/bookings/${data.booking_id}/cancel`) && r.request().method() === 'POST');
          await dialog.getByRole('button', { name: 'Hủy chuyến', exact: true }).click();
          const result = await cancellation;
          assert.equal(result.status(), 200);
          assert.equal((await result.json()).data.status, 'CANCELLED');
          await expect(dialog).toBeHidden();
          const saved = await p.request.get(endpoint + '/bookings/' + data.booking_id, { headers: auth });
          assert.equal((await saved.json()).data.status, 'CANCELLED');
          assert.equal(ctrl('count', call), '1');
          await expect(p).toHaveURL(url => url.pathname === '/customer/trips' && url.searchParams.get('bookingId') === data.booking_id);
          await expect(p.getByRole('heading', { name: data.booking_code, exact: true })).toBeFocused();
          await expect(p.locator('.detail-status-badge')).toHaveText('Đã hủy');
          await expect(p.locator('.desktop-trip-card').filter({ has: btn(p, 'Xem chi tiết ' + data.booking_code) }).locator('.trip-status')).toContainText('Đã hủy');
          await p.screenshot({ path: path.join(out, `cancellation-${entry}-cancelled.png`), animations: 'disabled' });
          if (entry === 'receipt') {
            await p.getByRole('link', { name: 'Gọi trợ lý', exact: true }).click();
            await btn(p, 'Đặt chuyến mới').click();
          }
          mark('Cancellation from ' + entry + ' persisted through Chromium, API and PostgreSQL');
        }
      });
    }
    await scenario('booking',async p=>{
      const auth=await login(p,'CUSTOMER','CUSTOMER');
      assert.equal((await p.request.get(endpoint+'/auth/me',{headers:auth})).status(),200);
      assert.equal((await p.request.get(endpoint+'/operator/handoffs',{headers:auth})).status(),403);
      const guest=await fresh();
      await guest.goto(ui+'/customer/trips');
      await expect(guest).toHaveURL(/\/login$/);
      await guest.close();
      mark('login CUSTOMER, JWT auth/me, API 403, anonymous UI redirect');
      if (mode === 'pilot-fixture' && process.env.GSM_INTEGRATION_RECORD === '1') {
        const earlier=await fresh();
        try {
          await login(earlier,'CUSTOMER','CUSTOMER');
          await start(earlier);
          await candidates(earlier);
          await quote(earlier);
          await selectOption(earlier);
          await tap(earlier,'Xác nhận đặt xe','/bookings',201);
        } finally { await earlier.close(); }
      }
      const id=await start(p);
      await candidates(p);
      if (!realProvider) ctrl('legacy-tiers','disable');
      const q=await quote(p).finally(() => { if (!realProvider) ctrl('legacy-tiers','restore'); });
      if (!realProvider) {
        assert.equal(q.data.distance_m,3100);
        assert.equal(q.data.options[0].fare_vnd,38350);
        assert.deepEqual(q.data.options.map(o=>o.vehicle_category),['CAR','MOTORBIKE']);
        assert.deepEqual(q.data.options.map(o=>o.route.travel_mode),['DRIVE','TWO_WHEELER']);
        assert.deepEqual(q.data.options.map(o=>o.route.distance_m),[3100,2700]);
        assert.deepEqual(q.data.availability.map(a=>a.status),['READY','READY']);
      } else assert.ok(q.data.distance_m > 0);
      mark('REST session, confirmed route and quote using '+(realProvider ? 'configured providers' : 'HTTP fixtures'));
      const conf=await selectOption(p);
      assert.equal(ctrl('count',id),'0');
      const before=JSON.parse(ctrl('proof',id));
      assert.deepEqual(before.map(x=>x.channel),['SCREEN']);
      let browserBookingPosts = 0;
      p.on('request', request => {
        if (request.method() === 'POST' && new URL(request.url()).pathname === '/api/v1/bookings') browserBookingPosts++;
      });
      const created=await tap(p,'Xác nhận đặt xe','/bookings',201);
      const body=created.request.postDataJSON(), key=created.request.headers()['idempotency-key'];
      assert.equal(key,conf.confirmation_request_id);
      assert.equal(key,body.confirmation_request_id);
      assert.equal(created.data.status,'CONFIRMED');
      assert.equal(created.data.fare_basis,conf.fare_basis);
      assert.equal(created.data.pricing_policy_version,conf.pricing_policy_version);
      const replay=await p.request.post(endpoint+'/bookings',{headers:{...auth,'Idempotency-Key':key},data:body});
      assert.equal(replay.status(),201);
      assert.equal(replay.headers()['idempotency-replayed'],'true');
      assert.deepEqual((await replay.json()).data,created.data);
      assert.equal(ctrl('count',id),'1');
      assert.deepEqual(JSON.parse(ctrl('proof',id)).map(x=>x.channel),['SCREEN','BUTTON']);
      const receipt = p.locator('[data-frame="C55b"] .found-vehicle-modal');
      await expect(receipt.locator('.booking-code')).toHaveText(created.data.booking_code);
      assert.match(created.data.booking_code, /^GSM-[A-F0-9]+$/);
      assert.ok(created.data.dispatch_snapshot.driver_display_name);
      await expect(receipt).toContainText(created.data.dispatch_snapshot.driver_display_name);
      await receipt.getByRole('button', { name: 'Xem thông tin chuyến' }).click();
      await expect(p.locator('[data-frame="C6"] .booking-code')).toBeVisible();
      assert.equal(browserBookingPosts, 1);
      await p.context().grantPermissions(['clipboard-read','clipboard-write'],{origin:ui});
      await btn(p,'Sao chép mã').dblclick();
      await expect(btn(p,'Đã sao chép')).toBeVisible();
      assert.equal(await p.evaluate(() => navigator.clipboard.readText()),created.data.booking_code);
      const persisted=await p.request.get(endpoint+'/bookings/'+created.data.booking_id,{headers:auth});
      const savedBooking = (await persisted.json()).data;
      assert.deepEqual(savedBooking.dispatch_snapshot, created.data.dispatch_snapshot);
      await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'booking-confirmed.png')});
      mark('SCREEN receipt before explicit BUTTON consent; 201 confirmed with worker stopped; identical replay -> one row');
      const detail=response(p,'/bookings/'+created.data.booking_id,'GET');
      await p.getByRole('link',{name:'Xem chi tiết chuyến'}).click();
      await expect(p).toHaveURL(url => url.pathname === '/customer/trips' && url.searchParams.get('bookingId') === created.data.booking_id);
      assert.equal((await detail).status(),200);
      const detailHeading=p.getByRole('heading',{name:created.data.booking_code,exact:true});
      await expect(detailHeading).toBeFocused();
      const savedFare=created.data.fare_vnd.toLocaleString('vi-VN')+' đ';
      await expect(p.getByRole('article',{name:'Chi tiết booking'})).toContainText(savedFare);
      const saveTrips = async frame => {
        for (const [theme, label] of [['light','Sáng'],['dark','Tối']]) {
          await btn(p,label).click();
          const html = p.locator('html');
          await expect(html).toHaveAttribute('data-theme',theme);
          await expect(html).not.toHaveClass(/theme-reveal|theme-fallback/);
          await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,frame+'-'+theme+'.png'),animations:'disabled'});
        }
      };
      await saveTrips('C9');
      const desktopViewport=p.viewportSize();
      const selectedTrip=btn(p,'Xem chi tiết '+created.data.booking_code);
      try {
        // The desktop frame keeps master/detail side by side and hides this action.
        await p.setViewportSize({width:880,height:desktopViewport.height});
        await btn(p,'Về danh sách').click();
        await expect(selectedTrip).toBeFocused();
      } finally {
        await p.setViewportSize(desktopViewport);
      }
      await expect(p.locator('[data-frame="C8"]')).toContainText(savedFare);
      if (mode === 'pilot-fixture' && process.env.GSM_INTEGRATION_RECORD === '1') {
        await expect(p.getByRole('button',{name:/^Xem chi tiết GSM-[A-F0-9]+$/})).toHaveCount(2);
      }
      await saveTrips('C8');
      await selectedTrip.press('Enter');
      await expect(detailHeading).toBeFocused();
      await p.reload();
      await expect(detailHeading.or(p.getByRole('heading',{name:/Đăng nhập/i})).first()).toBeVisible();
      if (new URL(p.url()).pathname === '/login') {
        await login(p,'CUSTOMER','CUSTOMER');
        await p.getByRole('link',{name:'Chuyến của tôi',exact:true}).click();
        await p.getByRole('button',{name:'Xem chi tiết '+created.data.booking_code,exact:true}).click();
      }
      await expect(detailHeading).toBeVisible();
      assert.equal(browserBookingPosts,1);
      assert.equal(ctrl('count',id),'1');
      const copied=await tap(p,'Đặt lại hành trình','/rebook',200);
      const newId=copied.data.call_session_id;
      const target=copied.data.state_snapshot;
      assert.notEqual(newId,id);
      assert.equal(target.route.confirmed,false);
      assert.equal(target.current_quote_id,null);
      await expect(p).toHaveURL(/\/customer\/call/);
      if (!pilot) {
        ctrl('grant',newId);
        const refreshed=response(p,'/calls/'+newId,'GET');
        await refreshed;
        await expect(btn(p,manualLabel)).toBeEnabled();
      } else assert.equal(target.fallback.manual_input_allowed, true);
      if (await btn(p,manualLabel).getAttribute('aria-expanded') === 'false') await btn(p,manualLabel).click();
      for (const slot of ['pickup','dropoff']) {
        const label = target.candidate_sets[slot].candidates[0].label;
        const field = p.getByRole('combobox',{name:slot === 'pickup' ? 'Điểm đón' : 'Điểm đến',exact:true});
        if (await field.inputValue() !== label) {
          await field.focus();
          await p.getByRole('option',{name:label,exact:true}).click();
        }
        await expect(field).toHaveValue(label);
      }
      const freshQuote=await quote(p);
      assert.notEqual(freshQuote.data.quote_id,q.data.quote_id);
      assert.equal(ctrl('count',newId),'0');
      assert.equal(ctrl('count',id),'1');
      assert.equal(browserBookingPosts,1);
      const historical=await p.request.get(endpoint+'/bookings/'+created.data.booking_id,{headers:auth});
      assert.equal((await historical.json()).data.fare_vnd,created.data.fare_vnd);
      await expect(p.locator('.vehicle-selection-panel')).toContainText(freshQuote.data.options[0].fare_vnd.toLocaleString('vi-VN')+' đ');
      mark('history and detail UI, rebook copies unconfirmed route, then UI creates a fresh quote');
      await p.getByText('Tài khoản', { exact: true }).click();
      await btn(p,'Đăng xuất').click();
      await expect(p).toHaveURL(/\/login$/);
      await p.goto(ui+'/customer/trips');
      await expect(p).toHaveURL(/\/login$/);
      mark('logout clears the browser session; protected history redirects to login');
    });
    if (!realProvider) await scenario('handoff-review', async customer => {
      const operator=await fresh(process.env.GSM_INTEGRATION_RECORD === '1');
      const contender=await fresh(process.env.GSM_INTEGRATION_RECORD === '1');
      const shots=async (p, frame) => {
        for (const [theme,label] of [['light','Sáng'], ['dark','Tối']]) {
          await btn(p,label).click();
          const root=p.locator('html');
          await expect(root).toHaveAttribute('data-theme',theme);
          await expect(root).not.toHaveClass(/theme-reveal|theme-fallback/);
          await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,frame+'-'+theme+'.png'),animations:'disabled'});
        }
      };
      try {
        process.env.GSM_SEED_OPERATOR2_EMAIL='test-operator-2@example.test';
        process.env.GSM_SEED_OPERATOR2_PASSWORD=process.env.GSM_SEED_OPERATOR_PASSWORD;
        ctrl('second-operator',process.env.GSM_SEED_OPERATOR2_EMAIL);
        const [customerAuth, operatorAuth, contenderAuth] = await Promise.all([
          login(customer,'CUSTOMER','CUSTOMER'),login(operator,'OPERATOR','OPERATOR'),login(contender,'OPERATOR2','OPERATOR'),
        ]);
        await expect(operator.getByText('Chưa có yêu cầu chờ.')).toBeVisible();
        const callId=await start(customer);
        const first=await tap(customer,'Gặp nhân viên hỗ trợ','/handoffs',201);
        let withdrawals=0;
        customer.on('request', request => {
          if (request.method() === 'POST' && new URL(request.url()).pathname.endsWith('/withdraw')) withdrawals++;
        });
        const result=response(customer,'/withdraw');
        await btn(customer,'Rút yêu cầu hỗ trợ').evaluate(button => { button.click(); button.click(); });
        assert.equal((await (await result).json()).data.status,'CANCELLED');
        await expect(customer.getByText('Đã rút yêu cầu hỗ trợ.',{exact:true})).toBeVisible();
        assert.equal(withdrawals,1);
        const second=await tap(customer,'Gặp nhân viên hỗ trợ','/handoffs',201);
        assert.notEqual(second.data.handoff_request_id, first.data.handoff_request_id);
        const id=second.data.handoff_request_id;
        const supportHeader=customer.locator('#handoff-header-button');
        const callHome=customer.getByRole('link',{name:'Gọi trợ lý',exact:true});
        await callHome.click();
        await expect(customer).toHaveURL(/[/]customer[/]call$/);
        await expect(customer.locator('[data-frame="C1"]')).toBeVisible();
        await expect(customer.getByText('Đang chờ nhân viên',{exact:true})).toBeVisible();
        await expect(btn(customer,'Gửi vị trí hiện tại')).toHaveCount(0);
        await supportHeader.click();
        await shots(customer,'H1');
        await refreshQueue(operator);
        await refreshQueue(contender);
        await expect(claimButton(operator,id)).toBeEnabled();
        await expect(claimButton(contender,id)).toBeEnabled();
        const search=operator.getByRole('searchbox',{name:'Tìm trong hàng chờ'});
        for (const query of ['gặp nhân viên','#'+id.slice(0,8)]) {
          await search.fill(query);
          await expect(claimButton(operator,id)).toBeVisible();
        }
        await search.clear();
        await shots(operator,'O1');
        const accepted=[operator,contender].map(p=>response(p,'/operator/handoffs/'+id+'/claim'));
        await Promise.all([operator,contender].map(p=>claimButton(p,id).press('Enter')));
        const outcomes=await Promise.all(accepted);
        assert.deepEqual(outcomes.map(result=>result.status()).sort(),[200,409]);
        const won=outcomes[0].status()===200;
        const winner=won?operator:contender, loser=won?contender:operator;
        const winnerAuth=won?operatorAuth:contenderAuth, loserAuth=won?contenderAuth:operatorAuth;
        await expect(winner).toHaveURL(/[/]operator[/]calls[/]/);
        await expect(loser).toHaveURL(/[/]operator[/]queue$/);
        await expect(loser.getByRole('alert')).toContainText('được người khác nhận');
        assert.equal((await winner.request.get(endpoint+'/calls/'+callId,{headers:winnerAuth})).status(),200);
        assert.equal((await loser.request.get(endpoint+'/calls/'+callId,{headers:loserAuth})).status(),404);
        const denied=await customer.request.post(endpoint+'/handoffs/'+id+'/withdraw',{headers:{...customerAuth,...keys()},
          data:{expected_context_revision:second.data.context.context_revision}});
        assert.equal(denied.status(),409);
        await expect(customer.getByRole('heading',{name:'Nhân viên đã tiếp nhận'})).toBeVisible({timeout:45000});
        await callHome.click();
        await expect(customer).toHaveURL(/[/]customer[/]call$/);
        await expect(customer.locator('[data-frame="C1"]')).toBeVisible();
        await expect(customer.getByRole('region',{name:'Trợ lý đặt xe'}).getByText('Nhân viên đã tiếp nhận',{exact:true})).toBeVisible();
        await expect(btn(customer,'Gửi vị trí hiện tại')).toHaveCount(0);
        await supportHeader.click();
        await expect(customer.getByRole('heading',{name:'Nhân viên đã tiếp nhận'})).toBeVisible();
        mark('Gọi trợ lý returns to /customer/call during WAITING and CLAIMED; both resume support from the header');
        await shots(customer,'H1-claimed');
        await winner.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'O2-entry.png')});
        await customer.context().grantPermissions(['geolocation'], { origin: ui });
        await customer.context().setGeolocation({ latitude: 21.0286, longitude: 105.8523, accuracy: 12 });
        const shared=await tap(customer,'Gửi vị trí hiện tại','/location',200);
        assert.equal(shared.data.accuracy_m,12);
        await expect(customer.getByText('Đã gửi vị trí',{exact:true})).toBeVisible();
        await expect(winner.getByText(/Vị trí khách đã chia sẻ/i).first()).toBeVisible({timeout:15000});
        assert.equal((await loser.request.get(endpoint+'/handoffs/'+id,{headers:loserAuth})).status(),404);
        const beforeMap=(await (await customer.request.get(endpoint+'/handoffs/'+id,{headers:customerAuth})).json()).data;
        assert.equal(beforeMap.context.route.pickup,null);
        assert.equal(beforeMap.context.route.dropoff,null);
        assert.equal(beforeMap.context.context_revision,second.data.context.context_revision);
        if (process.env.GSM_INTEGRATION_FIXTURE_MAP_STYLE === '1') {
          const operatorMap=winner.getByRole('region',{name:'Bản đồ hành trình'});
          await expect(operatorMap.locator('.map-point-label.shared')).toBeVisible({timeout:20000});
          await expect(operatorMap.locator('.map-point-label.pickup, .map-point-label.dropoff')).toHaveCount(0);
          await expect(operatorMap).not.toHaveAttribute('data-rendered-route',/.+/);
          await expect(loser.locator('.map-point-label.shared')).toHaveCount(0);
        }
        await btn(customer,'Xem vị trí và hành trình').click();
        const map=customer.getByRole('dialog',{name:'Vị trí và hành trình'});
        await expect(map.locator('.support-map-points').getByText('Vị trí khách đã chia sẻ')).toBeVisible();
        await btn(winner,'Chỉnh sửa tuyến').click();
        for (const [slot,query] of [['PICKUP','Diem A'],['DROPOFF','Diem B']]) {
          const {candidate}=await saveOperatorStop(winner,slot,query);
          await expect(map.getByText(candidate.label,{exact:true}).first()).toBeVisible({timeout:35000});
          await expect(customer.locator('.support-route-points').getByText(candidate.label,{exact:true})).toBeAttached();
        }
        if (process.env.GSM_VERIFY_MAP_CANVAS === '1') {
          for (const [theme,label] of [['dark','Tối'],['light','Sáng']]) {
            await map.getByRole('button',{name:'Đóng bản đồ'}).click();
            await btn(customer,label).click();
            await expect(customer.locator('html')).toHaveAttribute('data-theme',theme);
            await expect(customer.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
            await btn(customer,'Xem vị trí và hành trình').click();
            await expect(map.locator('.vietmapgl-canvas')).toBeVisible({timeout:20000});
            await expect(map.locator('.vietmapgl-ctrl-attrib-inner')).toContainText(/VIETMAP/i);
            for (const slot of ['pickup','dropoff','shared']) await expect(map.locator('.map-point-label.'+slot)).toBeVisible();
            await expect.poll(() => map.locator('.map-point-label.pickup').evaluate(label => {
              const pick = label.getBoundingClientRect();
              const pin = label.closest('.route-map').querySelector('.map-point-label.shared').parentElement;
              const shared = (pin.querySelector('svg') || pin).getBoundingClientRect();
              return Math.min(shared.right, pick.right) <= Math.max(shared.left, pick.left) ||
                Math.min(shared.bottom, pick.bottom) <= Math.max(shared.top, pick.top);
            }), { message: 'Shared pin glyph clears the pickup label' }).toBe(true);
            await expect.poll(() => map.locator('.map-point-label.shared').evaluate(label => {
              const text = label.getBoundingClientRect();
              const map = label.closest('.route-map').getBoundingClientRect();
              return text.left >= map.left && text.right <= map.right && text.bottom <= map.bottom;
            }), { message: 'Shared location label fits within the map viewport' }).toBe(true);
            await expect(map.getByRole('region',{name:'Bản đồ hành trình'})).not.toHaveAttribute('data-rendered-route',/.+/);
            await customer.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'H1-map-'+theme+'.png'),animations:'disabled'});
          }
          mark('QA H1: VietMap canvas and all three pins in light and dark; no route without a quote');
        }
        await map.getByRole('button',{name:'Đóng bản đồ'}).click();
        mark('QA H1/O2: browser location received by assigned operator only; both saved address candidates reach the customer and open dialog without reload');
        const resolved=await tap(winner,'Trả về AI','/resolve',200);
        assert.equal(resolved.data.status,'RESOLVED');
        await expect(customer.getByRole('heading',{name:'Hỗ trợ đã kết thúc'})).toBeVisible({timeout:35000});
        const afterResolve=(await (await customer.request.get(endpoint+'/handoffs/'+id,{headers:customerAuth})).json()).data;
        assert.equal(afterResolve.shared_location,undefined);
        const requestAgain=btn(customer,'Gặp nhân viên hỗ trợ');
        await expect(requestAgain).toBeEnabled();
        const race=await tap(customer,'Gặp nhân viên hỗ trợ','/handoffs',201);
        const raceId=race.data.handoff_request_id;
        const [claim,withdraw]=await Promise.all([
          operator.request.post(endpoint+'/operator/handoffs/'+raceId+'/claim',{headers:{...operatorAuth,...keys()}}),
          customer.request.post(endpoint+'/handoffs/'+raceId+'/withdraw',{headers:{...customerAuth,...keys()},
            data:{expected_context_revision:race.data.context.context_revision}}),
        ]);
        assert.deepEqual([claim.status(),withdraw.status()].sort(),[200,409]);
        const finalTicket=await customer.request.get(endpoint+'/handoffs/'+raceId,{headers:customerAuth});
        assert.equal((await finalTicket.json()).data.status,claim.status()===200?'CLAIMED':'CANCELLED');
        if (claim.status()===200) {
          const closed=await operator.request.post(endpoint+'/operator/handoffs/'+raceId+'/resolve',{
            headers:{...operatorAuth,...keys()},data:{outcome:'END_CALL',resolution_note:''},
          });
          assert.equal(closed.status(),200);
        }
        assert.equal(ctrl('count',callId),'0');
        mark('QA H1/O1: one withdraw on double-click, two operators 200/409, assignment gates workspace, customer polls CLAIMED/RESOLVED, zero bookings');
        if (process.env.GSM_INTEGRATION_RECORD === '1') {
          const recorded = winner.video();
          await winner.close();
          await recorded?.saveAs(path.join(process.env.GSM_INTEGRATION_OUTPUT,'handoff-operator.webm'));
        }
      } finally {
        await contender.close();
        await operator.close();
      }
    });
    await scenario('handoff',async p=>{
      const auth=await login(p,'CUSTOMER','CUSTOMER');
      const op=await fresh(process.env.GSM_INTEGRATION_RECORD === '1');
      const verifyMap=async (count, profile)=>{
        if (process.env.GSM_VERIFY_MAP_CANVAS !== '1') return;
        const map=op.getByRole('region',{name:'Bản đồ VietMap'});
        await expect(map.locator('.vietmapgl-canvas')).toBeVisible({timeout:20000});
        await expect(map.locator('.vietmapgl-ctrl-attrib-inner')).toContainText(/VIETMAP/i);
        await expect(map.locator('.map-point-label')).toHaveCount(count,{timeout:20000});
        const layer=op.getByRole('region',{name:'Bản đồ hành trình'});
        if (profile) await expect(layer).toHaveAttribute('data-rendered-route',profile,{timeout:20000});
        else await expect(layer).not.toHaveAttribute('data-rendered-route',/.+/);
      };
      const capture=async (page, frame, controls, verify=async () => {})=>{
        const original=page.viewportSize();
        try {
          for (const [width,height] of [[1366,768],[1440,900]]) {
            await page.setViewportSize({width,height});
            for (const [theme,label] of [['light','Sáng'],['dark','Tối']]) {
              await btn(page,label).click();
              const root=page.locator('html');
              await expect(root).toHaveAttribute('data-theme',theme);
              await expect(root).not.toHaveClass(/theme-reveal|theme-fallback/);
              await verify();
              for (const control of controls) await expect(btn(page,control)).toBeInViewport({ratio:1});
              const sizes=await page.evaluate(() => {
                const { clientWidth, clientHeight, scrollWidth, scrollHeight } = document.scrollingElement;
                return { clientWidth, clientHeight, scrollWidth, scrollHeight };
              });
              if (controls.length) {
                assert.equal(sizes.scrollWidth,sizes.clientWidth,frame+' has document horizontal overflow');
                assert.equal(sizes.scrollHeight,sizes.clientHeight,frame+' has document vertical overflow');
              }
              console.log(JSON.stringify({frame,theme,...sizes}));
              const suffix=width===1366?'':'-'+width+'x'+height;
              await expect(page.locator('vite-error-overlay')).toHaveCount(0);
              await page.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,frame+'-'+theme+suffix+'.png'),animations:'disabled'});
            }
          }
        } finally {
          await page.setViewportSize(original);
        }
      };
      try {
        const operator=await login(op,'OPERATOR','OPERATOR');
        const id=await start(p,false);
        const first=await tap(p,'Gặp nhân viên hỗ trợ','/handoffs',201);
        const h1=first.data.handoff_request_id;
        assert.equal(first.data.status,'WAITING');
        assert.equal((await op.request.get(endpoint+'/calls/'+id,{headers:operator})).status(),404);
        const withdrawn=await tap(p,'Rút yêu cầu hỗ trợ','/withdraw',200);
        assert.equal(withdrawn.data.handoff_request_id,h1);
        assert.equal(withdrawn.data.status,'CANCELLED');
        const after=await p.request.get(endpoint+'/calls/'+id,{headers:auth});
        const snapshot=(await after.json()).data;
        assert.equal(snapshot.status,'ACTIVE');
        assert.ok(snapshot.audio_epoch > 0);
        mark('UI withdraw WAITING, call ACTIVE with fresh audio epoch; operator denied before claim');
        await refreshQueue(op);
        await expect(claimButton(op,h1)).toHaveCount(0);
        const second=await tap(p,'Gặp nhân viên hỗ trợ','/handoffs',201);
        const h2=second.data.handoff_request_id;
        assert.equal(second.data.context.route.pickup,null);
        assert.equal(second.data.context.route.dropoff,null);
        const customerWrites=watchRideWrites(p);
        await refreshQueue(op);
        if (mode === 'pilot-fixture') await capture(op,'assisted-O1',['Nhận hỗ trợ']);
        const acquired=await claim(op,h2);
        assert.equal(acquired.data.handoff_request_id,h2);
        assert.equal(acquired.data.status,'CLAIMED');
        const identity=async (page, headers) => {
          const result=await page.request.get(endpoint+'/auth/me',{headers});
          assert.equal(result.status(),200);
          return (await result.json()).data;
        };
        const [customerIdentity,operatorIdentity]=await Promise.all([identity(p,auth),identity(op,operator)]);
        assert.equal(customerIdentity.role,'CUSTOMER');
        assert.equal(operatorIdentity.role,'OPERATOR');
        assert.notEqual(customerIdentity.user_id,operatorIdentity.user_id);
        assert.equal(acquired.data.operator_id,operatorIdentity.user_id);
        const workspace=op.getByRole('heading',{name:'Hỗ trợ khách hàng'});
        await expect(workspace).toBeVisible();
        if (process.env.GSM_INTEGRATION_RESTORE_WEB === '1') {
          await op.reload();
          await expect(workspace).toBeVisible();
          await op.goto(ui+'/operator/calls/'+h2);
          await expect(workspace).toBeVisible();
        }
        assert.equal((await op.request.get(endpoint+'/calls/'+id,{headers:operator})).status(),200);
        const denied=await p.request.post(endpoint+'/handoffs/'+h2+'/withdraw',{headers:{...auth,...keys()},
          data:{expected_context_revision:second.data.context.context_revision}});
        assert.equal(denied.status(),409);
        if (mode === 'pilot-fixture') {
          const routeConsent='Khách đã xác nhận hai điểm';
          const bookingConsent='Khách đã đồng ý · Đặt xe';
          const quoteLabel='Lấy báo giá cho khách';
          const support=p.locator('.human-wait-context');
          const assertRouteConsent=async revision => {
            const url=endpoint+'/handoffs/'+h2;
            const snapshots=await Promise.all([p.request.get(url,{headers:auth}),op.request.get(url,{headers:operator})]);
            for (const snapshot of snapshots) {
              assert.equal(snapshot.status(),200);
              assert.equal((await snapshot.json()).data.context.operator_route_consent_revision,revision);
            }
          };
          await expect(p.getByRole('heading',{name:'Nhân viên đã tiếp nhận'})).toBeVisible({timeout:35000});
          await expectPassiveSupport(p,customerWrites);
          await expect(btn(op,quoteLabel)).toBeHidden();
          await btn(op,'Chỉnh sửa tuyến').press('Enter');
          const saveStop=async (slot,query,index=0) => {
            const {candidate,revision}=await saveOperatorStop(op,slot,query,index);
            await expect(support.getByText(candidate.label,{exact:true}).first()).toBeVisible({timeout:35000});
            return {candidate,revision};
          };
          await expect(op.getByText('Nội dung cuộc trò chuyện',{exact:true})).toHaveCount(0);
          await expect(op.getByText('Ngữ cảnh khách',{exact:true})).toHaveCount(0);
          await expect(btn(op,'Cập nhật ngữ cảnh')).toHaveCount(0);
          const {revision:pickupRevision}=await saveStop('PICKUP','Diem A');
          const {revision:draftRevision}=await saveStop('DROPOFF','Diem B');
          assert.ok(draftRevision > pickupRevision);
          await capture(op,'assisted-O2-edit',['Kết thúc cuộc gọi'],async () => {
            for (const name of ['Điểm đón','Điểm đến']) {
              const field=op.getByRole('combobox',{name,exact:true});
              await expect(field).toBeEditable();
              await expect(field).toBeInViewport({ratio:1});
            }
          });
          await expectPassiveSupport(p,customerWrites);
          await btn(p,'Xem vị trí và hành trình').click();
          const map=p.getByRole('dialog',{name:'Vị trí và hành trình'});
          for (const label of ['Diem A (fixture)','Diem B (fixture)']) {
            await expect(map.getByText(label,{exact:true}).first()).toBeVisible();
          }
          if (process.env.GSM_VERIFY_MAP_CANVAS === '1') {
            await expect(map.locator('.map-point-label.pickup')).toBeVisible();
            await expect(map.locator('.map-point-label.dropoff')).toBeVisible();
          }
          await btn(map,'Đóng bản đồ').click();
          await expect(btn(op,quoteLabel)).toBeHidden();
          const route=await tap(op,routeConsent,'/operator/handoffs/'+h2+'/route-confirmations',200);
          assert.deepEqual(route.request.postDataJSON(),{expected_context_revision:draftRevision,verbal_consent:true});
          assert.ok(route.data.context_revision > draftRevision);
          assert.equal(route.data.state_snapshot.route.confirmed,true);
          await assertRouteConsent(route.data.context_revision);
          const firstQuote=await tap(op,quoteLabel,'/quotes',201);
          assert.equal(firstQuote.data.context_revision,route.data.context_revision);
          await expectPassiveSupport(p,customerWrites);
          const oldOption=firstQuote.data.options.find(option => option.vehicle_ready);
          assert.ok(oldOption);
          await tap(op,new RegExp(oldOption.service_name),'/confirmation-requests',201);
          await expect(btn(op,bookingConsent)).toBeEnabled();
          // A route edit invalidates the pending confirmation. Repeat the verbal
          // confirmation for the new pair before requesting a fresh quote.
          if (!await op.getByRole('combobox',{name:'Điểm đến',exact:true}).isVisible()) await btn(op,'Chỉnh sửa tuyến').click();
          const {candidate:chosenDropoff}=await saveStop('DROPOFF','Cho trung ten',1);
          await expect(btn(op,bookingConsent)).toBeHidden();
          await expect(btn(op,quoteLabel)).toBeHidden();
          assert.equal(ctrl('count',id),'0');
          const changedRoute=await tap(op,routeConsent,'/operator/handoffs/'+h2+'/route-confirmations',200);
          assert.ok(changedRoute.data.context_revision > route.data.context_revision);
          await assertRouteConsent(changedRoute.data.context_revision);
          const freshQuote=await tap(op,quoteLabel,'/quotes',201);
          assert.notEqual(freshQuote.data.quote_id,firstQuote.data.quote_id);
          assert.equal(freshQuote.data.context_revision,changedRoute.data.context_revision);
          assert.deepEqual(freshQuote.data.options.map(item => item.service_type_code).sort(),['BIKE','CAR5','CAR7','ECO']);
          for (const item of freshQuote.data.options) {
            await expect(btn(op,new RegExp(item.service_name))).toBeEnabled();
          }
          const option=freshQuote.data.options.find(item => item.vehicle_ready);
          assert.ok(option);
          const prepared=await tap(op,new RegExp(option.service_name),'/confirmation-requests',201);
          assert.equal(prepared.data.selected_option_id,option.option_id);
          const price=option.fare_vnd.toLocaleString('vi-VN');
          await expect(support).toContainText('Giá nhân viên đọc lại',{timeout:35000});
          await expect(support).toContainText(price);
          await expectPassiveSupport(p,customerWrites);
          await capture(op,'assisted-O2-ready',[bookingConsent,'Kết thúc cuộc gọi'],() => verifyMap(2,option.vehicle_category==='MOTORBIKE'?'vietmap/motorcycle':'vietmap/car'));
          let bookingPosts=0;
          op.on('request', request => {
            if (request.method()==='POST' && request.url()===endpoint+'/operator/handoffs/'+h2+'/bookings') bookingPosts++;
          });
          const received=response(op,'/operator/handoffs/'+h2+'/bookings');
          await btn(op,bookingConsent).evaluate(button => { button.click(); button.click(); });
          const booking=await received;
          assert.equal(booking.status(),201);
          const {data:booked}=await booking.json();
          assert.equal(booked.confirmation_request_id,prepared.data.confirmation_request_id);
          assert.equal(booked.status,'CONFIRMED');
          assert.deepEqual(booking.request().postDataJSON(),{
            confirmation_request_id:prepared.data.confirmation_request_id,
            expected_context_revision:changedRoute.data.context_revision,
            verbal_consent:true,
          });
          const replay=await op.request.post(booking.url(),{
            headers:{...operator,'Idempotency-Key':booking.request().headers()['idempotency-key']},
            data:booking.request().postDataJSON(),
          });
          assert.equal(replay.status(),201);
          assert.equal(replay.headers()['idempotency-replayed'],'true');
          assert.deepEqual((await replay.json()).data,booked);
          assert.equal(ctrl('count',id),'1');
          assert.equal(bookingPosts,1);
          const proofs=JSON.parse(ctrl('proof',id)).filter(event => event.event_type==='internal.operator.verbal_consent');
          assert.deepEqual(proofs.map(event => event.channel),['OPERATOR_VERBAL','OPERATOR_VERBAL','OPERATOR_VERBAL']);
          await expect(op.locator('[data-frame="O2"]')).toContainText(booked.booking_code);
          await expect(support).toContainText('Đã xác nhận · '+booked.booking_code,{timeout:35000});
          await expect(support).toContainText('Giá chốt');
          await expect(support).toContainText(price);
          await expectPassiveSupport(p,customerWrites);
          await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'assisted-H1-confirmed.png')});
          const history=endpoint+'/bookings?booking_code='+encodeURIComponent(booked.booking_code);
          const customerHistory=await p.request.get(history,{headers:auth});
          assert.equal(customerHistory.status(),200);
          const {data:owned}=await customerHistory.json();
          assert.deepEqual(owned.items.map(item => item.booking_id),[booked.booking_id]);
          assert.equal((await op.request.get(history,{headers:operator})).status(),403);
          const trips=await fresh();
          const outsider=await fresh();
          try {
            await login(trips,'CUSTOMER','CUSTOMER');
            await trips.getByRole('link',{name:'Chuyến của tôi',exact:true}).click();
            const row=btn(trips,'Xem chi tiết '+booked.booking_code);
            await expect(row).toBeEnabled();
            await row.press('Enter');
            const details=trips.getByRole('article',{name:'Chi tiết booking'});
            const code=details.getByRole('heading',{name:booked.booking_code,exact:true});
            const checkDetail=async () => {
              await expect(code).toBeVisible();
              const route=details.getByRole('region',{name:'Hành trình'});
              await expect(route.getByText('Diem A (fixture)',{exact:true}).first()).toBeVisible();
              await expect(route.getByText(chosenDropoff.label,{exact:true}).first()).toBeVisible();
              const header=details.locator('.desktop-detail-head');
              await expect(header.getByText('Đã xác nhận',{exact:true})).toBeVisible();
              await expect(header.getByText('Đã hoàn tất',{exact:true})).toHaveCount(0);
              await expect(header.getByText(price+' đ',{exact:true})).toBeVisible();
              const vehicle=details.locator('.trip-vehicle-details');
              if (await vehicle.getAttribute('open')===null) {
                await vehicle.getByText('Thông tin xe và người đi',{exact:true}).click();
              }
              await expect(vehicle.getByText(option.service_name,{exact:true})).toBeVisible();
            };
            await checkDetail();
            await trips.reload();
            await checkDetail();
            await capture(trips,'assisted-C9',[]);
            process.env.GSM_SEED_CUSTOMER2_EMAIL='test-customer-2@example.test';
            process.env.GSM_SEED_CUSTOMER2_PASSWORD=process.env.GSM_SEED_CUSTOMER_PASSWORD;
            ctrl('second-customer',process.env.GSM_SEED_CUSTOMER2_EMAIL);
            const outsiderAuth=await login(outsider,'CUSTOMER2','CUSTOMER');
            await outsider.getByRole('link',{name:'Chuyến của tôi',exact:true}).click();
            await expect(outsider.getByRole('region',{name:'Danh sách booking'})).toBeVisible();
            await expect(btn(outsider,'Xem chi tiết '+booked.booking_code)).toHaveCount(0);
            const outsideList=await outsider.request.get(history,{headers:outsiderAuth});
            assert.equal(outsideList.status(),200);
            assert.deepEqual((await outsideList.json()).data.items,[]);
            assert.equal((await outsider.request.get(endpoint+'/bookings/'+booked.booking_id,{headers:outsiderAuth})).status(),404);
          } finally { await Promise.all([trips.close(),outsider.close()]); }
          mark('operator-only route and booking from blank draft, stale quote cleared after update, replay returns same booking and customer history owns one confirmed trip');
        }
        const resolved=await tap(op,'Trả về AI','/resolve',200);
        assert.equal(resolved.data.status,'RESOLVED');
        assert.equal((await op.request.get(endpoint+'/calls/'+id,{headers:operator})).status(),404);
        await expect(p.getByRole('heading',{name:'Hỗ trợ đã kết thúc'})).toBeVisible({timeout:35000});
        await expect(op).toHaveURL(/[/]operator[/]queue$/);
        if (process.env.GSM_INTEGRATION_RESTORE_WEB === '1') {
          await op.goto(ui+'/operator/calls/'+h2);
          await expect(op.getByRole('alert')).toContainText('không còn được phân công');
          await expect(op.locator('[data-frame="O2"]')).toHaveCount(0);
          await expect(op.locator('.vietmapgl-canvas')).toHaveCount(0);
          await op.context().clearCookies();
          await op.reload();
          await expect(op).toHaveURL(/[/]login$/);
        }
        mark('operator UI queue, claim and resolve; context granted only during assignment; claimed withdraw 409');
      } finally {
        const recorded=op.video();
        await op.close();
        if (recorded) await recorded.saveAs(path.join(process.env.GSM_INTEGRATION_OUTPUT,'operator-workspace.webm'));
      }
    });
    if (mode === 'pilot-fixture') await scenario('handoff-inherited-route',async customer => {
      const op=await fresh();
      try {
        const [auth,operator]=await Promise.all([login(customer,'CUSTOMER','CUSTOMER'),login(op,'OPERATOR','OPERATOR')]);
        const callId=await start(customer);
        await candidates(customer);
        const {data:initial}=await quote(customer);
        const eco=initial.options.find(option => option.service_type_code==='ECO');
        assert.ok(eco);
        const request=await tap(customer,'Gặp nhân viên hỗ trợ','/handoffs',201);
        const id=request.data.handoff_request_id;
        const customerWrites=watchRideWrites(customer);
        await refreshQueue(op);
        await claim(op,id);
        const option=btn(op,new RegExp(eco.service_name));
        const routeConsent='Khách đã xác nhận hai điểm';
        await expect(btn(op,routeConsent)).toBeEnabled();
        await expect(option).toBeHidden();
        await expectPassiveSupport(customer,customerWrites);
        const confirmation=await tap(op,routeConsent,'/operator/handoffs/'+id+'/route-confirmations',200);
        assert.equal(confirmation.data.context_revision,initial.context_revision);
        const support=await op.request.get(endpoint+'/handoffs/'+id,{headers:operator});
        assert.equal(support.status(),200);
        const {data:{context}}=await support.json();
        assert.equal(context.operator_route_consent_revision,initial.context_revision);
        assert.equal(context.quote_id,initial.quote_id);
        const originalQuote=await op.request.get(endpoint+'/quotes/'+initial.quote_id,{headers:operator});
        assert.equal(originalQuote.status(),200);
        const {data:preserved}=await originalQuote.json();
        assert.equal(preserved.expires_at,initial.expires_at);
        await expect(option).toBeEnabled();
        await tap(op,new RegExp(eco.service_name),'/confirmation-requests',201);
        await expect(btn(op,'Khách đã đồng ý · Đặt xe')).toBeEnabled();
        await expectPassiveSupport(customer,customerWrites);
        assert.equal(ctrl('count',callId),'0');
        await tap(op,'Trả về AI','/resolve',200);
        await expect(customer.getByRole('heading',{name:'Hỗ trợ đã kết thúc'})).toBeVisible({timeout:35000});
        mark('inherited confirmed route requires operator readback; existing quote id and expiry retained, no customer action or booking');
      } finally { await op.close(); }
    });
    if (mode === 'pilot-fixture') await scenario('support-location-lifecycle',async customer=>{
      const operator=await fresh();
      let release;
      try {
        const [customerAuth, operatorAuth]=await Promise.all([
          login(customer,'CUSTOMER','CUSTOMER'),login(operator,'OPERATOR','OPERATOR'),
        ]);
        const callId=await start(customer);
        const ticket=(await tap(customer,'Gặp nhân viên hỗ trợ','/handoffs',201)).data;
        const ticketPath=endpoint+'/handoffs/'+ticket.handoff_request_id;
        const sharePath=ticketPath+'/location';
        const detail=async (p, headers) => (await (await p.request.get(ticketPath,{headers})).json()).data;
        const share=btn(customer,'Gửi vị trí hiện tại');
        const map=customer.getByRole('dialog',{name:'Vị trí và hành trình'});
        let posts=0;
        let createdCalls=0;
        let pickupLookups=0;
        customer.on('request', request => {
          if (request.method() !== 'POST') return;
          if (request.url() === sharePath) posts++;
          if (request.url() === endpoint+'/calls') createdCalls++;
          if (request.url().endsWith('/location-candidates')) pickupLookups++;
        });
        await customer.context().setGeolocation({latitude:21.0286,longitude:105.8523,accuracy:12});
        await customer.evaluate(() => Object.defineProperty(navigator.geolocation,'getCurrentPosition',{
          configurable:true,value:(_success,error) => error({code:1}),
        }));
        await share.click();
        await expect(customer.getByText(/Chưa được cấp quyền vị trí/)).toBeVisible();
        assert.equal(posts,0);
        assert.equal((await detail(customer,customerAuth)).shared_location ?? null,null);
        await customer.evaluate(() => Object.defineProperty(navigator.geolocation,'getCurrentPosition',{
          configurable:true,value:success => {
            window.deliverHeldGps = () => success({
              coords:{latitude:21.0286,longitude:105.8523,accuracy:12},timestamp:Date.now(),
            });
          },
        }));
        await share.click();
        await expect(btn(customer,'Đang lấy vị trí…')).toBeDisabled();
        const supportHeader=customer.locator('#handoff-header-button');
        await supportHeader.click();
        await expect(customer.locator('[data-frame="C1"]')).toBeVisible();
        await customer.evaluate(() => { window.deliverHeldGps(); delete window.deliverHeldGps; });
        await supportHeader.click();
        await expect(share).toBeEnabled();
        assert.equal(posts,0);
        await customer.evaluate(() => Object.defineProperty(navigator.geolocation,'getCurrentPosition',{
          configurable:true,value:success => success({
            coords:{latitude:21.0286,longitude:105.8523,accuracy:12},timestamp:Date.now()-180000,
          }),
        }));
        await share.click();
        await expect(customer.getByText('Không lấy được vị trí — Thử lại')).toBeVisible();
        assert.equal(posts,0);
        const stale=await customer.request.post(sharePath,{headers:customerAuth,data:{
          share_id:randomUUID(),lat:21.0286,lng:105.8523,accuracy_m:12,measured_at_ms:Date.now()-180000,
        }});
        assert.equal(stale.status(),422);
        assert.equal((await stale.json()).error.code,'INVALID_LOCATION');
        assert.equal((await detail(customer,customerAuth)).shared_location ?? null,null);
        await customer.evaluate(() => { delete navigator.geolocation.getCurrentPosition; });
        await customer.context().grantPermissions(['geolocation'],{origin:ui});
        const shared=(await tap(customer,'Gửi vị trí hiện tại','/location',200)).data;
        const remembered=await customer.evaluate(() => JSON.parse(sessionStorage.getItem('gsm08:active-support')));
        assert.deepEqual(Object.keys(remembered).sort(),['actorId','callId','handoffId']);
        assert.equal(remembered.callId,callId);
        assert.equal(remembered.handoffId,ticket.handoff_request_id);
        const openMap=btn(customer,'Xem vị trí và hành trình');
        let resumeRestore;
        const restorePaused=new Promise(resolve=>{resumeRestore=resolve;});
        const pauseRestore=async route=>{
          if (route.request().method()==='GET') await restorePaused;
          await route.continue();
        };
        await customer.route(ticketPath,pauseRestore);
        try {
          await customer.reload();
          await openMap.click();
          await expect(map).toBeVisible();
        } finally {
          resumeRestore();
        }
        await expect(customer.getByRole('heading',{name:'Đang chờ nhân viên hỗ trợ'})).toBeVisible({timeout:15000});
        await expect(map).toBeVisible();
        await expect(map.locator('.support-map-points').getByText('Vị trí khách đã chia sẻ',{exact:true})).toBeVisible();
        await customer.unroute(ticketPath,pauseRestore);
        await btn(map,'Đóng bản đồ').click();
        assert.equal(createdCalls,0);
        assert.equal(pickupLookups,0);
        assert.equal((await detail(customer,customerAuth)).shared_location.share_id,shared.share_id);
        assert.equal((await operator.request.get(ticketPath,{headers:operatorAuth})).status(),404);
        await refreshQueue(operator);
        await claim(operator,ticket.handoff_request_id);
        assert.equal((await detail(operator,operatorAuth)).shared_location.share_id,shared.share_id);
        let intercepted;
        const arrived=new Promise(resolve=>{intercepted=resolve;});
        const hold=new Promise(resolve=>{release=resolve;});
        await customer.route(sharePath,async route=>{
          if (route.request().method() !== 'POST') return route.continue();
          intercepted();
          await hold;
          await route.continue();
        });
        const inFlight=response(customer,'/location');
        await share.click();
        await Promise.race([arrived,inFlight.then(()=>{throw new Error('Location POST was not held');})]);
        await openMap.click();
        await expect(map).toBeVisible();
        await btn(operator,'Kết thúc cuộc gọi').click();
        await tap(operator,'Xác nhận kết thúc','/resolve',200);
        release();
        const late=await inFlight;
        assert.equal(late.status(),409);
        assert.equal((await late.json()).error.code,'CALL_NOT_ACTIVE');
        await expect(map).toBeHidden({timeout:45000});
        await customer.reload();
        await expect(share).toHaveCount(0);
        await expect.poll(() => customer.evaluate(() => sessionStorage.getItem('gsm08:active-support'))).toBe(null);
        assert.equal((await detail(customer,customerAuth)).shared_location,undefined);
        assert.equal((await operator.request.get(ticketPath,{headers:operatorAuth})).status(),404);
        assert.equal(ctrl('count',callId),'0');
        mark('support GPS permission denial sends zero POSTs; stale timestamp 422; reload restores a fresh fix; end during POST rejects the late fix and clears access');
      } finally {
        release?.();
        await operator.close();
      }
    });
    if (mode === 'pilot-fixture') await scenario('support-live-location',async customer => {
      const operator=await fresh();
      try {
        await customer.addInitScript(() => {
          let nextId=0;
          const watchers=new Map();
          window.qaGps={
            active:[],
            started:0,
            cleared:[],
            deliver(id,latitude,longitude,accuracy) {
              watchers.get(id)?.success({coords:{latitude,longitude,accuracy},timestamp:Date.now()});
            },
            deny(id) { watchers.get(id)?.error({code:1}); },
          };
          Object.defineProperty(navigator.geolocation,'watchPosition',{
            value:(success,error) => {
              const id=++nextId;
              watchers.set(id,{success,error});
              window.qaGps.started++;
              window.qaGps.active.push(id);
              return id;
            },
          });
          Object.defineProperty(navigator.geolocation,'clearWatch',{
            value:id => {
              window.qaGps.cleared.push(id);
              window.qaGps.active=window.qaGps.active.filter(active => active!==id);
            },
          });
        });
        const [auth,operatorAuth]=await Promise.all([login(customer,'CUSTOMER','CUSTOMER'),login(operator,'OPERATOR','OPERATOR')]);
        const callId=await start(customer);
        const waiting=(await tap(customer,'Gặp nhân viên hỗ trợ','/handoffs',201)).data;
        const ticketPath=endpoint+'/handoffs/'+waiting.handoff_request_id;
        const sharePath=ticketPath+'/location';
        const startLive=btn(customer,'Chia sẻ vị trí trực tiếp');
        const stopLive=btn(customer,'Dừng chia sẻ trực tiếp');
        assert.equal(await customer.evaluate(() => window.qaGps.started),0);
        await refreshQueue(operator);
        await claim(operator,waiting.handoff_request_id);
        await expect(startLive).toBeEnabled({timeout:15000});
        assert.equal(await customer.evaluate(() => window.qaGps.started),0);
        const detail=async (page,headers) => {
          const result=await page.request.get(ticketPath,{headers});
          assert.equal(result.status(),200);
          return (await result.json()).data;
        };
        const active=() => customer.evaluate(() => window.qaGps.active);
        let posts=0;
        customer.on('request',request => { if (request.method()==='POST' && request.url()===sharePath) posts++; });
        await startLive.click();
        await expect.poll(active).toEqual([1]);
        await customer.evaluate(() => window.qaGps.deny(1));
        await expect.poll(active).toEqual([]);
        await expect(customer.getByText(/Chưa được cấp quyền vị trí/).first()).toBeVisible();
        assert.equal(posts,0);
        assert.equal((await detail(operator,operatorAuth)).shared_location ?? null,null);
        const baseline=(await detail(operator,operatorAuth)).context;
        await startLive.click();
        await expect(stopLive).toBeVisible();
        await expect.poll(active).toEqual([2]);
        let lastFix;
        for (const [lat,lng,accuracy] of [[21.0286,105.8523,12],[21.0340,105.8580,19]]) {
          const accepted=response(customer,'/location');
          await customer.evaluate(([lat,lng,accuracy]) => window.qaGps.deliver(2,lat,lng,accuracy),[lat,lng,accuracy]);
          const result=await accepted;
          assert.equal(result.status(),200);
          const {data}=await result.json();
          assert.notEqual(data.share_id,lastFix?.share_id);
          lastFix=data;
          await expect(operator.getByText(new RegExp('Sai số khoảng '+accuracy+' m','i')).first()).toBeVisible({timeout:15000});
          const latest=await detail(operator,operatorAuth);
          assert.deepEqual(
            [latest.shared_location.share_id,latest.shared_location.lat,latest.shared_location.lng,latest.shared_location.accuracy_m],
            [data.share_id,lat,lng,accuracy],
          );
          for (const key of ['route','context_revision','quote_id']) assert.deepEqual(latest.context[key],baseline[key]);
          if (process.env.GSM_VERIFY_MAP_CANVAS==='1') await expect(operator.locator('.map-point-label.shared')).toBeVisible();
        }
        assert.equal(posts,2);
        assert.equal(await customer.evaluate(() => window.qaGps.started),2);
        await stopLive.click();
        await expect.poll(active).toEqual([]);
        await customer.evaluate(() => window.qaGps.deliver(2,21.038,105.866,30));
        await expect(startLive).toBeEnabled();
        assert.equal(posts,2);
        assert.equal((await detail(operator,operatorAuth)).shared_location?.share_id,lastFix.share_id);
        await btn(operator,'Chỉnh sửa tuyến').click();
        const reverse=await tap(operator,'Tìm địa chỉ từ vị trí khách','/location-candidates',200);
        const pickup=reverse.data.candidates[0];
        assert.ok(pickup);
        assert.deepEqual(reverse.request.postDataJSON(),{
          location:{lat:lastFix.lat,lng:lastFix.lng},
          accuracy_m:lastFix.accuracy_m,
          observed_at:new Date(lastFix.measured_at_ms).toISOString(),
          expected_context_revision:baseline.context_revision,
        });
        assert.deepEqual((await detail(operator,operatorAuth)).context.route,baseline.route);
        const locationOptions=operator.getByRole('listbox',{name:'Gợi ý điểm đón'});
        const picked=response(operator,'/route-draft');
        await locationOptions.getByRole('option',{name:pickup.label,exact:true}).click();
        const saved=await picked;
        assert.equal(saved.status(),200);
        assert.equal(saved.request().postDataJSON().candidate_id,pickup.candidate_id);
        const withPickup=(await detail(operator,operatorAuth)).context;
        assert.equal(withPickup.route.pickup.display_address,pickup.address.display_address);
        assert.equal(withPickup.route.pickup.source,'DEVICE_LOCATION');
        assert.ok(withPickup.context_revision>baseline.context_revision);
        await startLive.click();
        await expect.poll(active).toEqual([3]);
        await customer.getByRole('link',{name:'Gọi trợ lý',exact:true}).click();
        await expect.poll(active).toEqual([]);
        await customer.evaluate(() => window.qaGps.deliver(3,21.039,105.867,35));
        await customer.locator('#handoff-header-button').click();
        await expect(startLive).toBeEnabled();
        assert.equal(posts,2);
        await startLive.click();
        await expect.poll(active).toEqual([4]);
        await btn(operator,'Kết thúc cuộc gọi').click();
        await tap(operator,'Xác nhận kết thúc','/resolve',200);
        await expect.poll(active,{timeout:15000}).toEqual([]);
        await customer.evaluate(() => window.qaGps.deliver(4,21.040,105.868,40));
        await expect(startLive).toHaveCount(0);
        assert.equal(posts,2);
        assert.equal((await detail(customer,auth)).shared_location,undefined);
        assert.equal((await operator.request.get(ticketPath,{headers:operatorAuth})).status(),404);
        assert.equal(ctrl('count',callId),'0');
        mark('live GPS permission denied safely; two active updates without operator refresh; stop, switch and close clear the one watch');
      } finally { await operator.close(); }
    });
    if (mode === 'pilot-fixture') await scenario('operator-end',async customer=>{
      const op=await fresh();
      try {
        const [customerAuth,operatorAuth]=await Promise.all([login(customer,'CUSTOMER','CUSTOMER'),login(op,'OPERATOR','OPERATOR')]);
        const callId=await start(customer);
        const requested=await tap(customer,'Gặp nhân viên hỗ trợ','/handoffs',201);
        const id=requested.data.handoff_request_id;
        await refreshQueue(op);
        await claim(op,id);
        const launcher=btn(op,'Kết thúc cuộc gọi');
        await launcher.press('Enter');
        const dialog=op.getByRole('dialog',{name:'Kết thúc cuộc gọi hỗ trợ?'});
        await expect(btn(dialog,'Hủy')).toBeFocused();
        await op.keyboard.press('Escape');
        await expect(dialog).toHaveCount(0);
        await expect(launcher).toBeFocused();
        let posts=0;
        let committed;
        const stored=new Promise(resolve=>{committed=resolve;});
        await op.route('**/operator/handoffs/'+id+'/resolve',async route=>{
          if (route.request().method() !== 'POST') return route.continue();
          posts++;
          const actual=await route.fetch({maxRetries:0});
          committed({status:actual.status(), key:route.request().headers()['idempotency-key']});
          await route.abort('connectionreset');
        });
        await launcher.press('Enter');
        await expect(btn(dialog,'Xác nhận kết thúc')).toBeEnabled();
        await btn(dialog,'Xác nhận kết thúc').evaluate(button=>{button.click();button.click();});
        const timeout=new Promise((_,reject)=>setTimeout(()=>reject(new Error('No resolve commit seen')),10000).unref());
        const original=await Promise.race([stored,timeout]);
        assert.equal(original.status,200);
        assert.ok(original.key);
        await expect(op.getByRole('alert')).toContainText('Chưa xác định');
        assert.equal((await op.request.get(endpoint+'/handoffs/'+id,{headers:operatorAuth})).status(),404);
        const operation=response(op,'/operations/'+original.key,'GET');
        await btn(op,'Kiểm tra kết thúc hỗ trợ').click();
        const operationData=(await (await operation).json()).data;
        assert.equal(operationData.resource_id,id);
        assert.equal(operationData.status,'SUCCEEDED');
        await expect(op).toHaveURL(/[/]operator[/]queue$/);
        assert.equal(posts,1);
        const closed=await customer.request.get(endpoint+'/calls/'+callId,{headers:customerAuth});
        assert.equal((await closed.json()).data.status,'ENDED');
        await expect(customer.getByRole('heading',{name:'Hỗ trợ đã kết thúc'})).toBeVisible();
        mark('O2 Escape cancels and restores focus; double confirmation commits one END_CALL; lost reply reconciles by same key after permission is released');
      } finally { await op.close(); }
    });
    if (mode === 'pilot-fixture') await scenario('operator-backlog', async customer => {
      const context = await browser.newContext({ viewport:{width:1440,height:900} });
      const op = await context.newPage();
      const other = await fresh();
      const relogin = await fresh();
      try {
        process.env.GSM_SEED_OPERATOR2_EMAIL = 'test-operator-2@example.test';
        process.env.GSM_SEED_OPERATOR2_PASSWORD = process.env.GSM_SEED_OPERATOR_PASSWORD;
        ctrl('second-operator', process.env.GSM_SEED_OPERATOR2_EMAIL);
        const [customerAuth, opAuth, otherAuth] = await Promise.all([
          login(customer, 'CUSTOMER', 'CUSTOMER'), login(op, 'OPERATOR', 'OPERATOR'), login(other, 'OPERATOR2', 'OPERATOR'),
        ]);
        const call = await start(customer);
        const requested = await tap(customer, 'Gặp nhân viên hỗ trợ', '/handoffs', 201);
        const id = requested.data.handoff_request_id;
        const metricPath=endpoint+'/operator/handoffs/today';
        const beforeMetric=await op.request.get(metricPath,{headers:opAuth});
        assert.equal(beforeMetric.status(),200);
        const beforeCount=(await beforeMetric.json()).data.resolved_count;
        const notesPath = '/operator/handoffs/' + id + '/notes';
        const noteText = 'Ghi chú tổng hợp QA';
        await refreshQueue(op);
        await claim(op,id);
        let posts = 0;
        op.on('request', req => { if (req.method() === 'POST' && req.url().endsWith(notesPath)) posts++; });
        await op.getByLabel('Thêm ghi chú nội bộ').fill(noteText);
        await btn(op, 'Lưu ghi chú').evaluate(button => { button.click(); button.click(); });
        await expect(op.getByText('Đã lưu ghi chú.')).toBeVisible();
        assert.equal(posts, 1);
        assert.equal((await other.request.get(endpoint + notesPath, { headers: otherAuth })).status(), 404);
        assert.equal((await customer.request.get(endpoint + notesPath, { headers: customerAuth })).status(), 403);
        const snapshot = await customer.request.get(endpoint + '/calls/' + call, { headers: customerAuth });
        assert.equal(snapshot.status(), 200);
        assert.ok(!(await snapshot.text()).includes(noteText));
        const stored = await op.request.get(endpoint + notesPath, { headers: opAuth });
        assert.equal((await stored.json()).data.items.length, 1);
        const reopened = await context.newPage();
        await op.close();
        await reopened.goto(ui + '/operator/queue');
        await reopened.getByRole('link', { name: 'Cuộc gọi đang hỗ trợ', exact: true }).click();
        await btn(reopened, 'Làm mới cuộc gọi đang hỗ trợ').click();
        await reopened.getByRole('listitem').filter({ hasText: '#' + id.slice(0, 8) }).getByRole('link', { name: 'Mở ca' }).click();
        await expect(reopened).toHaveURL(new RegExp('/operator/calls/' + id + '$'));
        const savedNote = reopened.getByRole('region', { name: 'Ghi chú nội bộ' }).getByText(noteText, { exact: true });
        await expect(savedNote, 'saved note after reopening the assignment').toBeVisible({timeout:15000});
        await reopened.reload();
        await expect(savedNote, 'saved note after reloading the workspace').toBeVisible({timeout:15000});
        await login(relogin, 'OPERATOR', 'OPERATOR');
        await relogin.getByRole('link', { name: 'Cuộc gọi đang hỗ trợ', exact: true }).click();
        await expect(relogin.getByRole('listitem').filter({ hasText: '#' + id.slice(0, 8) })).toBeVisible();
        await other.getByRole('link', { name: 'Cuộc gọi đang hỗ trợ', exact: true }).click();
        await expect(other.getByRole('heading', { name: 'Bạn chưa có cuộc gọi nào đang phụ trách' })).toBeVisible();
        await btn(reopened, 'Kết thúc cuộc gọi').click();
        await tap(reopened, 'Xác nhận kết thúc', '/resolve', 200);
        await expect(reopened.locator('dt').filter({hasText:'Đã xử lý hôm nay'}).locator('..').locator('dd')).toHaveText(String(beforeCount+1));
        await reopened.getByRole('link', { name: 'Lịch sử hỗ trợ', exact: true }).click();
        await btn(reopened, 'Làm mới lịch sử hỗ trợ').click();
        await btn(reopened.getByRole('listitem').filter({ hasText: '#' + id.slice(0, 8) }), 'Xem ghi chú').click();
        await expect(savedNote, 'saved note in support history').toBeVisible({timeout:15000});
        await other.getByRole('link', { name: 'Lịch sử hỗ trợ', exact: true }).click();
        await btn(other,'Làm mới lịch sử hỗ trợ').click();
        await expect(other.getByRole('listitem').filter({hasText:'#'+id.slice(0,8)})).toHaveCount(0);
        mark('operator-backlog browser recovery, private persisted note, own history and Vietnam daily metric');
      } finally { await Promise.all([context.close(), other.close(), relogin.close()]); }
    });
    if (!realProvider) await scenario('no-vehicle',async p=>{
      await login(p,'CUSTOMER','CUSTOMER');
      await start(p);
      await candidates(p,'Diem xa');
      const available=ctrl('disable-fleet');
      try {
        const q=await quote(p,409);
        assert.equal(q.error.code,'NO_VEHICLE');
        await expect(p.getByRole('heading',{name:'Chưa tìm được xe'})).toBeVisible();
      } finally {
        ctrl('restore-fleet',available);
      }
      mark('no-vehicle quote: real 409 from simulator feasibility and matching browser error');
    });
    if (!realProvider) await scenario('expiry',async p=>{
      await login(p,'CUSTOMER','CUSTOMER');
      const id=await start(p);
      await candidates(p);
      const q=await quote(p);
      await selectOption(p);
      ctrl('expire',q.data.quote_id);
      const rejected=await tap(p,'Xác nhận đặt xe','/bookings',409);
      assert.equal(rejected.error.code,'QUOTE_EXPIRED');
      assert.equal(ctrl('count',id),'0');
      await expect(p.getByRole('alert')).toBeVisible();
      mark('quote expired in test DB: real 409 on consent, zero booking rows, browser shows rejection');
    });
    if (!realProvider) await scenario('reconcile',async p=>{
      const auth=await login(p,'CUSTOMER','CUSTOMER');
      const id=await start(p);
      await candidates(p);
      await quote(p);
      const c=await selectOption(p);
      let forward;
      const committed = new Promise(resolve => { forward = resolve; });
      await p.route(endpoint+'/bookings',async route=>{
        if (route.request().method()!=='POST') return route.continue();
        try {
          const r=await route.fetch({maxRetries:0});
          forward({status:r.status(),body:await r.json()});
          await route.abort('connectionreset');
        } catch {
          forward({status:0});
          await route.abort().catch(()=>{});
        }
      });
      const started = Date.now();
      await btn(p,'Xác nhận đặt xe').click();
      const timeout = new Promise((_,reject) => setTimeout(() => reject(new Error('Booking reply did not reach the interceptor')),15000).unref());
      const actual=await Promise.race([committed,timeout]);
      assert.equal(actual.status,201);
      await p.context().setOffline(true);
      assert.equal(ctrl('count',id),'1');
      const modal = p.getByRole('dialog', {name:'Đang kiểm tra chuyến đã được tạo chưa'});
      await expect(modal).toBeVisible({timeout:30000});
      const feedbackMs = Date.now() - started;
      assert.ok(feedbackMs <= 30000);
      const map = p.locator('.radar-field');
      const mapPosition = () => map.evaluate(node => {
        const {x,y,width,height} = node.getBoundingClientRect();
        return {x:x+scrollX,y:y+scrollY,width,height};
      });
      const before = await mapPosition();
      await btn(p,'Ở lại trang').click();
      await expect(btn(p,'Kiểm tra kết quả')).toBeFocused();
      await p.getByRole('link',{name:'Chuyến của tôi',exact:true}).click();
      await expect(modal).toBeVisible();
      await expect(p.getByRole('dialog')).toHaveCount(1);
      assert.deepEqual(await mapPosition(),before);
      await expect(p).toHaveURL(/\/customer\/call$/);
      await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'booking-recovery-fixture.png')});
      await p.context().setOffline(false);
      const observed=response(p,'/operations/'+c.confirmation_request_id,'GET');
      await btn(modal,'Kiểm tra kết quả').click();
      assert.equal((await (await observed).json()).data.status,'SUCCEEDED');
      await expect(modal).toHaveCount(0,{timeout:18000});
      await expect(p.locator('[data-frame="C55b"] .booking-code')).toHaveText(actual.body.data.booking_code,{timeout:18000});
      const status=await p.request.get(endpoint+'/bookings/'+actual.body.data.booking_id,{headers:auth});
      assert.equal((await status.json()).data.status,'CONFIRMED');
      assert.equal(ctrl('count',id),'1');
      reliabilityMark(`R1b lost response after real 201; feedback ${feedbackMs}ms; operation SUCCEEDED; rows 0→1; same receipt code`);
    });
    if (mode === 'pilot-fixture') await scenario('motorbike-booking',async p=>{
      const auth=await login(p,'CUSTOMER','CUSTOMER');
      const id=await start(p);
      await candidates(p);
      const q=await quote(p);
      const bike=q.data.options.find(option=>option.vehicle_category==='MOTORBIKE');
      assert.ok(bike);
      await btn(p,'Xe máy').click();
      await p.getByRole('radio',{name:/Xe máy điện/}).check();
      const receipt=response(p,'/presentations');
      const confirmation=await tap(p,/^Tiếp tục/,'/confirmation-requests',201);
      assert.equal(confirmation.data.selected_option_id,bike.option_id);
      assert.equal(confirmation.data.route.travel_mode,'TWO_WHEELER');
      assert.equal((await receipt).status(),201);
      await expect(btn(p,'Xác nhận đặt xe')).toBeEnabled();
      const created=await tap(p,'Xác nhận đặt xe','/bookings',201);
      await expect(p.locator('.radar-vehicle[data-category="MOTORBIKE"]')).toHaveCount(4);
      assert.equal(created.data.vehicle_category,'MOTORBIKE');
      assert.equal(created.data.route.distance_m,2700);
      await expect(p.locator('[data-frame="C55b"] .booking-code')).toHaveText(created.data.booking_code,{timeout:18000});
      const saved=await p.request.get(endpoint+'/bookings/'+created.data.booking_id,{headers:auth});
      assert.equal((await saved.json()).data.status,'CONFIRMED');
      assert.equal(ctrl('count',id),'1');
      mark('motorbike selection, receipt and immediate booking use TWO_WHEELER on real PostgreSQL');
    });
    if (mode === 'pilot-fixture') await scenario('gps-booking-context',async p=>{
      await p.context().grantPermissions(['geolocation'], {origin:ui});
      await p.context().setGeolocation({latitude:21.028,longitude:105.852,accuracy:20});
      const callWrites = [];
      p.on('request', request => { if (request.method() === 'POST' && request.url() === endpoint+'/calls') callWrites.push(request); });
      const auth=await login(p,'CUSTOMER','CUSTOMER');
      await expect(p.getByText('Vị trí đang ở dạng nháp. Bạn có thể nói hoặc nhập điểm đón.')).toBeVisible();
      assert.equal(callWrites.length,0);
      const lookup=response(p,'/location-candidates');
      const selected=response(p,'/route-draft');
      const id=await start(p);
      const result=await lookup;
      assert.equal(result.status(),200);
      const {data:candidates}=await result.json();
      assert.equal(candidates.call_session_id,id);
      assert.equal(candidates.slot,'PICKUP');
      assert.deepEqual(candidates.candidates[0].address.location,{lat:21.028,lng:105.852});
      const choice=await selected;
      assert.equal(choice.status(),200);
      assert.equal(choice.request().postDataJSON().candidate_id,candidates.candidates[0].candidate_id);
      const field=p.getByRole('combobox',{name:'Điểm đón',exact:true});
      if (!await field.isVisible()) await btn(p,manualLabel).click();
      await expect(field).toHaveValue('Vi tri gan day (fixture)');
      await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'gps-candidate.png')});
      assert.equal(callWrites.length,1);
      let arrived, release;
      const waiting = new Promise(resolve => { arrived = resolve; });
      const hold = new Promise(resolve => { release = resolve; });
      const locationEndpoint = endpoint+'/calls/'+id+'/location-candidates';
      const delay = async route => {
        if (route.request().method() !== 'POST') return route.continue();
        const result = await route.fetch();
        arrived(result.status());
        await hold;
        await route.fulfill({response:result});
      };
      await p.route(locationEndpoint,delay);
      await field.fill('Điểm đón sẽ được sửa');
      await p.context().setGeolocation({latitude:21.0287,longitude:105.8521,accuracy:20});
      await btn(p,'Dùng vị trí hiện tại').click();
      const timeout=new Promise((_,reject) => setTimeout(() => reject(new Error('No second GPS lookup seen')),15000).unref());
      try {
        assert.equal(await Promise.race([waiting,timeout]),200);
        await field.fill('Địa chỉ nhập sau khi lấy GPS');
      } finally { release(); }
      await expect(btn(p,'Dùng vị trí hiện tại')).toBeEnabled();
      await expect(field).toHaveValue('Địa chỉ nhập sau khi lấy GPS');
      await expect(btn(p,'Vi tri gan day (fixture)')).toHaveCount(0);
      await p.unroute(locationEndpoint,delay);
      await p.evaluate(() => Object.defineProperty(navigator,'geolocation',{
        configurable:true,
        value:{getCurrentPosition: success => success({coords:{latitude:20,longitude:104,accuracy:20},timestamp:Date.now()})},
      }));
      const outside=await tap(p,'Dùng vị trí hiện tại','/location-candidates',422);
      assert.equal(outside.error.details[0].reason,'OUTSIDE_SERVICE_AREA');
      await expect(p.getByText('Vị trí hiện tại nằm ngoài vùng phục vụ.')).toBeVisible();
      const updated=response(p,'/booking-context');
      await btn(p,'Đặt hộ').click();
      const body=(await (await updated).json()).data;
      assert.equal(body.state_snapshot.booking_for,'OTHER');
      assert.equal(body.state_snapshot.candidate_sets.pickup,null);
      await expect(btn(p,'Dùng vị trí hiện tại')).toHaveCount(0);
      await p.screenshot({path:path.join(process.env.GSM_INTEGRATION_OUTPUT,'booking-other.png')});
      const saved=await p.request.get(endpoint+'/calls/'+id,{headers:auth});
      assert.equal((await saved.json()).data.state_snapshot.booking_for,'OTHER');
      mark('GPS proposal and OTHER reset over real REST/PostgreSQL, synthetic VietMap reverse fixture');
    });
    if (!realProvider) await scenario('replay-after-404',async p=>{
      await login(p,'CUSTOMER','CUSTOMER');
      const id=await start(p);
      await candidates(p);
      await quote(p);
      const c=await selectOption(p);
      let lost;
      await p.route(endpoint+'/bookings',async route=>{
        if (route.request().method()!=='POST') return route.continue();
        if (!lost) {
          lost={body:route.request().postDataJSON(),key:route.request().headers()['idempotency-key']};
          await route.abort('connectionreset');
        } else await route.continue();
      });
      const lookup=response(p,'/operations/'+c.confirmation_request_id,'GET');
      const started = Date.now();
      await btn(p,'Xác nhận đặt xe').click();
      assert.equal((await lookup).status(),404);
      assert.equal(ctrl('count',id),'0');
      await expect(btn(p,'Gửi lại cùng yêu cầu')).toBeVisible({timeout:30000});
      const feedbackMs = Date.now() - started;
      assert.ok(feedbackMs <= 30000);
      const retry=await tap(p,'Gửi lại cùng yêu cầu','/bookings',201);
      assert.deepEqual(retry.request.postDataJSON(),lost.body);
      assert.equal(retry.request.headers()['idempotency-key'],lost.key);
      assert.equal(ctrl('count',id),'1');
      await expect(p.locator('[data-frame="C55b"] .booking-code')).toHaveText(retry.data.booking_code,{timeout:18000});
      reliabilityMark(`R1a request dropped before API; feedback ${feedbackMs}ms; operation 404; replay kept body/key; rows 0→0→1`);
    });
    if (mode === 'pilot-fixture') await scenario('reliability-reload', async p=>{
      await login(p,'CUSTOMER','CUSTOMER');
      await p.reload();
      await expect(btn(p,'Bắt đầu cuộc gọi')).toBeVisible();
      reliabilityMark('R2a reloaded after login; session restored');
      const id=await start(p);
      await candidates(p);
      const pickup=p.getByRole('combobox',{name:'Điểm đón',exact:true});
      const dropoff=p.getByRole('combobox',{name:'Điểm đến',exact:true});
      const stops=await Promise.all([pickup.inputValue(),dropoff.inputValue()]);
      const read=response(p,'/calls/'+id,'GET');
      await p.reload();
      await expect(btn(p,manualLabel)).toBeEnabled();
      assert.equal((await read).status(),200);
      await btn(p,manualLabel).click();
      await expect(pickup).toHaveValue(stops[0]);
      await expect(dropoff).toHaveValue(stops[1]);
      assert.equal(ctrl('count',id),'0');
      reliabilityMark('R2b reloaded after both stops; same route; rows 0→0');
      await quote(p);
      await p.reload();
      await expect(btn(p,/^Tiếp tục/)).toBeEnabled();
      assert.equal(ctrl('count',id),'0');
      reliabilityMark('R2c reloaded at fare; same offer actionable; rows 0→0');
      await selectOption(p);
      await p.reload();
      await expect(btn(p,'Xác nhận đặt xe')).toBeEnabled();
      assert.equal(ctrl('count',id),'0');
      reliabilityMark('R2d reloaded at confirmation; explicit consent still required; rows 0→0');
      const booking=await tap(p,'Xác nhận đặt xe','/bookings',201);
      await p.reload();
      await p.getByRole('link',{name:'Chuyến của tôi',exact:true}).click();
      await expect(p.getByRole('button',{name:'Xem chi tiết '+booking.data.booking_code,exact:true})).toBeVisible();
      assert.equal(ctrl('count',id),'1');
      reliabilityMark('R2e reloaded immediately after response; same booking code in history; rows 0→1');
    });
    if (mode === 'pilot-fixture') await scenario('reliability-maps', async p=>{
      await login(p,'CUSTOMER','CUSTOMER');
      const id=await start(p);
      await candidates(p);
      const pickup=p.getByRole('combobox',{name:'Điểm đón',exact:true});
      const dropoff=p.getByRole('combobox',{name:'Điểm đến',exact:true});
      const saved=await dropoff.inputValue();
      const intercept=/\/address-(suggestions|candidates)$/;
      await p.route(intercept,route=>route.abort('connectionreset'));
      await pickup.fill('Diem xa');
      const started=Date.now();
      await btn(p,'Tìm điểm đón').click();
      await expect(p.getByRole('status').filter({hasText:'Chưa xác định được kết quả yêu cầu'})).toBeVisible({timeout:15000});
      const feedbackMs=Date.now()-started;
      assert.ok(feedbackMs<=15000);
      await expect(dropoff).toHaveValue(saved);
      assert.equal(ctrl('count',id),'0');
      await p.unroute(intercept);
      const operationLookup=p.waitForResponse(r=>r.request().method()==='GET' && r.url().startsWith(endpoint + '/operations/'));
      void operationLookup.catch(()=>{});
      await btn(p,'Kiểm tra yêu cầu').click();
      assert.equal((await operationLookup).status(),404);
      const retry=await tap(p,'Gửi lại cùng mã yêu cầu','/address-candidates',200);
      assert.equal(retry.data.candidates.length,1);
      await pickup.click();
      const option=p.getByRole('option',{name:retry.data.candidates[0].label,exact:true});
      await expect(option).toBeVisible();
      await tap(p,'Chọn điểm đón','/route-draft',200,option);
      await expect(pickup).toHaveValue(retry.data.candidates[0].label);
      await expect(dropoff).toHaveValue(saved);
      assert.equal(ctrl('count',id),'0');
      reliabilityMark(`R4a stopped map requests in Chromium; feedback ${feedbackMs}ms; unaffected stop kept; retry returned options; rows 0→0`);
      await pickup.fill('Địa chỉ QA lỗi nhà cung cấp');
      const serverStarted=Date.now();
      const blocked=await tap(p,'Tìm điểm đón','/address-candidates',503);
      assert.match(blocked.error.code,/^PROVIDER_/);
      await expect(p.getByRole('alert').filter({hasText:/địa chỉ|thử lại/i}).first()).toBeVisible({timeout:15000});
      const serverFeedbackMs=Date.now()-serverStarted;
      assert.ok(serverFeedbackMs<=15000);
      await expect(dropoff).toHaveValue(saved);
      await pickup.fill('Diem A');
      const recovered=await tap(p,'Tìm điểm đón','/address-candidates',200);
      assert.equal(recovered.data.candidates.length,1);
      await expect(p.getByRole('option',{name:recovered.data.candidates[0].label,exact:true})).toBeVisible();
      assert.equal(ctrl('count',id),'0');
      reliabilityMark(`R4b upstream fixture returned 503 through FastAPI; feedback ${serverFeedbackMs}ms; unaffected stop kept; retry returned options; rows 0→0`);
    });
  } finally { await browser.close(); }
  console.log('Browser scenario failures: '+failures);
  if(failures) process.exitCode=1;
}
main().catch(e=>{console.log(String(e).split('\n')[0]);process.exitCode=1});
