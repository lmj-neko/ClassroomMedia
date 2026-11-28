/* web/static/js/console.js */
const $ = (id) => document.getElementById(id);
const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
const DAY_CN = { mon: '周一', tue: '周二', wed: '周三', thu: '周四', fri: '周五', sat: '周六', sun: '周日' };
const api = async (path, opt = {}) => {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    credentials: 'same-origin', ...opt,
  });
  let data = null; try { data = await res.json(); } catch (e) {}
  return { status: res.status, data };
};
const say = (el, text, ok = true) => {
  if (!el) return;
  el.textContent = text;
  el.className = 'msg ' + (ok ? 'ok' : 'err');
  setTimeout(() => { if (el.textContent === text) el.textContent = ''; }, 5000);
};

/* ---------- 状态轮询 ---------- */
const STATE_TXT = { class: '上课中', selfstudy: '自习', break: '课间', off: '非教学时段' };
let stateInClass = false;
async function refreshState() {
  const { status, data } = await api('/api/state');
  if (status === 401) { location.href = '/login'; return; }
  if (status !== 200) return;
  $('st-time').textContent = data.now;
  const key = data.state || 'off';
  const kind = key.split(':')[0];
  const pill = $('st-state');
  pill.textContent = STATE_TXT[kind] || key;
  pill.className = 'pill ' + kind;
  $('st-duty').textContent = '值日：' + (data.duty || '-');
  $('school-name').textContent = data.school || '';
  $('dy-now').textContent = data.duty || '-';
  $('ft-url').textContent = 'http://' + data.ip + ':' + data.port;
  stateInClass = (kind === 'class');
  syncLevelOptions();
}
function syncLevelOptions() {
  const sel = $('n-level');
  for (const o of sel.options) {
    if (o.value === 'strong' || o.value === 'urgent') o.disabled = stateInClass;
  }
  if (stateInClass && (sel.value === 'strong' || sel.value === 'urgent')) sel.value = 'normal';
  const hint = $('n-hint');
  hint.textContent = stateInClass ? '⚠ 上课中：较强/紧急通知暂不可用（自习时段除外）' : '';
  hint.className = 'hint' + (stateInClass ? ' warn' : '');
}
setInterval(refreshState, 5000);
refreshState();

/* ---------- 通知 ---------- */
async function loadNotices() {
  const { data } = await api('/api/notices');
  const ul = $('n-list');
  ul.innerHTML = '';
  (data.notices || []).forEach(n => {
    const li = document.createElement('li');
    const lvName = { normal: '普通', strong: '较强', urgent: '紧急' }[n.level] || n.level;
    li.innerHTML = `<span class="lv ${n.level}">${lvName}</span>
      <span class="tx"></span>
      <span class="ex">至 ${String(n.expires_at || '').slice(11, 16)}</span>
      <button class="del">撤销</button>`;
    li.querySelector('.tx').textContent = n.text;
    li.querySelector('.del').onclick = async () => {
      await api('/api/notices/' + n.id, { method: 'DELETE' });
      loadNotices();
    };
    ul.appendChild(li);
  });
}
$('n-send').onclick = async () => {
  const body = {
    text: $('n-text').value.trim(),
    level: $('n-level').value,
    duration_min: Number($('n-dur').value) || 30,
    repeat: Number($('n-rep').value) || 1,
  };
  if (!body.text) return say($('n-msg'), '请输入通知内容', false);
  const { status, data } = await api('/api/notices', { method: 'POST', body: JSON.stringify(body) });
  if (status === 403) return say($('n-msg'), data.error || '上课时段禁止发送此类通知', false);
  if (status !== 200) return say($('n-msg'), (data && data.error) || '发送失败', false);
  say($('n-msg'), '已发送，将自动显示并朗读');
  $('n-text').value = '';
  loadNotices();
};
loadNotices();

/* ---------- 临时公告 ---------- */
$('d-send').onclick = async () => {
  const body = {
    text: $('d-text').value.trim(),
    seconds: Number($('d-secs').value) || 15,
    speak: $('d-speak').checked,
  };
  if (!body.text) return say($('d-msg'), '请输入消息', false);
  const { status } = await api('/api/devmsg', { method: 'POST', body: JSON.stringify(body) });
  say($('d-msg'), status === 200 ? '已推送到教室长条' : '发送失败', status === 200);
  if (status === 200) $('d-text').value = '';
};

/* ---------- 值日 ---------- */
async function dutyPost(body) {
  const { status, data } = await api('/api/duty', { method: 'POST', body: JSON.stringify(body) });
  say($('dy-msg'), status === 200 ? '已更新' : ((data && data.error) || '操作失败'), status === 200);
  refreshState();
}
document.querySelectorAll('[data-dy]').forEach(b => {
  b.onclick = () => dutyPost({ action: b.dataset.dy });
});
$('dy-cal-btn').onclick = () => {
  const dorm = $('dy-cal').value.trim();
  if (dorm) dutyPost({ action: 'calibrate', dorm });
};
$('dy-per-btn').onclick = () => {
  const text = $('dy-per').value.trim();
  if (text) { dutyPost({ action: 'personal', text }); $('dy-per').value = ''; }
};
$('dy-order-btn').onclick = async () => {
  const order = $('dy-order').value.split(/[,，、\s]+/).filter(Boolean);
  if (!order.length) return say($('dy-msg'), '顺序为空', false);
  await dutyPost({ action: 'set_order', order });
};
(async () => {
  const { data } = await api('/api/duty');
  if (data && data.order) $('dy-order').value = data.order.join('，');
})();

/* ---------- 课表 ---------- */
let scData = { enabled: true, days: {} };
let scDay = 'mon';
const escapeAttr = s => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;')
  .replace(/</g, '&lt;').replace(/>/g, '&gt;');
function buildDayTabs() {
  const wrap = $('sc-tabs'); wrap.innerHTML = '';
  DAYS.forEach(d => {
    const el = document.createElement('div');
    el.className = 'tab' + (d === scDay ? ' on' : '');
    el.textContent = DAY_CN[d];
    el.dataset.day = d;
    el.onclick = () => { saveToData(); scDay = d; buildDayTabs(); renderScheduleTable(); };
    wrap.appendChild(el);
  });
}
function trRow(p = {}) {
  const tr = document.createElement('tr');
  tr.innerHTML = `
    <td><input class="c-no" value="${escapeAttr(p.no || '')}" placeholder="第X节"></td>
    <td><input class="c-course" value="${escapeAttr(p.course || '')}" placeholder="语文"></td>
    <td><input class="c-teacher" value="${escapeAttr(p.teacher || '')}" placeholder="张老师"></td>
    <td><input class="c-s" value="${escapeAttr(p.start || '')}" placeholder="08:00"></td>
    <td><input class="c-e" value="${escapeAttr(p.end || '')}" placeholder="08:45"></td>
    <td><select class="c-t">
      <option value="class">上课</option>
      <option value="selfstudy">自习</option>
    </select></td>
    <td><button class="rm">✕</button></td>`;
  tr.querySelector('.c-t').value = p.type === 'selfstudy' ? 'selfstudy' : 'class';
  tr.querySelector('.rm').onclick = () => tr.remove();
  return tr;
}
function renderScheduleTable() {
  const tb = $('sc-table').querySelector('tbody'); tb.innerHTML = '';
  ((scData.days && scData.days[scDay]) || []).forEach(p => tb.appendChild(trRow(p)));
}
function saveToData() {
  const rows = [...$('sc-table').querySelectorAll('tbody tr')];
  const list = rows.map(tr => ({
    no: tr.querySelector('.c-no').value.trim(),
    course: tr.querySelector('.c-course').value.trim(),
    teacher: tr.querySelector('.c-teacher').value.trim(),
    start: tr.querySelector('.c-s').value.trim(),
    end: tr.querySelector('.c-e').value.trim(),
    type: tr.querySelector('.c-t').value,
  })).filter(p => p.no && p.start && p.end);
  if (!scData.days) scData.days = {};
  scData.days[scDay] = list;
}
$('sc-add').onclick = () => $('sc-table').querySelector('tbody').appendChild(trRow());
$('sc-copy').onclick = () => {
  saveToData();
  const list = (scData.days && scData.days[scDay]) || [];
  if (!list.length) return say($('sc-msg'), '当前天无内容可复制', false);
  const others = DAYS.filter(d => d !== scDay);
  const ans = prompt('复制到哪些天？(逗号分隔，如 tue,wed,thu)\n可选：' + others.join(','));
  if (!ans) return;
  const targets = ans.split(/[,，\s]+/).map(s => s.toLowerCase()).filter(d => others.includes(d));
  if (!targets.length) return say($('sc-msg'), '未识别有效目标天', false);
  scData.days = scData.days || {};
  targets.forEach(d => { scData.days[d] = JSON.parse(JSON.stringify(list)); });
  say($('sc-msg'), `已复制到 ${targets.map(d => DAY_CN[d]).join('、')}（请点保存课表写入）`, true);
};
$('sc-save').onclick = async () => {
  saveToData();
  const { status } = await api('/api/schedule', {
    method: 'POST',
    body: JSON.stringify({ enabled: $('sc-enabled').checked, days: scData.days }),
  });
  say($('sc-msg'), status === 200 ? '课表已保存' : '保存失败', status === 200);
};
async function loadSchedule() {
  const { data } = await api('/api/schedule');
  if (data && typeof data === 'object') {
    scData.enabled = !!data.enabled;
    scData.days = (data.days && typeof data.days === 'object') ? data.days : {};
    DAYS.forEach(d => { if (!scData.days[d]) scData.days[d] = []; });
    $('sc-enabled').checked = scData.enabled;
    renderScheduleTable();
  }
}

/* ---------- 播报设置 ---------- */
async function loadVoices() {
  const { status, data } = await api('/api/voice/list');
  if (status !== 200 || !data || !Array.isArray(data.voices)) return;
  const fill = (sel, first) => {
    sel.innerHTML = first ? `<option value="">${first}</option>` : '';
    data.voices.forEach(v => {
      const opt = document.createElement('option');
      opt.value = v.id;
      opt.textContent = `${v.name}（${v.gender}）`;
      sel.appendChild(opt);
    });
  };
  fill($('cf-voice'), '');
  fill($('cf-urgent-voice'), '（同默认音色）');
}
async function loadConfig() {
  const { status, data } = await api('/api/config');
  if (status !== 200 || !data) return;
  $('cf-school').value = data.school_name || '';
  $('cf-cue').value = data.cue_mode || 'wav';
  $('cf-bell').value = data.duty_bell || '06:45';
  $('cf-pre').value = Number(data.pre_minutes != null ? data.pre_minutes : 3);
  $('cf-dutytpl').value = data.duty_template || '请 {dorm} 寝室的同学今天值日';
  $('cf-rate').value = data.tts_rate || '+0%';
  $('cf-alpha').value = Number(data.bar_alpha != null ? data.bar_alpha : 0.55);
  $('cf-alpha-v').textContent = $('cf-alpha').value;
  $('cf-bright').checked = data.bar_bright !== false;
  $('cf-next').checked = !!data.broadcast_next;
  $('cf-duty').checked = !!data.broadcast_duty;
  $('cf-wav-now').textContent = data.cue_wav
    ? '当前：' + String(data.cue_wav).split(/[\\/]/).pop()
    : '当前：默认 beep.wav';
    
  $('cf-weather-key').value = data.weather_api_key || '';
  $('cf-weather-city').value = data.weather_city || '101010100';
  
  await loadVoices();
  if (data.voice) $('cf-voice').value = data.voice;
  $('cf-urgent-voice').value = data.urgent_voice || '';
}
$('cf-alpha').oninput = () => { $('cf-alpha-v').textContent = $('cf-alpha').value; };
$('cf-wav-file').onchange = async (e) => {
  const f = e.target.files[0]; if (!f) return;
  const fd = new FormData(); fd.append('file', f);
  const res = await fetch('/api/upload/wav', { method: 'POST', body: fd, credentials: 'same-origin' });
  let data = null; try { data = await res.json(); } catch (err) {}
  if (res.ok && data && data.ok) {
    say($('cf-msg'), '上传成功，已切换到自定义 WAV', true);
    $('cf-wav-now').textContent = '当前：' + (data.name || f.name);
    $('cf-cue').value = 'wav';
  } else {
    say($('cf-msg'), (data && data.error) || '上传失败', false);
  }
};
$('cf-save').onclick = async () => {
  const body = {
    school_name: $('cf-school').value.trim(),
    cue_mode: $('cf-cue').value,
    duty_bell: $('cf-bell').value.trim(),
    pre_minutes: Number($('cf-pre').value) || 0,
    duty_template: $('cf-dutytpl').value,
    voice: $('cf-voice').value,
    urgent_voice: $('cf-urgent-voice').value,
    tts_rate: $('cf-rate').value,
    bar_alpha: Number($('cf-alpha').value),
    bar_bright: $('cf-bright').checked,
    broadcast_next: $('cf-next').checked,
    broadcast_duty: $('cf-duty').checked,
    weather_api_key: $('cf-weather-key').value.trim(),
    weather_city: $('cf-weather-city').value.trim(),
  };
  const { status } = await api('/api/config', { method: 'POST', body: JSON.stringify(body) });
  say($('cf-msg'), status === 200 ? '设置已保存' : '保存失败', status === 200);
};

/* ---------- 安全设置 ---------- */
$('sec-save').onclick = async () => {
  const o = $('sec-old').value, n = $('sec-new').value, n2 = $('sec-new2').value;
  if (!o || !n) return say($('sec-msg'), '请填写当前密钥和新密钥', false);
  if (n.length < 6) return say($('sec-msg'), '新密钥至少 6 位', false);
  if (n !== n2) return say($('sec-msg'), '两次新密钥不一致', false);
  const { status, data } = await api('/api/auth/change_password', {
    method: 'POST', body: JSON.stringify({ old: o, new: n }),
  });
  if (status === 200) {
    say($('sec-msg'), '密钥已修改', true);
    $('sec-old').value = ''; $('sec-new').value = ''; $('sec-new2').value = '';
  } else {
    say($('sec-msg'), (data && data.error) || '修改失败', false);
  }
};

/* ---------- 名言管理 ---------- */
async function loadQuotes() {
  const { status, data } = await api('/api/quotes');
  if (status === 200 && data.quotes) {
    $('quote-text').value = data.quotes.join('\n');
  }
}

$('quote-save').onclick = async () => {
  const raw = $('quote-text').value;
  const list = raw.split('\n').map(s => s.trim()).filter(s => s !== '');
  const { status, data } = await api('/api/quotes', {
    method: 'POST',
    body: JSON.stringify({ quotes: list })
  });
  say($('quote-msg'), status === 200 ? '名言已保存，将在下次刷新时生效' : '保存失败', status === 200);
};

/* ---------- 数据备份与恢复 ---------- */
$('backup-import-btn').onclick = async () => {
  const f = $('backup-file').files[0];
  if (!f) return say($('backup-msg'), '请先选择 zip 文件', false);
  
  if (!confirm('导入将覆盖当前所有配置，确定继续吗？')) return;
  
  const fd = new FormData();
  fd.append('file', f);
  say($('backup-msg'), '正在恢复...', true);
  $('backup-import-btn').disabled = true;
  
  const res = await fetch('/api/backup/import', { method: 'POST', body: fd, credentials: 'same-origin' });
  let data = null; try { data = await res.json(); } catch (e) {}
  
  $('backup-import-btn').disabled = false;
  if (res.ok && data && data.ok) {
    say($('backup-msg'), '恢复成功！页面即将刷新。', true);
    setTimeout(() => location.reload(), 1500);
  } else {
    say($('backup-msg'), (data && data.error) || '恢复失败', false);
  }
};

/* ---------- 初始化 ---------- */
buildDayTabs();
loadSchedule();
loadConfig();
loadQuotes();