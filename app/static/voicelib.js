/* ChatTTS 音色库独立页（/voicelib）前端：浏览本地总表 → 勾选多个 → 批量试听 → 听过后逐个确认加入音色库 */
(function () {
  'use strict';
  var PID = 'vl' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  var S = {
    meta: null,
    rows: [],
    total: 0,
    page: 1,
    pages: 1,
    page_size: 50,
    q: '',
    gender: '',
    age: '',
    only_new: false,
    only_added: false,
    sort: 'score',
    order: 'desc',
    selected: new Set(),
    played: new Set(),
    playedReady: false,
    adding: new Set(),
    job: null,
    listSeq: 0,
    searchTimer: null,
    jobTimer: null,
    toastTimer: null,
    serviceOnline: false,
    engine: '',
    listLoading: false,
    starting: false
  };

  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function showToast(msg, kind) {
    var t = $('toast'); if (!t) return;
    t.textContent = msg;
    t.className = 'vl-toast' + (kind ? ' is-' + kind : '');
    t.hidden = false;
    clearTimeout(S.toastTimer);
    S.toastTimer = setTimeout(function () { t.hidden = true; }, kind === 'error' ? 6500 : 4200);
  }
  async function api(url, opts) {
    opts = opts || {};
    var init = { method: opts.method || 'GET', headers: {}, cache: 'no-store' };
    if (opts.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(opts.body);
    }
    var r = await fetch(url, init);
    var d = {};
    try { d = await r.json(); } catch (e) { d = {}; }
    if (!r.ok || d.error) throw new Error(d.error || ('HTTP ' + r.status));
    return d;
  }
  function fmtScore(v) {
    if (v == null || !isFinite(Number(v))) return '—';
    return Number(v).toFixed(3);
  }
  function fmtRank(v) {
    if (v == null || !isFinite(Number(v))) return '—';
    var n = Number(v);
    return Number.isInteger(n) ? String(n) : n.toFixed(1);
  }
  function fmtTime(ts) {
    if (!ts) return '';
    try {
      var d = new Date(ts * 1000);
      function p(x) { return x < 10 ? '0' + x : String(x); }
      return p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
    } catch (e) { return ''; }
  }
  function isJobRunning() { return !!(S.job && S.job.status === 'running'); }

  // ---------------- 载入元信息 ----------------
  async function loadMeta() {
    try {
      var m = await api('/api/voicelib/meta');
      S.meta = m;
      S.engine = m.engine || '';
      S.played = new Set();
      S.playedReady = true;
      $('textMax').textContent = m.text_max_chars;
      var ta = $('testText');
      ta.setAttribute('maxlength', String(m.text_max_chars));
      if (!ta.value) ta.value = m.default_text || '';
      if (!$('seedInput').value) $('seedInput').value = String(m.default_text_seed || 42);
      fillSelect('genderSel', '全部性别', m.genders || []);
      fillSelect('ageSel', '全部年龄', m.ages || []);
      if (m.job) {
        S.job = m.job;
        if (S.only_added) S.job.items = (S.job.items || []).filter(function (it) { return it.added; });
        renderAudition();
        if (isJobRunning()) startJobPolling();
      }
      renderEngine();
      renderHeaderStats();
      updateTextCount();
      updateSelectionUI();
      await loadList();
    } catch (e) {
      showToast('加载音色库信息失败：' + e.message, 'error');
      setStatus('加载音色库信息失败：' + e.message, true);
    }
  }

  function fillSelect(id, firstLabel, values) {
    var sel = $(id); if (!sel) return;
    var cur = sel.value;
    sel.innerHTML = '<option value="">' + esc(firstLabel) + '</option>' +
      values.map(function (v) { return '<option value="' + esc(v) + '">' + esc(v) + '</option>'; }).join('') +
      '<option value="未标注">未标注</option>';
    sel.value = cur;
  }

  function renderEngine() {
    var eng = S.engine || (S.meta && S.meta.engine) || '';
    var isCt = eng === 'chattts';
    $('engineTag').textContent = '语音引擎：' + (isCt ? 'ChatTTS' : (eng || '—'));
    $('engineTag').className = 'nr-tag ' + (isCt ? 'nr-tag--ok' : 'nr-tag--warn');
    var warn = $('engineWarn');
    if (!isCt) {
      warn.hidden = false;
      warn.textContent = '当前语音引擎不是 ChatTTS：试听不可用（不会自动切换引擎）。请先回工作台「批量制作 → 朗读设置 → 语音引擎」切到 ChatTTS，再回本页试听。';
    } else {
      warn.hidden = true;
    }
  }

  function renderHeaderStats() {
    var m = S.meta || {};
    $('catStats').textContent = '总表 ' + (m.total || 0) + ' 条 · 已加入音色库 ' + (m.added_count || 0) + ' 条';
  }

  // ---------------- 总表列表 ----------------
  async function loadList() {
    var seq = ++S.listSeq;
    S.listLoading = true;
    var qs = new URLSearchParams({
      q: S.q, gender: S.gender, age: S.age, sort: S.sort, order: S.order,
      page: String(S.page), page_size: String(S.page_size)
    });
    if (S.only_new) qs.set('only_new', '1');
    if (S.only_added) qs.set('only_added', '1');
    try {
      var d = await api('/api/voicelib/list?' + qs.toString());
      if (seq !== S.listSeq) return;
      S.rows = d.rows || [];
      S.total = d.total || 0;
      S.page = d.page || 1;
      S.pages = d.pages || 1;
      S.page_size = d.page_size || S.page_size;
      S.meta.total = d.catalog_total || S.meta.total;
      S.meta.added_count = d.added_count || 0;
      S.meta.speaker_dir = d.speaker_dir || S.meta.speaker_dir;
      renderHeaderStats();
      renderCatalog();
      updateSelectionUI();
      renderCatalog();
    } catch (e) {
      if (seq !== S.listSeq) return;
      showToast('加载音色库总表失败：' + e.message, 'error');
      $('catBody').innerHTML = '<tr><td colspan="10" class="vl-err" style="white-space:normal">加载失败：' + esc(e.message) + '</td></tr>';
    } finally {
      if (seq === S.listSeq) S.listLoading = false;
    }
  }

  function renderCatalog() {
    renderSortHeaders();
    var body = $('catBody');
    if (!S.rows.length) {
      body.innerHTML = '<tr><td colspan="10" style="color:var(--text-dim);text-align:center;padding:18px 8px;white-space:normal">没有符合条件的音色，换个关键词或筛选条件试试。</td></tr>';
      renderPager();
      return;
    }
    body.innerHTML = S.rows.map(function (r) {
      var added = !!r.added;
      var checked = !added && S.selected.has(r.seed);
      return '<tr data-seed="' + esc(r.seed) + '" data-added="' + (added ? '1' : '0') + '"' +
        (added ? ' class="is-added"' : (checked ? ' class="is-selected"' : '')) + '>' +
        '<td class="vl-col-check"><input type="checkbox" data-row-check="1"' + (checked ? ' checked' : '') + (added ? ' disabled' : '') + ' aria-label="勾选编号 ' + esc(r.seed) + '"></td>' +
        '<td class="vl-seedcell"><b>' + esc(r.seed) + '</b><span class="vl-sub">seed_' + esc(r.seed) + '</span></td>' +
        '<td>' + esc(r.gender_text) + '</td>' +
        '<td>' + esc(r.age_text) + '</td>' +
        '<td style="white-space:normal;max-width:220px">' + esc(r.feature_text) + '</td>' +
        '<td class="vl-col-num">' + esc(fmtScore(r.score)) + '</td>' +
        '<td class="vl-col-num">' + esc(fmtRank(r.rank_long)) + '</td>' +
        '<td class="vl-col-num">' + esc(fmtRank(r.rank_multi)) + '</td>' +
        '<td class="vl-col-num">' + esc(fmtRank(r.rank_single)) + '</td>' +
        '<td>' + (added
          ? '<span class="vl-tag vl-tag--added" title="' + esc((r.files || []).join('、')) + '">已加入</span><button type="button" class="nr-btn nr-btn--secondary nr-btn--sm" data-play-added="' + esc(r.seed) + '">播放试听</button><span class="vl-sub">' + esc((r.files || [])[0] || '') + '</span>'
          : '<span class="vl-tag">未加入</span>') +
          (S.playedReady && S.played.has(Number(r.seed)) ? ' <span class="vl-tag vl-tag--played" title="已实际播放，仍可再次试听">已试听</span>' : '') + '</td>' +
        '</tr>';
    }).join('');
    renderPager();
    syncPageCheck();
  }

  function renderSortHeaders() {
    document.querySelectorAll('.vl-sortbtn[data-sort]').forEach(function (btn) {
      var active = btn.getAttribute('data-sort') === S.sort;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      btn.setAttribute('aria-label', btn.textContent.trim() + (active ? (S.order === 'asc' ? '，当前升序，点击切换降序' : '，当前降序，点击切换升序') : '，点击排序'));
      var mark = btn.querySelector('.vl-sortmark');
      if (mark) mark.textContent = active ? (S.order === 'asc' ? '↑' : '↓') : '';
    });
  }

  function renderPager() {
    $('pageInfo').textContent = '第 ' + S.page + ' / ' + S.pages + ' 页 · 筛选结果 ' + S.total + ' 条';
    $('btnPrev').disabled = S.page <= 1;
    $('btnNext').disabled = S.page >= S.pages;
  }

  function syncPageCheck() {
    var cb = $('checkPage');
    var selectable = S.rows.filter(function (r) { return !r.added; });
    if (!selectable.length) {
      cb.checked = false; cb.indeterminate = false; cb.disabled = true;
      return;
    }
    cb.disabled = false;
    var n = selectable.filter(function (r) { return S.selected.has(r.seed); }).length;
    cb.checked = n === selectable.length;
    cb.indeterminate = n > 0 && n < selectable.length;
  }

  function setStatus(msg, isErr, isOk) {
    var el = $('audStatus');
    el.textContent = msg || '';
    el.className = 'vl-status' + (isErr ? ' is-err' : (isOk ? ' is-ok' : ''));
  }

  function updateTextCount() {
    var ta = $('testText'); if (!ta) return;
    var max = (S.meta && S.meta.text_max_chars) || 160;
    var n = ta.value.length;
    var el = $('textCount');
    el.textContent = n + ' 字' + (n > max ? '（超过上限 ' + max + ' 字，请缩短）' : '');
    el.style.color = n > max ? 'var(--err)' : '';
  }

  // ---------------- 勾选与试听按钮 ----------------
  function updateSelectionUI() {
    var m = S.meta || {};
    var n = S.selected.size;
    var max = m.max_audition || 30;
    var running = isJobRunning();
    var isCt = (S.engine || m.engine) === 'chattts';
    var btn = $('btnAudition');
    btn.textContent = S.starting ? '正在启动试听…' : ('试听选中（' + n + ' 个）');
    btn.disabled = S.starting || running || !isCt || n <= 0 || n > max;
    $('btnStopAudition').disabled = !running;
    $('btnClearSel').disabled = n <= 0 || S.starting;
    var info = '已选 ' + n + ' 个';
    if (n > max) info += '（一次最多试听 ' + max + ' 个，请分批或先取消一些）';
    else if (n > 0) info += '（最多一次 ' + max + ' 个）';
    $('selInfo').textContent = info;
    $('selInfo2').textContent = info;
    if (isCt && !S.starting && !running) {
      if (S.job && S.job.message) setStatus(S.job.message, S.job.status === 'error', S.job.status === 'done');
      else if (!S.statusLocked) setStatus(n > 0 ? '已选 ' + n + ' 个：点「试听选中」批量生成试听音频，听完再决定是否加入。' : '在下方总表勾选要试听的编号（可跨页），然后点「试听选中」。');
    }
    if (S.rows.length) syncPageCheck();
  }

  function auditionItemHTML(it) {
    var st = it.status || 'pending';
    var tag = '', tagCls = '';
    if (st === 'done') { tag = '已完成'; tagCls = 'vl-tag--ok'; }
    else if (st === 'running') { tag = '合成中…'; tagCls = 'vl-tag--run'; }
    else if (st === 'error') { tag = '失败'; tagCls = 'vl-tag--err'; }
    else { tag = '排队中'; }
    var extra = '';
    if (st === 'done') {
      extra = (it.duration_s == null ? '' : '时长 ' + it.duration_s + ' 秒') +
        (it.elapsed_s == null ? '' : ' · 耗时 ' + it.elapsed_s + ' 秒');
    } else if (st === 'running') {
      extra = '正在生成试听音频…';
    }
    var addBtn = '';
    if (st === 'done') {
      if (it.added) addBtn = '<span class="vl-tag vl-tag--added" title="' + esc((it.files || []).join('、')) + '">已加入音色库</span>';
      else {
        var busy = S.adding.has(Number(it.seed));
        addBtn = '<button type="button" class="nr-btn nr-btn--primary nr-btn--sm" data-add-seed="' + esc(it.seed) + '"' +
          (busy ? ' disabled' : '') + '>' + (busy ? '正在加入…' : '加入音色库') + '</button>';
      }
    }
    return '<div class="vl-aud is-' + esc(st) + '" data-seed="' + esc(it.seed) + '" data-audio-src="' + esc(st === 'done' && it.url ? it.url : '') + '">' +
      '<div class="vl-aud__head">' +
        '<b>编号 ' + esc(it.seed) + '</b>' +
        '<span class="vl-aud__meta">自动标注：' + esc(it.gender_text) + ' · ' + esc(it.age_text) + ' · ' + esc(it.feature_text) +
          ' · 评分 ' + esc(fmtScore(it.score)) + '</span>' +
        '<span class="nr-spacer"></span>' +
        '<span class="vl-tag ' + tagCls + '">' + tag + '</span>' +
        (S.playedReady && S.played.has(Number(it.seed)) ? '<span class="vl-tag vl-tag--played" title="已实际播放，仍可再次试听">已试听</span>' : '') +
      '</div>' +
      '<div class="vl-aud__body">' +
        (st === 'done' && it.url ? '<audio controls preload="none" src="' + esc(it.url) + '"></audio>' : '') +
        '<span class="nr-hint">' + esc(extra) + '</span>' +
        '<span class="nr-spacer"></span>' +
        addBtn +
      '</div>' +
      (st === 'error' && it.error ? '<div class="vl-err">' + esc(it.error) + '</div>' : '') +
    '</div>';
  }

  function renderAudition() {
    var job = S.job;
    var box = $('audList');
    if (!job) {
      $('audMeta').textContent = '';
      box.innerHTML = '<div class="nr-hint">还没有试听。先在下方总表勾选编号（可跨页、最多 ' + ((S.meta && S.meta.max_audition) || 50) + ' 个），再点「试听选中」。</div>';
      return;
    }
    $('audMeta').textContent = '试听文本 ' + (job.text_chars || 0) + ' 字 · 文本种子 ' + job.text_seed +
      ' · 共 ' + job.total + ' 个 · 已完成 ' + job.done + '/' + job.total +
      (job.created_at ? ' · ' + fmtTime(job.created_at) : '');
    var items = job.items || [];
    var existing = {};
    box.querySelectorAll('.vl-aud[data-seed]').forEach(function (el) {
      existing[el.getAttribute('data-seed')] = el;
    });
    var seen = new Set();
    items.forEach(function (it) {
      var key = String(it.seed);
      seen.add(key);
      var old = existing[key];
      var next = document.createElement('div');
      next.innerHTML = auditionItemHTML(it);
      var fresh = next.firstElementChild;
      if (old) {
        old.className = fresh.className;
        var oldHead = old.querySelector('.vl-aud__head');
        var freshHead = fresh.querySelector('.vl-aud__head');
        if (oldHead && freshHead) {
          var oldStatus = oldHead.querySelector('.vl-tag');
          var freshStatus = freshHead.querySelector('.vl-tag');
          if (oldStatus && freshStatus) oldStatus.replaceWith(freshStatus);
          var oldPlayed = oldHead.querySelector('.vl-tag--played');
          var freshPlayed = freshHead.querySelector('.vl-tag--played');
          if (oldPlayed && freshPlayed) oldPlayed.replaceWith(freshPlayed);
          else if (freshPlayed) oldHead.appendChild(freshPlayed);
          else if (oldPlayed) oldPlayed.remove();
          var oldMeta = oldHead.querySelector('.vl-aud__meta');
          var freshMeta = freshHead.querySelector('.vl-aud__meta');
          if (oldMeta && freshMeta) oldMeta.replaceWith(freshMeta);
        }
        var oldBody = old.querySelector('.vl-aud__body');
        var freshBody = fresh.querySelector('.vl-aud__body');
        if (oldBody && freshBody) {
          var oldAudio = oldBody.querySelector('audio');
          var freshAudio = freshBody.querySelector('audio');
          if (oldAudio && freshAudio && oldAudio.getAttribute('src') === freshAudio.getAttribute('src')) {
            var oldHint = oldBody.querySelector('.nr-hint');
            var freshHint = freshBody.querySelector('.nr-hint');
            if (oldHint && freshHint) oldHint.replaceWith(freshHint);
            var oldAdd = oldBody.querySelector('[data-add-seed], .vl-tag--added');
            var freshAdd = freshBody.querySelector('[data-add-seed], .vl-tag--added');
            if (oldAdd && freshAdd) oldAdd.replaceWith(freshAdd);
          } else {
            oldBody.replaceWith(freshBody);
          }
        }
        var err = old.querySelector('.vl-err');
        if (err) err.remove();
        if (fresh.querySelector('.vl-err')) old.appendChild(fresh.querySelector('.vl-err'));
      } else {
        box.appendChild(fresh);
      }
    });
    box.querySelectorAll('.vl-aud[data-seed]').forEach(function (el) {
      if (!seen.has(el.getAttribute('data-seed'))) el.remove();
    });
    if (!items.length && !box.querySelector('.vl-aud')) {
      box.innerHTML = '<div class="nr-hint">本次没有试听条目。</div>';
    }
  }

  // ---------------- 启动 / 轮询 / 停止试听 ----------------
  async function startAudition() {
    var seeds = Array.from(S.selected).map(Number);
    if (!seeds.length) { showToast('请先勾选要试听的音色', 'warn'); return; }
    var max = (S.meta && S.meta.max_audition) || 30;
    if (seeds.length > max) { showToast('一次最多试听 ' + max + ' 个音色，请分批试听', 'warn'); return; }
    if ((S.engine || (S.meta && S.meta.engine)) !== 'chattts') { showToast('当前不是 ChatTTS 引擎，请先在工作台切换到 ChatTTS', 'warn'); return; }
    var text = ($('testText').value || '').trim();
    if (!text) { showToast('请填写试听文本', 'warn'); return; }
    var maxChars = (S.meta && S.meta.text_max_chars) || 160;
    if (text.length > maxChars) { showToast('试听文本超过 ' + maxChars + ' 字，请缩短后再试听', 'warn'); return; }
    var seed = parseInt($('seedInput').value || '', 10);
    if (!(seed >= 1 && seed <= 2147483647)) { showToast('文本种子必须是 1 ~ 2147483647 的整数', 'warn'); return; }
    S.starting = true; S.statusLocked = true;
    updateSelectionUI();
    setStatus('正在提交试听任务…');
    try {
      var r = await api('/api/voicelib/audition/start', { method: 'POST', body: { seeds: seeds, text: text, text_seed: seed } });
      S.job = r.job;
      S.starting = false;
      S.statusLocked = false;
      renderAudition();
      setStatus(S.job.message || '正在试听合成…');
      updateSelectionUI();
      startJobPolling();
      showToast('已开始试听 ' + seeds.length + ' 个音色（同一个文本、同一个种子依次合成）', 'info');
    } catch (e) {
      S.starting = false; S.statusLocked = false;
      setStatus('试听启动失败：' + e.message, true);
      showToast('试听启动失败：' + e.message, 'error');
      updateSelectionUI();
    }
  }

  function stopJobPolling() {
    if (S.jobTimer) { clearInterval(S.jobTimer); S.jobTimer = null; }
  }

  function startJobPolling() {
    stopJobPolling();
    if (!isJobRunning()) return;
    S.jobTimer = setInterval(pollJob, 1000);
  }

  async function pollJob() {
    try {
      var r = await api('/api/voicelib/audition/status');
      if (r.job) {
        var wasRunning = isJobRunning();
        S.job = r.job;
        renderAudition();
        if (isJobRunning()) {
          setStatus(S.job.message || '正在试听合成…');
          updateSelectionUI();
        } else {
          stopJobPolling();
          setStatus(S.job.message || '', S.job.status === 'error', S.job.status === 'done');
          updateSelectionUI();
          if (wasRunning) {
            if (S.job.status === 'done') showToast('试听完成：' + S.job.message, 'success');
            else if (S.job.status === 'cancelled') showToast('试听已停止', 'info');
            else if (S.job.status === 'error') showToast('试听失败：' + (S.job.error || S.job.message), 'error');
            loadMetaLight();
            loadList();
          }
        }
      }
    } catch (e) { /* 轮询失败忽略，下个周期再试 */ }
  }

  async function loadMetaLight() {
    try {
      var m = await api('/api/voicelib/meta');
      S.meta = m;
      renderHeaderStats();
      updateSelectionUI();
    } catch (e) { }
  }

  async function stopAudition() {
    try {
      var r = await api('/api/voicelib/audition/stop', { method: 'POST', body: {} });
      if (r.stopping) {
        setStatus('已请求停止：当前这条合成结束后停下');
        showToast('已请求停止试听', 'info');
      } else {
        showToast('当前没有正在运行的试听任务', 'info');
      }
    } catch (e) {
      showToast('停止试听失败：' + e.message, 'error');
    }
  }

  // ---------------- 加入音色库（仅在试听确认后） ----------------
  async function addVoice(seed) {
    seed = Number(seed);
    if (S.adding.has(seed)) return;
    S.adding.add(seed);
    renderAudition();
    try {
      var r = await api('/api/voicelib/add', { method: 'POST', body: { seed: seed } });
      S.played.add(seed);
      if (S.job && S.job.items) {
        S.job.items.forEach(function (it) {
          if (Number(it.seed) === seed) { it.added = true; it.files = [r.file]; }
        });
      }
      S.selected.delete(seed);
      showToast((r.already ? '该音色已经在音色库里：' : '已加入音色库：') +
        (r.label || r.voice) + '（' + r.file + '）；回工作台刷新页面后可在音色下拉里选择', 'success');
      renderAudition();
      updateSelectionUI();
      await loadMetaLight();
      await loadList();
    } catch (e) {
      showToast('加入音色库失败：' + e.message, 'error');
    } finally {
      S.adding.delete(seed);
      renderAudition();
    }
  }

  // ---------------- 事件绑定 ----------------
  function toggleSeed(seed) {
    seed = Number(seed);
    if (S.selected.has(seed)) S.selected.delete(seed);
    else S.selected.add(seed);
    renderCatalog();
    updateSelectionUI();
  }

  function bind() {
    $('testText').addEventListener('input', updateTextCount);
    $('btnSample').addEventListener('click', function () {
      $('testText').value = (S.meta && S.meta.default_text) || '';
      updateTextCount();
    });
    $('btnRandomSeed').addEventListener('click', function () {
      var n = Math.floor(Math.random() * 2147483646) + 1;
      $('seedInput').value = String(n);
    });
    $('btnAudition').addEventListener('click', startAudition);
    $('btnStopAudition').addEventListener('click', stopAudition);
    $('btnClearSel').addEventListener('click', function () {
      S.selected.clear();
      renderCatalog();
      updateSelectionUI();
      showToast('已清空勾选', 'info');
    });

    $('qInput').addEventListener('input', function () {
      var v = this.value;
      clearTimeout(S.searchTimer);
      S.searchTimer = setTimeout(function () {
        S.q = v.trim(); S.page = 1; S.selected.clear(); loadList();
      }, 250);
    });
    $('genderSel').addEventListener('change', function () { S.gender = this.value; S.page = 1; S.selected.clear(); loadList(); });
    $('ageSel').addEventListener('change', function () { S.age = this.value; S.page = 1; S.selected.clear(); loadList(); });
    function syncAddedButton() {
      $('btnShowAdded').textContent = S.only_added ? '查看全部' : '查看已加入';
      $('btnShowAdded').setAttribute('aria-pressed', S.only_added ? 'true' : 'false');
    }
    $('onlyNew').addEventListener('change', function () {
      S.only_new = this.checked;
      if (this.checked) {
        S.only_added = false;
        syncAddedButton();
      }
      S.page = 1; S.selected.clear(); loadList();
    });
    $('btnShowAdded').addEventListener('click', function () {
      S.only_added = !S.only_added;
      if (S.only_added) $('onlyNew').checked = false;
      S.only_new = false;
      syncAddedButton();
      if (S.job) {
        S.job.items = (S.job.items || []).filter(function (it) { return S.only_added ? it.added : true; });
        renderAudition();
      }
      this.setAttribute('aria-pressed', S.only_added ? 'true' : 'false');
      S.page = 1;
      S.selected.clear();
      loadList();
    });
    $('sortSel').addEventListener('change', function () {
      S.sort = this.value;
      S.order = (this.value === 'seed' || this.value.indexOf('rank_') === 0) ? 'asc' : 'desc';
      S.page = 1;
      S.selected.clear();
      loadList();
    });
    document.querySelectorAll('.vl-sortbtn[data-sort]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var key = btn.getAttribute('data-sort');
        if (S.sort === key) {
          S.order = S.order === 'asc' ? 'desc' : 'asc';
        } else {
          S.sort = key;
          S.order = (key === 'seed' || key.indexOf('rank_') === 0) ? 'asc' : 'desc';
        }
        $('sortSel').value = S.sort;
        S.page = 1;
        S.selected.clear();
        loadList();
      });
    });
    $('pageSizeSel').addEventListener('change', function () { S.page_size = parseInt(this.value, 10) || 50; S.page = 1; S.selected.clear(); loadList(); });
    $('btnPrev').addEventListener('click', function () {
      if (S.listLoading || S.page <= 1) return;
      S.page -= 1;
      S.selected.clear();
      loadList();
    });
    $('btnNext').addEventListener('click', function () {
      if (S.listLoading || S.page >= S.pages) return;
      S.page += 1;
      S.selected.clear();
      loadList();
    });

    $('checkPage').addEventListener('change', function () {
      var on = this.checked;
      var pageSeeds = S.rows.filter(function (r) { return !r.added; }).map(function (r) { return Number(r.seed); });
      var pageSet = new Set(pageSeeds);
      S.selected.forEach(function (seed) {
        if (pageSet.has(seed)) S.selected.delete(seed);
      });
      if (on) pageSeeds.forEach(function (seed) { S.selected.add(seed); });
      renderCatalog();
      updateSelectionUI();
    });

    $('catBody').addEventListener('change', function (ev) {
      var cb = ev.target.closest('input[data-row-check]');
      if (!cb) return;
      var tr = cb.closest('tr[data-seed]');
      if (!tr || tr.getAttribute('data-added') === '1') return;
      var seed = Number(tr.getAttribute('data-seed'));
      if (cb.checked) S.selected.add(seed); else S.selected.delete(seed);
      renderCatalog();
      updateSelectionUI();
    });

    $('catBody').addEventListener('click', function (ev) {
      if (ev.target.closest('input, button, a')) return;
      var tr = ev.target.closest('tr[data-seed]');
      if (!tr || tr.getAttribute('data-added') === '1') return;
      toggleSeed(tr.getAttribute('data-seed'));
    });

    $('audList').addEventListener('click', function (ev) {
      var btn = ev.target.closest('[data-add-seed]');
      if (!btn) return;
      addVoice(btn.getAttribute('data-add-seed'));
    });
    $('catBody').addEventListener('click', function (ev) {
      var btn = ev.target.closest('[data-play-added]');
      if (!btn) return;
      var seed = Number(btn.getAttribute('data-play-added'));
      var item = S.job && S.job.items && S.job.items.find(function (it) { return Number(it.seed) === seed && it.status === 'done' && it.url; });
      if (!item) {
        showToast('该音色没有可播放的历史试听音频，请先勾选并试听', 'info');
        return;
      }
      var player = $('audList').querySelector('.vl-aud[data-seed="' + seed + '"] audio');
      if (player) {
        player.scrollIntoView({ behavior: 'smooth', block: 'center' });
        player.play().catch(function () { showToast('浏览器未能开始播放，请点击音频播放器', 'error'); });
      } else {
        renderAudition();
        player = $('audList').querySelector('.vl-aud[data-seed="' + seed + '"] audio');
        if (player) {
          player.scrollIntoView({ behavior: 'smooth', block: 'center' });
          player.play().catch(function () { showToast('浏览器未能开始播放，请点击音频播放器', 'error'); });
        }
      }
    });
    $('audList').addEventListener('play', function (ev) {
      var audio = ev.target.closest('audio');
      if (!audio) return;
      var item = audio.closest('.vl-aud[data-seed]');
      if (!item) return;
      var seed = Number(item.getAttribute('data-seed'));
      if (!S.played.has(seed)) {
        S.played.add(seed);
        if (S.playedReady) renderCatalog();
      }
    }, true);
  }

  // ---------------- 心跳 + 服务状态 ----------------
  async function pollOverview() {
    try {
      var r = await fetch('/api/overview?pid=' + encodeURIComponent(PID) + '&vis=' + (document.visibilityState === 'visible' ? '1' : '0'), { cache: 'no-store' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      var d = await r.json();
      var eng = d.tts_engine || '';
      var online = !!d.tts_online && eng === 'chattts';
      S.serviceOnline = online;
      var led = $('svcLed');
      var st = (d.services && d.services.tts && d.services.tts.state) || '';
      if (online) { led.className = 'nr-led nr-led--ok'; $('svcText').textContent = 'ChatTTS 服务在线'; }
      else if (eng === 'chattts' && st === 'loading') { led.className = 'nr-led nr-led--warn nr-led--pulse'; $('svcText').textContent = 'ChatTTS 模型加载中…'; }
      else if (eng === 'chattts') { led.className = 'nr-led nr-led--off'; $('svcText').textContent = 'ChatTTS 服务未启动（点试听会自动启动）'; }
      else { led.className = 'nr-led nr-led--warn'; $('svcText').textContent = '当前引擎不是 ChatTTS'; }
      if (eng && eng !== S.engine) {
        S.engine = eng;
        if (S.meta) S.meta.engine = eng;
        renderEngine();
        updateSelectionUI();
      }
    } catch (e) {
      $('svcLed').className = 'nr-led nr-led--err';
      $('svcText').textContent = '后端连接失败（请确认网页服务在运行）';
    }
  }

  window.addEventListener('pagehide', function () {
    try { navigator.sendBeacon('/api/pagehide?pid=' + encodeURIComponent(PID)); } catch (e) { }
  });
  document.addEventListener('visibilitychange', function () { pollOverview(); });

  bind();
  loadMeta();
  pollOverview();
  setInterval(pollOverview, 1500);
})();
