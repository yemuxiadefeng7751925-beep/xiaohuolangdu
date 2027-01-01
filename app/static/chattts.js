/* ChatTTS 功能独立页（/chattts）前端：不依赖书目，全部原生参数可调、可试听、可保存预置音色与正式配置 */
(function () {
  'use strict';
  var PID = 'cl' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  var S = {
    meta: null,
    form: {},
    lookup: {},
    voiceMode: 'preset',
    voice: '',
    randomVoiceId: '',
    seed: 42,
    synthLoading: false,
    refineLoading: false,
    result: null,
    refineText: '',
    serviceOnline: false,
    pollTimer: null,
    toastTimer: null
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
    t.className = 'ct-toast' + (kind ? ' is-' + kind : '');
    t.hidden = false;
    clearTimeout(S.toastTimer);
    S.toastTimer = setTimeout(function () { t.hidden = true; }, kind === 'error' ? 6000 : 3200);
  }
  async function api(url, opts) {
    opts = opts || {};
    var init = { method: opts.method || 'GET', headers: {} };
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

  // ---------------- 初始化 ----------------
  async function load() {
    try {
      var m = await api('/api/chattts/lab');
      S.meta = m;
      S.lookup = {};
      S.form = {};
      (m.schema || []).forEach(function (g) {
        (g.params || []).forEach(function (p) {
          S.lookup[p.key] = p;
          S.form[p.key] = m.formal[p.key];
        });
      });
      var voices = m.voices || [];
      S.voice = voices.some(function (v) { return v.id === 'ChatTTS:2222'; })
        ? 'ChatTTS:2222' : ((voices[0] && voices[0].id) || '');
      S.seed = 42;
      S.serviceOnline = !!m.service_online;
      renderAll();
      if (!S.randomVoiceId) pickRandomVoice(true);
    } catch (e) {
      showToast('加载失败：' + e.message, 'error');
      $('statusLine').textContent = '加载失败：' + e.message;
      $('statusLine').className = 'ct-status is-err';
    }
  }

  function renderAll() {
    renderHeader();
    renderMarkers();
    renderVoices();
    renderParams();
    renderFormal();
    renderResult();
    renderHistory();
    renderExpose();
    renderStatus();
  }

  function renderHeader() {
    var m = S.meta; if (!m) return;
    $('engineTag').textContent = '语音引擎：' + (m.engine === 'chattts' ? 'ChatTTS' : m.engine);
    $('engineTag').className = 'nr-tag ' + (m.engine === 'chattts' ? 'nr-tag--ok' : 'nr-tag--warn');
    var warn = $('engineWarn');
    if (m.engine !== 'chattts') {
      warn.hidden = false;
      warn.textContent = '当前语音引擎不是 ChatTTS：本页不会自动切换引擎。请先回工作台「批量制作 → 朗读设置 → 语音引擎」切到 ChatTTS，再回本页使用。';
    } else {
      warn.hidden = true;
    }
  }

  function renderMarkers() {
    var m = S.meta; if (!m) return;
    var box = $('markerBtns');
    box.innerHTML = (m.markers || []).map(function (mk) {
      return '<button type="button" class="nr-btn nr-btn--secondary nr-btn--sm" data-marker="' + esc(mk.token) + '" title="' + esc(mk.desc) + '">插入 ' + esc(mk.token) + '（' + esc(mk.label) + '）</button>';
    }).join('');
    $('markerHelp').innerHTML = (m.markers || []).map(function (mk) {
      return '<b>' + esc(mk.token) + '</b>（' + esc(mk.label) + '）：' + esc(mk.desc);
    }).join('<br>');
  }

  function renderVoices() {
    var m = S.meta; if (!m) return;
    var sel = $('voiceSelect');
    sel.innerHTML = (m.voices || []).map(function (v) {
      return '<option value="' + esc(v.id) + '"' + (v.id === S.voice ? ' selected' : '') + '>' + esc(v.label) + '（' + esc(v.id) + '）</option>';
    }).join('') || '<option value="">没有可用的 ChatTTS 预置音色</option>';
    document.querySelectorAll('input[name="voiceMode"]').forEach(function (r) {
      r.checked = (r.value === S.voiceMode);
      r.disabled = m.engine !== 'chattts';
    });
    $('randomVoiceBox').hidden = S.voiceMode !== 'random';
    $('voiceSelect').disabled = m.engine !== 'chattts' || S.voiceMode !== 'preset';
    var iv = $('randomVoiceId');
    if (iv && S.randomVoiceId !== '' && iv.value === '' && document.activeElement !== iv) iv.value = String(S.randomVoiceId);
    updateVoiceButtons();
  }

  function updateVoiceButtons() {
    var m = S.meta; if (!m) return;
    var ok = m.engine === 'chattts';
    $('btnPickVoice').disabled = !ok;
    var rid = parseInt(($('randomVoiceId') && $('randomVoiceId').value) || '', 10);
    $('btnSaveVoice').disabled = !ok || !(rid >= 10000);
    $('btnSaveVoice').title = (!(rid >= 10000)) ? '候选号需 ≥10000（先填一个随机候选号）' : '把该候选号保存为 speaker\\<号>.csv 预置音色';
  }

  // ---------------- 参数表单 ----------------
  function fmtVal(v) {
    if (v === '' || v == null) return '空';
    return String(v);
  }
  function inputHtml(p) {
    var v = S.form[p.key];
    var id = 'p_' + p.key;
    if (p.kind === 'bool') {
      var on = Number(v) ? true : false;
      return '<label class="nr-check ct-param__bool"><input type="checkbox" id="' + id + '" data-param="' + esc(p.key) + '"' + (on ? ' checked' : '') + '><span data-bool-label="' + esc(p.key) + '">' + (on ? '开启（1）' : '关闭（0）') + '</span></label>';
    }
    if (p.kind === 'select') {
      return '<select id="' + id + '" class="nr-select ct-param__input" data-param="' + esc(p.key) + '">' +
        (p.options || []).map(function (o) {
          return '<option value="' + esc(o[0]) + '"' + (String(v) === String(o[0]) ? ' selected' : '') + '>' + esc(o[1]) + (o[0] ? '（' + esc(o[0]) + '）' : '') + '</option>';
        }).join('') + '</select>';
    }
    if (p.kind === 'text') {
      return '<input type="text" id="' + id + '" class="nr-input ct-param__input ct-param__input--wide" data-param="' + esc(p.key) + '" value="' + esc(v) + '" placeholder="如 [oral_2][laugh_0][break_6]">';
    }
    var step = p.kind === 'float' ? 0.01 : 1;
    return '<input type="number" id="' + id + '" class="nr-input ct-param__input" data-param="' + esc(p.key) + '" value="' + esc(v) + '" min="' + esc(p.min) + '" max="' + esc(p.max) + '" step="' + step + '">';
  }
  function metaLine(p) {
    if (p.kind === 'bool') return '取值 <b>0 / 1</b>（关 / 开） · 默认 <b>' + (Number(S.meta.env_defaults[p.key]) ? '1（开）' : '0（关）') + '</b>';
    if (p.kind === 'select') return '取值 <b>空（自动）/ zh / en</b> · 默认 <b>' + (S.meta.env_defaults[p.key] ? esc(S.meta.env_defaults[p.key]) : '空') + '</b>';
    if (p.kind === 'text') return '自由文本（≤300 字符） · 默认 <b>空</b>';
    return '默认 <b>' + esc(p.default) + '</b> · 范围 <b>' + esc(p.min) + ' ~ ' + esc(p.max) + '</b> · .env 初值 <b>' + esc(S.meta.env_defaults[p.key]) + '</b>';
  }
  function renderParams() {
    var m = S.meta; if (!m) return;
    var html = '';
    (m.schema || []).forEach(function (g) {
      html += '<div class="ct-group"><div class="ct-group__title">' + esc(g.title) + '</div>' +
        '<div class="ct-group__desc">' + esc(g.desc) + '</div>';
      (g.params || []).forEach(function (p) {
        html += '<div class="ct-param">' +
          '<div class="ct-param__head"><label class="ct-param__label" for="p_' + esc(p.key) + '">' + esc(p.label) + '<code>' + esc(p.key) + '</code></label>' +
          inputHtml(p) + '</div>' +
          '<div class="ct-param__meta">' + metaLine(p) + '</div>' +
          '<div class="ct-param__desc">' + esc(p.desc) + '</div>' +
          '</div>';
      });
      html += '</div>';
    });
    $('paramGroups').innerHTML = html;
  }

  function lookupKind(key) { return (S.lookup[key] && S.lookup[key].kind) || 'text'; }

  function syncFormFromDom() {
    document.querySelectorAll('[data-param]').forEach(function (el) {
      var key = el.getAttribute('data-param');
      var kind = lookupKind(key);
      if (kind === 'bool') S.form[key] = el.checked ? 1 : 0;
      else S.form[key] = el.value;
    });
  }

  function collectParams() {
    syncFormFromDom();
    var out = {};
    (S.meta.schema || []).forEach(function (g) {
      (g.params || []).forEach(function (p) {
        var v = S.form[p.key];
        if (p.kind === 'bool') { out[p.key] = Number(v) ? 1 : 0; return; }
        if (p.kind === 'select' || p.kind === 'text') { out[p.key] = (v == null ? '' : String(v)); return; }
        if (v === '' || v == null) return; // 留空：沿用当前正式值
        var n = Number(v);
        if (!isFinite(n)) throw new Error('参数「' + p.label + '」必须是数字');
        if (p.kind === 'int') {
          if (!Number.isInteger(n)) throw new Error('参数「' + p.label + '」必须是整数');
          out[p.key] = n;
        } else {
          out[p.key] = n;
        }
      });
    });
    return out;
  }

  // ---------------- 正式配置 ----------------
  function renderFormal() {
    var m = S.meta; if (!m) return;
    $('formalFile').textContent = m.formal_file || '.cache\\chattts_formal.json';
    var f = m.formal || {};
    var order = ['temperature', 'top_p', 'top_k', 'repetition_penalty', 'speed', 'skip_refine',
      'use_decoder', 'split_text', 'max_split_batch', 'preprocess', 'do_text_normalization',
      'do_homophone_replacement', 'lang', 'is_stream', 'infer_max_new_token', 'infer_min_new_token',
      'refine_temperature', 'refine_top_p', 'refine_top_k', 'refine_repetition_penalty',
      'refine_max_new_token', 'refine_min_new_token', 'refine_prompt'];
    var chips = order.map(function (k) {
      var def = S.lookup[k];
      var label = def ? def.label : k;
      var val = f[k];
      if (k === 'lang') val = val ? val : '自动';
      if (k === 'refine_prompt') val = val ? val : '空';
      return '<span class="ct-chip" title="' + esc(k) + '">' + esc(label) + ' <b>' + esc(fmtVal(val)) + '</b></span>';
    }).join('');
    chips += '<span class="ct-chip">保存状态 <b>' + (m.formal_saved ? '已保存覆盖文件' : '未保存（使用 .env 初值）') + '</b></span>';
    $('formalSummary').innerHTML = chips;
    $('btnResetFormal').hidden = !m.formal_saved;
  }

  function describeDiffs(params) {
    var f = S.meta.formal || {};
    var lines = [];
    Object.keys(params).forEach(function (k) {
      var oldV = f[k], newV = params[k];
      if (String(oldV) !== String(newV)) {
        var def = S.lookup[k];
        lines.push('· ' + (def ? def.label : k) + '（' + k + '）：' + fmtVal(oldV) + ' → ' + fmtVal(newV));
      }
    });
    return lines.join('\n');
  }

  async function doSaveFormal() {
    var params;
    try { params = collectParams(); } catch (e) { showToast(e.message, 'error'); return; }
    var diffs = describeDiffs(params);
    var msg = '把当前表单参数保存为 ChatTTS 正式合成配置？\n\n' +
      (diffs ? ('与当前正式配置的差异：\n' + diffs) : '（与当前正式配置相同）') +
      '\n\n保存后：正式合成、找种子、随机音色任务都改用这份配置；主页面参数芯片同步更新。\n写入：' + (S.meta.formal_file || '.cache\\chattts_formal.json');
    if (!window.confirm(msg)) return;
    try {
      var r = await api('/api/chattts/lab/formal', { method: 'POST', body: { params: params } });
      S.meta.formal = r.formal;
      S.meta.formal_saved = true;
      renderFormal(); renderParams();
      showToast('已保存为正式合成配置（正式合成、找种子、随机音色任务都会使用）', 'success');
    } catch (e) {
      showToast('保存失败：' + e.message, 'error');
    }
  }

  function fillDefaults() {
    if (!S.meta) return;
    var d = S.meta.env_defaults || {};
    Object.keys(d).forEach(function (k) { if (k in S.form) S.form[k] = d[k]; });
    renderParams();
    showToast('已把 .env 初值填入表单（还没保存；需要点「保存为正式合成配置」才生效）', 'info');
  }

  async function doResetFormal() {
    if (!window.confirm('删除已保存的正式配置覆盖文件，恢复为 .env 初值？\n（正式合成、找种子、随机音色任务都会跟着回到 .env 初值）')) return;
    try {
      var r = await api('/api/chattts/lab/formal/reset', { method: 'POST', body: {} });
      S.meta.formal = r.formal;
      S.meta.formal_saved = false;
      Object.keys(r.formal).forEach(function (k) { if (k in S.form) S.form[k] = r.formal[k]; });
      renderAll();
      showToast('已清除保存的覆盖，恢复 .env 默认配置', 'success');
    } catch (e) {
      showToast('恢复默认失败：' + e.message, 'error');
    }
  }

  // ---------------- 随机候选号 ----------------
  async function pickRandomVoice(silent) {
    try {
      var r = await api('/api/chattts/lab/random-voice', { method: 'POST', body: {} });
      S.randomVoiceId = r.voice_id;
      var iv = $('randomVoiceId'); if (iv) iv.value = String(r.voice_id);
      updateVoiceButtons();
      if (!silent) showToast('已换一个新的随机候选号：' + r.voice_id + '（同号同音色）', 'info');
    } catch (e) {
      if (!silent) showToast('生成候选号失败：' + e.message, 'error');
    }
  }

  async function doSaveVoice() {
    var vid = parseInt(($('randomVoiceId') && $('randomVoiceId').value) || '', 10);
    if (!(vid >= 10000)) { showToast('请先填一个 ≥10000 的随机候选号', 'warn'); return; }
    if (!window.confirm('把随机候选号 ' + vid + ' 的说话人向量保存为 speaker\\' + vid + '.csv？\n保存后它会出现在所有 ChatTTS 音色下拉里（全局可用，不绑定某本书）。')) return;
    try {
      var r = await api('/api/chattts/lab/save-voice', { method: 'POST', body: { voice_id: vid } });
      showToast(r.already ? ('候选号 ' + vid + ' 已经是预置音色') : ('已保存为预置音色：ChatTTS:' + vid), 'success');
      S.meta = await api('/api/chattts/lab');
      S.voice = 'ChatTTS:' + vid;
      S.voiceMode = 'preset';
      renderVoices(); renderHistory(); renderFormal();
    } catch (e) {
      showToast('保存预置音色失败：' + e.message, 'error');
    }
  }

  // ---------------- 合成 / 预览 / 中止 ----------------
  function renderStatus() {
    var el = $('statusLine'); if (!el) return;
    var m = S.meta;
    var cls = 'ct-status';
    var txt = '';
    if (!m) { txt = '正在加载…'; }
    else if (m.engine !== 'chattts') { txt = '当前不是 ChatTTS 模式：请先在工作台切换 TTS 引擎'; cls += ' is-err'; }
    else if (S.synthLoading) { txt = '正在合成试听…（长文本在 GTX 1080 上可能要几十秒到几分钟，期间可用「中止当前合成」）'; }
    else if (S.refineLoading) { txt = '正在做文本优化预览…'; }
    else if (S.error) { txt = S.error; cls += ' is-err'; }
    else { txt = '就绪：' + (S.serviceOnline ? 'ChatTTS 服务在线' : 'ChatTTS 服务未启动，点「开始合成试听」会自动启动'); }
    el.textContent = txt;
    el.className = cls;
    var m2 = S.meta || {};
    var can = m2.engine === 'chattts' && !S.synthLoading && !S.refineLoading;
    $('btnSynth').disabled = !can;
    $('btnRefine').disabled = !can;
    $('btnInterrupt').disabled = !(m2.engine === 'chattts');
    $('btnSynth').textContent = S.synthLoading ? '正在合成…' : '开始合成试听';
    $('btnRefine').textContent = S.refineLoading ? '正在预览…' : '文本优化预览';
  }

  function updateTextCount() {
    var t = $('labText'); if (!t) return;
    $('textCount').textContent = t.value.length + ' 字';
  }

  async function doSynth() {
    if (S.synthLoading) return;
    var text = ($('labText').value || '').trim();
    if (!text) { showToast('请先输入要合成的文本', 'warn'); return; }
    var params;
    try { params = collectParams(); } catch (e) { showToast(e.message, 'error'); return; }
    var seed = parseInt(($('seedInput').value || ''), 10);
    if (!(seed >= 1 && seed <= 2147483647)) { showToast('文本种子必须是 1 ~ 2147483647 的整数', 'warn'); return; }
    S.seed = seed;
    var body = { text: text, params: params, text_seed: seed, voice_mode: S.voiceMode };
    if (S.voiceMode === 'random') {
      var rid = parseInt(($('randomVoiceId').value || ''), 10);
      if (!(rid >= 10000)) { showToast('随机候选号必须是 ≥10000 的整数', 'warn'); return; }
      S.randomVoiceId = rid;
      body.random_voice_id = rid;
    } else {
      body.voice = $('voiceSelect').value || S.voice;
    }
    S.synthLoading = true; S.error = '';
    renderStatus();
    try {
      var r = await api('/api/chattts/lab/synth', { method: 'POST', body: body });
      S.result = r.result;
      S.meta.history = [r.result].concat((S.meta.history || []).filter(function (x) { return x.id !== r.result.id; })).slice(0, 40);
      renderResult(); renderHistory();
      var a = $('resultAudio');
      if (a) { try { a.play(); } catch (e) { /* 自动播放被浏览器拦截时忽略 */ } }
      showToast('合成完成：时长 ' + (r.result.duration_s == null ? '?' : r.result.duration_s) + ' 秒，推理耗时 ' + (r.result.elapsed_s == null ? '?' : r.result.elapsed_s) + ' 秒', 'success');
    } catch (e) {
      S.error = '合成失败：' + e.message;
      showToast(S.error, 'error');
    } finally {
      S.synthLoading = false;
      renderStatus();
    }
  }

  async function doRefine() {
    if (S.refineLoading) return;
    var text = ($('labText').value || '').trim();
    if (!text) { showToast('请先输入要预览的文本', 'warn'); return; }
    var params;
    try { params = collectParams(); } catch (e) { showToast(e.message, 'error'); return; }
    S.refineLoading = true; S.error = '';
    renderStatus();
    try {
      var r = await api('/api/chattts/lab/refine', { method: 'POST', body: { text: text, params: params } });
      S.refineText = r.text || '';
      $('refineText').textContent = S.refineText;
      $('refineBox').hidden = false;
      showToast('文本优化预览完成' + (Number(params.skip_refine) ? '（注意：当前 skip_refine=1，正式合成会跳过这一阶段）' : ''), 'success');
    } catch (e) {
      S.error = '文本优化预览失败：' + e.message;
      showToast(S.error, 'error');
    } finally {
      S.refineLoading = false;
      renderStatus();
    }
  }

  async function doInterrupt() {
    try {
      await api('/api/chattts/lab/interrupt', { method: 'POST', body: {} });
      showToast('已发送中止请求：当前这一条会在内核下一步停下', 'info');
    } catch (e) {
      showToast('中止失败：' + e.message, 'error');
    }
  }

  // ---------------- 结果 / 历史 ----------------
  function paramChips(p) {
    if (!p) return '';
    var keys = ['temperature', 'top_p', 'top_k', 'repetition_penalty', 'speed', 'skip_refine',
      'use_decoder', 'split_text', 'max_split_batch', 'preprocess', 'do_text_normalization',
      'do_homophone_replacement', 'lang', 'is_stream', 'infer_max_new_token', 'infer_min_new_token',
      'refine_prompt', 'refine_temperature', 'refine_top_p', 'refine_top_k',
      'refine_repetition_penalty', 'refine_max_new_token', 'refine_min_new_token'];
    return keys.filter(function (k) { return p[k] !== undefined; }).map(function (k) {
      var def = S.lookup[k];
      var val = p[k];
      if (k === 'lang') val = val ? val : '自动';
      if (k === 'refine_prompt') val = val ? val : '空';
      return '<span class="ct-chip" title="' + esc(k) + '">' + esc(def ? def.label : k) + ' <b>' + esc(fmtVal(val)) + '</b></span>';
    }).join('');
  }

  function renderResult() {
    var box = $('resultBox'); var r = S.result;
    if (!r) { box.hidden = true; return; }
    box.hidden = false;
    $('resultMeta').textContent = '音色 ' + (r.voice_label || r.voice) + '（' + r.voice + '） · 种子 ' + r.text_seed +
      ' · ' + r.text_chars + ' 字 · 时长 ' + (r.duration_s == null ? '?' : r.duration_s) + ' 秒 · 推理耗时 ' +
      (r.elapsed_s == null ? '?' : r.elapsed_s) + ' 秒 · ' + r.created_at;
    var a = $('resultAudio');
    if (a.getAttribute('src') !== r.url) a.setAttribute('src', r.url);
    $('resultParams').innerHTML = paramChips(r.params);
  }

  function renderHistory() {
    var box = $('historyList'); var m = S.meta;
    var list = (m && m.history) || [];
    if (!list.length) {
      box.innerHTML = '<div class="nr-hint">还没有试听记录。合成一条后这里会列出音频、参数与耗时，可回放、可回填参数。</div>';
      return;
    }
    box.innerHTML = list.map(function (it) {
      return '<div class="ct-hist">' +
        '<div class="ct-hist__head"><b>' + esc(it.voice_label || it.voice) + '</b> <span>' + esc(it.voice || '') + '</span>' +
        '<span>种子 ' + esc(it.text_seed) + ' · ' + esc(it.text_chars) + ' 字 · 时长 ' + esc(it.duration_s == null ? '?' : it.duration_s) + ' 秒 · 耗时 ' + esc(it.elapsed_s == null ? '?' : it.elapsed_s) + ' 秒</span>' +
        '<span class="nr-spacer"></span><span>' + esc(it.created_at || '') + '</span></div>' +
        '<div class="ct-hist__params">' + esc(it.text_preview || '') + (it.text_chars > 60 ? '…' : '') + '</div>' +
        '<audio controls preload="none" src="' + esc(it.url) + '"></audio>' +
        '<div class="ct-hist__acts">' +
        '<button type="button" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="hist-fill" data-id="' + esc(it.id) + '">回填参数</button>' +
        '<a class="nr-btn nr-btn--ghost nr-btn--sm" href="' + esc(it.url) + '" download="' + esc(it.file || '') + '">下载 WAV</a>' +
        '</div>' +
        '<div class="ct-chips">' + paramChips(it.params) + '</div>' +
        '</div>';
    }).join('');
  }

  function fillFromHistory(id) {
    var list = (S.meta && S.meta.history) || [];
    var it = list.filter(function (x) { return x.id === id; })[0];
    if (!it) return;
    Object.keys(it.params || {}).forEach(function (k) { if (k in S.form) S.form[k] = it.params[k]; });
    if (it.voice_mode === 'random' && it.random_voice_id) {
      S.voiceMode = 'random'; S.randomVoiceId = it.random_voice_id;
      $('randomVoiceId').value = String(it.random_voice_id);
    } else if (it.voice) {
      S.voiceMode = 'preset'; S.voice = it.voice;
    }
    S.seed = it.text_seed;
    $('seedInput').value = String(it.text_seed);
    renderParams(); renderVoices();
    showToast('已把这条记录的音色、种子和全部参数回填到表单', 'info');
  }

  function renderExpose() {
    var m = S.meta; if (!m) return;
    var groups = (m.schema || []).map(function (g) {
      return '<li><b>' + esc(g.title) + '</b>：' + (g.params || []).map(function (p) {
        return esc(p.label) + '（<code>' + esc(p.key) + '</code>）';
      }).join('、') + '</li>';
    }).join('');
    var markers = (m.markers || []).map(function (mk) {
      return '<code>' + esc(mk.token) + '</code>（' + esc(mk.label) + '）';
    }).join('、');
    var others = '文本优化预览（refine_text_only）、中止当前合成（chat.interrupt）、随机候选号采样与保存为预置音色、<code>text_seed</code> 文本种子、保存为正式合成配置';
    var nots = (m.not_exposed || []).map(function (x) {
      return '<li><b>' + esc(x.name) + '</b>：' + esc(x.reason) + '</li>';
    }).join('');
    $('exposeInfo').innerHTML =
      '<div><b>已接入（页面上全部可调，不只是展示名字）：</b></div>' +
      '<ul class="ct-expose__list">' + groups +
      '<li><b>文本内韵律标记</b>：' + markers + '</li>' +
      '<li><b>其它原生能力</b>：' + others + '</li></ul>' +
      '<div class="ct-formal__row" style="margin-top:6px"><b>本次未接入（原因写清楚，不藏着）：</b></div>' +
      '<ul class="ct-expose__list">' + nots + '</ul>';
  }

  // ---------------- 事件绑定 ----------------
  function bind() {
    $('labText').addEventListener('input', updateTextCount);
    $('btnClearText').addEventListener('click', function () { $('labText').value = ''; updateTextCount(); });
    $('btnSample').addEventListener('click', function () {
      $('labText').value = '夜色慢慢沉下来，院子里的灯一盏接一盏亮了。白洁把书轻轻合上，抬头看了一眼窗外，声音平静地说：“今天的事，就到这里吧。”';
      updateTextCount();
    });
    $('markerBtns').addEventListener('click', function (ev) {
      var btn = ev.target.closest('[data-marker]'); if (!btn) return;
      var ta = $('labText'); var token = btn.getAttribute('data-marker');
      var start = ta.selectionStart == null ? ta.value.length : ta.selectionStart;
      var end = ta.selectionEnd == null ? ta.value.length : ta.selectionEnd;
      ta.value = ta.value.slice(0, start) + token + ta.value.slice(end);
      var pos = start + token.length;
      ta.focus(); try { ta.setSelectionRange(pos, pos); } catch (e) { }
      updateTextCount();
    });
    document.querySelectorAll('input[name="voiceMode"]').forEach(function (r) {
      r.addEventListener('change', function () {
        S.voiceMode = r.checked ? r.value : S.voiceMode;
        renderVoices();
        if (S.voiceMode === 'random') {
          var iv = $('randomVoiceId');
          if (iv && !iv.value) pickRandomVoice(true);
        }
      });
    });
    $('voiceSelect').addEventListener('change', function () { S.voice = this.value; });
    $('randomVoiceId').addEventListener('input', function () {
      S.randomVoiceId = this.value;
      updateVoiceButtons();
      S.voiceMode = 'random';
      document.querySelectorAll('input[name="voiceMode"]').forEach(function (r) { r.checked = (r.value === 'random'); });
      $('randomVoiceBox').hidden = false; $('voiceSelect').disabled = true;
    });
    $('btnPickVoice').addEventListener('click', function () { pickRandomVoice(false); });
    $('btnSaveVoice').addEventListener('click', doSaveVoice);
    $('btnRandomSeed').addEventListener('click', function () {
      var n = Math.floor(Math.random() * 2147483646) + 1;
      $('seedInput').value = String(n); S.seed = n;
    });
    $('paramGroups').addEventListener('change', function (ev) {
      var el = ev.target.closest('[data-param]'); if (!el) return;
      var key = el.getAttribute('data-param');
      if (lookupKind(key) === 'bool') {
        S.form[key] = el.checked ? 1 : 0;
        var lb = document.querySelector('[data-bool-label="' + key + '"]');
        if (lb) lb.textContent = el.checked ? '开启（1）' : '关闭（0）';
      } else {
        S.form[key] = el.value;
      }
    });
    $('paramGroups').addEventListener('input', function (ev) {
      var el = ev.target.closest('[data-param]'); if (!el) return;
      var key = el.getAttribute('data-param');
      if (lookupKind(key) !== 'bool') S.form[key] = el.value;
    });
    $('btnSynth').addEventListener('click', doSynth);
    $('btnRefine').addEventListener('click', doRefine);
    $('btnInterrupt').addEventListener('click', doInterrupt);
    $('btnSaveFormal').addEventListener('click', doSaveFormal);
    $('btnFillDefaults').addEventListener('click', fillDefaults);
    $('btnResetFormal').addEventListener('click', doResetFormal);
    $('historyList').addEventListener('click', function (ev) {
      var btn = ev.target.closest('[data-action="hist-fill"]'); if (!btn) return;
      fillFromHistory(btn.getAttribute('data-id'));
    });
  }

  // ---------------- 心跳 + 服务状态 ----------------
  async function poll() {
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
      else if (eng === 'chattts') { led.className = 'nr-led nr-led--off'; $('svcText').textContent = 'ChatTTS 服务未启动（点合成会自动启动）'; }
      else { led.className = 'nr-led nr-led--warn'; $('svcText').textContent = '当前引擎不是 ChatTTS'; }
      if (S.meta && S.meta.engine !== eng) {
        S.meta.engine = eng || S.meta.engine;
        S.meta.engine_is_chattts = (eng === 'chattts');
        renderHeader(); renderStatus();
      } else if (S.meta) {
        renderStatus();
      }
    } catch (e) {
      $('svcLed').className = 'nr-led nr-led--err';
      $('svcText').textContent = '后端连接失败（请确认网页服务在运行）';
    }
  }

  window.addEventListener('pagehide', function () {
    try { navigator.sendBeacon('/api/pagehide?pid=' + encodeURIComponent(PID)); } catch (e) { }
  });
  document.addEventListener('visibilitychange', function () { poll(); });

  bind();
  load();
  poll();
  S.pollTimer = setInterval(poll, 1500);
})();
