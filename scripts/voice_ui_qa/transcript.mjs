const byId = (id) => document.getElementById(id);
const form = byId('probe');
const transcript = byId('transcript');
const submit = form.querySelector('button');
const status = byId('status');
const roleName = { pickup: 'Điểm đón', dropoff: 'Điểm đến' };
const useJudge = form.dataset.mode === 'map-judge';

function element(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function list(items) {
  const node = element('ol');
  node.append(...items.map((item) => element('li', item)));
  return node;
}

function renderLookup(lookup) {
  const article = element('article');
  article.append(element('h3', roleName[lookup.slot]), element('p', `Câu tra cứu: ${lookup.query}`));
  for (const attempt of lookup.attempts) {
    const count = attempt.raw_count === null ? 'chưa có kết quả' : `${attempt.raw_count} kết quả`;
    const details = element('details');
    details.append(element('summary', `VietMap Autocomplete: ${attempt.query} (${count})`));
    if (attempt.labels.length) details.append(list(attempt.labels));
    if (attempt.raw_count > 10) details.append(element('p', 'Hiện tối đa 10 kết quả đầu.'));
    article.append(details);
  }
  article.append(element('p', `${lookup.place_calls} lượt gọi VietMap Place để xác minh vị trí`));
  if (lookup.error) {
    const phase = { autocomplete: 'Autocomplete', place: 'Place' }[lookup.provider_error_phase];
    article.append(element('p', `Lỗi ${phase ?? 'tra cứu'}: ${lookup.error}`));
  } else if (lookup.candidates !== null) {
    article.append(element('p', `${lookup.candidates.length} ứng viên sau lọc và xác minh vị trí`));
    if (lookup.candidates.length) {
      article.append(list(lookup.candidates.map(({ label, location }) => (
        `${label} (${location.lat.toFixed(6)}, ${location.lng.toFixed(6)})`
      ))));
    }
  }
  return article;
}

function render(data) {
  byId('result').hidden = false;
  byId('decision').replaceChildren();
  for (const [key, label] of Object.entries({ intent: 'Ý định', action: 'Hành động', ...roleName })) {
    byId('decision').append(element('dt', label), element('dd', data.decision?.[key] ?? '—'));
  }
  byId('prediction').textContent = data.interpretation_error
    ?? JSON.stringify(data.model_prediction, null, 2);
  byId('lookups').replaceChildren(...(data.lookups.length
    ? data.lookups.map(renderLookup)
    : [element('p', 'Lượt này không gọi tra địa chỉ.')]));
  byId('reply').textContent = data.stopped_at
    ? `Đã dừng ngoài phạm vi tra địa chỉ (${data.stopped_at}).`
    : data.reply ?? 'Không có phản hồi.';
}

function renderJudge(data) {
  byId('result').hidden = false;
  const rows = [['Ý định', data.intent], ...Object.entries(roleName).map(([role, label]) => (
    [label, data.endpoints[role].query]
  ))];
  byId('decision').replaceChildren(...rows.flatMap(([label, value]) => (
    [element('dt', label), element('dd', value ?? '—')]
  )));
  byId('judge-status').textContent = data.judge_error
    ? 'Không nhận được quyết định hợp lệ từ judge.'
    : '';
  byId('lookups').replaceChildren(...Object.entries(data.endpoints).map(([role, lookup]) => {
    const article = element('article');
    article.append(element('h3', roleName[role]));
    if (lookup.error) {
      const message = lookup.error === 'HOUSE_NUMBER_UNGROUNDED'
        ? 'Cần làm rõ số nhà. Câu tra không khớp với số trong transcript.'
        : `Lỗi tra cứu: ${lookup.error}`;
      article.append(element('p', message));
    } else if (lookup.query === null) {
      article.append(element('p', 'LLM chưa đưa ra câu tra cho đầu này.'));
    } else if (lookup.candidates.length === 0) {
      article.append(element('p', 'VietMap không trả gợi ý.'));
    } else {
      const details = element('details');
      details.append(element('summary', `Autocomplete (${lookup.candidates.length} gợi ý)`));
      details.append(list(lookup.candidates.map(({ id, label }) => `${id} · ${label}`)));
      article.append(details);
    }
    if (lookup.judge) {
      const actions = {
        PROPOSE: 'Đề xuất một ghim',
        ASK: 'Hỏi lại hoặc mời khách chọn',
        NO_MATCH: 'Chưa có ghim phù hợp',
        KEEP: 'Giữ nguyên',
      };
      const { action, ids } = lookup.judge;
      article.append(element('p', `Judge: ${actions[action]}${ids.length ? ` (${ids.join(', ')})` : ''}`));
    }
    if (lookup.verified.length) {
      article.append(element('p', 'Ghim qua kiểm tra Place và vùng phục vụ'));
      article.append(list(lookup.verified.map(({ id, label, location }) => (
        `${id} · ${label} (${location.lat.toFixed(6)}, ${location.lng.toFixed(6)})`
      ))));
    }
    for (const rejected of lookup.rejected) {
      article.append(element('p', `Backend loại ${rejected.id}: ${rejected.reason}`));
    }
    return article;
  }));
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (submit.disabled) return;
  submit.disabled = true;
  byId('result').hidden = true;
  status.textContent = 'Đang xử lý transcript và tra địa chỉ…';
  status.classList.remove('error');
  try {
    const response = await fetch(useJudge ? './map-judge' : './transcript', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Voice-QA': '1' },
      body: JSON.stringify({ transcript: transcript.value }),
      cache: 'no-store',
    });
    if (!response.headers.get('content-type')?.includes('application/json')) {
      throw new Error(`Trang QA trả HTTP ${response.status}.`);
    }
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail ?? `HTTP ${response.status}`);
    if (useJudge) renderJudge(body.data);
    else render(body.data);
    status.textContent = 'Đã xử lý lượt thử.';
  } catch (error) {
    status.textContent = error.message;
    status.classList.add('error');
  } finally {
    submit.disabled = false;
  }
});
