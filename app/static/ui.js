/* 小说朗读 · 工程工作台前端逻辑（无内联事件；所有交互经 data-action / data-change / data-input 委托） */
(function () {
'use strict';

/* ---------------- 图标（45 枚内联 SVG，覆盖 3.3.5 全表） ---------------- */
const ICONS = {
  'menu': '<path d="M3 6h18M3 12h18M3 18h18"/>',
  'book': '<path d="M4 5a2 2 0 0 1 2-2h13v18H6a2 2 0 0 1-2-2z"/><path d="M8 3v18"/>',
  'library': '<path d="M4 5h5v15H4zM11 3h4v17h-4zM17 5l3 14-2.5 1L15 6z"/>',
  'folder': '<path d="M3 6a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  'folder-open': '<path d="M3 7a2 2 0 0 1 2-2h5l2 2h6a2 2 0 0 1 2 2v1H5l-2 7z"/><path d="M3 10h18l-2 8H5z"/>',
  'search': '<circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/>',
  'x': '<path d="M6 6l12 12M18 6L6 18"/>',
  'upload': '<path d="M12 16V4M7 9l5-5 5 5M4 20h16"/>',
  'download': '<path d="M12 4v12M7 11l5 5 5-5M4 20h16"/>',
  'play': '<path d="M7 4l13 8-13 8z" fill="currentColor"/>',
  'pause': '<path d="M8 4h3v16H8zM13 4h3v16h-3z" fill="currentColor"/>',
  'stop': '<path d="M6 6h12v12H6z" fill="currentColor"/>',
  'skip-prev': '<path d="M19 5v14L8 12zM5 5v14"/>',
  'skip-next': '<path d="M5 5v14l11-7zM19 5v14"/>',
  'refresh': '<path d="M20 11a8 8 0 1 0-2.3 6.3M20 4v7h-7"/>',
  'sliders': '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
  'cpu': '<rect x="6" y="6" width="12" height="12" rx="1"/><rect x="9.5" y="9.5" width="5" height="5"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
  'hard-drive': '<rect x="3" y="7" width="18" height="10" rx="2"/><path d="M7 14h.01M11 14h3"/>',
  'waveform': '<path d="M3 12h2M7 8v8M11 4v16M15 7v10M19 10v4M21 12h0"/>',
  'file-text': '<path d="M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6"/>',
  'edit': '<path d="M4 20h4L19 9l-4-4L4 16zM13 7l4 4"/>',
  'trash': '<path d="M5 7h14M10 11v6M14 11v6M7 7l1 13h8l1-13M9 7V4h6v3"/>',
  'plus': '<path d="M12 5v14M5 12h14"/>',
  'check': '<path d="M5 12l5 5 9-10"/>',
  'chevron-right': '<path d="M9 5l7 7-7 7"/>',
  'chevron-down': '<path d="M5 9l7 7 7-7"/>',
  'chevron-left': '<path d="M15 5l-7 7 7 7"/>',
  'alert-triangle': '<path d="M12 3l10 18H2zM12 9v5M12 17h.01"/>',
  'alert-circle': '<circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16h.01"/>',
  'info': '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>',
  'copy': '<rect x="8" y="8" width="12" height="12" rx="1"/><path d="M16 8V4H4v12h4"/>',
  'list': '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  'terminal': '<rect x="4" y="5" width="16" height="14" rx="1"/><path d="M8 9l3 3-3 3M13 15h4"/>',
  'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  'volume-2': '<path d="M4 9v6h4l5 4V5L8 9zM16 8a6 6 0 0 1 0 8M19 5a10 10 0 0 1 0 14"/>',
  'locate': '<circle cx="12" cy="12" r="7"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/><circle cx="12" cy="12" r="1.5" fill="currentColor"/>',
  'panel-right': '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>',
  'zap': '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  'headphones': '<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="4" y="14" width="4" height="6" rx="1"/><rect x="16" y="14" width="4" height="6" rx="1"/>',
  'package': '<path d="M12 3l9 5v8l-9 5-9-5V8zM3 8l9 5 9-5M12 13v8"/>',
  'rotate-ccw': '<path d="M3 4v6h6M3.5 10a9 9 0 1 1 2 6"/>',
  'arrow-up': '<path d="M12 20V5M6 11l6-6 6 6"/>',
  'sun': '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  'moon': '<path d="M20 14A8 8 0 1 1 10 4a6.5 6.5 0 0 0 10 10z"/>',
  'external-link': '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'
};
function icon(name, size) {
  size = size || 14;
  const body = ICONS[name] || ICONS.info;
  return '<svg class="nr-icon" width="' + size + '" height="' + size + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + '</svg>';
}
function hydrateIcons(root) {
  (root || document).querySelectorAll('[data-icon]').forEach(function (el) {
    if (!el.firstElementChild) el.innerHTML = icon(el.dataset.icon, parseInt(el.dataset.iconSize || '14', 10) || 14);
  });
}

/* ---------------- 情绪词表（六家族 68 词） ---------------- */
const EMO_FAMILIES = {
  neutral: ['平静', '平淡', '平静（叙述）', '陈述', '回忆', '沉思', '自嘲', '轻松', '冷静', '随口', '停顿', '思索', '迟疑', '疑问', '反问', '肯定', '否定', '安慰', '解释', '提醒', '催促', '叮嘱', '无奈', '叹息', '苦笑', '苦笑/感叹', '感慨', '期待', '试探', '犹豫', '客气', '正式', '随意', '严肃', '郑重', '自信', '笃定', '调侃', '戏谑', '冷漠', '轻蔑', '不屑', '鄙夷', '愤怒', '暴怒', '怒吼', '咆哮', '斥责', '咒骂', '质问', '威胁', '冷笑', '讥讽', '嘲讽', '讽刺', '厌恶', '烦躁', '不满', '委屈', '焦急', '急切', '催促（急）', '惊慌', '恐惧', '害怕', '惊恐', '紧张', '紧绷', '颤抖', '惊愕', '震惊', '惊讶', '诧异', '释然', '放松', '安心', '欣慰', '满足', '得意', '欣喜', '喜悦', '高兴', '开心', '兴奋', '激动', '狂喜', '大笑', '轻笑', '微笑', '温柔', '亲昵', '甜蜜', '深情', '柔情', '羞涩', '害羞', '撒娇', '恳求', '哀求', '悲伤', '难过', '忧伤', '沉痛', '悲痛', '绝望', '心酸', '哽咽', '哭泣', '惨叫', '痛苦', '呻吟', '虚弱', '疲惫', '恍惚', '醉意', '疯狂', '狰狞', '阴森', '冷冽', '决绝', '坚定', '豪迈', '高声', '低声', '耳语', '喊叫', '沉默']
};
/* 实际分类表（上面仅作词库兜底，下面覆盖为六家族精确归属） */
const EMO_TABLE = {
  neutral: ['平静', '平淡', '随口', '陈述', '自言自语', '轻声', '低声', '耳语', '沉默', '停顿'],
  soft: ['温柔', '亲昵', '羞涩', '甜蜜', '深情', '试探', '期待', '安慰', '恳求', '撒娇', '犹豫', '迟疑', '思索', '回忆'],
  joy: ['开心', '兴奋', '大笑', '轻笑', '欣喜', '得意', '满足', '感慨'],
  sad: ['悲伤', '难过', '委屈', '心酸', '绝望', '疲惫', '无奈', '叹息', '哽咽', '沉痛'],
  anger: ['愤怒', '暴怒', '怒吼', '斥责', '咒骂', '威胁', '质问', '冷笑', '讥讽', '厌恶', '烦躁', '不满', '不屑'],
  tense: ['紧张', '焦急', '惊慌', '恐惧', '震惊', '惊讶', '警惕', '阴森', '疯狂']
};
const EMO_MAP = {};
Object.keys(EMO_TABLE).forEach(function (fam) { EMO_TABLE[fam].forEach(function (w) { EMO_MAP[w] = fam; }); });
function emoClass(word) { return EMO_MAP[String(word || '').trim()] || 'unknown'; }
function emoBadge(word) {
  const w = String(word || '').trim() || '平静';
  const fam = emoClass(w);
  return '<span class="nr-emo nr-emo--' + fam + '" title="情绪：' + esc(w) + '">' + esc(w) + '</span>';
}
function fillEmoList() {
  const dl = $('emoList'); if (!dl) return;
  const all = [];
  Object.keys(EMO_TABLE).forEach(function (k) { EMO_TABLE[k].forEach(function (w) { if (all.indexOf(w) < 0) all.push(w); }); });
  const frag = document.createDocumentFragment();
  all.forEach(function (w) { const o = document.createElement('option'); o.value = w; frag.appendChild(o); });
  dl.innerHTML = ''; dl.appendChild(frag);
}

/* ---------------- 常量 / 存储键 ---------------- */
const LS_KEYS = {
  bid: 'nr_lite_bid', sel: 'nr_lite_sel', prefetch: 'nr_lite_prefetch_ahead', rate: 'nr_lite_playback_rate',
  tab: 'nr_lite_tab', sidebar: 'nr_lite_sidebar', theme: 'nr_lite_reader_theme', synthOpen: 'nr_lite_synth_open'
};
const TABS = ['read', 'chapters', 'batch', 'chatseed', 'logs'];
const SIDE_PAGE = 100, DET_PAGE = 100;
const PREFETCH_DEFAULT = 3, PREFETCH_MIN = 1, PREFETCH_MAX = 99999, HOT_KEEP = 3;
const PLAY_RATE_MIN = 0.01, PLAY_RATE_MAX = 3.00, PLAY_RATE_DEFAULT = 1.00, PLAY_RATE_STEP = 0.01;
const NATIVE_RATE_MIN = 0.0625; // Chromium HTMLMediaElement.playbackRate 下限（低于此值会抛 NotSupportedError）
const DUTY_STATES = new WeakMap();
const APPLIED_RATES = new WeakMap();
const CONFIRM_DELAY = 200;

/* ---------------- 运行状态 ---------------- */
const S = {
  ov: null, bid: null, book: null, tab: 'read',
  lib: { q: '', cat: '', sort: 'name', offset: 0, limit: 60, total: 0, items: [], categories: [], loaded: false, loading: false, error: '', lastAt: 0 },
  synth: { items: [], total: 0, expanded: {}, chaptersOpen: {}, loaded: false, loading: false, error: '', lastAt: 0 },
  ui: { sidebarCollapsed: false, explorerTab: 'books', inspectorOpen: false, readerTheme: 'dark', explorerDrawer: false, chapterDrawer: false, popover: '' },
  logAuto: true, logAtTop: true, logPullAt: 0, logLoading: false, logError: '', logPath: '', logPathReal: '', logTextRaw: '', logRenderedText: null, logReqToken: 0,
  logSwitches: null, logSwitchMeta: [],
  sel: null, selBid: null, selVer: 0, lastSelIdx: null,
  browse: { path: [], sidePage: 0, detPage: 0 },
  lazy: { chMap: new Map(), nodeMap: new Map(), pageMap: new Map(), inflight: new Map(), stats: null, statsSig: '', statsPending: '' },
  search: { open: false, q: '', items: [], total: 0, page: 0, loading: false, error: '', token: 0, task: '', scanned: 0, totalCh: 0, poll: 0 },
  pick: new Set(), lastPickKey: null,
  readIdx: null, readChapter: null, readToken: 0, readCache: {}, readLoading: false, readError: '', readSig: '', readLoadTimer: 0,
  pageIndices: [], jobBooks: {}, _chMapBook: null,
  detailBusy: false, stateBusy: false, lastDetailPull: 0, prevJobStatus: null,
  seedInfo: null, seedInfoBid: '', seedInfoLoading: false, seedInfoError: '',
  seed: { open: false, token: 0, text: '', manual: '', manualDirty: false, direct: '', results: null, auditionBusy: false, selecting: null, resetting: false, savingDirect: false, error: '', directError: '', auditionError: '', status: { kind: 'idle', text: '' }, statusMsg: '' },
  qseed: { open: false, loading: false, loadError: '', token: 0, defaults: { seed_min: 10, seed_max: 20, seed_default: 12, test_max_chars: 200, ref_text_max_chars: 400 }, samples: [], samplesDir: '', sample: '', refText: '', refSource: '', refRegister: '', testText: '', testMeta: null, testLoading: false, testBid: '', testVersion: '', testVersions: [], book: null, voice: '', voiceLabel: '', engine: '', modelLabel: '', count: '12', job: null, pollTimer: null, error: '', uploading: false, starting: false, stopping: false, screen: null, screenPollTimer: null, screenStarting: false, screenStopping: false, screenError: '', screenCfg: { per_batch: '20', batch_count: '10', final_keep: '10', base_seed: '1441136385' }, screenDefaults: { per_batch: 20, batch_count: 10, final_keep: 10, base_seed: 1441136385 }, sampleProfile: null, analysisLoading: false, analysisConfirming: false, analysisError: '' },
  edit: null, editError: '', editSaving: false,
  // GPT-SoVITS 专用批量找种子（与 Qwen3-TTS quickseed 状态完全分开）
  gseed: { open: false, loading: false, loadError: '', token: 0, bid: '', config: null, defaults: null, ref: null, refSaving: false, refMsg: '', voice: '', voiceLabel: '', engine: '', model: '', gptModel: '', modelLabel: '', params: { temperature: '0.92', top_p: '0.98', top_k: '50', speed: '1.0' }, savedParams: null, paramsDirty: false, saving: false, savedMsg: '', savedAt: 0, testText: '', seedsText: '', count: '12', job: null, pollTimer: null, error: '', starting: false, stopping: false, selectedSeed: null },
  // ChatTTS 参数说明与正式配置（/api/chattts/lab 缓存；找种子与随机音色探索共用参数编辑器）
  chatlab: { meta: null, loading: null, failed: '', rev: 0 },
  // ChatTTS 专用找种子（独立面板：不使用白洁样板与相似度评分，只换 text_seed；参数可调，调好可保存为正式配置）
  cseed: { open: false, loading: false, loadError: '', token: 0, bid: '', config: null, defaults: { seed_min: 10, seed_max: 20, seed_default: 12 }, voice: '', voiceLabel: '', voiceCount: 0, voices: [], bookVoice: '', bookVoiceLabel: '', bookVoiceOk: false, engine: '', adapter: '', model: '', modelLabel: '', params: { temperature: '0.3', top_p: '0.7', top_k: '20', speed: '5', skip_refine: '1' }, paramForm: null, paramFormRev: 0, view: 'seed', fixed: null, testText: '', testLoading: false, testMsg: '', seedsText: '', count: '12', job: null, pollTimer: null, error: '', starting: false, stopping: false },
  // ChatTTS 随机音色探索（随机采样新说话人向量 → 样板文字合成 → 与样板对比排序）
  // retest*：固定文本种子复测（锁定一个候选号 = 同一音色，只换 text_seed 逐条对比并统计稳定性）
  cv: { loading: false, loadError: '', token: 0, bid: '', samples: [], samplesDir: '', sample: '', sampleText: '', sampleTextDirty: false, count: '', startVoice: '', textSeed: '', defaults: null, config: null, paramForm: null, paramFormRev: 0, job: null, pollTimer: null, error: '', starting: false, stopping: false, saving: '', bookVoice: '', retestVoice: '', retestSeeds: '', retestCount: '', retestJob: null, retestStarting: false, retestStopping: false, retestError: '', retestMissing: false },
  imp: { open: false, tab: 'upload', file: null, uploading: false, ctl: null, token: 0, path: '', loading: false, error: '', aborted: false },
  batch: { forceScript: false, forceTts: false, formats: ['m4b'], submitting: null, error: '', jobPending: null },
  scopeModal: { open: false, q: '' },
  jobBar: { key: '', showUntil: 0 },
  jobConsole: { sig: '', pointerDown: false, pending: false, pendingJob: null },
  bookPop: { open: false, loaded: false, loading: false, error: '', items: [], at: 0, kbIdx: 0, requestId: 0 },
  svcPop: { open: false, which: '', pending: null, error: '', sig: '' },
  modalStack: [], confirmState: null, playStatusRaw: '', toastTimers: [], focusedBefore: null
};

/* ---------------- 基础工具 ---------------- */
function $(id) { return document.getElementById(id); }
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
    return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
  });
}
function fmtDur(sec) {
  sec = Math.max(0, Math.round(Number(sec) || 0));
  if (sec < 60) return sec + ' 秒';
  const m = Math.floor(sec / 60), s = sec % 60;
  if (m < 60) return m + ' 分' + (s ? ' ' + s + ' 秒' : '');
  const h = Math.floor(m / 60);
  return h + ' 小时' + (m % 60 ? ' ' + (m % 60) + ' 分' : '');
}
function fmtSize(n) {
  n = Number(n) || 0;
  if (n >= 1048576) return (n / 1048576).toFixed(1) + ' MB';
  if (n >= 1024) return (n / 1024).toFixed(0) + ' KB';
  return n + ' B';
}
function fmtChars(n) {
  n = Number(n) || 0;
  if (n >= 100000000) return (n / 100000000).toFixed(1) + ' 亿字';
  if (n >= 10000) return (n / 10000).toFixed(1) + ' 万字';
  return n ? n + ' 字' : '';
}
function fmtGB(mb) { return (Number(mb || 0) / 1024).toFixed(1); }
function fmtLibCount(n) {
  n = Number(n) || 0;
  if (n <= 999) return String(n);
  if (n < 10000) return (n / 1000).toFixed(1) + 'k';
  return (n / 10000).toFixed(1) + ' 万';
}
function midEllipsis(s, head, tail) {
  s = String(s == null ? '' : s);
  head = head == null ? 18 : head; tail = tail == null ? 24 : tail;
  if (s.length <= head + tail + 1) return s;
  return s.slice(0, head) + '…' + s.slice(-tail);
}
function timeAgo(ts) {
  if (!ts) return '';
  const d = Math.max(0, Date.now() - ts * 1000);
  if (d < 60000) return '刚刚';
  if (d < 3600000) return Math.floor(d / 60000) + ' 分钟前';
  if (d < 86400000) return Math.floor(d / 3600000) + ' 小时前';
  return Math.floor(d / 86400000) + ' 天前';
}
function isTyping(el) {
  if (!el) return false;
  const tag = el.tagName;
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable;
}
function isInteractive(el) {
  if (!el) return false;
  return !!el.closest('button,a,input,select,textarea,label,[role="button"],[tabindex]');
}
function saveLS(k, v) { try { localStorage.setItem(k, String(v)); } catch (e) {} }
function readLS(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : v; } catch (e) { return d; } }
function removeLS(k) { try { localStorage.removeItem(k); } catch (e) {} }
function clampNum(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function setLed(el, cls, pulse) {
  if (!el) return;
  el.className = 'nr-led' + (cls ? ' nr-led--' + cls : '') + (pulse ? ' nr-led--pulse' : '');
}

/* ---------------- API ---------------- */
async function api(url, opt) {
  const o = Object.assign({}, opt || {});
  o.headers = Object.assign({}, o.headers || {});
  if (o.body && !(o.body instanceof FormData)) {
    o.headers['Content-Type'] = 'application/json';
    if (typeof o.body !== 'string') o.body = JSON.stringify(o.body);
  }
  let r;
  try { r = await fetch(url, o); } catch (e) { throw new Error('无法连接网页服务'); }
  const txt = await r.text();
  let d = null;
  try { d = txt ? JSON.parse(txt) : {}; } catch (e) { d = null; }
  if (!r.ok || (d && d.error)) {
    const msg = (d && d.error) ? d.error : ('HTTP ' + r.status);
    throw new Error(msg);
  }
  if (d == null) throw new Error('响应解析失败');
  return d;
}

/* ---------------- Toast ---------------- */
function removeToastEl(el) {
  if (!el || !el.parentNode) return;
  if (el._timer) { clearTimeout(el._timer); el._timer = null; }
  el.classList.add('is-leaving');
  setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 190);
}
function toast(msg, typeOrMs, msArg) {
  let type = 'info', ms = null;
  if (typeof typeOrMs === 'number') { ms = typeOrMs; }
  else if (typeof typeOrMs === 'string') { type = typeOrMs; ms = msArg == null ? null : msArg; }
  const durations = { success: 3200, info: 3200, warning: 4000, error: 6000 };
  if (!durations[type]) type = 'info';
  if (ms == null) ms = durations[type];
  const stack = $('toastStack'); if (!stack) return;
  while (stack.children.length >= 3) {
    const first = stack.firstElementChild;
    if (first._timer) clearTimeout(first._timer);
    stack.removeChild(first);
  }
  const el = document.createElement('div');
  el.className = 'nr-toast nr-toast--' + type;
  el.setAttribute('role', type === 'error' ? 'alert' : 'status');
  const ic = type === 'success' ? 'check' : (type === 'warning' ? 'alert-triangle' : (type === 'error' ? 'alert-circle' : 'info'));
  el.innerHTML = '<span class="nr-toast__icon">' + icon(ic, 14) + '</span><span class="nr-toast__msg">' + esc(msg) + '</span>' +
    '<button class="nr-toast__x" type="button" aria-label="关闭提示">' + icon('x', 11) + '</button>';
  let remain = ms, start = 0, timer = null;
  function arm() {
    start = Date.now();
    timer = setTimeout(function () { removeToastEl(el); }, Math.max(0, remain));
    el._timer = timer;
  }
  el.addEventListener('mouseenter', function () { clearTimeout(timer); el._timer = null; remain -= Date.now() - start; });
  el.addEventListener('mouseleave', function () { if (remain <= 0) removeToastEl(el); else arm(); });
  el.querySelector('.nr-toast__x').addEventListener('click', function () { removeToastEl(el); });
  stack.appendChild(el);
  arm();
}

/* ---------------- 剪贴板 ---------------- */
async function copyText(text) {
  if (!text) throw new Error('没有可复制的内容');
  if (navigator.clipboard && navigator.clipboard.writeText) {
    try { await navigator.clipboard.writeText(text); return; } catch (e) { /* 回退 */ }
  }
  const ta = document.createElement('textarea');
  ta.value = text; ta.setAttribute('readonly', '');
  ta.className = 'nr-offscreen';
  document.body.appendChild(ta);
  ta.select();
  const ok = document.execCommand('copy');
  document.body.removeChild(ta);
  if (!ok) throw new Error('浏览器拒绝写入剪贴板');
}
async function doCopy(text, okMsg) {
  try { await copyText(text); toast(okMsg || '已复制', 'success'); }
  catch (e) { toast('复制失败：' + e.message, 'error'); }
}

/* ---------------- 模态管理 ---------------- */
function focusablesIn(el) {
  return Array.from(el.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])'))
    .filter(function (n) { return n.getClientRects().length > 0; });
}
function showModalEl(el, focusSel) {
  if (!el) return;
  el._lastFocus = document.activeElement;
  el.hidden = false;
  if (S.modalStack.indexOf(el) < 0) S.modalStack.push(el);
  $('appShell').inert = true;
  requestAnimationFrame(function () {
    let target = null;
    if (focusSel) target = el.querySelector(focusSel);
    if (!target) target = el.querySelector('[data-autofocus]');
    if (!target) { const f = focusablesIn(el); target = f[0] || null; }
    if (!target) target = el.querySelector('[role="dialog"]');
    if (target) { try { target.focus(); } catch (e) {} }
  });
}
function hideModalEl(el, restore) {
  if (!el) return;
  const i = S.modalStack.indexOf(el);
  if (i >= 0) S.modalStack.splice(i, 1);
  el.hidden = true;
  if (!S.modalStack.length && !S.confirmState) $('appShell').inert = false;
  if (restore !== false && el._lastFocus && el._lastFocus.isConnected) {
    const lf = el._lastFocus;
    setTimeout(function () { try { lf.focus(); } catch (e) {} }, 0);
  }
}
function topModalEl() {
  if (S.confirmState) return $('confirmModal');
  return S.modalStack.length ? S.modalStack[S.modalStack.length - 1] : null;
}
function confirmDlg(opts) {
  opts = opts || {};
  return new Promise(function (resolve) {
    if (S.confirmState) { resolve(false); return; }
    const el = $('confirmModal');
    const last = document.activeElement;
    S.confirmState = { opts: opts, resolve: resolve, lastFocus: last };
    el.innerHTML = '<div class="nr-dialog nr-dialog--sm" role="alertdialog" aria-modal="true" aria-labelledby="confirmTitle" aria-describedby="confirmBody" tabindex="-1">' +
      '<div class="nr-dialog__head"><h3 class="nr-dialog__title" id="confirmTitle">' + esc(opts.title || '确认操作') + '</h3></div>' +
      '<div class="nr-dialog__body"><div id="confirmBody" class="nr-confirmbody">' + esc(opts.body || '') + '</div></div>' +
      '<div class="nr-dialog__foot"><span class="nr-spacer"></span>' +
      '<button class="nr-btn nr-btn--secondary" data-action="confirm-cancel">' + esc(opts.cancelText || '取消') + '</button>' +
      '<button class="nr-btn ' + (opts.danger ? 'nr-btn--danger-solid' : 'nr-btn--primary') + '" data-action="confirm-ok">' + esc(opts.okText || '确定') + '</button>' +
      '</div></div>';
    el.hidden = false;
    $('appShell').inert = true;
    requestAnimationFrame(function () {
      const b = opts.danger ? el.querySelector('[data-action="confirm-cancel"]') : el.querySelector('[data-action="confirm-ok"]');
      if (b) b.focus();
    });
  });
}
function resolveConfirm(ok) {
  const st = S.confirmState;
  if (!st) return;
  S.confirmState = null;
  const el = $('confirmModal');
  el.hidden = true; el.innerHTML = '';
  if (!S.modalStack.length) $('appShell').inert = false;
  const lf = st.lastFocus;
  if (lf && lf.isConnected) setTimeout(function () { try { lf.focus(); } catch (e) {} }, 0);
  st.resolve(!!ok);
}

/* ---------------- 自绘 Tooltip ---------------- */
let tipState = { el: null, timer: null, target: null };
function hideTip() {
  clearTimeout(tipState.timer); tipState.timer = null; tipState.target = null;
  const el = $('tooltip'); if (el) el.hidden = true;
}
function showTipNow(target) {
  const text = target && target.dataset ? target.dataset.tip : '';
  if (!text) return;
  const el = $('tooltip');
  el.textContent = text; el.hidden = false;
  const r = target.getBoundingClientRect();
  const tw = el.offsetWidth, th = el.offsetHeight;
  let left = r.left + r.width / 2 - tw / 2;
  left = clampNum(left, 6, window.innerWidth - tw - 6);
  let top = r.bottom + 6;
  if (top + th > window.innerHeight - 6) top = r.top - th - 6;
  if (top < 6) top = 6;
  el.style.left = left + 'px'; el.style.top = top + 'px';
}
function bindTooltip() {
  let lastPointerAt = 0;
  document.addEventListener('pointerdown', function () { lastPointerAt = Date.now(); hideTip(); }, true);
  document.addEventListener('mouseover', function (e) {
    const t = e.target.closest ? e.target.closest('[data-tip]') : null;
    if (!t) return;
    if (tipState.target === t) return;
    hideTip(); tipState.target = t;
    tipState.timer = setTimeout(function () { if (tipState.target === t) showTipNow(t); }, 300);
  });
  document.addEventListener('mouseout', function (e) {
    const t = e.target.closest ? e.target.closest('[data-tip]') : null;
    if (!t) return;
    if (e.relatedTarget && t.contains(e.relatedTarget)) return;
    hideTip();
  });
  document.addEventListener('focusin', function (e) {
    // 鼠标点击产生的焦点不弹提示，避免按钮浮层常驻遮挡界面；仅键盘聚焦时显示
    if (Date.now() - lastPointerAt < 500) return;
    const t = e.target.closest ? e.target.closest('[data-tip]') : null;
    if (!t) return;
    hideTip(); tipState.target = t;
    tipState.timer = setTimeout(function () { if (tipState.target === t) showTipNow(t); }, 300);
  });
  document.addEventListener('focusout', function () { hideTip(); });
  window.addEventListener('scroll', hideTip, true);
  window.addEventListener('resize', hideTip);
}

/* ---------------- 通用轻量渲染（签名缓存） ---------------- */
function setHTMLIfChanged(el, html, sig) {
  if (!el) return false;
  if (sig != null && el._sig === sig) return false;
  el.innerHTML = html;
  if (sig != null) el._sig = sig;
  return true;
}
function emptyHtml(iconName, title, desc, actsHtml, cls) {
  return '<div class="nr-empty ' + (cls || '') + '"><span class="nr-empty__icon">' + icon(iconName || 'info', 18) + '</span>' +
    '<div class="nr-empty__title">' + esc(title || '') + '</div>' +
    (desc ? '<div class="nr-empty__desc">' + esc(desc) + '</div>' : '') +
    (actsHtml ? '<div class="nr-empty__acts">' + actsHtml + '</div>' : '') + '</div>';
}
function skeletonHtml(rows) {
  let h = '<div class="nr-skeleton">';
  for (let i = 0; i < (rows || 4); i++) h += '<div class="nr-skel nr-skel--' + (i === 0 ? 'title' : (i % 2 ? 'w80' : 'w60')) + '"></div>';
  return h + '</div>';
}
function pctOf(a, b) { return b > 0 ? clampNum(Math.round(a / b * 100), 0, 100) : 0; }
function fmtNum(n) { return Number(n || 0).toLocaleString('zh-CN'); }
/* ---------------- 中文日志转换（原样搬迁） ---------------- */
function ttsModelFile() { return (S.ov && S.ov.tts_model) || ''; }
function ttsModelLabel() {
  const f = ttsModelFile();
  if (S.ov && S.ov.tts_engine === 'chattts') return 'ChatTTS 官方预训练 · PyTorch（多音色种子）';
  if (/1\.7B-CustomVoice-Q8_0/i.test(f)) return '1.7B Q8_0 · 质量优先';
  if (/1\.7B-CustomVoice-Q4_K/i.test(f)) return '1.7B Q4_K · 速度优先';
  if (/0\.6B-CustomVoice-Q8_0/i.test(f)) return '0.6B Q8_0 · 小模型';
  return f || '未检测到模型';
}
function ttsModelShort() {
  const f = ttsModelFile();
  const m = f.match(/(?:1\.7B|0\.6B)-CustomVoice-(Q\d(?:_\d|_K)?)\.gguf/i);
  return m ? m[1] : '';
}
function zhAppLogLine(line) {
  let raw = String(line == null ? '' : line);
  if (/TTS 健康信息\s*=/.test(raw)) {
    const pre = raw.slice(0, raw.indexOf('TTS 健康信息'));
    return pre + '语音模型：' + (ttsModelFile() || '未知') + '（' + ttsModelLabel() + '）';
  }
  if (/全书单音色：/.test(raw) && ttsModelFile()) {
    raw = raw.replace(/全书单音色：([^\s（]+)/, '全书单音色：$1（' + ttsModelFile() + ' · ' + ttsModelLabel() + '）');
  }
  raw = raw.replace(/\|\s*INFO\s*\|/g, '| 信息 |')
    .replace(/\|\s*WARNING\s*\|/g, '| 警告 |')
    .replace(/\|\s*ERROR\s*\|/g, '| 错误 |')
    .replace(/\|\s*DEBUG\s*\|/g, '| 调试 |')
    .replace(/\|\s*CRITICAL\s*\|/g, '| 严重 |');
  if (/TTS 模型=/.test(raw)) {
    raw = raw.replace(/TTS 模型=/g, '语音模型：')
      .replace(/\s*\|\s*标签=/g, '｜标签：')
      .replace(/\s*\|\s*健康检查=/g, '｜接口检查：')
      .replace(/[{}]/g, '')
      .replace(/'status':\s*'ok'/g, '状态正常')
      .replace(/'status':\s*([^,，]+)/g, '状态：$1')
      .replace(/,?\s*'model':\s*'([^']+)'/g, '，模型：$1')
      .replace(/,?\s*'model':\s*([^,，]+)/g, '，模型：$1')
      .replace(/'([a-z_]+)':\s*/g, '$1：')
      .replace(/状态正常\s*，\s*，/g, '状态正常，');
  }
  if (/任务完成 \|/.test(raw)) {
    const m = raw.match(/任务完成 \| ([^|]+) \| ([^|]+) \| 耗时 ([\d.]+)s \| (.*)$/);
    if (m) {
      const kind = m[1].trim(), book = m[2].trim(), dur = fmtDur(Number(m[3])), body = m[4];
      const parts = [];
      const script = body.match(/'script':\s*\{([^}]*)\}/);
      if (script) {
        const b = script[1];
        if (/'skipped':\s*True/.test(b)) parts.push('程序切段：已跳过');
        else {
          const g = function (k) { return (b.match(new RegExp("'" + k + "':\\s*([\\d.]+)")) || [])[1] || '0'; };
          parts.push('程序切段：' + g('chapters_done') + ' 章 / ' + g('blocks') + ' 块 / ' + g('chars') + ' 字 / 用时 ' + fmtDur(Number(g('seconds'))));
        }
      }
      const tts = body.match(/'tts':\s*\{([^}]*)\}/);
      if (tts) {
        const b = tts[1];
        if (/'skipped':\s*True/.test(b)) parts.push('语音合成：已跳过');
        else {
          const g = function (k) { return (b.match(new RegExp("'" + k + "':\\s*([\\d.]+)")) || [])[1] || '0'; };
          const v = (b.match(/'voice':\s*'([^']*)'/) || [])[1] || '';
          parts.push('语音合成：' + g('chapters_done') + ' 章 / ' + g('lines') + ' 条 / 音色 ' + v + ' / 用时 ' + fmtDur(Number(g('seconds'))));
        }
      }
      const outsRaw = Array.from(body.matchAll(/'format':\s*'([^']+)',\s*'file':\s*'([^']+)',\s*'bytes':\s*(\d+),\s*'duration_s':\s*([\d.]+),\s*'chapters':\s*(\d+)/g));
      const seen = new Set();
      const outs = outsRaw.filter(function (o) { const k = o[1] + '|' + o[2] + '|' + o[3] + '|' + o[4] + '|' + o[5]; if (seen.has(k)) return false; seen.add(k); return true; });
      if (outs.length) {
        const txt = outs.map(function (o) { return String(o[1]).toUpperCase() + ' 成品 ' + o[2] + '（' + (Number(o[3]) / 1048576).toFixed(2) + ' MB，' + fmtDur(Number(o[4])) + '，' + o[5] + ' 章）'; }).join('、');
        parts.push('封装：' + outs.length + ' 个成品：' + txt);
      }
      const asm = body.match(/'assembled':\s*(\d+)/);
      if (asm && Number(asm[1]) > 0) parts.push('补拼章节：' + asm[1] + ' 章');
      return '任务完成 | ' + kind + ' | ' + book + ' | 耗时 ' + dur + (parts.length ? ' | ' + parts.join('；') : '');
    }
  }
  if (/任务开始 \|/.test(raw)) {
    const km = { chapters: '章节', force: '强制重做', force_tts: '强制重做语音', formats: '输出格式', tts_model: '语音模型' };
    raw = raw.replace(/params=\{([\s\S]*)\}\s*$/, function (mm, body) {
      let b = body;
      b = b.replace(/'chapters':\s*\[([^\]]*)\]/, function (m0, arr) {
        const xs = arr.split(',').map(function (x) { return x.trim(); }).filter(Boolean);
        return '章节：' + (xs.length <= 6 ? xs.map(function (x) { return '第' + x + '章'; }).join('、') : xs.length + ' 章');
      });
      b = b.replace(/'formats':\s*\[([^\]]*)\]/, function (m0, arr) { return '输出格式：' + arr.replace(/'/g, '').split(',').map(function (x) { return x.trim().toUpperCase(); }).join('、'); });
      b = b.replace(/'tts_model':\s*'auto'/g, '语音模型：自动');
      b = b.replace(/'([a-z_]+)':\s*/g, function (m0, k) { return (k in km ? km[k] + '：' : m0); })
        .replace(/\bTrue\b/g, '是').replace(/\bFalse\b/g, '否').replace(/\bNone\b/g, '自动');
      return b.replace(/['{}]/g, '').replace(/,\s*/g, '；');
    });
  }
  return raw;
}
function llmShortName(m) {
  if (!m) return '';
  const s = String(m.name || '').replace(/\.gguf$/i, '');
  if (/DeepSeek-V4-Pro/i.test(s)) return 'DeepSeek-V4-Pro 9B';
  if (/Huihui-Qwen3\.5-9B/i.test(s)) return 'Huihui 9B';
  if (/Huihui-Qwen3\.6-35B/i.test(s)) return 'Huihui 35B MTP';
  if (/Qwen3\.6-35B/i.test(s)) return 'Qwen3.6 35B';
  if (/0\.8B/i.test(s)) return 'Qwen3.5 0.8B';
  return s.length > 22 ? s.slice(0, 22) + '…' : s;
}
function zhLlamaBody(rest) {
  const s = rest.replace(/\s+/g, ' ').trim();
  let x;
  if ((x = s.match(/slot launch_slot_: id (\d+) \| task (-?\d+) \| processing task, is_child = (\d+)/)))
    return '槽位启动：槽位 ' + x[1] + ' ｜ 任务 ' + x[2] + ' ｜ 开始处理任务（子任务=' + x[3] + '）';
  if ((x = s.match(/slot select: id (\d+) \| task (-?\d+) \| selected slot by LCP similarity, f_sim_best = ([\d.]+) \(> ([\d.]+) thold\), f_keep = ([\d.]+)/)))
    return '槽位选择：槽位 ' + x[1] + ' ｜ 任务 ' + x[2] + ' ｜ 按最长公共前缀相似度选中槽位（最高相似度 ' + x[3] + ' > 阈值 ' + x[4] + '，保留旧前缀比例 ' + x[5] + '）';
  if ((x = s.match(/slot select: id (\d+) \| task (-?\d+) \| selected slot by LRU, n_tokens = (\d+), t_last = (-?\d+)/)))
    return '槽位选择：槽位 ' + x[1] + ' ｜ 任务 ' + x[2] + ' ｜ 按最久未使用(LRU)选中槽位（已有 ' + x[3] + ' 词，上次使用 ' + x[4] + '）';
  if ((x = s.match(/slot release: id (\d+) \| task (-?\d+) \| stop processing: n_tokens = (\d+), truncated = (\d+)/)))
    return '槽位释放：槽位 ' + x[1] + ' ｜ 任务 ' + x[2] + ' ｜ 处理结束：共 ' + x[3] + ' 词，' + (x[4] === '0' ? '未截断' : '发生截断') + '（截断标记=' + x[4] + '）';
  if ((x = s.match(/stop: cancel task, id_task = (\d+)/))) return '停止：取消任务 id_task=' + x[1];
  if ((x = s.match(/slot print_timing: id (\d+) \| task (-?\d+) \| (.*)/))) {
    const pre = '耗时统计：槽位 ' + x[1] + ' ｜ 任务 ' + x[2] + ' ｜ ', b = x[3].trim();
    let y;
    if ((y = b.match(/n_gen =\s*(\d+), tg =\s*([\d.]+) t\/s, tg_3s =\s*([\d.]+) t\/s/)))
      return pre + '已生成 ' + y[1] + ' 词，生成速度 ' + y[2] + ' 词/秒（近 3 秒 ' + y[3] + ' 词/秒）';
    if ((y = b.match(/prompt eval time =\s*([\d.]+) ms \/\s*(\d+) tokens \(\s*([\d.]+) ms per token,\s*([\d.]+) tokens per second\)/)))
      return pre + '提示词处理：耗时 ' + (parseFloat(y[1]) / 1000).toFixed(2) + ' 秒 / ' + y[2] + ' 词（每词 ' + y[3] + ' 毫秒，' + y[4] + ' 词/秒）';
    if ((y = b.match(/eval time =\s*([\d.]+) ms \/\s*(\d+) tokens \(\s*([\d.]+) ms per token,\s*([\d.]+) tokens per second\)/)))
      return pre + '生成阶段：耗时 ' + (parseFloat(y[1]) / 1000).toFixed(2) + ' 秒 / ' + y[2] + ' 词（每词 ' + y[3] + ' 毫秒，' + y[4] + ' 词/秒）';
    if ((y = b.match(/total time =\s*([\d.]+) ms \/\s*(\d+) tokens/)))
      return pre + '总耗时 ' + (parseFloat(y[1]) / 1000).toFixed(2) + ' 秒 / 共 ' + y[2] + ' 词';
    if ((y = b.match(/draft acceptance = ([\d.]+) \(\s*(\d+) accepted \/\s*(\d+) generated\), mean len =\s*([\d.]+)/)))
      return pre + '投机解码草稿接受率 ' + (parseFloat(y[1]) * 100).toFixed(2) + '%（接受 ' + y[2] + ' / 生成 ' + y[3] + '），平均每轮采纳 ' + y[4] + ' 词';
    if ((y = b.match(/graph reallocs =\s*(\d+) \/\s*(\d+)/)))
      return pre + '计算图重新分配：同尺寸 ' + y[1] + ' 次 / 变尺寸 ' + y[2] + ' 次';
    if ((y = b.match(/graphs reused =\s*(\d+)/))) return pre + '计算图复用 ' + y[1] + ' 次';
    if ((y = b.match(/prompt processing, n_tokens =\s*(\d+), progress =\s*([\d.]+), t =\s*([\d.]+) s \/\s*([\d.]+) tokens per second/)))
      return pre + '提示词处理进度：已处理 ' + y[1] + ' 词（' + Math.round(parseFloat(y[2]) * 100) + '%），用时 ' + y[3] + ' 秒，' + y[4] + ' 词/秒';
    return pre + b;
  }
  if ((x = s.match(/common_speculative_init_result: creating MTP draft context against the target model '([^']+)'/)))
    return '投机解码：为目标模型创建 MTP 草稿上下文（' + x[1] + '）';
  if ((x = s.match(/common_speculative_init_result: loading draft model '([^']+)'/)))
    return '投机解码：加载草稿模型（' + x[1] + '）';
  if ((x = s.match(/load_model: loading model '([^']+)'/))) return '加载模型：' + x[1];
  if ((x = s.match(/load_model: initializing, n_slots = (\d+), n_ctx_slot = (\d+), kv_unified = '(\w+)'/)))
    return '模型初始化：槽位数=' + x[1] + '，单槽上下文长度=' + x[2] + ' 词，KV 统一=' + (x[3].toLowerCase() === 'true' ? '是' : '否');
  if (s.includes('prompt sharing between slots is disabled: single slot')) return '模型初始化：槽位之间不共享提示词缓存（单槽模式）';
  if (s.includes('server_run_i: model loaded')) return '模型加载完成';
  if ((x = s.match(/server_on_li: listening on (http\S+)/))) return '服务已就绪，开始监听：' + x[1];
  if (s.includes('llama_server: initializing')) return '推理服务：初始化中…';
  if (s.includes('server_setup: security:') && s.includes('no API key')) return '服务设置：未设置 API Key 且允许所有来源（仅本机使用，正常）';
  if ((x = s.match(/init: llama threadpool init, n_threads = (\d+)/))) return '线程池初始化：线程数=' + x[1];
  if (s.includes('chat template supports preserving reasoning')) return '初始化：聊天模板支持保留思考内容（默认开启）';
  if ((x = s.match(/making room for prompt cache entry, removing oldest entry \(size = ([\d.]+) MiB\)/)))
    return '内存分配：提示词缓存已满，删除最旧一条腾位置（大小 ' + x[1] + ' MB）';
  return null;
}
function zhSpeechLine(rawLine) {
  const s = rawLine.replace(/[ \t]+/g, ' ').trim();
  let x;
  if ((x = s.match(/^(?:(\d{2}:\d{2}:\d{2}) )?===== (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) start \| (.*) =====$/)))
    return (x[1] ? x[1] + ' ' : '') + '===== ' + x[2] + ' 启动语音服务 | ' + x[3] + ' =====';
  if ((x = s.match(/^speech\.cpp ([\d.]+) · serve$/))) return '语音引擎版本 ' + x[1] + ' · 服务模式';
  if ((x = s.match(/^(\S+) synthesis (\S+) ([\d.]+) s$/))) { const q = ttsModelShort(); return '模型 ' + x[1] + (q ? ' · ' + q : '') + '（合成任务）在 ' + x[2] + ' 加载完成，耗时 ' + x[3] + ' 秒'; }
  if ((x = s.match(/^Ready at (http\S+)$/))) return '服务已就绪：' + x[1];
  if ((x = s.match(/^API at (http\S+); Ctrl-C stops the server$/))) return '接口地址：' + x[1] + '；按 Ctrl-C 停止服务';
  if ((x = s.match(/^(\d{2}:\d{2}:\d{2}) (GET|POST) (\S+) (\d{3}) ?(.*)$/))) {
    const t = x[1], method = x[2], path = x[3], code = x[4], extra = x[5] || '';
    const names = { '/health': '健康检查', '/v1/models': '查询模型列表', '/v1/audio/speech': '语音合成' };
    const name = names[path] || path;
    if (path === '/v1/audio/speech' && code === '200') {
      const y = extra.match(/voice (\S+), seed (\d+): waited ([\d.]+) s, time to first audio ([\d.]+) s, ([\d.]+) s of audio in ([\d.]+) s/);
      if (y) {
        const sp = parseFloat(y[5]) / Math.max(1e-6, parseFloat(y[6]));
        return t + ' 语音合成成功：音色 ' + y[1] + '，种子 ' + y[2] + ' ｜ 排队 ' + y[3] + ' 秒，首段音频 ' + y[4] + ' 秒，生成 ' + y[5] + ' 秒音频用时 ' + y[6] + ' 秒，约 ' + sp.toFixed(2) + ' 倍实时';
      }
    }
    const status = code === '200' ? '成功' : (code === '400' ? '请求错误' : '状态码 ' + code);
    return t + ' ' + name + '：' + status + '（' + method + ' ' + path + ' → ' + code + '）';
  }
  return null;
}
function zhEngineLine(line) {
  const raw = String(line == null ? '' : line);
  if (!raw.trim()) return raw;
  const s = raw.trim();
  let x;
  if ((x = s.match(/^(\d+\.\d+\.\d+\.\d+)\s+([IWEDT])\s+(.*)$/))) {
    const lv = ({ I: '信息', W: '警告', E: '错误', D: '调试', T: '追踪' })[x[2]] || x[2];
    const body = zhLlamaBody(x[3]);
    return x[1] + ' [' + lv + '] ' + (body || x[3].replace(/\s+/g, ' ').trim());
  }
  return zhSpeechLine(s) || raw;
}

/* ---------------- 命令栏 / 服务状态 / 弹层 ---------------- */
const STATE_ZH = { ready: '就绪', starting: '启动中', loading: '加载中', stopped: '未启动', error: '错误' };
const STATE_LED = { ready: 'ok', starting: 'warn', loading: 'warn', stopped: 'off', error: 'err' };
function isBusySvcState(st) { return st === 'starting' || st === 'loading' || st === 'ready'; }
function svcModelState(st) {
  const s = STATE_ZH[st] || st || '未知';
  return s;
}
function llmChosenEntry(llm, ov) {
  const models = (llm && llm.models) || [];
  const chosen = (llm && (llm.selected_model || llm.selected_path)) || (ov && ov.llm_model_path) || (llm && llm.model_path) || '';
  const ent = models.find(function (m) { return m.path === chosen; }) || { name: (llm && (llm.selected_label || llm.model)) || '', label: (llm && llm.selected_label) || '', path: chosen, mode_label: llm && llm.selected_mode_label };
  return { chosen: chosen, ent: ent, models: models };
}
function llmRunningEntry(llm, chosen) {
  const models = (llm && llm.models) || [];
  if (llm && llm.running_label) return { name: llm.running_label, label: llm.running_label, path: llm.model_path || '', mode_label: llm.mode_label || '' };
  if (llm && llm.model_path) return models.find(function (m) { return m.path === llm.model_path; }) || { name: llm.model || '', label: llm.model_label || llm.model || '', path: llm.model_path, mode_label: llm.mode_label || '' };
  if (llm && (llm.model_label || llm.model)) return { name: llm.model_label || llm.model, label: llm.model_label || llm.model, path: '', mode_label: llm.mode_label || '' };
  return chosen.ent;
}
function renderCommandBar(ov) {
  if (!ov) return;
  const svcs = ov.services || {};
  const llm = svcs.llm || { state: 'stopped' };
  const tts = svcs.tts || { state: 'stopped' };
  const gptMode = (ov.tts_engine === 'sovits');
  const jobRunning = !!(ov.job && ov.job.status === 'running');
  const llmRun = ['ready', 'starting', 'loading'].indexOf(llm.state) >= 0;
  const chosen = llmChosenEntry(llm, ov);
  const active = llmRunningEntry(llm, chosen);
  const shortName = llmShortName(active || chosen.ent) || '未选择';
  let llmState = svcModelState(llm.state);
  if (llm.restart_required) llmState += '·需重启';
  const llmTip = '模型服务\n当前运行：' + (llmRun ? ((active && active.label) || (active && active.name) || '—') : '未启动') +
    '\n已选模型：' + ((chosen.ent && (chosen.ent.label || chosen.ent.name)) || chosen.chosen || '—') +
    (chosen.ent && chosen.ent.mode_label ? '｜' + chosen.ent.mode_label : '') +
    (llm.restart_required ? '\n已选模型与运行模型不一致，需重启服务后生效' : '') +
    (jobRunning ? '\n任务运行中：模型服务由任务自动调度' : '');
  const llmHtml = '<span class="nr-led nr-led--' + (STATE_LED[llm.state] || 'off') + (llm.state === 'starting' || llm.state === 'loading' ? ' nr-led--pulse' : '') + '"></span>' +
    '<span class="nr-svcbtn__name">LLM ' + esc(shortName) + '</span><span class="nr-svcbtn__state">' + esc(llmState) + '</span>';
  const elLlm = $('svcBtnLlm');
  if (elLlm && elLlm._sig !== llmHtml) { elLlm.innerHTML = llmHtml; elLlm._sig = llmHtml; }
  if (elLlm) {
    elLlm.setAttribute('aria-label', llmTip.replace(/\n/g, '，'));
    elLlm.dataset.tip = llmTip;
    // 程序切段为唯一切段路径：顶部只展示语音服务入口
    elLlm.hidden = gptMode;
    elLlm.style.display = gptMode ? 'none' : '';
    if (gptMode) elLlm.setAttribute('aria-hidden', 'true'); else elLlm.removeAttribute('aria-hidden');
  }

  const ttsShort = ttsModelShort();
  const ttsName = gptMode ? 'GPT-SoVITS' : (ttsShort ? 'TTS ' + ttsShort : 'TTS');
  const ttsFile = ttsModelFile();
  const ttsTip = (gptMode ? 'GPT-SoVITS 语音服务' : '语音服务') + (ttsFile ? '\n当前语音模型：' + ttsFile + '（' + ttsModelLabel() + '）' : '\n当前语音模型未知') +
    (jobRunning ? '\n任务运行中：模型服务由任务自动调度' : '');
  const ttsHtml = '<span class="nr-led nr-led--' + (STATE_LED[tts.state] || 'off') + (tts.state === 'starting' || tts.state === 'loading' ? ' nr-led--pulse' : '') + '"></span>' +
    '<span class="nr-svcbtn__name">' + esc(ttsName) + '</span><span class="nr-svcbtn__state">' + esc(svcModelState(tts.state)) + '</span>';
  const elTts = $('svcBtnTts');
  if (elTts && elTts._sig !== ttsHtml) { elTts.innerHTML = ttsHtml; elTts._sig = ttsHtml; }
  if (elTts) { elTts.setAttribute('aria-label', ttsTip.replace(/\n/g, '，')); elTts.dataset.tip = ttsTip; }

  // 显存
  const gm = $('gpuMeter');
  if (gm) {
    const g = ov.gpu;
    if (g && g.total_mb) {
      const pct = pctOf(g.used_mb, g.total_mb);
      const warn = Number(g.free_mb) < Number(ov.min_free_vram_mb || 0);
      const html = '<span class="nr-meter__label nr-gpu__label">显存</span><span class="nr-meter__bar"><i class="nr-meter__fill" data-pct="' + pct + '"></i></span><span class="nr-meter__val nr-num">' + fmtGB(g.used_mb) + '/' + fmtGB(g.total_mb) + 'G</span>';
      if (gm._sig !== html) { gm.innerHTML = html; gm._sig = html; applyPct(gm); }
      gm.classList.toggle('is-warn', !!warn);
      gm.dataset.tip = '显存占用：已用 ' + Math.round(g.used_mb) + ' MB / 共 ' + Math.round(g.total_mb) + ' MB，空闲 ' + Math.round(g.free_mb) + ' MB' + (warn ? '（低于建议空闲 ' + ov.min_free_vram_mb + ' MB）' : '');
    } else {
      if (gm._sig !== 'na') { gm.innerHTML = '<span class="nr-meter__label nr-gpu__label">显存</span><span class="nr-meter__val">—</span>'; gm._sig = 'na'; }
      gm.classList.remove('is-warn');
      gm.dataset.tip = '显存信息不可用';
    }
  }
  // 磁盘
  const dm = $('diskMeter');
  if (dm) {
    const d = ov.disk || {};
    const keys = Object.keys(d);
    if (keys.length) {
      const html = keys.map(function (k) {
        const free = Number(d[k].free_gb) || 0;
        const cls = free < 10 ? ' nr-meter__val--warn' : '';
        return '<span class="nr-meter__item' + cls + '"><span class="nr-meter__label">' + esc(k) + '盘</span> <span class="nr-meter__val nr-num">' + free.toFixed(1) + 'G</span></span>';
      }).join('<span class="nr-meter__sep">·</span>');
      if (dm._sig !== html) { dm.innerHTML = html; dm._sig = html; }
      dm.dataset.tip = keys.map(function (k) { return k + ' 盘：空闲 ' + d[k].free_gb + ' GB / 共 ' + d[k].total_gb + ' GB'; }).join('\n');
    } else {
      if (dm._sig !== 'na') { dm.innerHTML = '<span class="nr-meter__label">磁盘</span><span class="nr-meter__val">—</span>'; dm._sig = 'na'; }
      dm.dataset.tip = '磁盘信息不可用';
    }
  }
}
function applyPct(root) {
  (root || document).querySelectorAll('[data-pct]').forEach(function (el) {
    const p = clampNum(parseFloat(el.dataset.pct) || 0, 0, 100);
    el.style.setProperty('--pct', p + '%');
  });
}
function positionPopoverAt(pop, anchor, width) {
  if (!pop) return;
  if (window.innerWidth <= 900) { pop.style.left = ''; pop.style.top = ''; return; }
  const r = anchor.getBoundingClientRect();
  const w = width || pop.offsetWidth || 360;
  const left = clampNum(r.left + r.width / 2 - w / 2, 8, window.innerWidth - w - 8);
  pop.style.left = left + 'px';
  pop.style.top = (r.bottom + 6) + 'px';
}
function setSvcAria() {
  ['svcBtnLlm', 'svcBtnTts', 'sbLlm', 'sbTts'].forEach(function (id) {
    const el = $(id); if (!el) return;
    const isSvc = el.dataset.svc;
    el.setAttribute('aria-expanded', String(!!(S.svcPop.open && S.svcPop.which === isSvc)));
  });
}

/* ---------------- 模型服务 Popover ---------------- */
function buildSvcSkeleton(which) {
  return '<div class="nr-popover__head"><span id="svcPopLed" class="nr-led nr-led--off"></span><span id="svcPopTitle"></span><span class="nr-spacer"></span><button class="nr-iconbtn nr-iconbtn--sm" data-action="svc-close" aria-label="关闭">' + icon('x', 13) + '</button></div>' +
    '<div class="nr-popover__body">' +
      '<div id="svcPopTaskWarn" class="nr-inlinewarn" hidden></div>' +
      '<div id="svcPopError" class="nr-inlineerr" hidden></div>' +
      '<div id="svcPopKv" class="nr-popover__kv"></div>' +
      '<div id="svcPopModelRow" class="nr-importfield" hidden></div>' +
      '<div id="svcPopActions" class="nr-popover__actions"></div>' +
      '<div id="svcPopHint" class="nr-hint"></div>' +
      '<div class="nr-section__title">最近日志</div>' +
      '<pre id="svcPopRecent" class="nr-svclog"></pre>' +
    '</div>' +
    '<div class="nr-popover__foot"><button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="svc-log" data-svc="' + esc(which) + '">' + icon('external-link', 12) + '在运行日志中查看</button><span class="nr-spacer"></span><span id="svcPopFootHint" class="nr-hint"></span></div>';
}
function openSvcPopover(which, anchorEl) {
  if (S.svcPop.open && S.svcPop.which === which) { closeSvcPopover(); return; }
  closeBookPopover();
  S.svcPop.open = true; S.svcPop.which = which; S.svcPop.error = ''; S.svcPop.pending = null;
  const el = $('svcPopover');
  el.innerHTML = buildSvcSkeleton(which);
  el.hidden = false;
  setSvcAria();
  updateSvcPopover();
  // 先填内容再定位：从状态栏灯打开时锚点在上方，需要知道浮层最终高度才能贴到灯上方
  const anchor = anchorEl || $(which === 'llm' ? 'svcBtnLlm' : 'svcBtnTts');
  if (window.innerWidth <= 900) { el.style.left = ''; el.style.top = ''; return; }
  const r = anchor.getBoundingClientRect();
  const w = 360;
  el.style.left = clampNum(r.left + r.width / 2 - w / 2, 8, window.innerWidth - w - 8) + 'px';
  if (anchor.closest && anchor.closest('#statusBar')) el.style.top = Math.max(8, r.top - el.offsetHeight - 6) + 'px';
  else el.style.top = (r.bottom + 6) + 'px';
}
function closeSvcPopover() {
  if (!S.svcPop.open) return;
  S.svcPop.open = false; S.svcPop.which = ''; S.svcPop.pending = null; S.svcPop.error = '';
  const el = $('svcPopover'); el.hidden = true; el.innerHTML = '';
  setSvcAria();
}
function updateSvcPopover() {
  if (!S.svcPop.open || !S.ov) return;
  const which = S.svcPop.which;
  const ov = S.ov;
  const svc = (ov.services || {})[which] || { state: 'stopped' };
  const job = ov.job; const jobRunning = !!(job && job.status === 'running');
  const isLlm = which === 'llm';
  const title = isLlm ? '模型服务' : (ov.tts_engine === 'sovits' ? '语音服务 · GPT-SoVITS' : (ov.tts_engine === 'chattts' ? '语音服务 · ChatTTS' : '语音服务 · TTS'));
  $('svcPopTitle').textContent = title;
  setLed($('svcPopLed'), STATE_LED[svc.state] || 'off', svc.state === 'starting' || svc.state === 'loading');
  const tw = $('svcPopTaskWarn');
  if (jobRunning) {
    tw.hidden = false;
    tw.innerHTML = icon('alert-triangle', 13) + '<span>任务运行中：模型服务由任务自动调度，等任务结束再手动操作。</span>';
  } else tw.hidden = true;
  const ew = $('svcPopError');
  if (S.svcPop.error) { ew.hidden = false; ew.innerHTML = icon('alert-circle', 13) + '<span>' + esc(S.svcPop.error) + '</span>'; }
  else ew.hidden = true;

  const rows = [];
  const addRow = function (k, vHtml, cls) { rows.push('<div class="nr-popover__row"><span class="nr-kv__k">' + esc(k) + '</span><span class="nr-kv__v ' + (cls || '') + '">' + vHtml + '</span></div>'); };
  const stTxt = STATE_ZH[svc.state] || svc.state || '未知';
  addRow('状态', '<span class="nr-led nr-led--' + (STATE_LED[svc.state] || 'off') + '"></span> ' + esc(stTxt) + (svc.error ? ' · ' + esc(svc.error) : ''), svc.state === 'error' ? 'is-err' : '');
  let modelRowHtml = '';
  if (isLlm) {
    const chosen = llmChosenEntry(svc, ov);
    const running = ['ready', 'starting', 'loading'].indexOf(svc.state) >= 0;
    const active = llmRunningEntry(svc, chosen);
    const runLabel = running ? ((active && (active.label || active.name)) || '—') : '未启动';
    addRow('运行模型', esc(runLabel), running ? '' : 'is-dim');
    addRow('已选模型', esc((chosen.ent && (chosen.ent.label || chosen.ent.name)) || chosen.chosen || '—') + (svc.restart_required ? ' <span class="nr-tag nr-tag--warn">建议重启</span>' : ''), svc.restart_required ? 'is-warn' : '');
    if (svc.mode_label) addRow('模式', esc(svc.mode_label));
    const models = svc.models || [];
    const optSig = models.map(function (m) { return m.path; }).join('|');
    let selectHtml = '<label for="svcLlmModelSel">已选模型（切换后保存）</label><select id="svcLlmModelSel" class="nr-select" data-sig="' + esc(optSig) + '"' + (jobRunning ? ' disabled' : '') + '>' +
      (models.length ? models.map(function (m) { return '<option value="' + esc(m.path) + '">' + esc(m.label || m.name) + (m.size_mb ? ' · ' + m.size_mb + 'MB' : '') + '</option>'; }).join('') : '<option value="">（未扫描到可用模型）</option>') + '</select>';
    modelRowHtml = selectHtml;
  } else {
    const file = ttsModelFile() || svc.model || '';
    addRow('运行模型', file ? esc(file) + '<br><span class="nr-hint">' + esc(ttsModelLabel()) + '</span>' : '未知', file ? '' : 'is-dim');
    if (svc.mode_label) addRow('模式', esc(svc.mode_label));
  }
  if (svc.port != null) addRow('端口', esc(String(svc.port)));
  if (svc.pid) addRow('PID', esc(String(svc.pid)));
  if (svc.uptime_s != null) addRow('运行时长', esc(fmtDur(svc.uptime_s)));
  if (svc.exe) addRow('可执行文件', '<span title="' + esc(svc.exe) + '">' + esc(String(svc.exe).split(/[\\/]/).pop()) + '</span>');
  if (svc.log_path) addRow('日志文件', '<span class="is-long" title="' + esc(svc.log_path) + '">' + esc(midEllipsis(svc.log_path, 12, 18)) + '</span>');
  $('svcPopKv').innerHTML = rows.join('');

  const mr = $('svcPopModelRow');
  if (isLlm) {
    mr.hidden = false;
    const oldSel = $('svcLlmModelSel');
    const oldSig = oldSel ? oldSel.dataset.sig : null;
    const models = svc.models || [];
    const newSig = models.map(function (m) { return m.path; }).join('|');
    if (oldSel && oldSig === newSig) {
      const chosen = llmChosenEntry(svc, ov).chosen;
      if (chosen && models.some(function (m) { return m.path === chosen; }) && oldSel.value !== chosen) oldSel.value = chosen;
      oldSel.disabled = jobRunning;
    } else {
      mr.innerHTML = modelRowHtml;
    }
    const selNow = $('svcLlmModelSel');
    if (selNow) {
      selNow.setAttribute('aria-label', '已选模型');
      const chosen = llmChosenEntry(svc, ov).chosen;
      if (chosen && models.some(function (m) { return m.path === chosen; })) selNow.value = chosen;
      selNow.disabled = jobRunning;
    }
  } else {
    mr.hidden = true; mr.innerHTML = '';
  }

  const pending = S.svcPop.pending && S.svcPop.pending.which === which ? S.svcPop.pending : null;
  const canStop = isBusySvcState(svc.state);
  const act = canStop ? 'stop' : 'start';
  const disabled = jobRunning || !!pending;
  let btnLabel = canStop ? '停止' : '启动';
  let btnIcon = canStop ? 'stop' : 'play';
  let btnCls = canStop ? 'nr-btn--danger' : 'nr-btn--primary';
  if (pending) { btnLabel = pending.act === 'stop' ? '停止中…' : '启动中…'; btnIcon = 'refresh'; }
  let actsHtml = '<button class="nr-btn ' + btnCls + ' nr-btn--sm' + (pending ? ' is-loading' : '') + '" data-action="svc-action" data-svc="' + which + '" data-act="' + act + '"' + (disabled ? ' disabled' : '') + '>' +
    '<span class="' + (pending ? 'nr-spin' : '') + '">' + icon(btnIcon, 12) + '</span>' + esc(btnLabel) + '</button>';
  if (isLlm && svc.restart_required && !pending && !jobRunning) {
    actsHtml += '<span class="nr-tag nr-tag--warn">需重启服务</span>';
  }
  $('svcPopActions').innerHTML = actsHtml;
  let hint = '';
  if (jobRunning) hint = '有任务正在运行，等它结束再手动操作';
  else if (isLlm && svc.restart_required) hint = '已选模型与运行模型不一致：请先「停止」，再「启动」使所选模型生效。';
  else hint = '8G 显存互斥：启动一个会先停止另一个；启动耗时取决于模型加载速度。';
  $('svcPopHint').textContent = hint;

  const tail = (svc.log_tail || []).filter(function (l) { return String(l).trim(); });
  const recent = tail.slice(-6).map(zhEngineLine).join('\n');
  $('svcPopRecent').textContent = recent || '（暂无日志）';
  $('svcPopFootHint').textContent = isLlm ? ('已选：' + llmShortName(llmChosenEntry(svc, ov).ent)) : (ttsModelShort() || '');
}
async function svcAction(which, act) {
  if (S.svcPop.pending) return;
  if (S.ov && S.ov.job && S.ov.job.status === 'running') return;
  S.svcPop.error = '';
  S.svcPop.pending = { which: which, act: act };
  updateSvcPopover();
  try {
    let body = {};
    if (act === 'start' && which === 'llm') {
      const sel = $('svcLlmModelSel');
      if (sel && sel.value) body = { model: sel.value };
    }
    await api('/api/service/' + which + '/' + act, { method: 'POST', body: body });
    S.svcPop.pending = null;
    if (which === 'llm' && act === 'start') {
      const sel = $('svcLlmModelSel');
      const txt = sel && sel.selectedIndex >= 0 ? sel.options[sel.selectedIndex].textContent : '';
      toast('已启动模型服务：' + txt, 'success');
    } else if (which === 'llm') {
      toast('已停止模型服务', 'success');
    } else if (act === 'start') {
      toast('已启动语音服务', 'success');
    } else {
      toast('已停止语音服务', 'success');
    }
  } catch (e) {
    S.svcPop.pending = null;
    S.svcPop.error = (act === 'stop' ? '停止失败：' : '启动失败：') + e.message;
    toast(S.svcPop.error, 'error');
  }
  if (S.svcPop.open) updateSvcPopover();
  await pollOnce();
}
async function changeLlmModel(path) {
  try {
    const r = await api('/api/service/llm/model', { method: 'POST', body: { model: path } });
    const label = (r.model && (r.model.label || r.model.name)) || path;
    if (r.restart_required) toast('已选择：' + label + '；需重启服务后生效（请先停止再启动）', 'warning');
    else toast('已选择：' + label + '（点击“启动”后生效）', 'success');
  } catch (e) {
    toast('切换服务失败：' + e.message, 'error');
    const old = S.ov && S.ov.services && S.ov.services.llm && (S.ov.services.llm.selected_model || '');
    const sel = $('svcLlmModelSel'); if (sel && old) sel.value = old;
  }
  await pollOnce();
}

async function changeBookVoice(voice) {
  if (!S.bid) return;
  try {
    await api('/api/book/' + encodeURIComponent(S.bid) + '/voice', { method: 'POST', body: { voice: voice } });
    toast('已设置音色：' + voiceLabelOf(voice), 'success');
    await refreshBook(true);
    renderBatchParams();
    // GPT 找种子弹窗若正打开，参考样本跟随本书音色一起刷新
    if (S.gseed.open) await loadGseedState(++S.gseed.token);
    // ChatTTS 找种子弹窗若正打开，音色标签一起刷新
    if (S.cseed.open) await loadChatseedState(++S.cseed.token);
    if (S.cseed.open) await loadChatvoiceState();
  } catch (e) {
    toast('切换音色失败：' + e.message, 'error');
    renderBatchParams();
  }
  await pollOnce();
}

async function changeTtsEngine(engine) {
  try {
    const r = await api('/api/service/tts/engine', { method: 'POST', body: { engine: engine } });
    // 引擎切换后快速找种子弹窗的参数/任务容易串，直接关掉重开
    if (S.gseed.open) closeGseedModal();
    if (S.cseed.open) closeCseedModal();
    if (S.qseed.open) closeQseedModal();
    toast('已切换语音引擎：' + (engine === 'sovits' ? 'GPT-SoVITS 样本克隆' : (engine === 'chattts' ? 'ChatTTS 多音色' : 'Qwen3-TTS 预置音色')) + '（点击“启动”加载模型）', 'success');
    const cloneVoice = ((S.ov && S.ov.clone_voices) || [])[0];
    const curVoice = String((S.book && S.book.voice) || '');
    if (S.bid && engine === 'sovits' && cloneVoice && !curVoice.startsWith('Clone')) {
      await api('/api/book/' + encodeURIComponent(S.bid) + '/voice', { method: 'POST', body: { voice: cloneVoice.id } });
      await refreshBook(true);
    } else if (S.bid && engine === 'chattts') {
      const targetVoice = r.voice_default || '';
      if (targetVoice && !curVoice.startsWith('ChatTTS:')) {
        await api('/api/book/' + encodeURIComponent(S.bid) + '/voice', { method: 'POST', body: { voice: targetVoice } });
        await refreshBook(true);
      }
    } else if (S.bid && engine === 'qwen3' && (curVoice.startsWith('Clone') || curVoice.startsWith('ChatTTS:'))) {
      await api('/api/book/' + encodeURIComponent(S.bid) + '/voice', { method: 'POST', body: { voice: 'Serena' } });
      await refreshBook(true);
    }
    renderBatchParams();
    if (S.tab === 'chatseed' && S.bid) await openChatseedPage();
  } catch (e) {
    toast('切换语音引擎失败：' + e.message, 'error');
    renderBatchParams();
  }
  await pollOnce();
}

/* ---------------- 当前书下拉 Popover ---------------- */
function renderBookPopHtml() {
  const el = $('bookPopover');
  if (!el || !S.bookPop.open) return;
  const cur = S.book && S.bid ? {
    id: S.bid, display_title: (S.book.meta && (S.book.meta.display_title || S.book.meta.title)) || S.bid,
    author: (S.book.meta && S.book.meta.author) || '', ext: S.book.meta && S.book.meta.ext,
    chapter_count: S.book.summary ? S.book.summary.chapters : 0, progress: S.book.progress
  } : null;
  const items = [];
  if (cur) items.push(cur);
  (S.bookPop.items || []).forEach(function (it) { if (!cur || it.id !== cur.id) items.push(it); });
  S.bookPop._rendered = items;
  let body = '';
  if (S.bookPop.loading && !items.length) body = skeletonHtml(4);
  else if (S.bookPop.error) body = '<div class="nr-inlineerr">' + icon('alert-circle', 13) + '<span>' + esc(S.bookPop.error) + '</span></div><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="pop-recent-retry">重试</button>';
  else if (!items.length) body = emptyHtml('library', '还没有最近书目', '从书库打开一本书后会出现在这里', '', 'nr-empty--small');
  else {
    body = items.map(function (it, i) {
      const isCur = cur && it.id === cur.id;
      const title = it.display_title || it.title || it.name || it.id;
      const prog = it.progress;
      let meta = '';
      if (prog && prog.chapter != null) meta = '第 ' + prog.chapter + ' 章' + (prog.line != null ? ' · 第 ' + (Number(prog.line) + 1) + ' 条' : '');
      else meta = '未开始';
      if (it.chapter_count) meta += ' · ' + it.chapter_count + ' 章';
      if (it.author) meta += ' · ' + it.author;
      const ext = String(it.ext || (it.name || '').split('.').pop() || '').toUpperCase();
      return '<button class="nr-switchbook' + (isCur ? ' is-current' : '') + (i === S.bookPop.kbIdx ? ' is-kb' : '') + '" data-action="pop-switch-book" data-id="' + esc(it.id) + '" data-kb="' + i + '" role="option" aria-selected="' + (isCur ? 'true' : 'false') + '">' +
        '<span class="nr-switchbook__row"><span class="nr-switchbook__title">' + esc(title) + '</span>' + (isCur ? '<span class="nr-switchbook__badge">当前</span>' : '') + (ext ? '<span class="nr-book__ext">' + esc(ext) + '</span>' : '') + '</span>' +
        '<span class="nr-switchbook__meta">' + esc(meta) + '</span></button>';
    }).join('');
    // 书库接口首次约需 2 秒：当前书已渲染时也要提示最近书目正在加载，避免只剩“当前”一项像空列表
    if (S.bookPop.loading) body += skeletonHtml(2);
  }
  el.innerHTML = '<div class="nr-popover__head"><span>' + icon('book', 13) + '</span><span>切换书籍</span><span class="nr-spacer"></span><span class="nr-hint">最近朗读</span><button class="nr-iconbtn nr-iconbtn--sm" data-action="bookpop-close" aria-label="关闭">' + icon('x', 13) + '</button></div>' +
    '<div class="nr-popover__body" role="listbox" aria-label="最近书目">' + body + '</div>' +
    '<div class="nr-popover__foot"><button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="pop-open-library">' + icon('library', 12) + '打开书库</button><span class="nr-spacer"></span><span class="nr-hint">↑↓ Enter</span></div>';
}
function positionBookPop() {
  const el = $('bookPopover'); if (!el) return;
  positionPopoverAt(el, $('curBookBtn'), 320);
}
async function loadRecentBooks(force) {
  if (S.bookPop.loading) return;
  if (!force && S.bookPop.loaded && Date.now() - S.bookPop.at < 30000) return;
  S.bookPop.loading = true; S.bookPop.error = '';
  renderBookPopHtml();
  const req = ++S.bookPop.requestId;
  try {
    const d = await api('/api/books?q=&offset=0&limit=10&refresh=0&category=&sort=progress');
    if (req !== S.bookPop.requestId) return;
    S.bookPop.items = (d.items || []).slice(0, 10);
    S.bookPop.loaded = true; S.bookPop.at = Date.now(); S.bookPop.loading = false;
    renderBookPopHtml();
  } catch (e) {
    if (req !== S.bookPop.requestId) return;
    S.bookPop.loading = false; S.bookPop.error = e.message;
    renderBookPopHtml();
  }
}
function openBookPopover() {
  if (S.bookPop.open) return;
  closeSvcPopover();
  S.bookPop.open = true; S.bookPop.kbIdx = 0; S.bookPop.error = '';
  const el = $('bookPopover');
  renderBookPopHtml();
  el.hidden = false;
  positionBookPop();
  $('curBookBtn').setAttribute('aria-expanded', 'true');
  loadRecentBooks(false);
}
function closeBookPopover() {
  if (!S.bookPop.open) return;
  S.bookPop.open = false;
  const el = $('bookPopover'); el.hidden = true; el.innerHTML = '';
  const b = $('curBookBtn'); if (b) b.setAttribute('aria-expanded', 'false');
}
function bookPopMove(delta) {
  const items = S.bookPop._rendered || [];
  if (!items.length) return;
  S.bookPop.kbIdx = clampNum((S.bookPop.kbIdx || 0) + delta, 0, items.length - 1);
  const el = $('bookPopover');
  el.querySelectorAll('.nr-switchbook').forEach(function (b, i) { b.classList.toggle('is-kb', i === S.bookPop.kbIdx); if (i === S.bookPop.kbIdx) b.scrollIntoView({ block: 'nearest' }); });
}
function bookPopActive() {
  const items = S.bookPop._rendered || [];
  if (!items.length) return null;
  const el = $('bookPopover');
  const b = el.querySelectorAll('.nr-switchbook')[S.bookPop.kbIdx || 0];
  return b || null;
}
async function onPopSwitchBook(id) {
  const ok = await openBook(id);
  if (ok) closeBookPopover();
}
function showExplorerBooks() {
  S.ui.explorerTab = 'books';
  renderExplorerTabs(); applyExplorerPane();
  if (window.innerWidth <= 1100) { if (!S.ui.explorerDrawer) toggleSidebar(); }
  else if (S.ui.sidebarCollapsed) { S.ui.sidebarCollapsed = false; saveLS(LS_KEYS.sidebar, '0'); applySidebarState(); }
  setTimeout(function () { const q = $('libQ'); if (q) { q.focus(); q.select(); } }, 30);
}

/* ---------------- 书库 ---------------- */
function renderExplorerTabs() {
  const el = $('explorerTabs'); if (!el) return;
  const libN = S.ov && S.ov.library_total != null ? fmtLibCount(S.ov.library_total) : (S.lib.loaded ? fmtLibCount(S.lib.total) : '…');
  const synN = S.synth.loaded ? fmtLibCount(S.synth.total) : '…';
  const job = S.ov && S.ov.job;
  const synBusy = !!(job && job.status === 'running' && job.kind !== 'mux');
  const html = '<button class="nr-extab" role="tab" data-action="switch-explorer" data-tab="books" aria-selected="' + (S.ui.explorerTab === 'books' ? 'true' : 'false') + '">' + icon('library', 13) + '书库<span class="nr-extab__count">' + esc(libN) + '</span></button>' +
    '<button class="nr-extab" role="tab" data-action="switch-explorer" data-tab="synth" aria-selected="' + (S.ui.explorerTab === 'synth' ? 'true' : 'false') + '">' + icon('waveform', 13) + '已合成' + (synBusy ? '<span class="nr-led nr-led--warn nr-led--pulse" title="有合成任务在运行"></span>' : '') + '<span class="nr-extab__count">' + esc(synN) + '</span></button>';
  setHTMLIfChanged(el, html, html);
}
function applyExplorerPane() {
  const b = $('explorerBooks'), s = $('explorerSynth');
  if (b) b.hidden = S.ui.explorerTab !== 'books';
  if (s) s.hidden = S.ui.explorerTab !== 'synth';
  if (S.ui.explorerTab === 'synth' && !S.synth.loaded && !S.synth.loading) refreshSynthLibrary(false);
}
function switchExplorerTab(tab) {
  if (tab !== 'books' && tab !== 'synth') return;
  S.ui.explorerTab = tab;
  renderExplorerTabs(); applyExplorerPane();
  if (tab === 'synth' && !S.synth.loaded) refreshSynthLibrary(false);
}
function syncLibInputs() {
  const q = $('libQ'), gq = $('globalQ');
  if (q && q.value !== S.lib.q) q.value = S.lib.q;
  if (gq && gq.value !== S.lib.q) gq.value = S.lib.q;
  const lc = $('libQClear'), gc = $('globalQClear');
  if (lc) lc.hidden = !(q ? q.value : S.lib.q);
  if (gc) gc.hidden = !(gq ? gq.value : S.lib.q);
  const cs = $('cmdSearch'); if (cs) cs.classList.toggle('is-loading', !!S.lib.loading);
  if (q && q.value !== S.lib.q) q.value = S.lib.q;
  if (gq && gq.value !== S.lib.q) gq.value = S.lib.q;
}
function toggleClearBtn(inputEl, clearEl) {
  if (!clearEl || !inputEl) return;
  clearEl.hidden = !inputEl.value;
}
function applyLibQuery(q, refresh) {
  S.lib.q = String(q == null ? '' : q).trim();
  S.lib.offset = 0;
  if (refresh) {
    S.ui.explorerTab = 'books'; renderExplorerTabs(); applyExplorerPane();
  }
  syncLibInputs();
  refreshBooks(!!refresh);
}
function renderCatOptions() {
  const sel = $('libCat'); if (!sel) return;
  const cats = S.lib.categories || [];
  const sig = JSON.stringify(cats);
  if (sel.dataset.sig !== sig) {
    sel.dataset.sig = sig;
    sel.innerHTML = '<option value="">全部分类</option>' + cats.map(function (c) {
      const v = typeof c === 'string' ? c : (c.path || c.name || '');
      const n = (typeof c === 'object' && c.count != null) ? '（' + c.count + '）' : '';
      return '<option value="' + esc(v) + '">' + esc(v || '未分类') + n + '</option>';
    }).join('');
  }
  if (S.lib.cat && !cats.some(function (c) { const v = typeof c === 'string' ? c : (c.path || c.name || ''); return v === S.lib.cat; })) {
    S.lib.cat = '';
  }
  if (sel.value !== S.lib.cat) sel.value = S.lib.cat;
  const so = $('libSort'); if (so && so.value !== S.lib.sort) so.value = S.lib.sort;
}
function renderExplorerStats() {
  const el = $('libStats'); if (!el) return;
  let t = '';
  if (S.lib.loading && !S.lib.items.length) t = '加载中…';
  else if (S.lib.error && !S.lib.items.length) t = '加载失败';
  else if (S.lib.q) t = '找到 ' + S.lib.total + ' 本' + (S.lib.loading ? ' · 刷新中…' : '');
  else t = '共 ' + S.lib.total + ' 本' + (S.lib.loading ? ' · 刷新中…' : '');
  el.textContent = t;
  syncLibInputs();
}
function renderBooks() {
  const el = $('bookList'); if (!el) return;
  renderExplorerStats();
  const totalPages = Math.max(1, Math.ceil((S.lib.total || 0) / S.lib.limit));
  const pageIdx = Math.floor(S.lib.offset / S.lib.limit) + 1;
  const pginfo = $('pginfo'); if (pginfo) pginfo.textContent = S.lib.total ? (pageIdx + ' / ' + totalPages + ' · 共 ' + S.lib.total + ' 本') : '—';
  const prev = $('libPrev'), next = $('libNext');
  if (prev) prev.disabled = S.lib.loading || S.lib.offset <= 0;
  if (next) next.disabled = S.lib.loading || S.lib.offset + S.lib.limit >= S.lib.total;

  if (S.lib.loading && !S.lib.items.length) { el.innerHTML = skeletonHtml(6); return; }
  if (S.lib.error && !S.lib.items.length) {
    el.innerHTML = emptyHtml('alert-circle', '书库加载失败', S.lib.error, '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="lib-retry">重试</button>', 'nr-empty--small');
    return;
  }
  if (!S.lib.items.length) {
    if (S.lib.q) el.innerHTML = emptyHtml('search', '没有匹配的书', '换个关键词，或清空搜索查看全部书库。', '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="lib-clear">清空搜索</button>', 'nr-empty--small');
    else el.innerHTML = emptyHtml('library', '书库是空的', '把 TXT / EPUB / CHM 文件放进书库目录，或直接导入。', '<button class="nr-btn nr-btn--primary nr-btn--sm" data-action="open-import">导入书籍</button>', 'nr-empty--small');
    return;
  }
  el.innerHTML = S.lib.items.map(function (it) {
    const active = S.bid && it.id === S.bid;
    const title = it.display_title || it.title || it.name || it.id;
    const ext = String(it.ext || (it.name || '').split('.').pop() || '').toUpperCase();
    const metaParts = [];
    if (it.author) metaParts.push(it.author);
    if (it.category) metaParts.push(it.category);
    if (it.chapter_count) metaParts.push(it.chapter_count + ' 章');
    metaParts.push(it.chars ? fmtChars(it.chars) : fmtSize(it.size));
    const meta = metaParts.join(' · ');
    const badges = [];
    const job = S.ov && S.ov.job;
    const runningHere = !!(job && job.status === 'running' && job.book_id === it.id);
    if (runningHere) badges.push('<span class="nr-tag nr-tag--accent"><span class="nr-led nr-led--sm nr-led--accent nr-led--pulse"></span>正在任务</span>');
    if (it.progress && it.progress.chapter != null) {
      const ch = Number(it.progress.chapter);
      const line = it.progress.line != null ? '-' + (Number(it.progress.line) + 1) : '';
      badges.push('<span class="nr-tag nr-tag--info">读至 ' + esc(String(ch)) + line + ' 章</span>');
    }
    if (it.script_done != null && it.script_done > 0) badges.push('<span class="nr-tag nr-tag--seed">标 ' + it.script_done + '</span>');
    if (it.synth_done != null && it.synth_done > 0) badges.push('<span class="nr-tag nr-tag--ok">合 ' + it.synth_done + '</span>');
    return '<div class="nr-book' + (active ? ' is-active' : '') + '" role="button" tabindex="0" data-action="open-book" data-id="' + esc(it.id) + '" aria-current="' + (active ? 'true' : 'false') + '" title="' + esc(title) + '">' +
      '<div class="nr-book__row1"><span class="nr-book__title">' + esc(title) + '</span><span class="nr-book__ext">' + esc(ext) + '</span></div>' +
      '<div class="nr-book__meta">' + esc(meta) + '</div>' +
      (badges.length ? '<div class="nr-book__badges">' + badges.join('') + '</div>' : '') + '</div>';
  }).join('');
}
async function refreshBooks(force, silent) {
  if (S.lib.loading) { if (force) S.lib.pendingRefresh = true; return; }
  S.lib.loading = true;
  syncLibInputs();
  renderBooks();
  const params = new URLSearchParams();
  params.set('q', S.lib.q); params.set('offset', String(S.lib.offset)); params.set('limit', String(S.lib.limit));
  params.set('refresh', force ? '1' : '0'); params.set('category', S.lib.cat); params.set('sort', S.lib.sort);
  try {
    const d = await api('/api/books?' + params.toString());
    S.lib.items = d.items || [];
    S.lib.total = Number(d.total != null ? d.total : S.lib.items.length) || 0;
    S.lib.categories = d.categories || [];
    S.lib.error = ''; S.lib.loaded = true; S.lib.lastAt = Date.now();
    S.lib.loading = false;
    renderCatOptions();
    renderBooks();
    renderExplorerTabs();
  } catch (e) {
    S.lib.loading = false; S.lib.error = e.message;
    renderBooks();
    if (!silent) toast('书库刷新失败：' + e.message, 'error');
  }
  syncLibInputs();
  if (S.lib.pendingRefresh) { S.lib.pendingRefresh = false; refreshBooks(false, true); }
}
function libPage(delta) {
  if (S.lib.loading) return;
  const maxOff = Math.max(0, Math.floor((Math.max(0, S.lib.total - 1)) / S.lib.limit) * S.lib.limit);
  const next = clampNum(S.lib.offset + delta * S.lib.limit, 0, maxOff);
  if (next === S.lib.offset) return;
  S.lib.offset = next;
  refreshBooks(false, true);
  const list = $('bookList'); if (list) list.scrollTop = 0;
}

/* ---------------- 已合成语音目录 ---------------- */
function loadSynthExpanded() {
  const raw = readLS(LS_KEYS.synthOpen, '');
  const out = {};
  if (!raw) return out;
  try {
    const v = JSON.parse(raw);
    if (Array.isArray(v)) v.forEach(function (x) { if (typeof x === 'string' || typeof x === 'number') out[String(x)] = true; });
    else if (v && typeof v === 'object') Object.keys(v).forEach(function (k) { if (v[k]) out[k] = true; });
  } catch (e) {}
  return out;
}
function saveSynthExpanded() {
  saveLS(LS_KEYS.synthOpen, JSON.stringify(Object.keys(S.synth.expanded).filter(function (k) { return S.synth.expanded[k]; })));
}
function toggleNovelFolder(id) {
  if (S.synth.expanded[id]) delete S.synth.expanded[id];
  else S.synth.expanded[id] = true;
  saveSynthExpanded();
  renderSynthDir();
}
function toggleSynthChapters(id) {
  S.synth.chaptersOpen[id] = !S.synth.chaptersOpen[id];
  renderSynthDir();
  const el = $('synthTree');
  if (el) {
    const b = el.querySelector('[data-action="toggle-synth-chapters"][data-id="' + (window.CSS && CSS.escape ? CSS.escape(id) : id) + '"]');
    if (b) b.focus();
  }
}
function renderSynthDir() {
  const tree = $('synthTree'); if (!tree) return;
  const totalEl = $('synthTotal'); if (totalEl) totalEl.textContent = '共 ' + (S.synth.total || 0) + ' 本';
  const btn = $('btnSynthRefresh');
  if (btn) btn.classList.toggle('is-spinning', !!S.synth.loading);
  if (S.synth.loading && !S.synth.items.length) { tree.innerHTML = skeletonHtml(5); return; }
  if (S.synth.error && !S.synth.items.length) {
    tree.innerHTML = emptyHtml('alert-circle', '已合成目录加载失败', S.synth.error, '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="synth-refresh">重试</button>', 'nr-empty--small');
    return;
  }
  if (!S.synth.loaded && !S.synth.items.length) { tree.innerHTML = skeletonHtml(5); return; }
  if (!S.synth.items.length) {
    tree.innerHTML = emptyHtml('waveform', '还没有已合成语音', '完成任意一本书的语音合成后，会按书目录显示在这里，可继续播放或下载成品。', '', 'nr-empty--small');
    return;
  }
  const job = S.ov && S.ov.job;
  tree.innerHTML = S.synth.items.map(function (it) {
    const id = it.id;
    const open = !!S.synth.expanded[id];
    const title = it.title || it.id;
    const jobHere = !!(job && job.status === 'running' && job.book_id === id);
    const chs = it.chapters || [];
    const totalCh = it.chapters_total != null ? it.chapters_total : (it.chapter_count || chs.length);
    const outputs = it.outputs || [];
    const dls = outputs.map(function (o) {
      const fmt = String(o.format || '').toUpperCase();
      const ext = String(o.file || '').split('.').pop();
      const url = o.url || ('/api/book/' + encodeURIComponent(id) + '/output/' + encodeURIComponent(o.format || ext));
      return '<a class="nr-dl" href="' + esc(url) + '" download title="' + esc(o.rel || o.file || '') + '">' + icon('download', 12) + '<span>' + esc(fmt || ext.toUpperCase()) + '</span> · <span>' + esc(fmtSize(o.bytes)) + '</span></a>';
    }).join('');
    const tags = [];
    tags.push('<span class="nr-tag nr-tag--ok">已合成 ' + (it.synth_done != null ? it.synth_done : totalCh) + ' / ' + totalCh + ' 章</span>');
    if (it.duration_s) tags.push('<span class="nr-tag">' + esc(fmtDur(it.duration_s)) + '</span>');
    if (it.last_ts) tags.push('<span class="nr-tag">' + esc(timeAgo(it.last_ts)) + '</span>');
    if (jobHere) tags.push('<span class="nr-tag nr-tag--accent">正在任务</span>');
    const stateBadge = (it.progress && it.progress.chapter != null)
      ? '<span class="nr-tag nr-tag--info" title="上次听到第 ' + esc(String(it.progress.chapter)) + ' 章第 ' + (Number(it.progress.line || 0) + 1) + ' 条">读至 ' + esc(String(it.progress.chapter)) + '-' + (Number(it.progress.line || 0) + 1) + ' 章</span>'
      : '<span class="nr-tag">未开始</span>';
    let body = '<div class="nr-folder__body"><div class="nr-folder__tags">' + tags.join('') + '</div>' +
      '<div class="nr-folder__meta">' + (it.author ? '作者：' + esc(it.author) + ' · ' : '') + (totalCh ? totalCh + ' 章' : '') + (it.chars ? ' · ' + esc(fmtChars(it.chars)) : '') + '</div>' +
      (dls ? '<div class="nr-folder__dls">' + dls + '</div>' : '<div class="nr-folder__meta">尚未封装成品</div>') +
      '<div class="nr-folder__acts"><button class="nr-btn nr-btn--primary nr-btn--sm" data-action="continue-listen" data-id="' + esc(id) + '">' + icon('play', 11) + '继续播放</button>' + stateBadge +
      '<span class="nr-spacer"></span><button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="toggle-synth-folder" data-id="' + esc(id) + '">' + (open ? '收起' : '详情') + icon(open ? 'chevron-down' : 'chevron-right', 11) + '</button></div>';
    if (open) {
      const folder = it.folder || it.folder_rel || '';
      const chOpen = !!S.synth.chaptersOpen[id];
      let chHtml = '';
      if (chs.length) {
        const list = chOpen ? '<ol class="nr-folder__list">' + chs.map(function (c) {
          return '<li><button class="nr-folder__chapter" data-action="open-synth-chapter" data-id="' + esc(id) + '" data-idx="' + Number(c.index) + '" title="打开章节"><span>' + esc(c.title || ('第 ' + c.index + ' 章')) + '</span><span>' + esc(c.duration_s ? fmtDur(c.duration_s) : '') + '</span></button></li>';
        }).join('') + '</ol>' : '';
        const more = totalCh > chs.length ? '<div class="nr-folder__more">仅列前 ' + chs.length + ' 章，共 ' + totalCh + ' 章；完整列表在书目录的播放列表里。</div>' : '';
        chHtml = '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="toggle-synth-chapters" data-id="' + esc(id) + '">' + icon(chOpen ? 'chevron-down' : 'chevron-right', 11) + '章节明细（' + chs.length + '）</button>' + list + more;
      }
      body += '<div class="nr-folder__detail">' +
        '<div class="nr-folder__path"><span>目录</span><span class="nr-folder__pathcode" title="' + esc(folder) + '">' + esc(folder || '（目录未生成）') + '</span>' + (folder ? '<button class="nr-iconbtn nr-iconbtn--sm" data-action="copy-text" data-copy="' + esc(folder) + '" aria-label="复制目录路径" data-tip="复制目录路径">' + icon('copy', 12) + '</button>' : '') + '</div>' +
        '<div class="nr-folder__meta">播放列表：' + esc(it.playlist || '（未生成）') + (outputs.length ? ' · 成品 ' + outputs.length + ' 个' : '') + '</div>' +
        chHtml + '</div>';
    }
    return '<div class="nr-folder"><div class="nr-folder__head"><button class="nr-folder__toggle" data-action="toggle-synth-folder" data-id="' + esc(id) + '" aria-expanded="' + (open ? 'true' : 'false') + '" aria-label="展开或收起">' + icon(open ? 'chevron-down' : 'chevron-right', 12) + '</button>' +
      '<span class="nr-folder__icon">' + icon(open ? 'folder-open' : 'folder', 14) + '</span>' +
      '<button class="nr-folder__title" data-action="open-book" data-id="' + esc(id) + '" title="' + esc(title) + '">' + esc(title) + '</button>' +
      '<span class="nr-folder__n">' + totalCh + ' 章</span></div>' + body + '</div>';
  }).join('');
}
async function refreshSynthLibrary(showTip) {
  if (S.synth.loading) return;
  S.synth.loading = true; S.synth.error = '';
  renderSynthDir();
  try {
    const d = await api('/api/library/synth');
    S.synth.items = d.items || [];
    S.synth.total = Number(d.total != null ? d.total : S.synth.items.length) || 0;
    S.synth.loaded = true; S.synth.lastAt = Date.now(); S.synth.loading = false;
    const ids = {};
    S.synth.items.forEach(function (it) { ids[it.id] = true; });
    Object.keys(S.synth.expanded).forEach(function (k) { if (!ids[k]) delete S.synth.expanded[k]; });
    renderSynthDir(); renderExplorerTabs();
    if (showTip) toast('已刷新：' + S.synth.total + ' 本已合成语音', 'success');
  } catch (e) {
    S.synth.loading = false; S.synth.error = e.message;
    renderSynthDir(); renderExplorerTabs();
    if (showTip) toast('刷新已合成目录失败：' + e.message, 'error');
  }
}
async function openSynthChapter(id, idx) {
  const opened = S.bid === id || await openBook(id);
  if (!opened) return;
  switchTab('read');
  await readChapter(idx);
}
async function continueListening(id) {
  const item = (S.synth.items || []).find(function (x) { return x.id === id; });
  if (!item) { toast('找不到这本已合成书籍', 'error'); return; }
  if (P.playing && S.bid === id) { togglePlay(); return; }
  if (P.playing) stopPlay(false);
  if (S.bid !== id) {
    const ok = await openBook(id);
    if (!ok) return;
  }
  ensureSelForCurrentBook();
  const hadPartial = !(S.sel === null);
  S.selBid = S.bid; S.sel = null; S.selVer += 1; S.lastSelIdx = null; saveSel();
  syncScopeUI();
  if (S.tab === 'read') renderBook(); else if (S.tab === 'chapters') renderChaptersPanel();
  if (hadPartial) toast('已切换为整本续播', 'info');
  togglePlay();
}
/* ---------------- 打开书籍 / 书籍主区 ---------------- */
async function openBook(bid) {
  try {
    const d = await api('/api/book/' + encodeURIComponent(bid));
    setBook(bid, d);
    if (S.tab === 'logs') loadLog(false);
    return true;
  } catch (e) {
    toast(e.message, 'error');
    return false;
  }
}
function setBook(bid, d) {
  if (S.bid !== bid) {
    // 换书第一步：先丢弃上一本书的内存勾选（selBid 置空并清空集合），
    // 期间任何写入都会被 saveSel 的归属校验拦住，绝不会把旧书章号写进新书的存储键
    resetSelOnBookChange();
    stopPlay(false);
    P.chapter = null; P.line = 0;
    S.pick.clear(); S.lastPickKey = null;
    S.readIdx = null; S.readChapter = null; S.readCache = {}; S.readSig = ''; S.readToken += 1;
    S.readLoading = false; S.readError = ''; clearTimeout(S.readLoadTimer);
    S.browse = { path: [], sidePage: 0, detPage: 0 };
    if (S.search.poll) { clearTimeout(S.search.poll); S.search.poll = 0; }
    S.search = { open: false, q: '', items: [], total: 0, page: 0, loading: false, error: '', token: S.search.token + 1, task: '', scanned: 0, totalCh: 0, poll: 0 };
    const bs = $('bkSearch'); if (bs) bs.value = '';
    const bsc = $('bkSearchClear'); if (bsc) bsc.hidden = true;
    S.batch.forceScript = false; S.batch.forceTts = false; S.batch.error = ''; S.batch.submitting = null;
    S.synth.chaptersOpen = {};
    S.seedInfo = null; S.seedInfoBid = ''; S.seedInfoError = ''; S.seedInfoLoading = false;
    if (S.seed.open) closeSeedModal();
    if (S.qseed.open) closeQseedModal();
    if (S.gseed.open) closeGseedModal();
    if (S.cseed.open) closeCseedModal();
    if (S.edit) closeEditNow();
    S.pageIndices = [];
  }
  S.bid = bid; S.book = d;
  lazyReset();
  rememberChapters(d.playable);
  if (d.progress_chapter) rememberChapters([d.progress_chapter]);
  const rootKids = d.flat ? [] : (((d.tree_root && d.tree_root.children) || []).slice());
  const rootNode = { name: '全部', path: '', count: Number(d.chapter_count || (d.indices || []).length || 0), is_leaf: !!d.flat, children: rootKids };
  S.lazy.nodeMap.set('', rootNode);
  rootKids.forEach(function (c) { S.lazy.nodeMap.set(c.path, Object.assign({}, c)); });
  S.book.chapters = d.chapters || [];
  saveLS(LS_KEYS.bid, bid);
  // 勾选状态严格绑定当前书：S.selBid 与当前书不一致时一律按当前书重新加载，
  // 不沿用上一本书的 S.sel（上一本书的勾选只保留在它自己的 localStorage 键里）
  syncSelAfterBookSet(bid, d);
  const m = d.meta || {};
  const title = m.display_title || m.title || bid;
  const lbl = $('curBookLabel');
  if (lbl) { lbl.textContent = title; lbl.classList.remove('is-empty'); lbl.title = title; }
  showBook();
  refreshSeedInfo();
  updatePlayInfo();
  if (S.tab === 'chatseed') openChatseedPage();
}
function showBook() {
  const ev = $('emptyView'), main = $('main');
  if (ev) ev.hidden = true;
  if (main) main.hidden = false;
  renderBook();
}
function voiceLabelOf(id) {
  const all = ((S.ov && S.ov.voices) || []).concat((S.ov && S.ov.clone_voices) || []);
  const v = all.find(function (x) { return x && x.id === id; });
  if (v) return (String(v.id).indexOf('CloneSample:') === 0 || String(v.id).indexOf('ChatTTS:') === 0) ? (v.label || v.id) : (v.id + ' · ' + v.label);
  return id || config_voice_default();
}
function config_voice_default() { return (S.ov && S.ov.voice_default) || 'Serena'; }
function dlChips(outputs) {
  return (outputs || []).map(function (o) {
    return '<a class="nr-dl" href="' + esc(o.url) + '" download title="' + esc(o.rel || o.file || '') + '">' + icon('download', 12) + '<span>' + esc(String(o.format || '').toUpperCase()) + '</span> · <span>' + esc(fmtSize(o.bytes)) + '</span></a>';
  }).join('');
}
function renderBookHeader() {
  const d = S.book; if (!d) return;
  const m = d.meta || {}, s = d.summary || {};
  const title = m.display_title || m.title || m.id || S.bid;
  const source = m.source || m.path || m.file || '';
  const ext = String(m.ext || (m.file || m.source || '').split('.').pop() || '').toUpperCase();
  const outs = d.outputs || [];
  const totalCh = Number(s.chapters || 0) || 0;
  const scriptDone = Number(s.script_done || 0) || 0, synthDone = Number(s.synth_done || 0) || 0;
  const scriptPct = pctOf(scriptDone, totalCh), synthPct = pctOf(synthDone, totalCh);
  const stats = [];
  stats.push('<span class="nr-bk-stat"><span class="nr-bk-stat__k">章节</span><span class="nr-bk-stat__v nr-num">' + totalCh + '</span></span>');
  stats.push('<span class="nr-bk-stat"><span class="nr-bk-stat__k">字数</span><span class="nr-bk-stat__v nr-num">' + esc(fmtChars(s.chars) || '0 字') + '</span></span>');
  stats.push('<span class="nr-bk-stat"><span class="nr-bk-stat__k">切段稿</span><span class="nr-bk-stat__v nr-num">' + scriptDone + '/' + totalCh + '</span><span class="nr-progress" data-pct="' + scriptPct + '" title="切段稿进度 ' + scriptPct + '%"><i></i></span></span>');
  stats.push('<span class="nr-bk-stat"><span class="nr-bk-stat__k">语音</span><span class="nr-bk-stat__v nr-num">' + synthDone + '/' + totalCh + '</span><span class="nr-progress nr-progress--ok" data-pct="' + synthPct + '" title="语音合成进度 ' + synthPct + '%"><i></i></span></span>');
  if (Number(s.pending_join || 0) > 0) stats.push('<span class="nr-bk-stat is-warn"><span class="nr-bk-stat__k">待拼接</span><span class="nr-bk-stat__v nr-num">' + s.pending_join + ' 章</span></span>');
  stats.push('<span class="nr-bk-stat nr-bk-stat--opt"><span class="nr-bk-stat__k">条目</span><span class="nr-bk-stat__v nr-num">' + Number(s.lines || 0) + '</span></span>');
  stats.push('<span class="nr-bk-stat nr-bk-stat--opt"><span class="nr-bk-stat__k">音频时长</span><span class="nr-bk-stat__v nr-num">' + (s.duration_s ? esc(fmtDur(s.duration_s)) : '0 秒') + '</span></span>');
  stats.push('<span class="nr-bk-stat nr-bk-stat--opt"><span class="nr-bk-stat__k">音色</span><span class="nr-bk-stat__v">' + esc(voiceLabelOf(d.voice)) + '</span></span>');
  const pathShort = midEllipsis(source, 18, 26);
  const html = '<div class="nr-bookheader__row1">' +
    '<h2 id="bkTitle" class="nr-bk-title" title="' + esc(title) + '">' + esc(title) + '</h2>' +
    '<span class="nr-tag">' + esc(ext || '书') + '</span>' +
    '<span id="bkMeta" class="nr-bk-path" title="' + esc(source) + '">' + esc(pathShort) + '</span>' +
    (source ? '<button class="nr-iconbtn nr-iconbtn--sm" data-action="copy-path" data-copy="' + esc(source) + '" aria-label="复制文件路径" data-tip="复制文件路径">' + icon('copy', 12) + '</button>' : '') +
    '<span class="nr-spacer"></span>' +
    '<div id="bkDl" class="nr-bk-dl">' + dlChips(outs) + '</div>' +
    '<button class="nr-btn nr-btn--primary nr-btn--sm" data-action="goto-batch">' + icon('zap', 12) + '批量制作</button></div>' +
    '<div id="bkStats" class="nr-bk-stats">' + stats.join('') + '</div>';
  const box = $('bookHeader');
  const sig = html;
  if (setHTMLIfChanged(box, html, sig)) applyPct(box);
}
function updateBookLabel() {
  const d = S.book; if (!d) return;
  const m = d.meta || {};
  const title = m.display_title || m.title || S.bid || '';
  const lbl = $('curBookLabel');
  if (lbl) { lbl.textContent = title || '未打开书目'; lbl.classList.toggle('is-empty', !title); lbl.title = title; }
}

/* ---------------- 章节浏览：按源 CHM 目录逐层懒加载 + 叶子分页 ---------------- */
function rememberChapters(items) {
  if (!S.lazy) return;
  (items || []).forEach(function (c) { if (c && c.index != null) S.lazy.chMap.set(Number(c.index), c); });
}
function lazyReset() {
  S.lazy = { chMap: new Map(), nodeMap: new Map(), pageMap: new Map(), inflight: new Map(), stats: null, statsSig: '', statsPending: '' };
  S.pageIndices = [];
}
function refreshBrowseViews() {
  if (!S.book) return;
  if (S.tab === 'read') renderChapters();
  else if (S.tab === 'chapters') renderChaptersPanel();
}
function ensureTreeChildren(bid, pathStr) {
  const ik = 't|' + pathStr;
  if (S.lazy.inflight.has(ik)) return;
  const p = api('/api/book/' + encodeURIComponent(bid) + '/tree?path=' + encodeURIComponent(pathStr))
    .then(function (r) {
      if (S.bid !== bid) return;
      const prev = S.lazy.nodeMap.get(pathStr) || {};
      const node = Object.assign({}, prev, r, { children: r.children || [] });
      delete node.error; delete node._needTree; delete node._stale;
      S.lazy.nodeMap.set(pathStr, node);
      (r.children || []).forEach(function (c) { S.lazy.nodeMap.set(c.path, Object.assign({}, S.lazy.nodeMap.get(c.path) || {}, c)); });
    })
    .catch(function (e) {
      if (S.bid !== bid) return;
      const prev = S.lazy.nodeMap.get(pathStr) || { name: pathStr || '全部分类', path: pathStr, count: 0 };
      S.lazy.nodeMap.set(pathStr, Object.assign({}, prev, { error: e.message }));
    })
    .then(function () { S.lazy.inflight.delete(ik); if (S.bid === bid) refreshBrowseViews(); });
  S.lazy.inflight.set(ik, p);
}
function ensureChapterPage(bid, pathStr, page) {
  const key = pathStr + '|' + page;
  if (S.lazy.pageMap.has(key)) return;
  const ik = 'p|' + key;
  if (S.lazy.inflight.has(ik)) return;
  const p = api('/api/book/' + encodeURIComponent(bid) + '/chapters?path=' + encodeURIComponent(pathStr) + '&page=' + page + '&size=' + DET_PAGE)
    .then(function (r) {
      if (S.bid !== bid) return;
      S.lazy.pageMap.set(key, r);
      rememberChapters(r.items);
    })
    .catch(function (e) {
      if (S.bid !== bid) return;
      S.lazy.pageMap.set(key, { error: e.message, items: [], total: 0, pages: 1, page: page });
    })
    .then(function () { S.lazy.inflight.delete(ik); if (S.bid === bid) refreshBrowseViews(); });
  S.lazy.inflight.set(ik, p);
}
function ensureNodeReady(pathStr) {
  let node = S.lazy.nodeMap.get(pathStr);
  if (!node || node._needTree) {
    if (!node) {
      const parts = pathStr ? pathStr.split('/') : [];
      node = { name: parts[parts.length - 1] || '全部', path: pathStr, count: 0, _needTree: true };
      S.lazy.nodeMap.set(pathStr, node);
    }
    if (!node.error) ensureTreeChildren(S.bid, pathStr);
    return null;
  }
  if (node.error) return node;
  if (!node.is_leaf && !Array.isArray(node.children)) {
    ensureTreeChildren(S.bid, pathStr);
    return null;
  }
  if (!node.is_leaf && node._stale && !S.lazy.inflight.has('t|' + pathStr)) {
    node._stale = false;
    ensureTreeChildren(S.bid, pathStr);
  }
  return node;
}
function breadcrumbHtml() {
  const parts = S.browse.path;
  let h = '<button class="nr-crumb__btn" data-action="browse-to" data-path="">全部分类</button>';
  parts.forEach(function (p, i) {
    const path = parts.slice(0, i + 1).join('/');
    h += '<span class="nr-crumb__sep">›</span>';
    h += (i === parts.length - 1) ? '<span class="nr-crumb__btn is-cur">' + esc(p) + '</span>' : '<button class="nr-crumb__btn" data-action="browse-to" data-path="' + esc(path) + '">' + esc(p) + '</button>';
  });
  return h;
}
function setBrowse(path) {
  S.browse = { path: path || [], sidePage: 0, detPage: 0 };
  refreshBrowseViews();
  if (window.innerWidth <= 1100) closeChapterDrawer();
}
function browseTo(path) { setBrowse(path ? String(path).split('/').filter(Boolean) : []); }
function enterCat(path) { setBrowse(path ? String(path).split('/').filter(Boolean) : []); }
async function syncBrowseToChapter(idx) {
  if (!S.book || !S.bid) return;
  const bid = S.bid;
  let loc = null;
  try {
    loc = await api('/api/book/' + encodeURIComponent(bid) + '/locate?idx=' + encodeURIComponent(idx));
  } catch (e) { return; }
  if (S.bid !== bid || !loc || !loc.found) return;
  const path = loc.path || [];
  const page = Math.floor((loc.pos || 0) / SIDE_PAGE);
  const pathStr = path.join('/');
  const ex = S.lazy.nodeMap.get(pathStr);
  if (!ex || !ex.is_leaf || ex.error) {
    S.lazy.nodeMap.set(pathStr, Object.assign({}, ex || {}, {
      name: loc.leaf_name || path[path.length - 1] || '全部', path: pathStr,
      count: Number(loc.count || 0), is_leaf: true, children: []
    }));
    const nn = S.lazy.nodeMap.get(pathStr); delete nn.error;
  }
  const same = pathStr === S.browse.path.join('/');
  if (!same) S.browse = { path: path, sidePage: page, detPage: page };
  else { S.browse.sidePage = page; S.browse.detPage = page; }
  if (!S.search.open) refreshBrowseViews();
}
function sidePageMove(d) {
  if (!S.book) return;
  const node = S.lazy.nodeMap.get(S.browse.path.join('/'));
  const total = node && Number(node.count) ? Number(node.count) : (S.book.chapter_count || 0);
  const pages = Math.max(1, Math.ceil(total / SIDE_PAGE));
  S.browse.sidePage = Math.min(pages - 1, Math.max(0, S.browse.sidePage + d));
  renderChapters();
  const box = $('chapterList'); if (box) box.scrollTop = 0;
}
function detPageMove(d) {
  if (S.search.open) return;
  if (!S.book) return;
  const node = S.lazy.nodeMap.get(S.browse.path.join('/'));
  const total = node && Number(node.count) ? Number(node.count) : (S.book.chapter_count || 0);
  const pages = Math.max(1, Math.ceil(total / DET_PAGE));
  S.browse.detPage = Math.min(pages - 1, Math.max(0, S.browse.detPage + d));
  renderChaptersPanel();
  const wrap = $('panelChaptersBody'); if (wrap) wrap.scrollTop = 0;
}
function retryBrowsePage() {
  if (!S.book) return;
  const pathStr = S.browse.path.join('/');
  [S.browse.sidePage, S.browse.detPage].forEach(function (pg) {
    const key = pathStr + '|' + pg;
    const p = S.lazy.pageMap.get(key);
    if (p && p.error) S.lazy.pageMap.delete(key);
  });
  const node = S.lazy.nodeMap.get(pathStr);
  if (node && node.error) {
    const nn = Object.assign({}, node, { _needTree: true });
    delete nn.error; delete nn.children;
    S.lazy.nodeMap.set(pathStr, nn);
  }
  refreshBrowseViews();
}
function searchPageMove(d) {
  if (!S.search.open) return;
  const pages = Math.max(1, Math.ceil((S.search.items || []).length / DET_PAGE));
  S.search.page = Math.min(pages - 1, Math.max(0, (S.search.page || 0) + d));
  renderChaptersPanel();
  const body = $('chaptersPanelBody'); if (body) body.scrollTop = 0;
}
function chapItemHtml(c) {
  const run = S.ov && S.ov.job && S.ov.job.status === 'running' && S.ov.job.book_id === S.bid && S.ov.job.chapter_index === c.index;
  return '<div class="nr-chap' + (c.index === S.readIdx ? ' is-active' : '') + (run ? ' is-reading' : '') + '" data-action="read-chapter" data-idx="' + c.index + '" title="' + esc(c.title) + '">' +
    '<input type="checkbox" data-change="toggle-one" data-idx="' + c.index + '"' + (isSel(c.index) ? ' checked' : '') + ' aria-label="加入批量范围 第' + c.index + '章" title="加入批量生成范围">' +
    '<span class="nr-chap__idx nr-num">' + c.index + '</span>' +
    '<span class="nr-chap__title">' + esc(c.title) + '</span>' +
    '<span class="nr-chap__leds" title="绿=已切段 / 青=已合成 / 黄=任务中">' +
      '<span class="nr-led nr-led--sm ' + (c.script ? 'nr-led--ok' : 'nr-led--off') + '" title="' + (c.script ? '已切段' : '未切段') + '"></span>' +
      '<span class="nr-led nr-led--sm ' + (run ? 'nr-led--warn nr-led--pulse' : (c.synth ? 'nr-led--done' : 'nr-led--off')) + '" title="' + (run ? '任务中' : (c.synth ? '已合成' : '未合成')) + '"></span>' +
    '</span></div>';
}
function chapterLegendHtml() {
  return '<div class="nr-legend"><span><span class="nr-led nr-led--sm nr-led--ok"></span>已切段</span><span><span class="nr-led nr-led--sm nr-led--done"></span>已合成</span><span><span class="nr-led nr-led--sm nr-led--warn nr-led--pulse"></span>任务中</span></div>';
}
function listPagerHtml(page, pages, total, action) {
  if (pages <= 1) return '';
  return '<div class="nr-pager"><button class="nr-iconbtn nr-iconbtn--sm" data-action="' + action + '" data-delta="-1" aria-label="上一页"' + (page <= 0 ? ' disabled' : '') + '>' + icon('chevron-left', 13) + '</button>' +
    '<span class="nr-pager__info">第 ' + (page + 1) + ' / ' + pages + ' 页 · 共 ' + total + ' 项</span>' +
    '<button class="nr-iconbtn nr-iconbtn--sm" data-action="' + action + '" data-delta="1" aria-label="下一页"' + (page >= pages - 1 ? ' disabled' : '') + '>' + icon('chevron-right', 13) + '</button></div>';
}
function renderChapters() {
  const box = $('chapterList'); if (!box) return;
  // 只渲染当前页签对应的浏览区：另一页签隐藏时不构建几百个节点
  if (S.tab !== 'read') return;
  const d = S.book; if (!d) return;
  const si = $('chSideInfo');
  const totalN = Number(d.chapter_count || (d.indices || []).length || 0);
  if (!totalN) { box.innerHTML = emptyHtml('list', '没有章节', '解析结果里没有可显示的章节', '', 'nr-empty--small nr-empty--full'); if (si) si.textContent = ''; return; }
  const selCount = selIndices().length;
  if (S.search.open) {
    const sr = S.search;
    let inner = '<div class="nr-crumb"><span class="nr-crumb__btn is-cur">' + icon('search', 11) + ' 搜「' + esc(sr.q) + '」</span></div>';
    if (sr.loading) {
      if (sr.totalCh) inner += '<div class="nr-hint nr-searchbannercount">正在扫描全书：已扫 ' + fmtNum(sr.scanned || 0) + ' / ' + fmtNum(sr.totalCh) + ' 篇…（期间可继续浏览目录）</div>';
      inner += skeletonHtml(5);
    }
    else if (sr.error) inner += emptyHtml('alert-circle', '搜索失败', sr.error, '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="do-search">重试</button>', 'nr-empty--small');
    else if (!sr.items.length) inner += emptyHtml('search', '没有找到「' + sr.q + '」', '试试更短的关键词，或只搜篇名。', '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="search-clear">退出搜索</button>', 'nr-empty--small');
    else {
      inner += '<div class="nr-hint nr-searchbannercount">找到 ' + sr.total + ' 篇' + (sr.total > sr.items.length ? '（只显示前 ' + sr.items.length + ' 篇）' : '') + '</div>' + sr.items.map(searchResultItemHtml).join('');
    }
    if (si) si.textContent = sr.loading ? '搜索中…' : (sr.error ? '搜索失败' : (sr.total + ' 个结果'));
    box.innerHTML = '<div class="nr-chlist__scroll">' + inner + '</div>';
    return;
  }
  const pathStr = S.browse.path.join('/');
  const node = ensureNodeReady(pathStr);
  let scroll = '<div class="nr-crumb">' + breadcrumbHtml() + '</div>';
  if (!node) {
    if (si) si.textContent = '加载中…';
    box.innerHTML = '<div class="nr-chlist__scroll">' + scroll + skeletonHtml(6) + '</div>';
    return;
  }
  if (node.error) {
    if (si) si.textContent = '加载失败';
    box.innerHTML = '<div class="nr-chlist__scroll">' + scroll + emptyHtml('alert-circle', '目录加载失败', node.error, '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="browse-retry">重试</button>', 'nr-empty--small') + '</div>';
    return;
  }
  if (node.is_leaf) {
    const total = Number(node.count || 0);
    const pages = Math.max(1, Math.ceil(total / SIDE_PAGE));
    const pg = Math.min(Math.max(0, S.browse.sidePage), pages - 1);
    S.browse.sidePage = pg;
    const payload = S.lazy.pageMap.get(pathStr + '|' + pg);
    if (!payload) {
      ensureChapterPage(S.bid, pathStr, pg);
      if (si) si.textContent = '加载篇目中…';
      box.innerHTML = '<div class="nr-chlist__scroll">' + scroll + skeletonHtml(6) + '</div>';
      return;
    }
    if (payload.error) {
      if (si) si.textContent = '加载失败';
      box.innerHTML = '<div class="nr-chlist__scroll">' + scroll + emptyHtml('alert-circle', '篇目加载失败', payload.error, '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="browse-retry">重试</button>', 'nr-empty--small') + '</div>';
      return;
    }
    const curPg = payload.page != null ? Number(payload.page) : pg;
    S.browse.sidePage = curPg;
    const totalShown = payload.total != null ? Number(payload.total) : total;
    const pagesShown = payload.pages || pages;
    const items = payload.items || [];
    scroll += items.map(chapItemHtml).join('');
    scroll += listPagerHtml(curPg, pagesShown, totalShown, 'side-page');
    if (si) si.textContent = totalShown + ' 篇 · 已选 ' + selCount + '/' + totalN;
    box.innerHTML = '<div class="nr-chlist__scroll">' + scroll + '</div>' + chapterLegendHtml();
    return;
  }
  const children = node.children || [];
  scroll += children.map(function (c) {
    const sub = c.is_leaf ? 0 : Number(c.child_count || 0);
    return '<button class="nr-catrow" data-action="enter-cat" data-path="' + esc(c.path) + '" title="' + esc(c.name) + '（' + c.count + ' 篇）">' +
      '<span class="nr-catrow__icon">' + icon('folder', 14) + '</span>' +
      '<span class="nr-catrow__title">' + esc(c.name) + '</span>' +
      (sub ? '<span class="nr-catrow__sub">' + sub + '子类</span>' : '') +
      '<span class="nr-catrow__n">' + c.count + ' 篇</span></button>';
  }).join('');
  if (si) si.textContent = Number(node.count || 0) + ' 篇 · ' + children.length + ' 个子类';
  box.innerHTML = '<div class="nr-chlist__scroll">' + scroll + '</div>';
}

/* ---------------- 本书内搜索 ---------------- */
function hlText(s, q) {
  const src = String(s || ''), ql = String(q || '').toLowerCase();
  if (!ql) return esc(src);
  const low = src.toLowerCase();
  let out = '', i = 0, j;
  while ((j = low.indexOf(ql, i)) >= 0) {
    out += esc(src.slice(i, j)) + '<mark class="nr-hl">' + esc(src.slice(j, j + q.length)) + '</mark>';
    i = j + q.length;
  }
  return out + esc(src.slice(i));
}
async function doBookSearch() {
  if (!S.bid || !S.book) return;
  const inp = $('bkSearch');
  const q = (inp ? inp.value : '').trim();
  if (!q) { clearBookSearch(); return; }
  if (S.search.poll) { clearTimeout(S.search.poll); S.search.poll = 0; }
  const token = ++S.search.token;
  const bid = S.bid;
  S.search = { open: true, q: q, items: [], total: 0, page: 0, loading: true, error: '', token: token, task: '', scanned: 0, totalCh: Number(S.book.chapter_count || 0), poll: 0 };
  const bsc = $('bkSearchClear'); if (bsc) bsc.hidden = false;
  renderChapters();
  renderChaptersPanel();
  try {
    // 后台线程流式扫描全书；界面只轮询进度，期间翻层/翻页照常响应
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/search/start', { method: 'POST', body: { q: q, limit: 200 } });
    if (token !== S.search.token || S.bid !== bid) return;
    S.search.task = r.task || '';
    S.search.totalCh = Number(r.total || S.search.totalCh || 0) || 0;
    pollBookSearch(token, bid, 0);
  } catch (e) {
    if (token !== S.search.token) return;
    S.search.loading = false; S.search.error = e.message;
    toast('搜索失败：' + e.message, 'error');
    renderChapters();
    renderChaptersPanel();
  }
}
async function pollBookSearch(token, bid, checks) {
  if (token !== S.search.token || S.bid !== bid) return;
  const task = S.search.task;
  if (!task) return;
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/search/status?task=' + encodeURIComponent(task));
    if (token !== S.search.token || S.bid !== bid) return;
    if (r.state === 'missing') throw new Error(r.error || '搜索任务已过期');
    if (r.state === 'running') {
      S.search.scanned = Number(r.scanned || 0);
      S.search.totalCh = Number(r.total || S.search.totalCh || 0) || 0;
      if (checks % 3 === 0) { renderChapters(); renderChaptersPanel(); }
      S.search.poll = setTimeout(function () { pollBookSearch(token, bid, checks + 1); }, checks < 15 ? 180 : 350);
      return;
    }
    if (r.state === 'error') throw new Error(r.error || '搜索失败');
    S.search.items = r.items || [];
    S.search.total = Number(r.total_hits || 0) || 0;
    S.search.scanned = Number(r.scanned || 0) || S.search.totalCh;
    S.search.loading = false;
    rememberChapters(S.search.items);
  } catch (e) {
    if (token !== S.search.token) return;
    S.search.loading = false; S.search.error = e.message;
    toast('搜索失败：' + e.message, 'error');
  }
  renderChapters();
  renderChaptersPanel();
}
function clearBookSearch() {
  if (S.search.poll) { clearTimeout(S.search.poll); S.search.poll = 0; }
  S.search = { open: false, q: '', items: [], total: 0, page: 0, loading: false, error: '', token: S.search.token + 1, task: '', scanned: 0, totalCh: 0, poll: 0 };
  const bs = $('bkSearch'); if (bs) bs.value = '';
  const bsc = $('bkSearchClear'); if (bsc) bsc.hidden = true;
  renderChapters();
  renderChaptersPanel();
}
function searchResultItemHtml(it) {
  const c = chapterByIndex(it.index);
  const cat = it.cat || '';
  const chars = it.chars != null ? it.chars : (c && c.chars) || 0;
  return '<div class="nr-sres" data-action="read-chapter" data-idx="' + it.index + '" title="' + esc(it.title) + '">' +
    '<div class="nr-sres__head"><span class="nr-sres__idx nr-num">' + it.index + '</span><span class="nr-sres__title">' + hlText(it.title, S.search.q) + '</span>' + (cat ? '<span class="nr-tag">' + esc(cat) + '</span>' : '') + '</div>' +
    (it.snippet ? '<div class="nr-sres__snip">' + hlText(it.snippet, S.search.q) + '</div>' : '') +
    '<div class="nr-hint">' + chars + ' 字</div></div>';
}

/* ---------------- 章节管理面板 ---------------- */
function chapterRowHtml(c) {
  const run = S.ov && S.ov.job && S.ov.job.status === 'running' && S.ov.job.book_id === S.bid && S.ov.job.chapter_index === c.index;
  const picked = isSel(c.index);
  let synthCell = '';
  if (c.synth_state === 'lines') {
    synthCell = '<span class="nr-cell-state__inner" title="全部逐条音频已生成，点“只封装”会直接拼接章节音频，不调用语音模型"><span class="nr-led nr-led--sm nr-led--done"></span>逐条已合成<small class="nr-cell-sub">待拼接/封装</small></span>';
  } else if (c.synth_state === 'partial') {
    synthCell = '<span class="nr-cell-state__inner"><span class="nr-led nr-led--sm nr-led--warn"></span>逐条 ' + (c.synth_lines_ready || 0) + '/' + (c.synth_lines_total || c.lines || 0) + '</span>';
  } else if (c.synth) {
    synthCell = '<span class="nr-cell-state__inner"><span class="nr-led nr-led--sm nr-led--done"></span>已合成</span>';
  } else if (run) {
    synthCell = '<span class="nr-cell-state__inner"><span class="nr-led nr-led--sm nr-led--warn nr-led--pulse"></span>合成中</span>';
  } else {
    synthCell = '<span class="nr-cell-state__inner"><span class="nr-led nr-led--sm nr-led--off"></span>未合成</span>';
  }
  const stateCell = c.script
    ? '<span class="nr-cell-state__inner"><span class="nr-led nr-led--sm nr-led--ok"></span>已切段</span>'
    : '<span class="nr-cell-state__inner"><span class="nr-led nr-led--sm nr-led--off"></span>未切段</span>';
  const linesCell = c.script ? (Number(c.lines || 0) + (c.fallback_blocks ? ' <small class="nr-cell-sub">（兜底' + c.fallback_blocks + '块）</small>' : '')) : '—';
  const dur = c.duration_s ? fmtDur(c.duration_s) : (c.synth_state === 'lines' ? '待拼接' : '—');
  const acts = (c.script ? '<button class="nr-iconbtn nr-iconbtn--sm" data-action="open-edit" data-idx="' + c.index + '" aria-label="编辑切段稿" data-tip="编辑切段稿">' + icon('edit', 13) + '</button>' : '') +
    '<button class="nr-iconbtn nr-iconbtn--sm" data-action="redo-script" data-idx="' + c.index + '" aria-label="重新切段本章" data-tip="重新切段本章">' + icon('rotate-ccw', 13) + '</button>' +
    '<button class="nr-iconbtn nr-iconbtn--sm" data-action="redo-tts" data-idx="' + c.index + '" aria-label="重新合成本章" data-tip="重新合成本章">' + icon('waveform', 13) + '</button>';
  return '<tr class="nr-drow' + (run ? ' is-reading' : '') + (c.index === S.readIdx ? ' is-active' : '') + (picked ? '' : ' is-unpicked') + '" data-idx="' + c.index + '" data-action="open-chapter-row" tabindex="0" aria-selected="' + (c.index === S.readIdx ? 'true' : 'false') + '">' +
    '<td class="nr-cell-check"><input type="checkbox" data-change="toggle-one" data-idx="' + c.index + '"' + (picked ? ' checked' : '') + ' aria-label="选择第' + c.index + '章"></td>' +
    '<td class="nr-cell-num">' + c.index + '</td>' +
    '<td class="nr-cell-title" title="' + esc(c.title) + '">' + esc(c.title) + '</td>' +
    '<td class="nr-cell-num">' + (c.chars || 0) + '</td>' +
    '<td class="nr-cell-num">' + (c.blocks ? c.blocks : '—') + '</td>' +
    '<td class="nr-cell-num">' + linesCell + '</td>' +
    '<td>' + stateCell + '</td>' +
    '<td>' + synthCell + '</td>' +
    '<td class="nr-cell-num">' + esc(dur) + '</td>' +
    '<td><span class="nr-rowacts">' + acts + '</span></td></tr>';
}
function detailTableHtml(slice) {
  return '<div class="nr-gridwrap"><table class="nr-grid">' +
    '<colgroup><col class="nr-col-c-check"><col class="nr-col-c-num"><col><col class="nr-col-c-chars"><col class="nr-col-c-blocks"><col class="nr-col-c-lines"><col class="nr-col-c-state"><col class="nr-col-c-synth"><col class="nr-col-c-dur"><col class="nr-col-c-acts"></colgroup>' +
    '<thead><tr><th class="nr-cell-check"><input type="checkbox" id="chkAll" class="nr-grid__chk" data-change="chk-page-all" title="全选当前页" aria-label="全选当前页"></th><th class="nr-cell-num">章号</th><th>章节名</th><th class="nr-cell-num">字数</th><th class="nr-cell-num">块</th><th class="nr-cell-num">条目</th><th>程序切段</th><th>语音合成</th><th class="nr-cell-num">时长</th><th>操作</th></tr></thead>' +
    '<tbody>' + (slice.map(chapterRowHtml).join('') || '<tr><td colspan="10" class="nr-gridempty">没有章节</td></tr>') + '</tbody></table></div>';
}
function detailPagerHtml(page, pages, total, action) {
  if (pages <= 1) return '';
  return '<div class="nr-panel__pager"><button class="nr-iconbtn nr-iconbtn--sm" data-action="' + action + '" data-delta="-1" aria-label="上一页"' + (page <= 0 ? ' disabled' : '') + '>' + icon('chevron-left', 13) + '</button>' +
    '<span>第 ' + (page + 1) + ' / ' + pages + ' 页 · 共 ' + total + ' 章（每页 ' + DET_PAGE + '）</span>' +
    '<button class="nr-iconbtn nr-iconbtn--sm" data-action="' + action + '" data-delta="1" aria-label="下一页"' + (page >= pages - 1 ? ' disabled' : '') + '>' + icon('chevron-right', 13) + '</button></div>';
}
function selSummaryText() {
  const all = allIndices(), n = all.filter(isSel).length;
  return '已勾选 ' + n + '/' + all.length + ' 章（批量生成与整本连播按勾选顺序）';
}
function renderChaptersPanel() {
  const el = $('panelChapters'); if (!el) return;
  if (S.tab !== 'chapters') return;
  const d = S.book; if (!d) return;
  const selTxt = selSummaryText();
  let head = '', body = '', pager = '';
  S.pageIndices = [];
  const headPanel = '<div class="nr-panel__head"><span class="nr-panel__title">' + icon('list', 13) + '章节目录</span><span class="nr-panel__sub">' + esc(selTxt) + '</span><span class="nr-spacer"></span>' +
    '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="scope-all">全选</button><button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="scope-none">清空</button></div>';
  if (S.search.open) {
    const sr = S.search;
    const mapped = (sr.items || []).map(function (it) { return chapterByIndex(it.index) || it; }).filter(Boolean);
    const pages = Math.max(1, Math.ceil(mapped.length / DET_PAGE));
    const pg = Math.min(Math.max(0, sr.page || 0), pages - 1);
    sr.page = pg;
    const slice = mapped.slice(pg * DET_PAGE, (pg + 1) * DET_PAGE);
    S.pageIndices = slice.map(function (c) { return c.index; });
    head = '<div class="nr-panel__head"><span class="nr-panel__title">' + icon('list', 13) + '章节管理</span><span class="nr-panel__sub">' + esc(selTxt) + '</span><span class="nr-spacer"></span>' +
      '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="scope-all">全选</button><button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="scope-none">清空</button></div>';
    const scanTxt = sr.loading ? (' · 正在扫描 ' + fmtNum(sr.scanned || 0) + ' / ' + fmtNum(sr.totalCh || 0) + ' 篇…') : '';
    body = '<div id="chaptersPanelBody" class="nr-panel__body nr-chapbody">' +
      '<div class="nr-searchbanner">' + icon('search', 12) + '<span>搜索「<b>' + esc(sr.q) + '</b>」' + (sr.loading ? scanTxt : ' · 找到 ' + sr.total + ' 篇' + (sr.total > sr.items.length ? '（只显示前 ' + sr.items.length + ' 篇）' : '')) + '</span>' +
      '<button class="nr-btn nr-btn--ghost nr-btn--sm nr-searchbanner__x" data-action="search-clear">退出搜索</button></div>';
    if (sr.loading) body += skeletonHtml(7);
    else if (sr.error) body += emptyHtml('alert-circle', '搜索失败', sr.error, '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="do-search">重试</button>');
    else if (!mapped.length) body += emptyHtml('search', '没有找到「' + sr.q + '」', '换个关键词再试。');
    else { body += detailTableHtml(slice); pager = detailPagerHtml(pg, pages, mapped.length, 'search-page'); }
    body += '</div>';
    el.innerHTML = head + body + pager;
    syncPanelChecks();
    return;
  }
  const pathStr = S.browse.path.join('/');
  const node = ensureNodeReady(pathStr);
  head = headPanel;
  body = '<div id="chaptersPanelBody" class="nr-panel__body nr-chapbody"><div class="nr-crumb">' + breadcrumbHtml() + '</div>';
  if (!node) { body += skeletonHtml(7) + '</div>'; el.innerHTML = head + body; return; }
  if (node.error) {
    body += emptyHtml('alert-circle', '目录加载失败', node.error, '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="browse-retry">重试</button>') + '</div>';
    el.innerHTML = head + body;
    return;
  }
  if (!node.is_leaf) {
    const children = node.children || [];
    body += '<div class="nr-catgrid">' + children.map(function (c) {
      const sub = c.is_leaf ? 0 : Number(c.child_count || 0);
      const sd = Number(c.script_done || 0), yd = Number(c.synth_done || 0);
      const meta = (sub ? sub + ' 个子类 · ' : '') + c.count + ' 篇' + (sd ? ' · 已切段 ' + sd : '') + (yd ? ' · 已合成 ' + yd : '');
      return '<button class="nr-catcard" data-action="enter-cat" data-path="' + esc(c.path) + '">' +
        '<span class="nr-catcard__top"><span class="nr-catcard__icon">' + icon('folder', 15) + '</span><span class="nr-catcard__title">' + esc(c.name) + '</span></span>' +
        '<span class="nr-catcard__meta"><span class="nr-catcard__sub">' + esc(meta) + '</span><span class="nr-catcard__n">' + c.count + ' 篇</span></span></button>';
    }).join('') + '</div></div>';
    el.innerHTML = head + body;
    return;
  }
  const total = Number(node.count || 0);
  const pages = Math.max(1, Math.ceil(total / DET_PAGE));
  const pg = Math.min(Math.max(0, S.browse.detPage), pages - 1);
  S.browse.detPage = pg;
  const payload = S.lazy.pageMap.get(pathStr + '|' + pg);
  if (!payload) {
    ensureChapterPage(S.bid, pathStr, pg);
    body += skeletonHtml(7) + '</div>';
    el.innerHTML = head + body;
    return;
  }
  if (payload.error) {
    body += emptyHtml('alert-circle', '篇目加载失败', payload.error, '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="browse-retry">重试</button>') + '</div>';
    el.innerHTML = head + body;
    return;
  }
  const curPg = payload.page != null ? Number(payload.page) : pg;
  S.browse.detPage = curPg;
  const items = payload.items || [];
  S.pageIndices = items.map(function (c) { return c.index; });
  body += detailTableHtml(items) + '</div>';
  pager = detailPagerHtml(curPg, payload.pages || pages, payload.total != null ? Number(payload.total) : total, 'det-page');
  el.innerHTML = head + body + pager;
  syncPanelChecks();
}
function syncPanelChecks() {
  const page = S.pageIndices || [];
  const pageSel = page.filter(isSel).length;
  const ck = $('chkAll');
  if (ck) { ck.checked = page.length > 0 && pageSel === page.length; ck.indeterminate = pageSel > 0 && pageSel < page.length; }
  const selEl = $('selInfo');
  if (selEl) selEl.textContent = selSummaryText();
  document.querySelectorAll('#chaptersPanelBody tr.nr-drow').forEach(function (tr) {
    const idx = Number(tr.dataset.idx), on = isSel(idx);
    tr.classList.toggle('is-unpicked', !on);
    const cb = tr.querySelector('input[data-change="toggle-one"]'); if (cb) cb.checked = on;
  });
  const sub = document.querySelector('#panelChapters .nr-panel__sub');
  if (sub) sub.textContent = selSummaryText();
}

/* ---------------- 阅读区：章节目录 + 正文选段 ---------------- */
function chapterCacheKey(idx) { return S.bid + ':' + idx; }
function chapterSig(idx) {
  const c = chapterByIndex(idx);
  return idx + '|' + (c && c.script ? 1 : 0) + '|' + (c && c.lines ? c.lines : 0);
}
function ensureReader() {
  if (!S.book) return;
  const idxs = allIndices();
  if (!idxs.length) return;
  if (S.readIdx != null && idxs.includes(S.readIdx)) {
    const sig = chapterSig(S.readIdx);
    if (S.readSig && S.readSig !== sig) {
      delete S.readCache[chapterCacheKey(S.readIdx)];
      S.readSig = '';
      readChapter(S.readIdx);
    } else if (S.readChapter) {
      renderReaderHead(S.readIdx, chapterByIndex(S.readIdx), S.readChapter);
    }
    return;
  }
  // 懒加载书目：打开只展示根目录/首页篇目，不自动读正文；点章节（或开始朗读）才读原文
  if (S.book.lazy) { renderReaderPlaceholder(); return; }
  const pr = S.book.progress;
  const idx = (pr && idxs.includes(pr.chapter)) ? pr.chapter : idxs[0];
  readChapter(idx);
}
function renderReaderPlaceholder() {
  if (!S.book) return;
  const head = $('readerHead');
  if (head) {
    const total = S.book.chapter_count || allIndices().length;
    const note = S.book.flat
      ? '第 1 页已加载，共 ' + total + ' 篇（每页 100 篇）'
      : '已加载根目录，共 ' + total + ' 篇';
    head.innerHTML = '<span class="nr-reader-head__title">按目录选择章节</span><span class="nr-reader-head__meta">' + esc(note) + '</span>';
  }
  const tool = $('readerTool'); if (tool) tool.hidden = true;
  const body = $('readerBody');
  if (body) {
    applyReaderTheme();
    const tip = S.book.flat
      ? '请在左侧列表翻页选择章节，点击章节后才读取并渲染原文；需要继续上次进度可直接点下方播放。'
      : '请按左侧目录逐层进入分类 / 子类，叶子目录里翻页选择章节，点击章节后才读取并渲染原文；需要继续上次进度可直接点下方播放。';
    body.innerHTML = '<div class="nr-reader-note">' + esc(tip) + '</div>';
  }
  updatePickUI();
  if (S.ui.inspectorOpen) renderInspector();
}
async function readChapter(idx) {
  if (!S.bid || !S.book) return;
  const idxs = allIndices();
  if (!idxs.includes(idx)) return;
  S.readIdx = idx;
  S.readSig = chapterSig(idx);
  S.readError = ''; S.readLoading = true;
  syncBrowseToChapter(idx);
  renderChapters();
  renderChaptersPanel();
  const token = ++S.readToken;
  clearTimeout(S.readLoadTimer);
  const cached = S.readCache[chapterCacheKey(idx)];
  if (cached) {
    S.readChapter = cached; S.readLoading = false;
    const oc = S.lazy.chMap.get(idx) || { index: idx };
    const rl = (cached.script && cached.script.lines) || [];
    S.lazy.chMap.set(idx, Object.assign({}, oc, { index: idx, title: cached.title || oc.title || '', chars: cached.chars || oc.chars || 0, script: !!cached.script, lines: rl.length }));
    S.readSig = chapterSig(idx);
    renderReader();
    if (window.innerWidth <= 1100) closeChapterDrawer();
    return;
  }
  S.readChapter = null;
  const c = chapterByIndex(idx);
  renderReaderHead(idx, c, null);
  const tool = $('readerTool'); if (tool) tool.hidden = true;
  const body = $('readerBody');
  if (body) body.innerHTML = '';
  const loadTimer = setTimeout(function () {
    if (token === S.readToken && !S.readChapter && S.readLoading) {
      const b = $('readerBody');
      if (b) b.innerHTML = '<div class="nr-reader-note">正在加载章节…</div>';
    }
  }, 300);
  S.readLoadTimer = loadTimer;
  try {
    const r = await api('/api/book/' + encodeURIComponent(S.bid) + '/chapter/' + idx);
    if (token !== S.readToken || S.readIdx !== idx) return;
    clearTimeout(loadTimer);
    S.readLoading = false;
    S.readCache[chapterCacheKey(idx)] = r;
    S.readChapter = r;
    const oc = S.lazy.chMap.get(idx) || { index: idx };
    const rl = (r.script && r.script.lines) || [];
    S.lazy.chMap.set(idx, Object.assign({}, oc, { index: idx, title: r.title || oc.title || '', chars: r.chars || oc.chars || 0, script: !!r.script, lines: rl.length }));
    S.readSig = chapterSig(idx);
    renderReader();
    if (window.innerWidth <= 1100) closeChapterDrawer();
  } catch (e) {
    if (token !== S.readToken) return;
    clearTimeout(loadTimer);
    S.readLoading = false; S.readError = e.message;
    const b = $('readerBody');
    if (b) b.innerHTML = emptyHtml('alert-circle', '章节加载失败', e.message, '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="read-retry" data-idx="' + idx + '">重试</button>', 'nr-empty--full');
  }
}
function stepChapter(d) {
  const idxs = allIndices(); const i = idxs.indexOf(S.readIdx);
  const ni = i + d;
  if (ni >= 0 && ni < idxs.length) readChapter(idxs[ni]);
  else toast(d < 0 ? '已经是第一章' : '已经是最后一章', 'info');
}
function chapterSynthShort(c) {
  if (!c) return '未合成';
  if (c.synth_state === 'lines') return '逐条已合成';
  if (c.synth_state === 'partial') return '逐条 ' + (c.synth_lines_ready || 0) + '/' + (c.synth_lines_total || c.lines || 0);
  if (c.synth) return '已合成';
  return '未合成';
}
function renderReaderHead(idx, ch, r) {
  const head = $('readerHead'); if (!head) return;
  const title = (r && r.title) || (ch && ch.title) || ('第 ' + idx + ' 章');
  const chars = r ? (r.chars || 0) : ((ch && ch.chars) || 0);
  const lines = (r && r.script && r.script.lines) || [];
  const job = S.ov && S.ov.job;
  const running = !!(job && job.status === 'running' && job.book_id === S.bid && job.chapter_index === idx);
  let stat = '';
  if (r) {
    if (r.script && lines.length) {
      stat = lines.length + ' 条 · ' + ((running && ch && !ch.synth) ? '合成中' : chapterSynthShort(ch));
    } else {
      stat = '未切段';
    }
  }
  const paper = S.ui.readerTheme === 'paper';
  const html = '<button class="nr-iconbtn nr-iconbtn--sm" data-action="step-chapter" data-delta="-1" aria-label="上一章" data-tip="上一章">' + icon('chevron-left', 14) + '</button>' +
    '<button class="nr-iconbtn nr-iconbtn--sm" data-action="step-chapter" data-delta="1" aria-label="下一章" data-tip="下一章">' + icon('chevron-right', 14) + '</button>' +
    '<span class="nr-reader-head__title" title="第 ' + idx + ' 章 ' + esc(title) + '">第 ' + idx + ' 章 · ' + esc(title) + '</span>' +
    '<span class="nr-reader-head__meta">' + chars + ' 字' + (stat ? ' · ' + esc(stat) : '') + '</span>' +
    '<span class="nr-spacer"></span>' +
    '<span class="nr-reader-head__acts">' +
      ((r && !r.script) || (!r && !S.readLoading && S.readError) ? '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="mark-chapter" data-idx="' + idx + '">' + icon('zap', 12) + '切段本章</button>' : '') +
      (r && r.script ? '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="open-edit" data-idx="' + idx + '">' + icon('edit', 12) + '编辑切段稿</button>' : '') +
      '<button class="nr-iconbtn nr-iconbtn--sm nr-only-narrow" data-action="toggle-chapter-drawer" aria-label="章节目录" data-tip="章节目录">' + icon('list', 14) + '</button>' +
      '<button id="btnInspectorToggle" class="nr-iconbtn nr-iconbtn--sm" data-action="toggle-inspector" aria-pressed="' + (S.ui.inspectorOpen ? 'true' : 'false') + '" aria-label="播放检查器" data-tip="播放检查器">' + icon('panel-right', 14) + '</button>' +
      '<button class="nr-iconbtn nr-iconbtn--sm" data-action="toggle-theme" aria-label="' + (paper ? '切换为深色阅读' : '切换为纸面阅读') + '" data-tip="' + (paper ? '切换为深色阅读' : '切换为纸面阅读') + '">' + icon(paper ? 'moon' : 'sun', 14) + '</button>' +
    '</span>';
  setHTMLIfChanged(head, html, html);
}
function applyReaderTheme() {
  const body = $('readerBody'); if (!body) return;
  body.classList.toggle('nr-reader--paper', S.ui.readerTheme === 'paper');
}
function renderReader() {
  const r = S.readChapter, idx = S.readIdx;
  if (!r) return;
  const ch = chapterByIndex(idx);
  renderReaderHead(idx, ch, r);
  const lines = (r.script && r.script.lines) || [];
  const tool = $('readerTool'), body = $('readerBody');
  if (!body) return;
  applyReaderTheme();
  if (!r.script || !lines.length) {
    if (tool) tool.hidden = true;
    const text = String(r.text || r.text_head || '');
    const paras = text.split(/\n+/).map(function (s) { return s.trim(); }).filter(Boolean);
    body.innerHTML = '<div class="nr-reader-note">本章还没有切段稿，下面是原文（只读）。点右上角“切段本章”，或到“批量制作”页签执行【仅程序切段】/【批量生成有声书】，完成后即可按条选择朗读。</div>' +
      (paras.length ? '<div class="nr-rawparas">' + paras.map(function (p) { return '<p class="nr-rawpara">' + esc(p) + '</p>'; }).join('') + '</div>' : emptyHtml('file-text', '（没有正文）', '', '', 'nr-empty--full'));
    updatePickUI();
    if (S.ui.inspectorOpen) renderInspector();
    return;
  }
  if (tool) tool.hidden = false;
  body.innerHTML = '<div class="nr-lines">' + lines.map(function (l, i) {
    const key = lineKey(idx, i), picked = S.pick.has(key);
    return '<div class="nr-line' + (picked ? ' is-picked' : '') + '" data-key="' + key + '" id="rl-' + idx + '-' + i + '">' +
      '<input type="checkbox" data-change="line-check" data-key="' + key + '"' + (picked ? ' checked' : '') + ' aria-label="选择第 ' + (i + 1) + ' 条" title="勾选这条（按住 Shift 可连选）">' +
      '<span class="nr-line__idx nr-num">' + (i + 1) + '</span>' +
      '<span class="nr-line__emo">' + emoBadge(l.emotion || '平静') + '</span>' +
      '<span class="nr-line__text">' + esc(l.text || '') + '</span>' +
      '<button class="nr-btn nr-btn--ghost nr-btn--sm nr-line__play" data-action="play-from" data-idx="' + idx + '" data-li="' + i + '" title="从这一条开始朗读">' + icon('play', 11) + '<span>从这里读</span></button>' +
      '</div>';
  }).join('') + '</div>';
  updatePickUI();
  P.hlKey = '';
  highlightPlaying();
  if (S.ui.inspectorOpen) renderInspector();
}
function updatePickUI() {
  const n = S.pick.size;
  const el = $('pickInfo'); if (el) el.textContent = n ? '已选 ' + n + ' 条' : '未选条目';
  const r = S.readChapter, lines = (r && r.script && r.script.lines) || [];
  const pa = $('pickAll');
  if (pa) {
    let picked = 0;
    lines.forEach(function (_, i) { if (S.readIdx != null && S.pick.has(lineKey(S.readIdx, i))) picked++; });
    pa.disabled = !lines.length;
    pa.checked = lines.length > 0 && picked === lines.length;
    pa.indeterminate = picked > 0 && picked < lines.length;
  }
  const b1 = $('btnPlayPicked'), b2 = $('btnClearPick');
  if (b1) b1.disabled = !S.pick.size;
  if (b2) b2.disabled = !S.pick.size;
}
function syncPickDom() {
  document.querySelectorAll('#readerBody .nr-line').forEach(function (el) {
    const on = S.pick.has(el.dataset.key);
    el.classList.toggle('is-picked', on);
    const cb = el.querySelector('input[type="checkbox"]'); if (cb) cb.checked = on;
  });
  updatePickUI();
}
function lineCheck(key, checked, shift) {
  if (shift && S.lastPickKey && S.readIdx != null && S.lastPickKey.indexOf(S.readIdx + ':') === 0) {
    const a = parseInt(S.lastPickKey.split(':')[1], 10), b = parseInt(key.split(':')[1], 10);
    if (Number.isFinite(a) && Number.isFinite(b)) {
      const lo = Math.min(a, b), hi = Math.max(a, b);
      for (let i = lo; i <= hi; i++) { const k = lineKey(S.readIdx, i); if (checked) S.pick.add(k); else S.pick.delete(k); }
      S.lastPickKey = key;
      syncPickDom();
      return;
    }
  }
  if (checked) S.pick.add(key); else S.pick.delete(key);
  S.lastPickKey = key;
  syncPickDom();
}
function pickAllInChapter(checked) {
  const r = S.readChapter, lines = (r && r.script && r.script.lines) || [];
  if (S.readIdx == null) return;
  lines.forEach(function (_, i) { const k = lineKey(S.readIdx, i); if (checked) S.pick.add(k); else S.pick.delete(k); });
  S.lastPickKey = null;
  syncPickDom();
}
function clearPick() { S.pick.clear(); S.lastPickKey = null; syncPickDom(); }
function playPicked() {
  if (jobBlocksPlayback()) { toast('有任务正在运行，等它结束或先停止再朗读', 'warning'); return; }
  if (!S.book || !S.pick.size) { toast('请先在正文里勾选要朗读的条目', 'warning'); return; }
  const byCh = new Map();
  S.pick.forEach(function (k) {
    const parts = String(k).split(':');
    const ch = Number(parts[0]), li = Number(parts[1]);
    if (!Number.isFinite(ch) || !Number.isFinite(li)) return;
    if (!byCh.has(ch)) byCh.set(ch, []);
    byCh.get(ch).push(li);
  });
  const queue = [];
  Array.from(byCh.keys()).sort(function (a, b) { return a - b; }).forEach(function (ch) {
    const c = S.lazy.chMap.get(ch);
    if (!playable(c)) return;
    byCh.get(ch).sort(function (a, b) { return a - b; }).forEach(function (li) { queue.push({ ch: ch, line: li }); });
  });
  if (!queue.length) { toast('所选章节还没有切段稿，无法朗读', 'warning'); return; }
  startPlay(queue[0].ch, queue[0].line, queue);
}
function playFrom(idx, li) {
  if (jobBlocksPlayback()) { toast('有任务正在运行，等它结束或先停止再朗读', 'warning'); return; }
  startPlay(idx, li, null);
}
function highlightPlaying(force) {
  const key = P.playing ? lineKey(P.chapter, P.line) : '';
  if (!force && P.hlKey === key) return;
  document.querySelectorAll('#readerBody .nr-line.is-playing').forEach(function (el) { el.classList.remove('is-playing'); });
  P.hlKey = key;
  if (!key || S.readIdx !== P.chapter) { if (S.ui.inspectorOpen) renderInspector(); return; }
  const el = document.getElementById('rl-' + P.chapter + '-' + P.line);
  if (el) {
    el.classList.add('is-playing');
    if (!P.paused && !el.contains(document.activeElement)) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }
  if (S.ui.inspectorOpen) renderInspector();
}

/* ---------------- 章节勾选（严格绑定当前书） ---------------- */
function selKey(bid) { return 'nr_lite_sel_' + bid; }
// 换书时调用：丢弃上一本书的内存勾选并把归属置空（此后任何 saveSel 都会被归属校验拒绝）
function resetSelOnBookChange() {
  S.sel = new Set(); S.selBid = null; S.selVer += 1; S.lastSelIdx = null;
  if (S.scopeModal && S.scopeModal.open && typeof closeScopeModal === 'function') closeScopeModal();
}
// 换书后调用：按当前书自己的存储重载勾选（无记录 = 未勾选），不沿用上一本书的 S.sel
function syncSelAfterBookSet(bid, d) {
  if (S.selBid === bid) return;
  S.sel = new Set(); S.selBid = bid;
  S.selVer += 1; S.lastSelIdx = null;
  S.sel = loadSel(bid, (d && d.indices) || []);
}
// 勾选归属当前书的唯一判定：S.selBid 必须等于 S.bid。
// 任何异步/异常导致归属不一致时，立即丢弃旧书选择并按当前书重新加载，
// 后续读取 / 写入 / 提交都只认 S.sel + S.selBid === S.bid 这一份状态。
function ensureSelForCurrentBook() {
  if (!S.bid) return;
  if (S.selBid === S.bid) return;
  S.sel = new Set(); S.selBid = S.bid;
  S.selVer += 1; S.lastSelIdx = null;
  S.sel = loadSel(S.bid, allIndices());
}
function isSel(idx) {
  ensureSelForCurrentBook();
  return S.sel === null ? true : S.sel.has(Number(idx));
}
function allIndices() {
  const b = S.book;
  if (!b) return [];
  if (Array.isArray(b.indices)) return b.indices;
  if (Array.isArray(b.chapters) && b.chapters.length) return b.chapters.map(function (c) { return c.index; });
  return [];
}
function selIndices() {
  ensureSelForCurrentBook();
  const all = allIndices();
  if (S.sel === null) return all.slice();
  return all.filter(function (idx) { return S.sel.has(Number(idx)); });
}
// 内存里混入了不属于当前书的章号（异常/手工改写）时的数量：读时忽略、写时剔除、提交永不带上
function selResidualCount() {
  if (!S.bid || S.sel === null || S.selBid !== S.bid) return 0;
  const valid = new Set(allIndices().map(Number));
  let n = 0;
  S.sel.forEach(function (x) { if (!valid.has(Number(x))) n += 1; });
  return n;
}
function pruneSelToBook() {
  if (S.sel === null) return;
  const valid = new Set(allIndices().map(Number));
  Array.from(S.sel).forEach(function (x) { if (!valid.has(Number(x))) S.sel.delete(x); });
}
function selSnapshot() {
  ensureSelForCurrentBook();
  const all = allIndices();
  const sel = selIndices();
  const bid = S.bid;
  const meta = (S.book && S.book.meta) || {};
  return {
    bid: bid,
    title: (S.bid === bid && (meta.display_title || meta.title)) || bid || '未命名',
    total: all.length,
    // all=true：显式全选；chapters 永远只包含当前书内的章号
    all: S.sel === null || (all.length > 0 && sel.length === all.length),
    chapters: sel,
    residual: selResidualCount()
  };
}
function chaptersParam() {
  const snap = selSnapshot();
  if (!snap.total || snap.all || snap.chapters.length === snap.total) return null;
  return snap.chapters.slice();
}
function loadSel(bid, validList) {
  try {
    const raw = localStorage.getItem(selKey(bid));
    // 无记录 = 未勾选；用户可主动全选，选择结果按书 ID 单独存放
    if (raw === null) return new Set();
    const arr = JSON.parse(raw);
    // 有记录但内容损坏/不是数组：按“未勾选”处理，宁可提示用户勾选，也不能默认整本误跑
    if (!Array.isArray(arr)) return new Set();
    const valid = new Set((validList || []).map(function (c) { return Number(typeof c === 'number' ? c : c.index); }));
    return new Set(arr.map(Number).filter(function (i) { return Number.isFinite(i) && valid.has(i); }));
  } catch (e) { return new Set(); }
}
function saveSel() {
  if (!S.bid) return;
  // 归属校验：选择不属于当前书时拒绝写入，避免把上一本书的章号写进当前书的存储键
  if (S.selBid !== S.bid) return;
  try {
    if (S.sel === null) localStorage.removeItem(selKey(S.bid));
    else {
      const valid = new Set(allIndices().map(Number));
      const arr = [];
      S.sel.forEach(function (x) { const n = Number(x); if (valid.has(n)) arr.push(n); });
      arr.sort(function (a, b) { return a - b; });
      localStorage.setItem(selKey(S.bid), JSON.stringify(arr));
    }
  } catch (e) {}
}
function syncScopeUI() {
  ensureSelForCurrentBook();
  const all = allIndices(), n = all.filter(isSel).length;
  const pill = $('scopePill');
  if (pill) {
    const total = all.length;
    let txt = '', cls = 'nr-scope__pill is-all', title = '';
    if (S.sel === null) { txt = '范围：全部 ' + total; cls = 'nr-scope__pill is-all'; title = '当前范围：全部 ' + total + ' 章（批量生成与连播按全部章节）'; }
    else if (n === 0) { txt = '未勾选（0/' + total + '）'; cls = 'nr-scope__pill is-empty'; title = '没有勾选章节：批量生成与连播不会处理任何章节'; }
    else if (n === total) { txt = '范围：全部 ' + total; cls = 'nr-scope__pill is-all'; title = '已选 ' + n + '/' + total + ' 章'; }
    else { txt = '已选 ' + n + '/' + total; cls = 'nr-scope__pill is-partial'; title = '当前范围：已勾选 ' + n + '/' + total + ' 章（批量生成与连播按勾选顺序）'; }
    pill.textContent = txt; pill.className = cls; pill.title = title; pill.setAttribute('aria-label', title);
  }
  const tc = $('tabChaptersCount');
  if (tc) tc.textContent = all.length ? (n + '/' + all.length) : '';
}
function syncChapterChecks() {
  document.querySelectorAll('#chapterList input[data-change="toggle-one"]').forEach(function (cb) { cb.checked = isSel(Number(cb.dataset.idx)); });
  document.querySelectorAll('#readerBody .nr-line').forEach(function (el) {
    if (el.dataset.key && el.dataset.key.indexOf(S.readIdx + ':') === 0) {
      const li = Number(el.dataset.key.split(':')[1]);
      const cb = el.querySelector('input[data-change="line-check"]'); if (cb) cb.checked = S.pick.has(lineKey(S.readIdx, li));
    }
  });
  syncPanelChecks();
}
function toggleAll(checked) {
  ensureSelForCurrentBook();
  S.sel = checked ? null : new Set();
  S.selVer += 1;
  saveSel();
  syncScopeUI();
  renderBook();
  if (S.scopeModal.open) renderScopeModal();
}
function toggleOne(idx, checked, shift) {
  ensureSelForCurrentBook();
  if (S.sel === null) S.sel = new Set(allIndices());
  pruneSelToBook();
  const all = allIndices();
  if (shift && S.lastSelIdx != null && all.indexOf(S.lastSelIdx) >= 0) {
    const a = all.indexOf(S.lastSelIdx), b = all.indexOf(idx);
    const lo = Math.min(a, b), hi = Math.max(a, b);
    for (let i = lo; i <= hi; i++) { if (checked) S.sel.add(all[i]); else S.sel.delete(all[i]); }
  } else {
    if (checked) S.sel.add(Number(idx)); else S.sel.delete(Number(idx));
  }
  S.lastSelIdx = idx;
  S.selVer += 1;
  saveSel();
  syncScopeUI();
  syncChapterChecks();
  if (S.tab === 'batch') renderBatchParams();
  if (S.scopeModal.open) renderScopeModal();
}
function togglePageAll(checked) {
  ensureSelForCurrentBook();
  const page = S.pageIndices || [];
  if (!page.length) return;
  if (S.sel === null) S.sel = new Set(allIndices());
  pruneSelToBook();
  page.forEach(function (idx) { if (checked) S.sel.add(Number(idx)); else S.sel.delete(Number(idx)); });
  S.selVer += 1;
  saveSel();
  syncScopeUI();
  syncPanelChecks();
  if (S.tab === 'batch') renderBatchParams();
  if (S.scopeModal.open) renderScopeModal();
}

/* ---------------- 直接朗读与预取（原逻辑保留） ---------------- */
const P = {
  job: 0, playing: false, paused: false, chapter: null, line: 0, audio: null, url: null, resolve: null, timer: 0,
  queue: null, hlKey: '', ahead: loadPrefetchAhead(), rate: loadPlaybackRate(),
  cache: new Map(), warm: new Set(), ready: new Map(), readyPending: new Map(), inflight: new Map(), ctls: new Set()
};
/* ---------------- 播放层速率（仅影响播放，不参与合成，不发送 speech.cpp speed） ---------------- */
function normalizePlaybackRate(v, fallback) {
  const fb = Number(fallback);
  let n = Number(v);
  if (!Number.isFinite(n)) n = Number.isFinite(fb) ? fb : PLAY_RATE_DEFAULT;
  n = Math.round(n * 100) / 100;
  return clampNum(n, PLAY_RATE_MIN, PLAY_RATE_MAX);
}
function loadPlaybackRate() {
  const raw = String(readLS(LS_KEYS.rate, '')).trim();
  if (!raw) return PLAY_RATE_DEFAULT;
  const n = Number(raw);
  return Number.isFinite(n) ? normalizePlaybackRate(n, PLAY_RATE_DEFAULT) : PLAY_RATE_DEFAULT;
}
function getDutyState(audio) {
  let st = DUTY_STATES.get(audio);
  if (!st) { st = { timer: null, pausedByDuty: false, internalPause: false, internalPlay: false }; DUTY_STATES.set(audio, st); }
  return st;
}
function clearDutyTimer(st) {
  if (st && st.timer) { clearTimeout(st.timer); st.timer = null; }
}
function stopDuty(audio, resumeIfPaused) {
  const st = DUTY_STATES.get(audio);
  if (!st) return;
  clearDutyTimer(st);
  st.internalPause = false;
  if (st.pausedByDuty) {
    st.pausedByDuty = false;
    if (resumeIfPaused && !audio.ended) {
      st.internalPlay = true;
      try { const p = audio.play(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
      setTimeout(function () { st.internalPlay = false; }, 300);
    }
  }
}
function scheduleDuty(audio) {
  if (!audio || audio.ended) return;
  if (P.rate >= NATIVE_RATE_MIN - 1e-9) { stopDuty(audio, true); return; }
  const st = getDutyState(audio);
  if (st.timer || st.pausedByDuty) return;
  function cycleStep() {
    st.timer = null;
    if (audio.ended || P.rate >= NATIVE_RATE_MIN - 1e-9) { st.pausedByDuty = false; return; }
    if (audio.paused) { st.pausedByDuty = false; return; }
    // 原生最低 0.0625 倍；按目标速率/0.0625 的占空比播放，保持音高并让平均进度等于目标速率
    const fraction = clampNum(P.rate / NATIVE_RATE_MIN, 0.001, 1);
    const cycleMs = 2000;
    const playMs = Math.max(40, Math.round(cycleMs * fraction));
    const pauseMs = cycleMs - playMs;
    if (pauseMs <= 0) return;
    st.timer = setTimeout(function () {
      st.timer = null;
      if (audio.ended || P.rate >= NATIVE_RATE_MIN - 1e-9) { st.pausedByDuty = false; return; }
      st.internalPause = true;
      st.pausedByDuty = true;
      try { audio.pause(); } catch (e) {}
      if (audio === P.audio) syncPlaybackRateState();
      st.timer = setTimeout(function () {
        st.timer = null;
        st.internalPause = false;
        if (audio.ended || P.rate >= NATIVE_RATE_MIN - 1e-9) { st.pausedByDuty = false; return; }
        st.internalPlay = true;
        st.pausedByDuty = false;
        try { const p = audio.play(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
        if (audio === P.audio) syncPlaybackRateState();
        cycleStep();
      }, pauseMs);
    }, playMs);
  }
  cycleStep();
}
function applyPlaybackRateToAudio(audio, rate) {
  if (!audio) return;
  const r = normalizePlaybackRate(rate == null ? P.rate : rate, PLAY_RATE_DEFAULT);
  const nativeRate = Math.max(NATIVE_RATE_MIN, r);
  const prev = APPLIED_RATES.get(audio);
  try {
    audio.defaultPlaybackRate = nativeRate;
    audio.playbackRate = nativeRate;
    // 尽量保持音高不变；Chrome 同时识别标准属性与 webkit 前缀属性
    audio.preservesPitch = true;
    if ('webkitPreservesPitch' in audio) audio.webkitPreservesPitch = true;
  } catch (e) {}
  APPLIED_RATES.set(audio, r);
  if (audio.tagName !== 'AUDIO') return;
  if (r >= NATIVE_RATE_MIN - 1e-9) { stopDuty(audio, true); return; }
  const st = getDutyState(audio);
  if (prev === r) {
    if (!audio.paused && !audio.ended && !st.timer && !st.pausedByDuty) scheduleDuty(audio);
    return;
  }
  // 低速率变化：立刻重排占空比；如果正处在占空暂停段则恢复播放
  const wasActive = !!(st.timer || st.pausedByDuty);
  const wasPausedByDuty = st.pausedByDuty;
  clearDutyTimer(st);
  if (wasPausedByDuty) {
    st.pausedByDuty = false;
    st.internalPlay = true;
    try { const p = audio.play(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
    setTimeout(function () { st.internalPlay = false; }, 300);
  }
  if (!audio.ended && (wasActive || !audio.paused)) scheduleDuty(audio);
}
function applyPlaybackRateToAudios(root) {
  // 章节朗读的 P.audio 是内存对象，不在 DOM 中，必须显式同步
  if (P.audio) applyPlaybackRateToAudio(P.audio, P.rate);
  if (!root) return;
  if (root.tagName === 'AUDIO') applyPlaybackRateToAudio(root, P.rate);
  if (root.querySelectorAll) root.querySelectorAll('audio').forEach(function (a) { applyPlaybackRateToAudio(a, P.rate); });
}
function syncPlaybackRateUI(forceInput) {
  const inp = $('playRate');
  if (inp && (forceInput || document.activeElement !== inp)) inp.value = P.rate.toFixed(2);
  const dec = $('rateDec'), inc = $('rateInc');
  if (dec) dec.disabled = P.rate <= PLAY_RATE_MIN + 1e-9;
  if (inc) inc.disabled = P.rate >= PLAY_RATE_MAX - 1e-9;
}
function syncPlaybackRateState() {
  const bar = $('statusBar'); if (!bar) return;
  const a = P.audio;
  const st = a ? DUTY_STATES.get(a) : null;
  bar.dataset.rate = P.rate.toFixed(2);
  bar.dataset.audioRate = a ? Number(a.playbackRate).toFixed(2) : '';
  bar.dataset.nativeAudioRate = a ? String(a.playbackRate) : '';
  bar.dataset.effectiveRate = a ? (P.rate < NATIVE_RATE_MIN - 1e-9 ? P.rate.toFixed(2) : Number(a.playbackRate).toFixed(2)) : '';
  bar.dataset.preservesPitch = a ? String(!!a.preservesPitch) : '';
  bar.dataset.audioPaused = a ? String(!!a.paused) : '';
  bar.dataset.dutyPaused = a ? String(!!(st && st.pausedByDuty)) : '';
  bar.dataset.audioTime = a ? Number(a.currentTime || 0).toFixed(3) : '';
}
function setPlaybackRate(v, opts) {
  const rate = normalizePlaybackRate(v, P.rate);
  P.rate = rate;
  saveLS(LS_KEYS.rate, rate.toFixed(2));
  applyPlaybackRateToAudios(document);
  syncPlaybackRateState();
  syncPlaybackRateUI(!!(opts && opts.forceInput));
  return rate;
}
function adjustPlaybackRate(delta, forceInput) {
  return setPlaybackRate(P.rate + (Number(delta) || 0), { forceInput: forceInput !== false });
}
function handlePlaybackRateInput(el) {
  const raw = String(el.value || '').trim();
  if (!/^\d{1,2}(?:\.\d{0,2})?$/.test(raw) || raw.endsWith('.')) return;
  const n = Number(raw);
  if (!Number.isFinite(n) || n < PLAY_RATE_MIN || n > PLAY_RATE_MAX) return;
  if (Math.abs(n * 100 - Math.round(n * 100)) > 1e-7) return;
  setPlaybackRate(n, { forceInput: false });
}
function commitPlaybackRateInput(el, forceInput) {
  const raw = String(el.value || '').trim();
  let n = raw === '' ? NaN : Number(raw);
  if (!Number.isFinite(n)) n = P.rate;
  setPlaybackRate(n, { forceInput: forceInput !== false });
}
function loadPrefetchAhead() {
  const raw = readLS(LS_KEYS.prefetch, '');
  const n = parseInt(raw, 10);
  return Number.isFinite(n) ? Math.min(PREFETCH_MAX, Math.max(PREFETCH_MIN, n)) : PREFETCH_DEFAULT;
}
function syncPrefetchUI() {
  ['prefetchAhead', 'batchPrefetch'].forEach(function (id) {
    const el = $(id);
    if (el && document.activeElement !== el && el.value !== String(P.ahead)) el.value = String(P.ahead);
  });
  const pd = $('prefetchDec'), pi = $('prefetchInc'), bd = $('batchPrefetchDec'), bi = $('batchPrefetchInc');
  if (pd) pd.disabled = P.ahead <= PREFETCH_MIN;
  if (pi) pi.disabled = P.ahead >= PREFETCH_MAX;
  if (bd) bd.disabled = P.ahead <= PREFETCH_MIN;
  if (bi) bi.disabled = P.ahead >= PREFETCH_MAX;
  const hint = $('batchPrefetchHint');
  if (hint) hint.textContent = '前 ' + Math.min(HOT_KEEP, P.ahead) + ' 条放内存秒播；更远的只生成到磁盘缓存（当前 ' + P.ahead + ' 条）';
}
function setPrefetchAhead(v) {
  const raw = String(v == null ? '' : v).trim();
  if (!/^\d+$/.test(raw)) { syncPrefetchUI(); return; }
  let n = parseInt(raw, 10);
  if (!Number.isFinite(n)) { syncPrefetchUI(); return; }
  n = clampNum(n, PREFETCH_MIN, PREFETCH_MAX);
  if (n === P.ahead) { syncPrefetchUI(); return; }
  const prev = P.ahead;
  P.ahead = n;
  saveLS(LS_KEYS.prefetch, String(n));
  syncPrefetchUI();
  toast('预生成条数已改为 ' + n + '：前 ' + Math.min(HOT_KEEP, n) + ' 条放内存秒播，后面的边播边提前生成到磁盘缓存', 'info');
  if (S.ui.inspectorOpen) renderInspector();
}
function adjustPrefetch(delta) { setPrefetchAhead(P.ahead + delta); }
const sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
let _chMapBook = null, _chMap = null;
function chapterByIndex(idx) {
  if (!S.lazy) return null;
  const key = Number(idx);
  const hit = S.lazy.chMap.get(key);
  if (hit) return hit;
  return { index: key, title: '第 ' + key + ' 章', chars: 0, blocks: 0, script: false, lines: 0, synth: false, synth_state: '', fallback_blocks: 0, duration_s: 0 };
}
function playable(ch) { return !!(ch && ch.script && (ch.lines || 0) > 0); }
let _scopeKey = '', _scopeBookRef = null, _scopeList = [], _scopeNext = new Map(), _scopeFirst = null;
function scopeMemo() {
  ensureSelForCurrentBook();
  const key = S.bid + '#' + S.selVer + '#' + (S.sel === null ? 'all' : 'sel');
  if (_scopeKey === key && _scopeBookRef === S.book) return;
  // 可朗读清单由后端按已切段章节生成，前端不必持有全部两万多章对象
  const list = (S.book && S.book.playable) || [];
  _scopeList = S.sel === null ? list : list.filter(function (c) { return S.sel.has(c.index); });
  _scopeNext = new Map();
  let nextPlayable = null;
  for (let i = _scopeList.length - 1; i >= 0; i--) {
    const c = _scopeList[i];
    if (playable(c)) { _scopeNext.set(c.index, nextPlayable); nextPlayable = c.index; }
    else _scopeNext.set(c.index, nextPlayable);
  }
  _scopeFirst = nextPlayable;
  _scopeKey = key;
  _scopeBookRef = S.book;
}
function playScope() { scopeMemo(); return _scopeList; }
function nextPlayChapter(idx) {
  scopeMemo();
  if (_scopeNext.has(idx)) return _scopeNext.get(idx);
  for (let i = 0; i < _scopeList.length; i++) {
    if (Number(_scopeList[i].index) > Number(idx)) return _scopeList[i].index;
  }
  return _scopeFirst;
}
function nextPos(chIdx, lineIdx) {
  if (P.queue && P.queue.length) {
    const cur = lineKey(chIdx, lineIdx);
    const i = P.queue.findIndex(function (q) { return lineKey(q.ch, q.line) === cur; });
    if (i >= 0) return i + 1 < P.queue.length ? { ch: P.queue[i + 1].ch, line: P.queue[i + 1].line } : null;
    const nx = P.queue.find(function (q) { return q.ch > chIdx || (q.ch === chIdx && q.line > lineIdx); });
    return nx ? { ch: nx.ch, line: nx.line } : null;
  }
  const ch = chapterByIndex(chIdx);
  if (ch && lineIdx + 1 < (ch.lines || 0)) return { ch: chIdx, line: lineIdx + 1 };
  const nx = nextPlayChapter(chIdx);
  return nx == null ? null : { ch: nx, line: 0 };
}
function lineKey(chIdx, li) { return chIdx + ':' + li; }
function isPrepared(chIdx, li) {
  const key = lineKey(chIdx, li);
  if (P.cache.has(key) || P.warm.has(key)) return true;
  const arr = P.ready.get(chIdx);
  return !!(arr && arr[li]);
}
function readyAheadCount() {
  let n = 0, pos = { ch: P.chapter, line: P.line };
  for (let guard = 0; guard < 200000; guard++) {
    const nx = nextPos(pos.ch, pos.line);
    if (!nx) break;
    if (nx.ch === P.chapter && nx.line === P.line) break;
    if (!isPrepared(nx.ch, nx.line)) break;
    n++; pos = nx;
  }
  return n;
}
function ensureReadyMap(job, chIdx) {
  if (P.ready.has(chIdx)) return Promise.resolve(P.ready.get(chIdx));
  if (P.readyPending.has(chIdx)) return P.readyPending.get(chIdx);
  const bid = S.bid;
  const p = (async function () {
    try {
      const r = await fetch('/api/book/' + encodeURIComponent(bid) + '/chapter/' + chIdx + '/ready');
      if (!r.ok) return null;
      const d = await r.json();
      if (P.job === job && Array.isArray(d.ready)) { P.ready.set(chIdx, d.ready); return d.ready; }
    } catch (e) { /* 服务重启中：下一轮再取 */ }
    return null;
  })();
  P.readyPending.set(chIdx, p);
  p.finally(function () { if (P.readyPending.get(chIdx) === p) P.readyPending.delete(chIdx); });
  return p;
}
async function ensureWindowReady(job) {
  if (P.queue && P.queue.length) return true;
  const need = P.ahead + 1;
  const scope = playScope().filter(playable);
  let i = scope.findIndex(function (c) { return c.index === P.chapter; });
  if (i < 0) i = 0;
  let lines = 0; const todo = [];
  for (let k = i; k < scope.length && lines < need; k++) {
    const c = scope[k];
    if (!P.ready.has(c.index)) todo.push(c.index);
    lines += (k === i) ? Math.max(0, (c.lines || 0) - P.line) : (c.lines || 0);
  }
  if (!todo.length) return true;
  const batch = todo.slice(0, 4);
  const res = await Promise.all(batch.map(function (ci) { return ensureReadyMap(job, ci); }));
  return res.every(function (x) { return x != null; });
}
function markPrepared(chIdx, li) {
  const arr = P.ready.get(chIdx);
  if (arr && li >= 0 && li < arr.length) arr[li] = true;
}
function playStatusText() {
  const n = readyAheadCount();
  return (P.paused ? '已暂停' : '朗读中') + (n ? ' · 已备好 ' + n + ' 条' : '');
}
function setPlayStatus(txt) {
  S.playStatusRaw = txt || '';
  const el = $('playStatus'); if (!el) return;
  let cls = '';
  if (!txt) cls = '';
  else if (/^出错：/.test(txt)) cls = 'is-err';
  else if (/已暂停|正在合成|读取已生成|准备中|重启中|重连/.test(txt)) cls = 'is-warn';
  else if (/^朗读中/.test(txt)) cls = 'is-ok';
  else cls = 'is-dim';
  el.textContent = txt || '';
  el.className = 'nr-status__pstate' + (cls ? ' ' + cls : '');
  el.title = txt || '';
}
function updatePlayInfo() {
  if (!S.book) return;
  const btn = $('btnPlay'), info = $('playInfo'), stopBtn = $('btnStop');
  if (!btn || !info) return;
  const blocked = jobBlocksPlayback();
  btn.disabled = blocked;
  btn.className = 'nr-playbtn' + (P.playing && !P.paused ? ' is-playing' : '');
  btn.innerHTML = icon(P.playing && !P.paused ? 'pause' : 'play', 14);
  let label = '开始朗读', infoHtml = '从第 1 条开始朗读', pct = 0, progText = '';
  if (P.playing) {
    const act = P.paused ? '继续播放' : '暂停';
    label = act;
    btn.setAttribute('aria-label', act); btn.dataset.tip = act + (blocked ? '（任务运行中）' : '');
    const ch = chapterByIndex(P.chapter);
    const total = ch ? (ch.lines || 0) : 0;
    if (P.queue && P.queue.length) {
      const i = P.queue.findIndex(function (q) { return q.ch === P.chapter && q.line === P.line; });
      const cur = i >= 0 ? i + 1 : 1;
      pct = pctOf(cur, P.queue.length);
      progText = '所选 ' + cur + '/' + P.queue.length;
      infoHtml = '<span class="nr-status__mode">所选 ' + P.queue.length + ' 条</span>第 ' + cur + '/' + P.queue.length + ' 条 ｜ 第 ' + P.chapter + ' 章《' + esc(ch ? ch.title : '') + '》第 ' + Math.min(P.line + 1, Math.max(total, 1)) + '/' + Math.max(total, 1) + ' 条';
    } else {
      pct = pctOf(P.line + 1, Math.max(total, 1));
      progText = '第 ' + P.chapter + ' 章 ' + Math.min(P.line + 1, Math.max(total, 1)) + '/' + Math.max(total, 1);
      infoHtml = '第 ' + P.chapter + ' 章《' + esc(ch ? ch.title : '') + '》 · 第 ' + Math.min(P.line + 1, Math.max(total, 1)) + (total ? '/' + total : '') + ' 条';
    }
  } else {
    const pr = S.book.progress;
    const hasPr = !!(pr && pr.chapter != null);
    label = hasPr ? '继续朗读' : '开始朗读';
    btn.setAttribute('aria-label', label); btn.dataset.tip = label + (blocked ? '（任务运行中）' : '');
    if (hasPr) {
      const c0 = chapterByIndex(pr.chapter), tot = c0 ? (c0.lines || 0) : 0;
      pct = pctOf(Number(pr.line || 0) + 1, Math.max(tot, 1));
      progText = '上次听到 第 ' + pr.chapter + ' 章 · 第 ' + Math.min(Number(pr.line || 0) + 1, Math.max(tot, 1)) + '/' + Math.max(tot, 1) + ' 条';
      infoHtml = '<span class="nr-status__mode">断点</span>上次听到：第 ' + pr.chapter + ' 章《' + esc(c0 ? c0.title : '') + '》· 第 ' + Math.min(Number(pr.line || 0) + 1, Math.max(tot, 1)) + (tot ? '/' + tot : '') + ' 条';
    } else {
      infoHtml = '从第 1 条开始朗读'; progText = '';
    }
  }
  info.innerHTML = infoHtml;
  info.title = info.textContent;
  if (stopBtn) stopBtn.disabled = !P.playing;
  const bar = $('playProgress');
  if (bar) {
    bar.dataset.pct = String(pct);
    bar.style.setProperty('--pct', pct + '%');
    bar.setAttribute('aria-valuenow', String(pct));
    bar.setAttribute('aria-valuetext', progText || '未在朗读');
  }
  highlightPlaying();
  renderStatusBar();
  if (S.ui.inspectorOpen) renderInspector();
}
function renderStatusBar() {
  const ov = S.ov;
  const runJob = ov && ov.job && ov.job.status === 'running';
  const llmEl = $('sbLlm'), ttsEl = $('sbTts'), hb = $('sbHeartbeat');
  if (llmEl && ov) {
    const llm = (ov.services || {}).llm || { state: 'stopped' };
    setLed(llmEl.querySelector('.nr-led'), STATE_LED[llm.state] || 'off', false);
    const st = llmEl.querySelector('.nr-sblight__state');
    if (st) st.textContent = llm.restart_required ? '需重启' : (STATE_ZH[llm.state] || '');
    llmEl.title = '模型服务';
  }
  if (ttsEl && ov) {
    const tts = (ov.services || {}).tts || { state: 'stopped' };
    setLed(ttsEl.querySelector('.nr-led'), STATE_LED[tts.state] || 'off', false);
    const st = ttsEl.querySelector('.nr-sblight__state');
    if (st) st.textContent = STATE_ZH[tts.state] || '';
    ttsEl.title = '语音服务';
  }
  if (hb) {
    const on = !!ov;
    setLed(hb.querySelector('.nr-led'), on ? 'ok' : 'err', false);
    const txt = hb.querySelector('span:last-child');
    if (txt) txt.textContent = on ? '已连接' : '未连接';
    hb.title = on ? '网页服务心跳正常（每 1.2 秒）' : '无法连接网页服务，正在重试';
  }
  const ts = $('taskSummary');
  if (ts) {
    const job = ov && ov.job;
    const barVisible = job && (job.status === 'running' || (S.jobBar.key === jobKey(job) && Date.now() <= S.jobBar.showUntil));
    if (job && barVisible) {
      ts.classList.remove('is-idle');
      const led = ts.querySelector('.nr-led');
      const state = job.status === 'running' ? (job.paused ? '已暂停' : (job.stopping ? '停止中' : '运行中')) : (job.status === 'done' ? '已完成' : (job.status === 'error' ? '出错' : '已停止'));
      setLed(led, job.status === 'running' ? (job.paused ? 'warn' : 'ok') : (job.status === 'done' ? 'ok' : (job.status === 'error' ? 'err' : 'warn')), job.status === 'running' && !job.paused);
      const txt = ts.querySelector('.nr-status__tasktxt');
      if (txt) txt.textContent = '任务 ' + (job.kind_label || '') + ' · ' + state + ' · ' + jobPctText(job);
      ts.dataset.tip = '点击打开批量制作与任务控制台';
    } else {
      ts.classList.add('is-idle');
      setLed(ts.querySelector('.nr-led'), 'off', false);
      const txt = ts.querySelector('.nr-status__tasktxt'); if (txt) txt.textContent = '任务 空闲';
      ts.dataset.tip = '当前没有任务；点击打开批量制作';
    }
  }
  if (S.playStatusRaw) setPlayStatus(S.playStatusRaw);
  syncPrefetchUI();
}
function stopPlay(keepStatus) {
  P.job += 1;
  for (const ctl of P.ctls) { try { ctl.abort(); } catch (e) {} }
  P.ctls.clear(); P.inflight.clear();
  for (const url of P.cache.values()) { try { URL.revokeObjectURL(url); } catch (e) {} }
  P.cache.clear(); P.warm.clear(); P.ready.clear(); P.readyPending.clear();
  if (P.resolve) { const r = P.resolve; P.resolve = null; try { r(); } catch (e) {} }
  if (P.audio) { P.audio.onended = null; P.audio.onerror = null; try { P.audio.pause(); } catch (e) {} P.audio.src = ''; P.audio = null; }
  syncPlaybackRateState();
  if (P.url) { try { URL.revokeObjectURL(P.url); } catch (e) {} P.url = null; }
  P.playing = false; P.paused = false; P.queue = null;
  if (!keepStatus) setPlayStatus('');
  updatePlayInfo();
}
function saveProgress(chapter, line) {
  if (!S.bid) return;
  const bid = S.bid;
  if (S.book) S.book.progress = { chapter: chapter, line: line, ts: Date.now() / 1000 };
  clearTimeout(P.timer);
  P.timer = setTimeout(function () {
    fetch('/api/book/' + encodeURIComponent(bid) + '/progress', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ chapter: chapter, line: line })
    }).catch(function () {});
  }, 250);
}
async function togglePlay(skipJobCheck) {
  if (P.playing) {
    if (P.paused) {
      P.paused = false;
      if (P.audio) { applyPlaybackRateToAudio(P.audio, P.rate); try { await P.audio.play(); } catch (e) { toast('播放失败：' + e.message, 'error'); } }
    } else {
      P.paused = true;
      if (P.audio) P.audio.pause();
      if (P.audio) stopDuty(P.audio, false);
    }
    syncPlaybackRateState();
    setPlayStatus(playStatusText());
    updatePlayInfo();
    return;
  }
  if (!S.bid || !S.book) return;
  ensureSelForCurrentBook();
  if (!skipJobCheck && jobBlocksPlayback()) { toast('有任务正在运行，等它结束或先停止再朗读', 'warning'); return; }
  const scope = playScope().filter(playable);
  if (!scope.length) {
    toast(selIndices().length ? '勾选的章节还没有切段稿：先点「仅程序切段」或「自动生成」' : '请先在章节列表里勾选要朗读的章节', 'warning');
    return;
  }
  let ch = null, line = 0;
  const pr = S.book.progress;
  if (pr && pr.chapter != null && scope.some(function (c) { return c.index === pr.chapter; })) { ch = chapterByIndex(pr.chapter); line = pr.line || 0; }
  if (!ch) { ch = scope[0]; line = 0; }
  if (line >= (ch.lines || 0)) {
    const nx = nextPlayChapter(ch.index);
    if (nx == null) { toast(S.sel === null ? '这本书已经读到最后一条了' : '勾选的章节已经读到最后一条了', 'info'); return; }
    ch = chapterByIndex(nx); line = 0;
  }
  startPlay(ch.index, line);
  if (S.readIdx !== ch.index) readChapter(ch.index);
}
function startPlay(chIdx, lineIdx, queue) {
  stopPlay(true);
  const job = ++P.job;
  P.queue = (queue && queue.length) ? queue : null;
  P.playing = true; P.paused = false; P.chapter = chIdx; P.line = Math.max(0, lineIdx || 0);
  P.hlKey = '';
  setPlayStatus('准备中…');
  updatePlayInfo();
  playLoop(job);
  prefetchLoop(job);
}
function fetchLine(job, bid, chIdx, li, keep) {
  if (keep === undefined) keep = true;
  const key = lineKey(chIdx, li);
  if (P.inflight.has(key)) return P.inflight.get(key);
  const ctl = new AbortController();
  P.ctls.add(ctl);
  const p = (async function () {
    try {
      let res = null, tries = 0;
      for (;;) {
        try {
          res = await fetch('/api/book/' + encodeURIComponent(bid) + '/chapter/' + chIdx + '/line/' + li + '/audio', { signal: ctl.signal });
          break;
        } catch (e) {
          if (e && e.name === 'AbortError') throw e;
          if (P.job !== job) throw new Error('已停止');
          if (++tries > 150) throw e;
          if (P.playing) setPlayStatus('网页服务重启中，自动重连…');
          await sleep(tries < 3 ? 600 : 1500);
        }
      }
      if (!res.ok) {
        let msg = '合成失败（' + res.status + '）';
        try { const d = await res.json(); if (d && d.error) msg = d.error; } catch (e) {}
        throw new Error(msg);
      }
      markPrepared(chIdx, li);
      if (!keep) {
        await res.arrayBuffer();
        if (P.job !== job) throw new Error('已停止');
        P.warm.add(key);
        return null;
      }
      const blob = await res.blob();
      if (P.job !== job) throw new Error('已停止');
      const url = URL.createObjectURL(blob);
      P.warm.delete(key);
      P.cache.set(key, url);
      return url;
    } finally {
      P.ctls.delete(ctl);
      P.inflight.delete(key);
    }
  })();
  P.inflight.set(key, p);
  return p;
}
async function takeLine(job, bid, chIdx, li) {
  const key = lineKey(chIdx, li);
  const hit = P.cache.get(key);
  if (hit) { P.cache.delete(key); P.warm.delete(key); return hit; }
  let url = await fetchLine(job, bid, chIdx, li, true);
  if (url == null) url = await fetchLine(job, bid, chIdx, li, true);
  P.warm.delete(key);
  if (P.cache.get(key) === url) P.cache.delete(key);
  return url;
}
async function prefetchLoop(job) {
  while (P.job === job && P.playing && S.bid && S.book) {
    if (P.inflight.has(lineKey(P.chapter, P.line))) { await sleep(60); continue; }
    if (!(await ensureWindowReady(job))) {
      if (P.job !== job) return;
      await sleep(1000);
      continue;
    }
    if (P.job !== job) break;
    let pos = { ch: P.chapter, line: P.line };
    let target = null, keep = false;
    for (let step = 1; step <= P.ahead; step++) {
      pos = nextPos(pos.ch, pos.line);
      if (!pos) break;
      if (pos.ch === P.chapter && pos.line === P.line) break;
      const key = lineKey(pos.ch, pos.line);
      if (P.inflight.has(key)) break;
      if (step <= HOT_KEEP) {
        if (!P.cache.has(key) && !P.warm.has(key)) { target = pos; keep = true; break; }
      } else {
        if (!isPrepared(pos.ch, pos.line)) { target = pos; keep = false; break; }
      }
    }
    if (!target) { await sleep(150); continue; }
    try {
      await fetchLine(job, S.bid, target.ch, target.line, keep);
      if (P.job === job && P.playing && P.audio) setPlayStatus(playStatusText());
    } catch (e) {
      if (P.job !== job) return;
      await sleep(1000);
    }
  }
}
async function playLoop(job) {
  while (P.playing && P.job === job && S.bid && S.book) {
    if (P.queue && P.queue.length) {
      let qi = P.queue.findIndex(function (x) { return x.ch === P.chapter && x.line === P.line; });
      if (qi < 0) qi = P.queue.findIndex(function (x) { return x.ch > P.chapter || (x.ch === P.chapter && x.line >= P.line); });
      if (qi < 0) { toast('所选条目已读完', 'info'); stopPlay(true); return; }
      const it = P.queue[qi], c0 = chapterByIndex(it.ch);
      if (!c0 || !playable(c0) || it.line >= (c0.lines || 0)) {
        if (qi + 1 >= P.queue.length) { toast('所选条目已读完', 'info'); stopPlay(true); return; }
        P.chapter = P.queue[qi + 1].ch; P.line = P.queue[qi + 1].line;
        continue;
      }
      P.chapter = it.ch; P.line = it.line;
    } else {
      const ch = chapterByIndex(P.chapter);
      if (!ch) { stopPlay(); return; }
      const total = ch.lines || 0;
      if (!playable(ch) || P.line >= total) {
        const nx = nextPlayChapter(ch.index);
        if (nx == null) {
          saveProgress(ch.index, total);
          toast(S.sel === null ? '已读完整本书' : '已读完勾选的章节', 'info');
          stopPlay(true);
          return;
        }
        P.chapter = nx; P.line = 0;
        updatePlayInfo();
        continue;
      }
    }
    const chNow = chapterByIndex(P.chapter);
    const totalNow = chNow ? (chNow.lines || 0) : 0;
    updatePlayInfo();
    const bid = S.bid;
    const key = lineKey(P.chapter, P.line);
    setPlayStatus(P.cache.has(key) ? playStatusText() : (P.warm.has(key) ? '读取已生成音频…' : '正在合成这一条…'));
    try {
      const url = await takeLine(job, bid, P.chapter, P.line);
      if (P.job !== job) { try { URL.revokeObjectURL(url); } catch (e) {} return; }
      if (P.url) { try { URL.revokeObjectURL(P.url); } catch (e) {} }
      P.url = url;
      const audio = new Audio(url);
      P.audio = audio;
      applyPlaybackRateToAudio(audio, P.rate);
      syncPlaybackRateState();
      saveProgress(P.chapter, P.line);
      setPlayStatus(playStatusText());
      await new Promise(function (resolve, reject) {
        P.resolve = resolve;
        audio.onended = function () { resolve(); };
        audio.onerror = function () { reject(new Error('音频播放失败')); };
        audio.play().then(function () {
          if (P.audio === audio) { applyPlaybackRateToAudio(audio, P.rate); syncPlaybackRateState(); }
        }).catch(reject);
      });
      P.resolve = null;
      if (P.job !== job) return;
      P.audio = null;
      if (P.queue && P.queue.length) {
        const qq = P.queue;
        const qi = qq.findIndex(function (x) { return x.ch === P.chapter && x.line === P.line; });
        if (qi < 0 || qi + 1 >= qq.length) {
          saveProgress(P.chapter, Math.min(P.line + 1, totalNow));
          toast('所选条目已读完（共 ' + qq.length + ' 条）', 'info');
          stopPlay(true);
          return;
        }
        P.chapter = qq[qi + 1].ch; P.line = qq[qi + 1].line;
        updatePlayInfo();
        continue;
      }
      P.line += 1;
      saveProgress(P.chapter, Math.min(P.line, totalNow));
    } catch (e) {
      if (P.job === job) {
        P.resolve = null;
        setPlayStatus('出错：' + e.message);
        toast('朗读失败：' + e.message, 'error');
        stopPlay(true);
      }
      return;
    }
  }
}
function jobBlocksPlayback(job) {
  const j = job === undefined ? (S.ov && S.ov.job) : job;
  if (!j || j.status !== 'running') return false;
  // 一键朗读在语音合成阶段可边生成边播放；程序切段、封装等阶段仍禁止启动播放。
  return !(j.kind === 'tts' || j.phase === '② 语音合成');
}
/* ---------------- 任务 / 任务条 / 任务控制台 ---------------- */
function jobKey(job) {
  return [job.status ? 'j' : '', job.kind || '', job.book_id || '', job.started || '', job.ended || ''].join('|');
}
function jobBookTitle(job) {
  const id = job && job.book_id;
  if (!id) return '—';
  if (S.bid === id && S.book) {
    const m = S.book.meta || {};
    return m.display_title || m.title || id;
  }
  if (S.jobBooks[id]) return S.jobBooks[id];
  const guard = '!' + id;
  if (!S.jobBooks[guard]) {
    S.jobBooks[guard] = 1;
    fetch('/api/book/' + encodeURIComponent(id)).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
      if (d && d.meta) {
        S.jobBooks[id] = d.meta.display_title || d.meta.title || id;
        if (S.ov && S.ov.job && S.ov.job.book_id === id) { renderJob(S.ov.job); updateJobBar(S.ov.job); }
      }
    }).catch(function () {});
  }
  return '其他书籍 · ' + String(id).slice(0, 6) + '…';
}
function jobTitleLabel(job) {
  return (job.kind_label || job.kind || '任务') + (job.book_id && job.book_id !== S.bid ? '（' + jobBookTitle(job) + '）' : '');
}
function jobStatusInfo(job) {
  const st = job.status;
  const flags = (job.paused && st === 'running' ? ' · 已暂停' : '') + (job.stopping && st === 'running' ? ' · 停止中…' : '');
  let text = ({ running: '运行中', done: '已完成', error: '出错', stopped: '已停止' }[st] || st || '未知') + flags;
  let led = 'off', pulse = false, tag = '';
  if (st === 'running') {
    if (job.stopping) { led = 'warn'; pulse = true; tag = 'nr-tag--warn'; }
    else if (job.paused) { led = 'warn'; pulse = false; tag = 'nr-tag--warn'; }
    else { led = 'warn'; pulse = true; tag = 'nr-tag--warn'; }
  } else if (st === 'done') { led = 'ok'; tag = 'nr-tag--ok'; }
  else if (st === 'error') { led = 'err'; tag = 'nr-tag--err'; }
  else if (st === 'stopped') { led = 'off'; tag = ''; }
  return { text: text, led: led, pulse: pulse, tag: tag };
}
function jobPct(job) {
  if (job.unit_n) return clampNum(Math.round((Number(job.unit_i) || 0) / job.unit_n * 100), 0, 100);
  if (job.status === 'done') return 100;
  return null;
}
function jobPctText(job) {
  const p = jobPct(job);
  return p == null ? (job.phase || '运行中') : (p + '%');
}
function fmtJobTime(started) {
  if (started == null || started === '') return '—';
  const n = Number(started);
  if (!Number.isFinite(n) || n <= 0) return '—';
  const d = new Date(n > 1e12 ? n : n * 1000);
  if (isNaN(d.getTime())) return '—';
  function p2(x) { return String(x).padStart(2, '0'); }
  return p2(d.getHours()) + ':' + p2(d.getMinutes()) + ':' + p2(d.getSeconds());
}
function outputsPlain(arr) {
  return (arr || []).map(function (o) {
    const parts = [String(o.format || '').toUpperCase() + ' 成品 ' + (o.file || '')];
    const meta = [];
    if (o.bytes != null) meta.push(fmtSize(o.bytes));
    if (o.duration_s != null) meta.push(fmtDur(o.duration_s));
    if (o.chapters != null) meta.push(Number(o.chapters) + ' 章');
    return parts[0] + (meta.length ? '（' + meta.join('，') + '）' : '');
  }).join('、');
}
function stageResultPlain(kind, r) {
  if (!r || typeof r !== 'object') return '';
  if (r.skipped) return '已跳过';
  if (kind === 'script') {
    return '程序切段：' + (r.chapters_done != null ? r.chapters_done : 0) + ' 章 / ' + (r.blocks != null ? r.blocks : 0) + ' 块 / ' + fmtNum(r.chars || 0) + ' 字 / 用时 ' + fmtDur(r.seconds || 0) + (r.skipped ? ' · 跳过 ' + r.skipped + ' 章' : '');
  }
  if (kind === 'tts') {
    return '语音合成：' + (r.chapters_done != null ? r.chapters_done : 0) + ' 章 / ' + (r.lines != null ? r.lines : 0) + ' 条 / 音色 ' + (r.voice ? voiceLabelOf(r.voice) : '—') + ' / 用时 ' + fmtDur(r.seconds || 0) + (r.skipped ? ' · 跳过 ' + r.skipped + ' 章' : '');
  }
  if (kind === 'mux') {
    const outs = r.outputs || [];
    let t = '封装：' + outs.length + ' 个成品' + (outs.length ? '：' + outputsPlain(outs) : '');
    if (r.assembled) t += '，补拼章节 ' + r.assembled + ' 章';
    return t;
  }
  return '';
}
function jobResultPlain(job) {
  const r = job.result;
  if (!r || typeof r !== 'object') return '';
  if (job.kind === 'auto') {
    const parts = [];
    if (r.script) parts.push(stageResultPlain('script', r.script));
    if (r.tts) parts.push(stageResultPlain('tts', r.tts));
    if (r.mux) parts.push(stageResultPlain('mux', r.mux));
    else if (r.outputs && r.outputs.length) parts.push('封装：' + outputsPlain(r.outputs));
    return parts.join('；');
  }
  return stageResultPlain(job.kind, r);
}
function jobOutputChips(bid, outs) {
  return (outs || []).map(function (o) {
    const fmt = String(o.format || '').toUpperCase();
    const url = '/api/book/' + encodeURIComponent(bid) + '/output/' + encodeURIComponent(String(o.format || fmt).toLowerCase());
    const meta = [];
    if (o.duration_s != null) meta.push(fmtDur(o.duration_s));
    if (o.chapters != null) meta.push(Number(o.chapters) + ' 章');
    return '<a class="nr-dl" href="' + esc(url) + '" download title="' + esc(o.file || '') + '">' + icon('download', 11) + '<span>' + esc(fmt) + '</span> · ' + esc(fmtSize(o.bytes)) + '</a>' + (meta.length ? '<span class="nr-hint">' + esc(meta.join(' · ')) + '</span>' : '');
  }).join(' ');
}
function jobResultHtml(job) {
  const r = job.result;
  if (!r || typeof r !== 'object') return '';
  if (r.skipped && job.kind !== 'auto') return '<div class="nr-console-result"><div class="nr-console-result__row"><span class="nr-console-result__tag">结果</span><span class="nr-kv__v is-dim">已跳过</span></div></div>';
  const bid = job.book_id || S.bid || '';
  const rows = [];
  function row(tag, val, dim) {
    rows.push('<div class="nr-console-result__row"><span class="nr-console-result__tag">' + esc(tag) + '</span><span' + (dim ? ' class="nr-kv__v is-dim"' : '') + '>' + val + '</span></div>');
  }
  if (job.kind === 'auto') {
    const parts = [];
    if ('script' in r) row('程序切段', r.script ? esc(stageResultPlain('script', r.script)) : '<span class="nr-kv__v is-dim">未执行</span>');
    if ('tts' in r) row('语音合成', r.tts ? esc(stageResultPlain('tts', r.tts)) : '<span class="nr-kv__v is-dim">未执行</span>');
    if ('mux' in r) row('封装', r.mux ? esc(stageResultPlain('mux', r.mux)) : '<span class="nr-kv__v is-dim">未执行</span>');
    const outs = r.outputs || (r.mux && r.mux.outputs) || [];
    if (outs.length) row('下载', jobOutputChips(bid, outs));
    if (r.mux && r.mux.assembled) row('补拼章节', esc(r.mux.assembled + ' 章'));
    if (!rows.length && r.skipped) row('结果', '已跳过', true);
  } else if (job.kind === 'script') {
    row('摘要', esc(stageResultPlain('script', r)), r.skipped);
  } else if (job.kind === 'tts') {
    row('摘要', esc(stageResultPlain('tts', r)), r.skipped);
  } else if (job.kind === 'mux') {
    const outs = r.outputs || [];
    row('摘要', esc(stageResultPlain('mux', r)));
    if (outs.length) row('下载', jobOutputChips(bid, outs));
    if (r.assembled) row('补拼章节', esc(r.assembled + ' 章'));
  } else {
    row('结果', esc(JSON.stringify(r)));
  }
  if (!rows.length) return '';
  return '<div class="nr-console-result">' + rows.join('') + '</div>';
}
function jobParamsHtml(job) {
  const p = job.params;
  if (!p || typeof p !== 'object') return '<div class="nr-console-params">参数摘要：—</div>';
  const rows = [];
  rows.push(['范围', p.chapters == null ? '全部章节' : (Array.isArray(p.chapters) ? p.chapters.length + ' 章' : '—')]);
  rows.push(['格式', p.formats && p.formats.length ? p.formats.map(function (x) { return String(x).toUpperCase(); }).join(' + ') : (p.formats && !p.formats.length ? '未选' : '—')]);
  const fs = p.force_script != null ? !!p.force_script : (job.kind === 'script' && p.force != null ? !!p.force : null);
  const ft = p.force_tts != null ? !!p.force_tts : (job.kind === 'tts' && p.force != null ? !!p.force : null);
  rows.push(['强制重切段', fs == null ? '—' : (fs ? '是' : '否')]);
  rows.push(['强制重合成', ft == null ? '—' : (ft ? '是' : '否')]);
  if (p.tts_model) rows.push(['语音模型', ttsModelShort() || String(p.tts_model)]);
  return '<div class="nr-console-params">参数摘要：' + rows.map(function (r) {
    return '<span class="nr-kv__k">' + esc(r[0]) + '</span> <span class="nr-kv__v">' + esc(r[1]) + '</span>';
  }).join(' · ') + '</div>';
}
function jobStepsHtml(job) {
  const steps = job.steps || [];
  if (!steps.length) return '';
  return '<div class="nr-steps">' + steps.map(function (s) {
    const st = s.state || 'pending';
    let cls = '', mark = '', label = s.label || s.id || '';
    if (st === 'running') { cls = ' is-run'; mark = '<span class="nr-spin"></span>'; }
    else if (st === 'done') { cls = ' is-done'; mark = icon('check', 12); }
    else if (st === 'error') { cls = ' is-fail'; mark = icon('x', 12); }
    else if (st === 'skipped') { cls = ' is-skip'; mark = '<span class="nr-step__dash">–</span>'; label = label + '（已跳过）'; }
    else if (st === 'stopped') { cls = ' is-skip'; mark = '<span class="nr-step__dash">–</span>'; label = label + '（已停止）'; }
    else { mark = '<span class="nr-step__dot"></span>'; }
    const detail = s.detail || '';
    return '<div class="nr-step' + cls + '" title="' + esc(label + (detail ? '：' + detail : '')) + '"><span class="nr-step__mark">' + mark + '</span><span class="nr-step__label">' + esc(label) + '</span>' + (detail ? '<span class="nr-step__detail">' + esc(detail) + '</span>' : '') + '</div>';
  }).join('') + '</div>';
}
function consoleButtonsHtml(job) {
  if (!job || job.status !== 'running') return '';
  const pending = S.batch.jobPending;
  function btn(act, label, ic, cls) {
    const busy = pending === act;
    return '<button class="nr-btn ' + cls + ' nr-btn--sm" data-action="job-' + act + '"' + (pending ? ' disabled' : '') + '>' +
      (busy ? '<span class="nr-spin"></span>' : icon(ic, 12)) + '<span>' + esc(label) + '</span></button>';
  }
  let h = '';
  if (job.stopping) h += btn('stop', '停止中…', 'stop', 'nr-btn--danger') ;
  else if (job.paused) h += btn('resume', '继续', 'play', 'nr-btn--secondary') + btn('stop', '彻底停止', 'stop', 'nr-btn--danger');
  else h += btn('pause', '暂停', 'pause', 'nr-btn--secondary') + btn('stop', '彻底停止', 'stop', 'nr-btn--danger');
  return h;
}
async function jobAction(act) {
  if (S.batch.jobPending) return;
  S.batch.jobPending = act;
  try {
    const r = await api('/api/job/' + act, { method: 'POST' });
    if (r && r.ok === false) toast('操作无效：当前没有运行中的任务', 'warning');
    else if (act === 'stop') toast('已发出停止指令：立即中断当前合成并停止任务', 'info');
    else if (act === 'pause') toast('已暂停：当前这一段完成后停住', 'info');
    else if (act === 'resume') toast('继续运行', 'info');
  } catch (e) {
    toast('操作失败：' + e.message, 'error');
  }
  S.batch.jobPending = null;
  if (S.ov) { renderJob(S.ov.job); updateJobBar(S.ov.job); }
  pollOnce();
}
function renderJob(job) {
  const box = $('jobConsole'); if (!box) return;
  let html;
  const restartBtn = '<button id="btnRestartBackend" class="nr-iconbtn nr-iconbtn--sm" data-action="restart-backend" aria-label="重启后端并刷新网页" data-tip="重启后端并刷新网页">' + icon('rotate-ccw', 13) + '</button>';
  if (!job) {
    if (!S.ov) {
      html = '<div class="nr-panel__head"><span class="nr-panel__title">' + icon('terminal', 13) + '任务控制台</span><span class="nr-spacer"></span>' + restartBtn + '</div><div class="nr-panel__body">' + skeletonHtml(3) + '</div>';
    } else {
      html = '<div class="nr-panel__head"><span class="nr-panel__title">' + icon('terminal', 13) + '任务控制台</span><span class="nr-spacer"></span>' + restartBtn + '</div>' +
        '<div class="nr-panel__body">' + emptyHtml('sliders', '当前没有任务', '在左侧选择范围与参数后开始批量生成，或执行单步任务', '', 'nr-empty--full') + '</div>';
    }
  } else {
    const st = jobStatusInfo(job);
    const pct = jobPct(job);
    const msg = job.message || job.phase || '—';
    const stepTitle = job.phase || '—';
    const kv = [];
    kv.push(['当前步骤', stepTitle]);
    kv.push(['章节', job.chapter_n ? (job.chapter_i + '/' + job.chapter_n + (job.chapter_title ? ' · ' + job.chapter_title : '')) : '—']);
    if (job.unit_n) kv.push([job.unit_name || '当前项', job.unit_i + '/' + job.unit_n]);
    if (job.ch_unit_n) kv.push(['本章进度', (job.ch_unit_i == null ? 0 : job.ch_unit_i) + '/' + job.ch_unit_n]);
    kv.push(['已用', job.elapsed_s != null ? fmtDur(job.elapsed_s) : '—']);
    kv.push(['预计剩余', job.eta_s != null ? fmtDur(job.eta_s) : '—']);
    if (job.speed) kv.push(['速度', job.speed]);
    kv.push(['开始', fmtJobTime(job.started)]);
    const stateLine = job.stopping ? '停止中…' : (job.paused ? '已暂停' : ({ running: '运行中', done: '已完成', error: '出错', stopped: '已停止' }[job.status] || job.status));
    kv.push(['状态', stateLine || '—']);
    html = '<div class="nr-panel__head"><span class="nr-panel__title">' + icon('terminal', 13) + '任务控制台</span><span class="nr-panel__sub"><span class="nr-led nr-led--sm nr-led--' + st.led + (st.pulse ? ' nr-led--pulse' : '') + '"></span> ' + esc(job.kind_label || job.kind || '') + '</span><span class="nr-spacer"></span><button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="view-job-logs">' + icon('terminal', 12) + '查看运行日志</button>' + restartBtn + '</div>' +
      '<div class="nr-panel__body">' +
      '<div class="nr-console-head"><span class="nr-console-title"><span class="nr-led nr-led--' + st.led + (st.pulse ? ' nr-led--pulse' : '') + '"></span>' + esc(job.kind_label || job.kind || '任务') + ' · ' + esc(jobBookTitle(job)) + '</span><span class="nr-tag ' + st.tag + '">' + esc(st.text) + '</span></div>' +
      '<div class="nr-console-msg" aria-live="polite" title="' + esc(msg) + '">' + esc(msg) + '</div>' +
      jobStepsHtml(job) +
      '<div class="nr-console-status"><span class="nr-progress' + (job.status === 'done' ? ' nr-progress--ok' : '') + '" data-pct="' + (pct == null ? 0 : pct) + '" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + (pct == null ? 0 : pct) + '" aria-valuetext="' + esc(pct == null ? (job.phase || '运行中') : pct + '%') + '"><i></i></span><span class="nr-console-status__pct">' + (pct == null ? '—' : pct + '%') + '</span></div>' +
      (job.status === 'running' ? '<div class="nr-console-acts">' + consoleButtonsHtml(job) + '</div>' : '') +
      '<div class="nr-kv">' + kv.map(function (r) { return '<div class="nr-kv__row"><span class="nr-kv__k">' + esc(r[0]) + '</span><span class="nr-kv__v" title="' + esc(String(r[1])) + '">' + esc(String(r[1])) + '</span></div>'; }).join('') + '</div>' +
      (job.error ? '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span class="nr-selectable">' + esc(job.error) + '</span></div>' : '') +
      jobResultHtml(job) +
      jobParamsHtml(job) +
      '</div>';
  }
  const boxState = S.jobConsole;
  if (boxState.sig === html) return;
  if (boxState.pointerDown) { boxState.pending = true; boxState.pendingJob = job; return; }
  boxState.sig = html; boxState.pending = false;
  box.innerHTML = html;
  applyPct(box);
}
let jobBarSig = '';
function updateJobBar(job) {
  const el = $('jobBar'); if (!el) return;
  if (!job) {
    if (S.jobBar.key) { S.jobBar.key = ''; S.jobBar.showUntil = 0; }
    if (!el.hidden) el.hidden = true;
    if (jobBarSig) { el.innerHTML = ''; jobBarSig = ''; el._sig = ''; }
    return;
  }
  const key = jobKey(job);
  const now = Date.now();
  if (S.jobBar.key !== key) {
    S.jobBar.key = key;
    S.jobBar.showUntil = job.status === 'running' ? 0 : now + 8000;
  }
  if (job.status === 'running') S.jobBar.showUntil = 0;
  const visible = S.tab !== 'batch' && (job.status === 'running' || (S.jobBar.showUntil && now <= S.jobBar.showUntil));
  if (!visible) { if (!el.hidden) el.hidden = true; return; }
  const st = jobStatusInfo(job);
  const pct = jobPct(job);
  let detail = '';
  if (job.status === 'running') {
    const parts = [];
    if (job.chapter_n) parts.push('章节 ' + job.chapter_i + '/' + job.chapter_n);
    if (job.unit_n) parts.push((job.unit_name || '进度') + ' ' + job.unit_i + '/' + job.unit_n);
    if (!parts.length) parts.push(job.phase || job.message || '');
    detail = parts.join(' · ');
  } else if (job.status === 'done') detail = jobResultPlain(job) || job.message || '';
  else if (job.status === 'error') detail = job.error || job.message || '任务失败';
  else detail = job.message || '已停止';
  const pending = S.batch.jobPending;
  let acts = '';
  if (job.status === 'running') {
    if (job.stopping) {
      acts += '<button class="nr-iconbtn nr-iconbtn--sm is-danger" data-action="job-stop" aria-label="停止中…" data-tip="停止中…" disabled><span class="nr-spin"></span></button>';
    } else {
      const pAct = job.paused ? 'resume' : 'pause';
      const pTip = job.paused ? '继续' : '暂停（当前这一段完成后停住）';
      acts += '<button class="nr-iconbtn nr-iconbtn--sm" data-action="job-' + pAct + '" aria-label="' + (job.paused ? '继续' : '暂停') + '" data-tip="' + pTip + '"' + (pending ? ' disabled' : '') + '>' + (pending === pAct ? '<span class="nr-spin"></span>' : icon(job.paused ? 'play' : 'pause', 13)) + '</button>';
      acts += '<button class="nr-iconbtn nr-iconbtn--sm is-danger" data-action="job-stop" aria-label="彻底停止" data-tip="彻底停止任务并中断当前合成"' + (pending ? ' disabled' : '') + '>' + (pending === 'stop' ? '<span class="nr-spin"></span>' : icon('stop', 12)) + '</button>';
    }
  }
  acts += '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="goto-batch" title="查看任务控制台">详情</button>';
  acts += '<button id="btnRestartBackend" class="nr-iconbtn nr-iconbtn--sm" data-action="restart-backend" aria-label="重启后端并刷新网页" data-tip="重启后端并刷新网页">' + icon('rotate-ccw', 13) + '</button>';
  const html = '<span class="nr-led nr-led--' + st.led + (st.pulse ? ' nr-led--pulse' : '') + '"></span>' +
    '<span class="nr-jobbar__text"><b>' + esc(jobTitleLabel(job)) + '</b>' + (detail ? ' · ' + esc(detail) : '') + '</span>' +
    '<span class="nr-jobbar__pct" aria-live="polite">' + (pct == null ? '—' : pct + '%') + '</span>' +
    '<span class="nr-progress' + (job.status === 'done' ? ' nr-progress--ok' : '') + '" data-pct="' + (pct == null ? 0 : pct) + '"><i></i></span>' +
    '<span class="nr-jobbar__acts">' + acts + '</span>';
  if (jobBarSig === html && !el.hidden) return;
  if (S.jobConsole.pointerDown) { S.jobConsole.pending = true; S.jobConsole.pendingJob = job; return; }
  jobBarSig = html;
  el.innerHTML = html;
  el.hidden = false;
  el.dataset.state = job.status;
  el.setAttribute('aria-live', 'polite');
  applyPct(el);
}
function applyJobState(job) {
  updateBatchValidation();
  updatePlayInfo();
  updateTabLogLed(job);
}
function updateTabLogLed(job) {
  const led = $('tabLogLed'); if (!led) return;
  if (job && job.status === 'running') setLed(led, 'ok', true);
  else if (job && job.status === 'error') setLed(led, 'err', false);
  else setLed(led, 'off', false);
}

/* ---------------- 批量制作 ---------------- */
function batchScopeStats() {
  // 统计口径与提交口径共用 selSnapshot()：同一本书、同一份勾选
  const snap = selSnapshot();
  const total = snap.total;
  const selCount = snap.chapters.length;
  const allSel = snap.all;
  const sig = snap.bid + '#' + S.selVer + '#' + (allSel ? 'all' : selCount);
  if (!S.lazy.stats || S.lazy.statsSig !== sig) {
    ensureScopeStats(sig, snap);
    return { pending: true, chars: 0, scriptHave: 0, scriptTodo: 0, synthHave: 0, synthTodo: 0, estS: 0, estT: 0, estKnown: false };
  }
  const r = S.lazy.stats;
  return {
    pending: false, chars: Number(r.chars || 0),
    scriptHave: Number(r.script_have || 0), scriptTodo: Number(r.script_todo || 0),
    synthHave: Number(r.synth_have || 0), synthTodo: Number(r.synth_todo || 0),
    estS: Number(r.est_s || 0), estT: Number(r.est_t || 0), estKnown: !!r.est_known
  };
}
function ensureScopeStats(sig, snap) {
  if (!S.bid || !S.book || S.lazy.statsPending === sig) return;
  const bid = snap.bid;
  S.lazy.statsPending = sig;
  const body = snap.all ? { chapters: null } : { chapters: snap.chapters.slice() };
  api('/api/book/' + encodeURIComponent(bid) + '/scope_stats', { method: 'POST', body: body })
    .then(function (r) {
      if (S.bid !== bid || S.lazy.statsPending !== sig) return;
      S.lazy.stats = r; S.lazy.statsSig = sig; S.lazy.statsPending = '';
      if (S.tab === 'batch') renderBatchParams();
    })
    .catch(function () { if (S.bid === bid && S.lazy.statsPending === sig) S.lazy.statsPending = ''; });
}
function batchSeedHtml() {
  const info = S.seedInfo && S.seedInfo._bid === S.bid ? S.seedInfo : null;
  if (info) {
    return '<span class="nr-seedbox__val">' + esc(info.seed) + ' <span class="nr-tag ' + (info.custom ? 'nr-tag--seed' : '') + '">' + (info.custom ? '自选' : '默认') + '</span></span>' +
      '<span class="nr-hint" id="batchSeedMeta">默认 ' + esc(info.default_seed) + ' · 引擎 ' + esc(info.engine || '—') + '</span>';
  }
  if (S.seedInfoLoading) return '<span class="nr-seedbox__val is-dim">读取中…</span><span class="nr-hint" id="batchSeedMeta">正在读取本书种子…</span>';
  if (S.seedInfoError) return '<span class="nr-seedbox__val is-err">读取失败</span><span class="nr-hint" id="batchSeedMeta">' + esc(S.seedInfoError) + ' · 点「重试」</span>';
  return '<span class="nr-seedbox__val is-dim">—</span><span class="nr-hint" id="batchSeedMeta">种子信息未加载</span>';
}
function updateBatchSeedUI() {
  const val = $('batchSeedVal'), row = $('batchSeedRow');
  if (val && S.bid) val.innerHTML = batchSeedHtml();
  if (row) row.classList.toggle('is-err', !!S.seedInfoError && !(S.seedInfo && S.seedInfo._bid === S.bid));
}
function updateBatchValidation() {
  const running = !!(S.ov && S.ov.job && S.ov.job.status === 'running');
  const submitting = S.batch.submitting;
  const emptyFmt = !(S.batch.formats || []).length;
  const warn = $('batchFormatWarn'); if (warn) warn.hidden = !emptyFmt;
  ['btnAuto', 'btnScript', 'btnTts', 'btnMux'].forEach(function (id) {
    const el = $(id); if (!el) return;
    const dis = running || emptyFmt || !!submitting;
    el.disabled = dis;
    el.title = running ? '有任务正在运行' : (emptyFmt ? '请先选择输出格式' : (submitting ? '正在提交…' : ''));
    if (submitting) {
      const b = el.classList.contains('nr-batch__primary') && id === 'btnAuto';
    }
  });
  const banner = $('batchRunningBanner');
  if (banner) {
    banner.hidden = !running;
    if (running && S.ov.job) banner.innerHTML = icon('alert-triangle', 13) + '<span>有任务正在运行（' + esc(S.ov.job.kind_label || S.ov.job.kind || '任务') + '）；结束后可再次发起，或到右侧控制台暂停 / 停止。</span>';
  }
  const empty = $('batchEmptyWarn'); if (empty) { const e = $('batchRangeVal'); if (e) e.classList.toggle('is-warn', e.dataset.empty === '1'); }
  // 提交中按钮文案
  ['auto', 'script', 'tts', 'mux'].forEach(function (kind) {
    const btn = $({ auto: 'btnAuto', script: 'btnScript', tts: 'btnTts', mux: 'btnMux' }[kind]);
    if (!btn) return;
    const lab = btn.querySelector('.nr-btn__label'); if (!lab) return;
    if (submitting === kind) lab.textContent = '提交中…';
    else lab.textContent = btn.dataset.label || lab.textContent;
  });
}
function renderBatchParams() {
  const el = $('batchParams'); if (!el) return;
  const d = S.book;
  const ov = S.ov || {};
  const eng = ov.tts_engine || 'qwen3';
  // 音色选项随引擎切换：sovits = 样本目录动态扫描；chattts = speaker 目录；qwen3 = 预置音色
  const _voiceSeen = {};
  const _voiceSrc = eng === 'sovits' ? (ov.voices || []).concat(ov.clone_voices || []) : (ov.voices || []);
  const voiceOpts = _voiceSrc.filter(function (v) {
    if (!v || !v.id || _voiceSeen[v.id]) return false;
    _voiceSeen[v.id] = 1;
    return true;
  });
  if (!d) {
    el.innerHTML = '<div class="nr-panel__head"><span class="nr-panel__title">' + icon('zap', 13) + '制作参数</span></div><div class="nr-panel__body">' + emptyHtml('sliders', '还没有打开书目', '先从书库选择一本小说。') + '</div>';
    return;
  }
  const snap = selSnapshot();
  const total = snap.total, selCount = snap.chapters.length;
  const bookTitle = snap.title;
  const st = batchScopeStats();
  let rangeHtml = '';
  if (!total) rangeHtml = '<span class="nr-kv__v is-warn" id="batchRangeVal">没有章节</span>';
  else if (!selCount) rangeHtml = '<span class="nr-kv__v is-warn" id="batchRangeVal" data-empty="1">未勾选</span>';
  else if (snap.all) rangeHtml = '<span class="nr-kv__v" id="batchRangeVal">整本全部 ' + total + ' 章</span>';
  else {
    const selected = snap.chapters.map(function (idx) { return chapterByIndex(idx); }).filter(Boolean);
    const names = selected.map(function (c) { return '第' + c.index + '章《' + c.title + '》'; });
    const shown = names.slice(0, 3).join('、') + (names.length > 3 ? ' 等' + names.length + '章' : '');
    rangeHtml = '<span class="nr-kv__v is-ok nr-batch-rangeval" id="batchRangeVal" title="' + esc(names.join('\n')) + '">已选 ' + selCount + '/' + total + ' 章' + (shown ? '：' + esc(shown) : '') + '</span>';
  }
  const otherStores = selStoreEntries().filter(function (e) { return !e.current; });
  const otherHint = otherStores.length
    ? '<div class="nr-hint" id="batchOtherHint">其它书另有 ' + otherStores.length + ' 份勾选记录，不参与本次批量；点「查看 / 调整」可核对或清除。</div>'
    : '';
  const residualHint = snap.residual
    ? '<div class="nr-inlinewarn" role="alert">' + icon('alert-triangle', 13) + '<span>已忽略 ' + snap.residual + ' 个不属于本书的旧章号，不会提交。</span></div>'
    : '';
  const charsTxt = selCount ? (st.pending ? '统计中…' : fmtChars(st.chars)) : '0 字';
  const doneSuffix = st.pending ? '正在统计所选章节…' : ('已标 ' + st.scriptHave + ' 章 · 已合成 ' + st.synthHave + ' 章');
  let estTxt, estCls = '';
  if (st.pending) { estTxt = '统计中…'; }
  else if (selCount && !st.scriptTodo && !st.synthTodo) { estTxt = '无需处理'; estCls = 'is-ok'; }
  else if (!st.estKnown) { estTxt = '—'; }
  else estTxt = '标注 ~' + fmtDur(st.estS) + ' · 语音 ~' + fmtDur(st.estT);
  const fmts = S.batch.formats || [];
  const ffOk = S.ov ? S.ov.ffmpeg_ok : undefined;
  const ffHtml = ffOk === false
    ? '<span class="nr-kv__v is-err"><span class="nr-led nr-led--err nr-led--sm"></span> ffmpeg 未找到</span>'
    : (ffOk === true ? '<span class="nr-kv__v is-ok"><span class="nr-led nr-led--ok nr-led--sm"></span> ffmpeg 可用</span>' : '<span class="nr-kv__v is-dim"><span class="nr-led nr-led--off nr-led--sm"></span> 未知</span>');
  const ffTitle = ffOk === true ? (S.ov.ffmpeg || '') : (ffOk === false ? '未检测到 ffmpeg，封装功能不可用' : '');
  const seedInfo = S.seedInfo && S.seedInfo._bid === S.bid ? S.seedInfo : null;
  const fp = (S.ov && S.ov.tts_fixed_params) || { temperature: 0.92, top_p: 0.98, top_k: 50, repetition_penalty: 1.05, max_seconds: 60 };
  const html = '<div class="nr-panel__head"><span class="nr-panel__title">' + icon('zap', 13) + '制作参数</span><span class="nr-spacer"></span><span class="nr-hint">仅对当前书《' + esc(bookTitle) + '》的勾选章节生效</span></div>' +
    '<div class="nr-panel__body">' +
      '<div id="batchRunningBanner" class="nr-inlinewarn" role="status" hidden></div>' +
      '<div class="nr-section">' +
        '<div class="nr-section__title">处理范围</div>' +
        '<div class="nr-kv">' +
          '<div class="nr-kv__row"><span class="nr-kv__k">本书</span><span class="nr-kv__v" id="batchBookVal" title="' + esc(snap.bid || '') + '">' + esc(bookTitle) + '</span></div>' +
          '<div class="nr-kv__row"><span class="nr-kv__k">范围</span>' + rangeHtml + '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="open-scope-modal" id="btnScopeDetail" title="查看本书全部已选章节并逐章调整，同时核对其它书的勾选记录">查看 / 调整</button></div>' +
          otherHint + residualHint +
          '<div class="nr-kv__row"><span class="nr-kv__k">字数</span><span class="nr-kv__v">约 ' + esc(charsTxt) + ' <span class="nr-hint">' + esc(doneSuffix) + '</span></span></div>' +
          '<div class="nr-kv__row"><span class="nr-kv__k">预计</span><span class="nr-kv__v ' + estCls + '" title="按剩余字数 ÷ 11 估算，仅作参考">' + esc(estTxt) + '</span></div>' +
        '</div>' +
        (selCount ? '' : '<div id="batchEmptyWarn" class="nr-inlinewarn" role="alert">' + icon('alert-triangle', 13) + '<span>尚未勾选任何章节；请到“章节管理”勾选，或用全选处理整本。</span></div><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="goto-chapters">去勾选</button>') +
        (selCount ? (function () {
          const totalSel = Math.max(1, selCount);
          const segS = st.scriptTodo / totalSel * 100, segT = st.synthTodo / totalSel * 100, segD = st.synthHave / totalSel * 100;
          return '<div class="nr-edge" title="所选章节构成：未切段 / 待合成 / 已完成">' +
            '<span class="nr-edge__seg nr-edge__seg--script" data-flex="' + segS.toFixed(1) + '"></span>' +
            '<span class="nr-edge__seg nr-edge__seg--synth" data-flex="' + segT.toFixed(1) + '"></span>' +
            '<span class="nr-edge__seg nr-edge__seg--rest" data-flex="' + Math.max(0, segD - 0).toFixed(1) + '"></span></div>' +
            '<div class="nr-edge__legend"><span><span class="nr-led nr-led--sm nr-led--warn"></span>未切段 ' + st.scriptTodo + '</span><span><span class="nr-led nr-led--sm nr-led--done"></span>待合成 ' + st.synthTodo + '</span><span><span class="nr-led nr-led--sm nr-led--ok"></span>已完成 ' + st.synthHave + '</span></div>';
        })() : '') +
      '</div>' +
      '<div class="nr-section">' +
        '<div class="nr-section__title">输出格式</div>' +
        '<div class="nr-formatrow" title="只封装已合成且待拼接的章节">' +
          '<label class="nr-check"><input type="checkbox" id="fmtM4b" data-change="fmt" data-fmt="m4b"' + (fmts.indexOf('m4b') >= 0 ? ' checked' : '') + '><span>M4B <span class="nr-hint">单文件 + 章节标记</span></span></label>' +
          '<label class="nr-check"><input type="checkbox" id="fmtMp3" data-change="fmt" data-fmt="mp3"' + (fmts.indexOf('mp3') >= 0 ? ' checked' : '') + '><span>MP3 <span class="nr-hint">单声道 64k</span></span></label>' +
        '</div>' +
        '<div id="batchFormatWarn" class="nr-inlinewarn" role="alert"' + (fmts.length ? ' hidden' : '') + '>' + icon('alert-triangle', 13) + '<span>请至少选择一种输出格式</span></div>' +
      '</div>' +
      '<div class="nr-section">' +
        '<div class="nr-section__title">强制重做</div>' +
        '<label class="nr-switchrow' + (S.batch.forceScript ? ' is-on' : '') + '" for="forceScript"><input type="checkbox" id="forceScript" class="nr-switch" data-change="force" data-force="script"' + (S.batch.forceScript ? ' checked' : '') + '><span class="nr-switchrow__text"><span class="nr-switchrow__title">强制重切段</span><span class="nr-switchrow__desc">忽略已有切段稿，所选章节全部重新切段（仅「批量生成 / 仅程序切段」生效）</span></span></label>' +
        '<label class="nr-switchrow' + (S.batch.forceTts ? ' is-on' : '') + '" for="forceTts"><input type="checkbox" id="forceTts" class="nr-switch" data-change="force" data-force="tts"' + (S.batch.forceTts ? ' checked' : '') + '><span class="nr-switchrow__text"><span class="nr-switchrow__title">强制重合成</span><span class="nr-switchrow__desc">忽略已有逐条音频，所选章节全部重新合成（仅「批量生成 / 仅合成语音」生效）</span></span></label>' +
      '</div>' +
      '<div class="nr-section">' +
        '<div class="nr-section__title">朗读设置</div>' +
        '<div class="nr-readcard">' +
          '<div class="nr-readcard__title">TTS 引擎</div>' +
          '<select id="ttsEngineSel" class="nr-select" aria-label="TTS 引擎">' +
            (ov.tts_engine_choices || [{ id: 'qwen3', label: 'Qwen3-TTS 1.7B 预置音色' }, { id: 'sovits', label: 'GPT-SoVITS 样本克隆' }]).map(function (c) {
              return '<option value="' + esc(c.id) + '"' + (c.id === eng ? ' selected' : '') + '>' + esc(c.label) + '</option>';
            }).join('') +
          '</select>' +
          '<div class="nr-readcard__hint">' + (eng === 'sovits'
            ? '程序切段：纯程序确定性切段（不调用模型；仅清洗明确推广/页眉页脚/乱码行，保留正文原词），按完整句与自然停顿切段，单段不超过 ' + esc(String((ov.clone_config && ov.clone_config.gpt_seg_max) || 160)) + ' 字（完整句短段可独立），逐段交样本克隆合成；参考音频 ' + esc((ov.clone_config && ov.clone_config.ref_audio) || String(d.voice || '').replace('CloneSample:', '') || '随音色选择（样本目录）') + '，权重 ' + esc((ov.clone_config && ov.clone_config.sovits_model) || '') + '。'
            : (eng === 'chattts'
              ? 'ChatTTS 多音色（PyTorch，本地离线）：按程序切段后的整条文本合成，单条上限 ' + esc(String((ov.chattts_config && ov.chattts_config.max_chars) || 160)) + ' 字；默认跳过 refine（不改写原文），音色来自 speaker 目录的说话人向量，种子固定。'
              : 'Qwen3-TTS 1.7B 预置音色，固定声纹，不是声音克隆。')) + '</div>' +
        '</div>' +
        '<div class="nr-readcard nr-mt8">' +
          '<div class="nr-readcard__title">音色 <span class="nr-tag">全书统一</span></div>' +
          '<select id="ttsVoiceSel" class="nr-select" aria-label="朗读音色">' +
            voiceOpts.map(function (v) {
              return '<option value="' + esc(v.id) + '"' + (v.id === d.voice ? ' selected' : '') + '>' + esc(v.label || v.id) + '</option>';
            }).join('') +
          '</select>' +
          '<div class="nr-readcard__hint">' + (eng === 'sovits' ? '按参考样本克隆说话人音色；换音色会作废已合成章节标记。' : (eng === 'chattts' ? 'ChatTTS 预训练多音色（不是样本克隆，也不能用白洁样本克隆）；换音色会作废已合成章节标记。' : '预置音色，与 15 秒样板说话人本色不同，不是声音克隆。')) + '</div>' +
        '</div>' +
        '<div class="nr-readcard nr-mt8">' +
          '<div class="nr-readcard__title">TTS 模型</div>' +
          '<div class="nr-readcard__value nr-readcard__value--mono">' + esc(ttsModelFile() || '未检测到模型') + '</div>' +
          '<div class="nr-readcard__hint">' + esc(ttsModelLabel()) + ' · 引擎 ' + esc((seedInfo && seedInfo.engine) || ov.tts_engine || '') + '</div>' +
        '</div>' +
        '<div class="nr-readcard nr-mt8">' +
          '<div class="nr-readcard__title">固定种子</div>' +
          '<div class="nr-seedbox__row" id="batchSeedRow"><div id="batchSeedVal" class="nr-seedbox__body">' + batchSeedHtml() + '</div></div>' +
          '<div class="nr-seedbox__actions"><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="open-seed">' + icon('headphones', 12) + '试听 / 更换种子</button><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="open-qseed" title="' + (eng === 'sovits' ? 'GPT-SoVITS 专用批量找种子：独立采样参数、参考白洁样本与准确参考文本固定、测试文本自行填写、批量换 seed 试听' : (eng === 'chattts' ? 'ChatTTS 专用找种子：可从 24 个预置音色中选择试听音色，采样参数固定，只换 text_seed 批量试听（不使用白洁样板、不做相似度评分）' : '固定样板音频、样板文本和当前小说测试文本，只变化种子批量试听并按相似度排序')) + '">' + icon('zap', 12) + (eng === 'sovits' ? 'GPT 批量找种子' : (eng === 'chattts' ? 'ChatTTS 找种子' : '快速找种子')) + '</button></div>' +
          '<div class="nr-readcard__hint">自选后全书统一按该种子合成，已合成章节会作废；同一条重试只改文本，不换 seed。</div>' +
        '</div>' +
        '<div class="nr-readcard nr-mt8">' +
          '<div class="nr-readcard__title">手动生成固定参数</div>' +
          '<div class="nr-paramchips">' +
            '<span class="nr-paramchip">voice <b>' + esc(String(d.voice || (eng === 'sovits' ? ((ov.clone_voices || [])[0] || {}).id || '' : config_voice_default()))) + '</b></span>' +
            (eng === 'sovits' && ov.clone_config ? (
              '<span class="nr-paramchip">ref_audio <b>样本</b></span>' +
              '<span class="nr-paramchip">sample_steps <b>' + esc(String(ov.clone_config.sample_steps)) + '</b></span>' +
              '<span class="nr-paramchip">cfg_rate <b>' + esc(String(ov.clone_config.cfg_rate)) + '</b></span>' +
              '<span class="nr-paramchip">temperature <b>' + esc(String(ov.clone_config.temperature)) + '</b></span>' +
              '<span class="nr-paramchip">top_p <b>' + esc(String(ov.clone_config.top_p)) + '</b></span>' +
              '<span class="nr-paramchip">top_k <b>' + esc(String(ov.clone_config.top_k)) + '</b></span>' +
              '<span class="nr-paramchip">text_language <b>' + esc(String(ov.clone_config.text_language)) + '</b></span>' +
              '<span class="nr-paramchip">prompt_text <b>' + (String(ov.clone_config.ref_text || '').trim() ? ('已填 ' + String(ov.clone_config.ref_text).trim().length + ' 字') : '空（ref_free）') + '</b></span>'
            ) : (eng === 'chattts' && ov.chattts_config ? (
              '<span class="nr-paramchip">temperature <b>' + esc(String(ov.chattts_config.temperature)) + '</b></span>' +
              '<span class="nr-paramchip">top_p <b>' + esc(String(ov.chattts_config.top_p)) + '</b></span>' +
              '<span class="nr-paramchip">top_k <b>' + esc(String(ov.chattts_config.top_k)) + '</b></span>' +
              '<span class="nr-paramchip">speed <b>' + esc(String(ov.chattts_config.speed)) + '</b></span>' +
              '<span class="nr-paramchip">skip_refine <b>' + (ov.chattts_config.skip_refine ? '是（不改写原文）' : '否') + '</b></span>' +
              '<span class="nr-paramchip">max_chars <b>' + esc(String(ov.chattts_config.max_chars)) + '</b></span>'
            ) : (
              '<span class="nr-paramchip">temperature <b>' + esc(String(fp.temperature)) + '</b></span>' +
              '<span class="nr-paramchip">top_p <b>' + esc(String(fp.top_p)) + '</b></span>' +
              '<span class="nr-paramchip">top_k <b>' + esc(String(fp.top_k)) + '</b></span>' +
              '<span class="nr-paramchip">repetition_penalty <b>' + esc(String(fp.repetition_penalty)) + '</b></span>' +
              '<span class="nr-paramchip">max_seconds <b>' + esc(String(fp.max_seconds)) + '</b></span>' +
              '<span class="nr-paramchip">code_predictor <b>默认</b></span>' +
              '<span class="nr-paramchip">ref_audio/speed <b>不传</b></span>'
            ))) +
          '</div>' +
          '<div class="nr-readcard__hint">种子试听与手动测试按此固定；长章仍按文本时长上限兜底。音高守卫只检测告警，不重合成、不自动换 seed。</div>' +
        '</div>' +
      '</div>' +
      '<div class="nr-section">' +
        '<div class="nr-section__title">播放与封装环境</div>' +
        '<div class="nr-seedfoot">' +
          '<span>预生成后</span>' +
          '<div class="nr-stepper"><button id="batchPrefetchDec" data-action="prefetch-dec" aria-label="减少预生成条数">−</button><input id="batchPrefetch" type="number" min="1" max="99999" step="1" value="' + P.ahead + '" aria-label="预生成条数" data-change="prefetch-input"><button id="batchPrefetchInc" data-action="prefetch-inc" aria-label="增加预生成条数">+</button></div>' +
          '<span>条</span><span id="batchPrefetchHint" class="nr-hint">前 ' + Math.min(HOT_KEEP, P.ahead) + ' 条提前放内存，其余只提前生成落盘</span>' +
        '</div>' +
        '<div class="nr-kv nr-mt6"><div class="nr-kv__row" title="' + esc(ffTitle) + '"><span class="nr-kv__k">封装环境</span>' + ffHtml + '</div></div>' +
      '</div>' +
      '<div class="nr-section">' +
        '<div class="nr-section__title">任务</div>' +
        '<div class="nr-batch-actions">' +
          '<button id="btnAuto" class="nr-btn nr-btn--primary nr-btn--lg nr-batch__primary" data-action="batch-action" data-kind="auto" data-label="批量生成有声书">' + (S.batch.submitting === 'auto' ? '<span class="nr-spin"></span>' : icon('zap', 14)) + '<span class="nr-btn__label">' + (S.batch.submitting === 'auto' ? '提交中…' : '批量生成有声书') + '</span></button>' +
          '<div class="nr-hint">程序切段 → 语音合成 → 封装成品</div>' +
          '<div class="nr-batch__subacts">' +
            '<button id="btnScript" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="batch-action" data-kind="script" data-label="仅程序切段">' + (S.batch.submitting === 'script' ? '<span class="nr-spin"></span>' : icon('edit', 13)) + '<span class="nr-btn__label">' + (S.batch.submitting === 'script' ? '提交中…' : '仅程序切段') + '</span></button>' +
            '<button id="btnTts" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="batch-action" data-kind="tts" data-label="仅合成语音">' + (S.batch.submitting === 'tts' ? '<span class="nr-spin"></span>' : icon('waveform', 13)) + '<span class="nr-btn__label">' + (S.batch.submitting === 'tts' ? '提交中…' : '仅合成语音') + '</span></button>' +
            '<button id="btnMux" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="batch-action" data-kind="mux" data-label="仅封装成品">' + (S.batch.submitting === 'mux' ? '<span class="nr-spin"></span>' : icon('package', 13)) + '<span class="nr-btn__label">' + (S.batch.submitting === 'mux' ? '提交中…' : '仅封装成品') + '</span></button>' +
          '</div>' +
        '</div>' +
        (S.batch.error ? '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>' + esc(S.batch.error) + '</span></div>' : '') +
      '</div>' +
    '</div>';
  el.innerHTML = html;
  applyPct(el);
  applyFlex(el);
  syncPrefetchUI();
  updateBatchValidation();
  updateBatchSeedUI();
}
function applyFlex(root) {
  if (!root) return;
  root.querySelectorAll('[data-flex]').forEach(function (el) {
    const v = Number(el.dataset.flex);
    el.style.flex = (Number.isFinite(v) && v > 0 ? v : 0) + ' 0 0';
  });
}
async function startJob(kind, body) {
  if (!S.bid) return false;
  stopPlay(false);
  try {
    const r = await api('/api/book/' + encodeURIComponent(S.bid) + '/' + kind, { method: 'POST', body: body || {} });
    if (r && r.ok === false) throw new Error(r.message || '启动失败');
    pollOnce();
    return true;
  } catch (e) {
    toast('启动失败：' + e.message, 'error');
    return false;
  }
}
function batchRangeLabel() {
  const snap = selSnapshot();
  if (!snap.total) return '0 章';
  if (snap.all) return '整本全部 ' + snap.total + ' 章';
  return '已选 ' + snap.chapters.length + ' 章';
}
async function batchAction(kind) {
  if (!S.bid || !S.book) return;
  ensureSelForCurrentBook();
  if (S.batch.submitting) return;
  if (S.ov && S.ov.job && S.ov.job.status === 'running') { toast('有任务正在运行，等它结束或先停止再发起', 'warning'); return; }
  const fmts = S.batch.formats || [];
  if (kind !== 'script' && kind !== 'tts' && !fmts.length) { toast('请至少选择一种输出格式', 'warning'); const w = $('batchFormatWarn'); if (w) w.scrollIntoView({ block: 'nearest' }); return; }
  // 提交范围只取当前书的快照：bid + 当前书内的勾选章节（换过书就是新书自己的勾选）
  const snap = selSnapshot();
  const sel = snap.chapters;
  if (!sel.length) {
    toast('请先在章节列表里勾选要处理的章节', 'warning');
    const e = $('batchEmptyWarn'); if (e) e.scrollIntoView({ block: 'nearest' });
    return;
  }
  if ((kind === 'auto' || kind === 'mux') && S.ov && S.ov.ffmpeg_ok === false) { toast('未检测到 ffmpeg，无法封装', 'warning'); return; }
  const rangeTxt = batchRangeLabel() + '（《' + snap.title + '》）';
  const formatsTxt = fmts.map(function (x) { return String(x).toUpperCase(); }).join(' + ');
  const forceScript = !!S.batch.forceScript, forceTts = !!S.batch.forceTts;
  let title = '', bodyTxt = '', okText = '', danger = true;
  if (kind === 'auto') {
    if (forceScript && forceTts) {
      title = '强制重切段 ' + rangeTxt + '？';
      bodyTxt = '将忽略所选章节已有切段稿并全部重新切段；检查点失效，关联语音需要重新合成。同时强制重新合成所选章节，已有逐条音频将作废。';
      okText = '强制重切段并生成';
    } else if (forceScript) {
      title = '强制重切段 ' + rangeTxt + '？';
      bodyTxt = '将忽略所选章节已有切段稿并全部重新切段；检查点失效，关联语音需要重新合成。';
      okText = '强制重切段并生成';
    } else if (forceTts) {
      title = '强制重合成 ' + rangeTxt + '？';
      bodyTxt = '将忽略所选章节已有逐条音频并全部重新合成；已有音频会被覆盖。';
      okText = '强制重合成并生成';
    }
  } else if (kind === 'script' && forceScript) {
    title = '强制重新切段 ' + rangeTxt + '？';
    bodyTxt = '所选章节已有切段稿将被覆盖，重新切段后的章节需要重新合成语音。';
    okText = '强制重新切段';
  } else if (kind === 'tts' && forceTts) {
    title = '强制重新合成 ' + rangeTxt + '？';
    bodyTxt = '所选章节已有逐条音频将全部作废并重新生成。';
    okText = '强制重新合成';
  }
  if (title) {
    const ok = await confirmDlg({ title: title, body: bodyTxt, okText: okText, danger: danger });
    if (!ok) return;
  }
  // 确认框关闭后重新取当前书快照：书已切换则放弃提交，保证提交范围与界面此刻显示一致
  const submitSnap = selSnapshot();
  if (submitSnap.bid !== snap.bid) return;
  const selNow = submitSnap.chapters;
  if (!selNow.length) { toast('当前书未勾选任何章节', 'warning'); return; }
  const chaptersPayload = (submitSnap.all || selNow.length === submitSnap.total) ? null : selNow.slice();
  S.batch.error = '';
  S.batch.submitting = kind;
  renderBatchParams();
  let payload;
  if (kind === 'auto') payload = { formats: fmts, chapters: chaptersPayload, force_script: forceScript, force_tts: forceTts };
  else if (kind === 'script') payload = { chapters: chaptersPayload, force: forceScript };
  else if (kind === 'tts') payload = { chapters: chaptersPayload, force: forceTts };
  else payload = { formats: fmts, chapters: chaptersPayload };
  stopPlay(false);
  const label = { auto: '批量生成有声书', script: '仅程序切段', tts: '仅合成语音', mux: '仅封装成品' }[kind];
  try {
    const r = await api('/api/book/' + encodeURIComponent(submitSnap.bid) + '/' + kind, { method: 'POST', body: payload });
    if (r && r.ok === false) throw new Error(r.message || '启动失败');
    S.batch.submitting = null;
    toast('已启动：' + label + '（《' + submitSnap.title + '》' + (chaptersPayload === null ? '整本全部 ' + submitSnap.total + ' 章' : '已选 ' + selNow.length + ' 章') + '）', 'success');
    pollOnce();
  } catch (e) {
    S.batch.submitting = null;
    S.batch.error = '启动失败：' + e.message;
    toast('启动失败：' + e.message, 'error');
  }
  if (S.tab === 'batch') renderBatchParams();
  else renderBatchParams();
}

/* ---------------- 批量范围明细弹窗（核对/调整本书全部已选章节 + 其它书记录） ---------------- */
function knownBookTitle(bid) {
  if (!bid) return '—';
  if (bid === S.bid && S.book) {
    const m = S.book.meta || {};
    return m.display_title || m.title || bid;
  }
  const pools = [(S.lib && S.lib.items) || [], (S.synth && S.synth.items) || []];
  for (let i = 0; i < pools.length; i++) {
    const arr = pools[i];
    for (let j = 0; j < arr.length; j++) {
      const it = arr[j];
      if (it && it.id === bid) return it.display_title || it.title || it.name || bid;
    }
  }
  return bid;
}
// 读取本地存储里所有书的勾选记录（nr_lite_sel_<bid>），只用来展示/清理，不参与当前书提交
function selStoreEntries() {
  const out = [];
  try {
    const prefix = 'nr_lite_sel_';
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (!k || k.indexOf(prefix) !== 0) continue;
      const bid = k.slice(prefix.length);
      let arr = [];
      try {
        const raw = localStorage.getItem(k);
        const v = raw == null ? null : JSON.parse(raw);
        arr = Array.isArray(v) ? v.map(Number).filter(Number.isFinite) : [];
      } catch (e) { arr = []; }
      out.push({ bid: bid, chapters: arr, current: bid === S.bid });
    }
  } catch (e) {}
  out.sort(function (a, b) { return (b.current ? 1 : 0) - (a.current ? 1 : 0) || String(a.bid).localeCompare(String(b.bid)); });
  return out;
}
const SCOPE_LIST_CAP = 400;
function scopeModalListModel() {
  ensureSelForCurrentBook();
  const snap = selSnapshot();
  const q = String((S.scopeModal && S.scopeModal.q) || '').trim().toLowerCase();
  let list = snap.chapters;
  if (q) {
    list = list.filter(function (idx) {
      const c = chapterByIndex(idx);
      return String(idx).indexOf(q) >= 0 || String((c && c.title) || '').toLowerCase().indexOf(q) >= 0;
    });
  }
  return { snap: snap, q: q, total: snap.chapters.length, filtered: list.length, rows: list.slice(0, SCOPE_LIST_CAP) };
}
function scopeModalRowsHtml(m) {
  if (!m.snap.total) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">这本书没有章节。</div></div>';
  if (!m.total) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">本书当前未勾选任何章节，批量制作不会处理任何章节。</div></div>';
  if (!m.rows.length) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">没有匹配「' + esc(S.scopeModal.q || '') + '」的已选章节。</div></div>';
  let h = m.rows.map(function (idx) {
    const c = chapterByIndex(idx) || { index: idx, title: '', chars: 0, script: false, synth: false };
    const scriptLed = '<span class="nr-led nr-led--sm ' + (c.script ? 'nr-led--ok' : 'nr-led--off') + '" title="' + (c.script ? '已切段' : '未切段') + '"></span>';
    const synthLed = '<span class="nr-led nr-led--sm ' + (c.synth ? 'nr-led--ok' : 'nr-led--off') + '" title="' + (c.synth ? '已合成' : '未合成') + '"></span>';
    return '<label class="nr-scoperow" title="' + esc('第' + idx + '章 ' + (c.title || '')) + '">' +
      '<input type="checkbox" checked data-change="scope-row-toggle" data-idx="' + idx + '" aria-label="批量范围包含第' + idx + '章">' +
      '<span class="nr-scoperow__idx nr-num">第 ' + idx + ' 章</span>' +
      '<span class="nr-scoperow__title">' + esc(c.title || ('第 ' + idx + ' 章')) + '</span>' +
      '<span class="nr-scoperow__meta">' + Number(c.chars || 0) + ' 字</span>' + scriptLed + synthLed + '</label>';
  }).join('');
  if (m.filtered > m.rows.length) {
    h += '<div class="nr-scopehint">共 ' + m.filtered + ' 章匹配，只列出前 ' + m.rows.length + ' 章；可用上方筛选框按章号或篇名查找后逐章调整。</div>';
  }
  return h;
}
function renderScopeModal() {
  const m = $('scopeModal');
  if (!m || !S.scopeModal || !S.scopeModal.open) return;
  ensureSelForCurrentBook();
  const model = scopeModalListModel();
  const snap = model.snap;
  const others = selStoreEntries().filter(function (e) { return !e.current; });
  const stateTxt = !snap.total ? '本书没有章节'
    : (snap.all ? '本书整本全部 ' + snap.total + ' 章' : (snap.chapters.length ? '本书已选 ' + snap.chapters.length + '/' + snap.total + ' 章' : '本书未勾选任何章节'));
  const stateCls = (!snap.total || (!snap.all && !snap.chapters.length)) ? ' is-empty' : (snap.all ? '' : ' is-partial');
  const othersHtml = others.length ? others.map(function (e) {
    const title = knownBookTitle(e.bid);
    const preview = e.chapters.slice(0, 12).map(function (i) { return '第' + i + '章'; }).join('、') + (e.chapters.length > 12 ? ' 等' + e.chapters.length + ' 章' : '');
    return '<div class="nr-scopeother">' +
      '<div class="nr-scopeother__row"><span class="nr-scopeother__name" title="' + esc(e.bid) + '">' + esc(title) + '</span>' +
      '<span class="nr-tag">不参与本次批量</span><span class="nr-hint">' + (e.chapters.length ? ('记录：已选 ' + e.chapters.length + ' 章') : '记录：未勾选（已清空）') + '</span></div>' +
      (preview ? '<div class="nr-scopeother__preview">' + esc(preview) + '</div>' : '') +
      '<div class="nr-scopeother__acts">' +
        '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="scope-open-book" data-bid="' + esc(e.bid) + '">打开这本书</button>' +
        '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="scope-other-empty" data-bid="' + esc(e.bid) + '" title="把这本书的勾选记录改为未勾选（下次打开不会整本全选）">设为未勾选</button>' +
        '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="scope-other-all" data-bid="' + esc(e.bid) + '" title="删除这本书的勾选记录（下次打开恢复整本全选）">删除记录（整本）</button>' +
      '</div></div>';
  }).join('') : '<div class="nr-scopehint">没有其它书的勾选记录。</div>';
  m.innerHTML = '<div class="nr-dialog nr-dialog--scope" role="dialog" aria-modal="true" aria-labelledby="scopeTitle" tabindex="-1">' +
    '<div class="nr-dialog__head"><h3 class="nr-dialog__title" id="scopeTitle">批量制作范围</h3><span class="nr-dialog__meta" title="' + esc(snap.bid || '') + '">' + esc(snap.title) + '</span><span class="nr-spacer"></span><button class="nr-iconbtn nr-iconbtn--sm" data-action="close-scope-modal" aria-label="关闭批量范围" data-tip="关闭">' + icon('x', 13) + '</button></div>' +
    '<div class="nr-dialog__body">' +
      '<div class="nr-scopesum"><span class="nr-scopesum__book">《' + esc(snap.title) + '》</span><span class="nr-scopesum__val' + stateCls + '">' + esc(stateTxt) + '</span>' +
        (snap.residual ? '<span class="nr-inlinewarn">已忽略 ' + snap.residual + ' 个不属于本书的旧章号（不会提交）</span>' : '') + '</div>' +
      '<div class="nr-scopehint">批量生成 / 仅程序切段 / 仅合成语音 / 仅封装成品只提交上面这本书（《' + esc(snap.title) + '》）列出的范围；换书时勾选按各自的书重新读取，不沿用上一本书。</div>' +
      '<div class="nr-scopebar"><input id="scopeFilter" class="nr-input" type="search" placeholder="筛选：章号或篇名…" aria-label="筛选已选章节" value="' + esc(S.scopeModal.q || '') + '" autocomplete="off" spellcheck="false">' +
        '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="scope-modal-all">全选整本</button>' +
        '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="scope-modal-none">清空</button></div>' +
      '<div id="scopeList" class="nr-scopelist">' + scopeModalRowsHtml(model) + '</div>' +
      '<div class="nr-scopebar"><span class="nr-scopehint">本书已选 ' + snap.chapters.length + ' 章 · 列表勾选框可逐章移出/移回批量范围</span></div>' +
      '<div class="nr-scopeothers"><div class="nr-section__title">其它书的勾选记录（只在打开对应书时生效，不参与本次批量）</div>' + othersHtml + '</div>' +
    '</div>' +
    '<div class="nr-dialog__foot"><span class="nr-hint">勾选变化即时保存到当前书</span><span class="nr-spacer"></span>' +
      '<button class="nr-btn nr-btn--ghost nr-btn--sm" data-action="scope-goto-chapters">到章节管理逐章调整</button>' +
      '<button class="nr-btn nr-btn--primary nr-btn--sm" data-action="close-scope-modal">完成</button></div>' +
  '</div>';
}
function openScopeModal() {
  if (!S.bid || !S.book) return;
  ensureSelForCurrentBook();
  S.scopeModal = { open: true, q: '' };
  renderScopeModal();
  showModalEl($('scopeModal'), '#scopeFilter');
}
function closeScopeModal() {
  if (!S.scopeModal || !S.scopeModal.open) return;
  S.scopeModal.open = false; S.scopeModal.q = '';
  const m = $('scopeModal');
  if (m) { hideModalEl(m); m.innerHTML = ''; }
}
function updateScopeModalList() {
  if (!S.scopeModal || !S.scopeModal.open) return;
  const box = $('scopeList');
  if (!box) { renderScopeModal(); return; }
  box.innerHTML = scopeModalRowsHtml(scopeModalListModel());
}
async function redoScript(idx) {
  if (!S.bid) return;
  const c = chapterByIndex(idx); const title = c ? c.title : '';
  const ok = await confirmDlg({
    title: '重新切段第 ' + idx + ' 章？',
    body: '第 ' + idx + ' 章《' + title + '》现有的切段稿将被重新生成覆盖，该章已合成音频需要重新合成。',
    okText: '重新切段', danger: true
  });
  if (!ok) return;
  const r = await startJob('script', { chapters: [idx], force: true });
  if (r) toast('已启动：重新切段第 ' + idx + ' 章', 'success');
}
async function redoTts(idx) {
  if (!S.bid) return;
  const c = chapterByIndex(idx); const title = c ? c.title : '';
  const ok = await confirmDlg({
    title: '重新合成第 ' + idx + ' 章？',
    body: '第 ' + idx + ' 章《' + title + '》已有的逐条音频将全部作废并重新生成。',
    okText: '重新合成', danger: true
  });
  if (!ok) return;
  const r = await startJob('tts', { chapters: [idx], force: true });
  if (r) toast('已启动：重新合成第 ' + idx + ' 章', 'success');
}
async function markChapter(idx) {
  const r = await startJob('script', { chapters: [idx], force: true });
  if (r) toast('已启动：标注第 ' + idx + ' 章', 'success');
}

/* ---------------- 编辑切段稿 ---------------- */
function editDirty() {
  return !!(S.edit && JSON.stringify(S.edit.lines) !== S.edit.orig);
}
function showEditError() {
  const el = $('editError'); if (!el) return;
  const msg = S.edit && S.edit.error ? S.edit.error : '';
  el.hidden = !msg;
  el.innerHTML = msg ? icon('alert-circle', 13) + '<span>' + esc(msg) + '</span>' : '';
}
function autoGrowTextarea(ta) {
  if (!ta) return;
  ta.style.height = 'auto';
  const h = Math.max(32, Math.min(180, ta.scrollHeight || 32));
  ta.style.height = h + 'px';
  ta.style.overflowY = (ta.scrollHeight || 0) > 180 ? 'auto' : 'hidden';
}
function updateEditFoot() {
  const ed = S.edit; if (!ed) return;
  const cnt = $('editCount');
  const nonEmpty = ed.lines.filter(function (l) { return String(l.text || '').trim(); });
  const chars = nonEmpty.reduce(function (a, l) { return a + String(l.text || '').length; }, 0);
  const blanks = ed.lines.length - nonEmpty.length;
  if (cnt) {
    cnt.innerHTML = '共 ' + ed.lines.length + ' 条 · 合计 ' + chars + ' 字' +
      (blanks > 0 ? '<span class="nr-editcount__hint">空文本条目保存时忽略（' + blanks + ' 条）</span>' : '') +
      '<span class="nr-editcount__hint">保存后该章需要重新合成</span>';
  }
  const dirtyEl = $('editDirty');
  if (dirtyEl) {
    dirtyEl.textContent = ed.saving ? '正在保存…' : (editDirty() ? '有未保存的修改' : '未修改');
    dirtyEl.className = 'nr-hint' + (editDirty() ? ' is-warn' : '');
  }
  const saveBtn = $('btnEditSave');
  if (saveBtn) {
    saveBtn.disabled = !!ed.saving;
    saveBtn.innerHTML = ed.saving ? '<span class="nr-spin"></span><span>保存中…</span>' : '保存';
  }
  const addBtn = $('btnEditAdd');
  if (addBtn) addBtn.disabled = !!ed.saving;
}
function renderEditModal() {
  const m = $('editModal'); const ed = S.edit; if (!m || !ed) return;
  const rows = ed.lines.map(function (l, i) {
    const emo = l.emotion || '平静';
    const fam = emoClass(emo);
    return '<tr data-i="' + i + '">' +
      '<td class="nr-cell-i nr-num">' + (i + 1) + '</td>' +
      '<td class="nr-cell-text"><textarea class="nr-edit-textarea" data-edit-field="text" data-i="' + i + '" rows="1" spellcheck="false" placeholder="朗读文本（空文本保存时会忽略）"' + (i === 0 ? ' data-autofocus' : '') + ' aria-label="第 ' + (i + 1) + ' 条朗读文本">' + esc(l.text || '') + '</textarea></td>' +
      '<td class="nr-cell-emo"><div class="nr-edit-emo"><span class="nr-edit-emo__bar nr-dot--' + fam + '" data-emo-bar="' + i + '" title="情绪族：' + esc(fam) + '"></span><input list="emoList" data-edit-field="emotion" data-i="' + i + '" value="' + esc(emo) + '" maxlength="24" spellcheck="false" placeholder="情绪" aria-label="第 ' + (i + 1) + ' 条情绪" title="' + esc(emo) + '"></div></td>' +
      '<td class="nr-cell-del"><button class="nr-iconbtn nr-iconbtn--sm" data-action="edit-del" data-i="' + i + '" aria-label="删除第 ' + (i + 1) + ' 条" data-tip="删除这一条">' + icon('trash', 12) + '</button></td></tr>';
  }).join('');
  m.innerHTML = '<div class="nr-dialog nr-dialog--edit" role="dialog" aria-modal="true" aria-labelledby="editTitle" tabindex="-1">' +
    '<div class="nr-dialog__head"><h3 class="nr-dialog__title" id="editTitle">编辑切段稿 · 第 ' + ed.idx + ' 章</h3><span class="nr-dialog__meta" title="' + esc(ed.title) + '">' + esc(ed.title) + ' · ' + Number(ed.chars || 0) + ' 字</span><span class="nr-spacer"></span><button class="nr-iconbtn nr-iconbtn--sm" data-action="close-edit" aria-label="关闭编辑切段稿" data-tip="关闭">' + icon('x', 13) + '</button></div>' +
    '<div class="nr-dialog__body">' +
      '<div id="editError" class="nr-inlineerr" role="alert" hidden></div>' +
      '<div class="nr-editinfo"><div>每一行是一条朗读条目：文本逐字保留，情绪决定这一句的念法。</div><div class="nr-editinfo__legend"><span><span class="nr-dot nr-dot--neutral"></span>中性</span><span><span class="nr-dot nr-dot--soft"></span>柔</span><span><span class="nr-dot nr-dot--joy"></span>喜</span><span><span class="nr-dot nr-dot--sad"></span>悲</span><span><span class="nr-dot nr-dot--anger"></span>怒</span><span><span class="nr-dot nr-dot--tense"></span>紧</span><span class="nr-hint">词表外情绪不阻断保存；后端仅清洗标点并截断到 6 字</span></div></div>' +
      '<div class="nr-editgrid"><div class="nr-gridwrap"><table class="nr-grid nr-grid--edit"><colgroup><col class="nr-col-e-idx"><col><col class="nr-col-e-emo"><col class="nr-col-e-del"></colgroup>' +
        '<thead><tr><th class="nr-cell-i">#</th><th>朗读文本</th><th>情绪</th><th class="nr-cell-center">删</th></tr></thead>' +
        '<tbody>' + (rows || '<tr><td colspan="4"><div class="nr-empty nr-empty--small"><div class="nr-empty__desc">还没有朗读条目，点下方「添加一条」新增。</div></div></td></tr>') + '</tbody></table></div></div>' +
    '</div>' +
    '<div class="nr-dialog__foot">' +
      '<button id="btnEditAdd" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="edit-add">' + icon('plus', 12) + '<span>添加一条</span></button>' +
      '<span id="editCount" class="nr-editcount"></span><span class="nr-spacer"></span><span id="editDirty" class="nr-hint"></span>' +
      '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="close-edit">取消</button>' +
      '<button id="btnEditSave" class="nr-btn nr-btn--primary nr-btn--sm" data-action="save-edit">保存</button>' +
    '</div></div>';
  showEditError();
  updateEditFoot();
  m.querySelectorAll('textarea[data-edit-field="text"]').forEach(autoGrowTextarea);
}
async function openEdit(idx) {
  if (!S.bid) return;
  try {
    const r = await api('/api/book/' + encodeURIComponent(S.bid) + '/chapter/' + idx);
    const lines = ((r.script && r.script.lines) || []).map(function (x) { return { text: x.text || '', emotion: x.emotion || '平静' }; });
    S.edit = { bid: S.bid, idx: idx, title: r.title || ('第 ' + idx + ' 章'), chars: r.chars || 0, lines: lines, orig: JSON.stringify(lines), saving: false, error: '' };
    S.editSaving = false;
    renderEditModal();
    showModalEl($('editModal'), 'textarea[data-edit-field="text"]');
    // 弹窗首次显示后布局尚未稳定（表格列宽/换行会变），补两帧再按最终宽度量一次 scrollHeight，避免长文本被裁切
    const growEdit = function () { $('editModal').querySelectorAll('textarea[data-edit-field="text"]').forEach(autoGrowTextarea); };
    growEdit();
    requestAnimationFrame(function () { growEdit(); requestAnimationFrame(growEdit); });
  } catch (e) {
    toast('读取切段稿失败：' + e.message, 'error');
  }
}
function closeEdit(force) {
  if (S.editSaving && !force) return;
  S.edit = null; S.editSaving = false;
  const m = $('editModal');
  if (m) { hideModalEl(m); m.innerHTML = ''; }
}
function closeEditNow() {
  S.edit = null; S.editSaving = false;
  const m = $('editModal');
  if (m) { hideModalEl(m, false); m.innerHTML = ''; }
}
function requestCloseEdit() {
  if (!S.edit) return;
  if (S.edit.saving) { toast('正在保存…', 'info'); return; }
  if (editDirty()) {
    confirmDlg({ title: '放弃未保存的修改？', body: '本章切段稿的修改尚未保存，关闭后将丢失。', okText: '放弃修改', danger: true }).then(function (ok) {
      if (ok) closeEdit(true);
    });
    return;
  }
  closeEdit(true);
}
function editAddLine() {
  if (!S.edit || S.edit.saving) return;
  S.edit.lines.push({ text: '', emotion: '平静' });
  S.edit.error = '';
  renderEditModal();
  requestAnimationFrame(function () {
    const list = $('editModal').querySelectorAll('textarea[data-edit-field="text"]');
    const last = list[list.length - 1];
    if (last) { last.focus(); last.scrollIntoView({ block: 'nearest' }); autoGrowTextarea(last); }
  });
}
function editDelLine(i) {
  if (!S.edit || S.edit.saving) return;
  const lines = S.edit.lines;
  if (!lines[i]) return;
  lines.splice(i, 1);
  S.edit.error = '';
  renderEditModal();
  requestAnimationFrame(function () {
    const m = $('editModal'); if (!m) return;
    if (lines.length) {
      const next = m.querySelector('textarea[data-edit-field="text"][data-i="' + Math.min(i, lines.length - 1) + '"]');
      if (next) { next.focus(); next.scrollIntoView({ block: 'nearest' }); autoGrowTextarea(next); }
    } else {
      const add = $('btnEditAdd'); if (add) add.focus();
    }
  });
}
async function saveEdit() {
  if (!S.edit || S.edit.saving || !S.bid) return;
  const ed = S.edit;
  if (ed.bid !== S.bid) return;
  const lines = ed.lines.filter(function (l) { return String(l.text || '').trim(); }).map(function (l) { return { text: l.text, emotion: l.emotion || '平静' }; });
  if (!lines.length) {
    ed.error = '至少保留一条朗读条目';
    showEditError();
    toast('至少保留一条', 'warning');
    const ta = $('editModal').querySelector('textarea[data-edit-field="text"]');
    if (ta) ta.focus();
    return;
  }
  ed.saving = true; S.editSaving = true; ed.error = '';
  showEditError(); updateEditFoot();
  const bid = S.bid, idx = ed.idx;
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/chapter/' + idx, { method: 'POST', body: { lines: lines } });
    ed.saving = false; S.editSaving = false;
    toast('已保存 ' + r.lines + ' 条；该章需要重新合成', 'success');
    closeEdit(true);
    delete S.readCache[chapterCacheKey(idx)];
    await refreshBook(true);
    if (S.readIdx === idx && S.tab === 'read') readChapter(idx);
    refreshSynthLibrary(false);
  } catch (e) {
    ed.saving = false; S.editSaving = false;
    const extra = String(e.message || '').indexOf('任务') >= 0 ? '（任务运行中保存会被拒绝，等任务结束后再试）' : '';
    ed.error = '保存失败：' + e.message + extra;
    showEditError();
    toast('保存失败：' + e.message, 'error');
    updateEditFoot();
  }
}

/* ---------------- 种子信息 / 种子试听 ---------------- */
function seedInfoValid() {
  return (S.seedInfo && S.seedInfo._bid === S.bid) ? S.seedInfo : null;
}
function seedCurHtml() {
  const info = seedInfoValid();
  if (info) {
    return '<div class="nr-seedcur"><div class="nr-seedcur__top">' +
      '<span class="nr-kv__k">当前种子</span><span class="nr-seedcur__num">' + esc(info.seed) + '</span><span class="nr-tag ' + (info.custom ? 'nr-tag--seed' : '') + '">' + (info.custom ? '自选' : '默认') + '</span>' +
      '<span class="nr-kv__k">默认种子</span><span class="nr-num">' + esc(info.default_seed) + '</span>' +
      '<span class="nr-kv__k">音色</span><span>' + esc(info.voice || '—') + '</span>' +
      '<span class="nr-kv__k">引擎</span><span>' + esc(info.engine || '—') + '</span>' +
      '</div><div class="nr-seedcur__acts"><button class="nr-btn nr-btn--danger nr-btn--sm" data-action="seed-reset"' + (!info.custom || S.seed.resetting ? ' disabled' : '') + ' title="' + (!info.custom ? '当前已是默认种子' : '清除自选种子，恢复默认种子') + '">' + (S.seed.resetting ? '<span class="nr-spin"></span>' : icon('rotate-ccw', 12)) + '<span>' + (S.seed.resetting ? '恢复中…' : '恢复默认种子') + '</span></button></div></div>';
  }
  if (S.seedInfoLoading) return '<div class="nr-seedcur"><div class="nr-hint">当前种子：读取中…</div></div>';
  if (S.seedInfoError) {
    return '<div class="nr-seedcur"><div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>读取失败：' + esc(S.seedInfoError) + '</span></div><div><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="seed-retry">重试</button></div></div>';
  }
  return '<div class="nr-seedcur"><div class="nr-hint">当前种子：—</div></div>';
}
function seedResultsHtml() {
  const results = S.seed.results;
  if (results == null) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">试听结果会显示在这里</div></div>';
  if (!results.length) return '<div class="nr-hint">没有返回试听音频</div>';
  const info = seedInfoValid();
  return results.map(function (it) {
    const seed = it.seed;
    if (it.error || !it.url) {
      return '<div class="nr-seedres is-error"><div class="nr-seedres__head"><span class="nr-seedres__seed">种子 ' + esc(String(seed)) + '</span></div><div class="nr-seedres__err">合成失败 ' + esc(it.error || '（未返回音频）') + '</div></div>';
    }
    const isCur = !!(info && Number(info.seed) === Number(seed));
    const isDef = !!(info && Number(info.default_seed) === Number(seed));
    const busy = S.seed.selecting != null;
    let badges = '';
    if (isCur) badges += '<span class="nr-tag nr-tag--ok">当前</span>';
    if (isDef) badges += '<span class="nr-tag">默认</span>';
    if (it.pitch_ok === false) badges += '<span class="nr-tag nr-tag--err" title="基频偏离本节判定范围，可能存在音色失真">音高越界</span>';
    const dur = it.duration_s != null ? it.duration_s + ' s' : '—';
    const f0 = it.f0 != null ? it.f0 + ' Hz' : '—';
    return '<div class="nr-seedres"><div class="nr-seedres__head"><span class="nr-seedres__seed">种子 ' + esc(String(seed)) + '</span>' + badges + '<span class="nr-seedres__meta">' + esc(dur) + ' · 基频 ' + esc(f0) + '</span><span class="nr-spacer"></span><div class="nr-seedres__acts"><button class="nr-btn ' + (isCur ? 'nr-btn--secondary' : 'nr-btn--primary') + ' nr-btn--sm" data-action="seed-use" data-seed="' + esc(String(seed)) + '"' + (isCur || busy ? ' disabled' : '') + '>' + (S.seed.selecting === seed ? '<span class="nr-spin"></span>设置中…' : (isCur ? '当前使用中' : '使用此种子')) + '</button></div></div>' +
      '<audio controls preload="metadata" data-seed-audio="1" src="' + esc(it.url) + '"></audio></div>';
  }).join('');
}
function seedStatusHtml() {
  const st = S.seed.status || { kind: 'idle', text: '' };
  let led = 'off', pulse = false, cls = '';
  if (st.kind === 'loading') { led = 'warn'; pulse = true; cls = ' is-loading'; }
  else if (st.kind === 'ok') { led = 'ok'; cls = ' is-ok'; }
  else if (st.kind === 'err') { led = 'err'; cls = ' is-err'; }
  const text = st.text || (st.kind === 'idle' ? '用不同采样种子合成同一句，选出音色 / 音高最稳定的一条。' : '');
  return '<span class="nr-seedstatus' + cls + '" id="seedStatus" role="status" aria-live="polite"><span class="nr-led nr-led--' + led + (pulse ? ' nr-led--pulse' : '') + ' nr-led--sm"></span><span>' + esc(text) + '</span></span>';
}
function seedFootHtml() {
  const info = seedInfoValid();
  const engine = (S.seed.results && S.seed.results.engine) || (info && info.engine) || '—';
  const voice = (info && info.voice) || '—';
  return '引擎 ' + esc(engine) + ' · 音色 ' + esc(voice);
}
function updateSeedModalDynamic() {
  const m = $('seedModal'); if (!m || !S.seed.open) return;
  const cur = $('seedCurBox'); if (cur) cur.innerHTML = seedCurHtml();
  const directInp = $('seedDirectInput'); if (directInp) { if (document.activeElement !== directInp) directInp.value = S.seed.direct; directInp.disabled = !!S.seed.savingDirect; }
  const directBtn = $('btnSeedDirect');
  if (directBtn) {
    directBtn.disabled = !!S.seed.savingDirect;
    directBtn.innerHTML = S.seed.savingDirect ? '<span class="nr-spin"></span><span>保存中…</span>' : '保存为本书种子';
  }
  const directErr = $('seedDirectErr');
  if (directErr) { directErr.hidden = !S.seed.directError; directErr.innerHTML = S.seed.directError ? icon('alert-circle', 13) + '<span>' + esc(S.seed.directError) + '</span>' : ''; }
  const dHint = $('seedDirectHint');
  if (dHint) { const inf = seedInfoValid(); dHint.textContent = (inf ? '默认 ' + inf.default_seed + '，' : '') + '自选后全书统一按该种子合成；已合成章节会作废，需要重新合成。'; }
  const textEl = $('seedText'); if (textEl && document.activeElement !== textEl) textEl.value = S.seed.text;
  const countEl = $('seedTextCount');
  if (countEl) { const len = S.seed.text.length; countEl.textContent = len + '/160'; countEl.className = 'nr-seedcounter' + (len >= 160 ? ' is-err' : (len >= 150 ? ' is-warn' : '')); }
  const man = $('seedManual'); if (man && document.activeElement !== man) man.value = S.seed.manual;
  if (man) man.disabled = !!S.seed.auditionBusy;
  const tuneDec = $('seedTuneDec'), tuneInc = $('seedTuneInc');
  if (tuneDec) tuneDec.disabled = !!S.seed.auditionBusy;
  if (tuneInc) tuneInc.disabled = !!S.seed.auditionBusy;
  const tuneHint = $('seedTuneHint');
  if (tuneHint) {
    const inf = seedInfoValid();
    let ht = '围绕当前种子微调：点 −1 / +1 调整后立即试听；也可直接输入其他种子后点“开始试听”。';
    if (inf && String(inf.engine || '').indexOf('sovits:') === 0) ht += ' GPT-SoVITS 模式下输入文本同时作为参考文本与试听朗读文本。';
    tuneHint.textContent = ht;
  }
  if (textEl) textEl.disabled = !!S.seed.auditionBusy;
  const audBtn = $('btnSeedAudition');
  if (audBtn) {
    const dis = !!S.seed.auditionBusy || !S.seed.text.trim();
    audBtn.disabled = dis;
    audBtn.title = !S.seed.text.trim() ? '请先输入 1~160 字试听文本' : (S.seed.auditionBusy ? '正在合成试听…' : '');
    audBtn.innerHTML = S.seed.auditionBusy ? '<span class="nr-spin"></span><span>正在合成试听…</span>' : icon('headphones', 12) + '<span>开始试听</span>';
  }
  const errEl = $('seedAuditionErr');
  if (errEl) { errEl.hidden = !S.seed.auditionError; errEl.innerHTML = S.seed.auditionError ? icon('alert-circle', 13) + '<span>' + esc(S.seed.auditionError) + '</span>' : ''; }
  const statusEl = $('seedStatusWrap'); if (statusEl) statusEl.innerHTML = seedStatusHtml();
  const resEl = $('seedResults'); if (resEl) { resEl.innerHTML = seedResultsHtml(); applyPlaybackRateToAudios(resEl); }
  const foot = $('seedFootMeta'); if (foot) foot.innerHTML = seedFootHtml();
}
function renderSeedModal() {
  const m = $('seedModal'); if (!m || !S.seed.open) return;
  const title = S.book ? ((S.book.meta && (S.book.meta.display_title || S.book.meta.title)) || S.bid) : '';
  m.innerHTML = '<div class="nr-dialog nr-dialog--seed" role="dialog" aria-modal="true" aria-labelledby="seedTitle" tabindex="-1">' +
    '<div class="nr-dialog__head"><h3 class="nr-dialog__title" id="seedTitle">种子试听</h3><span class="nr-dialog__meta" title="' + esc(title) + '">' + esc(title) + '</span><span class="nr-spacer"></span><button class="nr-iconbtn nr-iconbtn--sm" data-action="close-seed" aria-label="关闭种子试听" data-tip="关闭">' + icon('x', 13) + '</button></div>' +
    '<div class="nr-dialog__body">' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('sliders', 13) + '当前种子</div><div id="seedCurBox">' + seedCurHtml() + '</div></div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('edit', 13) + '直接设置</div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">设为</span><input id="seedDirectInput" class="nr-input" inputmode="numeric" placeholder="0 ~ 2147483647" value="' + esc(S.seed.direct) + '" aria-label="输入要设置的种子" aria-describedby="seedDirectHint"><button id="btnSeedDirect" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="seed-direct">保存为本书种子</button></div>' +
        '<div id="seedDirectHint" class="nr-seedgroup__hint nr-mt4"></div>' +
        '<div id="seedDirectErr" class="nr-inlineerr" role="alert" hidden></div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('headphones', 13) + '试听（固定种子微调）</div>' +
        '<textarea id="seedText" class="nr-textarea" rows="3" maxlength="160" placeholder="粘贴要试听的一句话……" aria-label="试听文本">' + esc(S.seed.text) + '</textarea>' +
        '<div class="nr-seedrow nr-seedrow--end"><span id="seedTextCount" class="nr-seedcounter">0/160</span></div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">种子</span><input id="seedManual" class="nr-input" inputmode="numeric" maxlength="10" placeholder="0 ~ 2147483647" value="' + esc(S.seed.manual) + '" aria-label="试听种子"><button id="seedTuneDec" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="seed-tune" data-delta="-1" aria-label="种子减一后试听">−1</button><button id="seedTuneInc" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="seed-tune" data-delta="1" aria-label="种子加一后试听">+1</button><button id="btnSeedAudition" class="nr-btn nr-btn--primary nr-btn--sm" data-action="seed-audition">' + icon('headphones', 12) + '<span>开始试听</span></button></div>' +
        '<div id="seedTuneHint" class="nr-seedgroup__hint nr-mt4"></div>' +
        '<div class="nr-seedrow"><span id="seedStatusWrap" class="nr-seedstatuswrap">' + seedStatusHtml() + '</span></div>' +
        '<div id="seedAuditionErr" class="nr-inlineerr" role="alert" hidden></div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('list', 13) + '试听结果</div><div id="seedResults" class="nr-seedresults">' + seedResultsHtml() + '</div></div>' +
    '</div>' +
    '<div class="nr-dialog__foot"><span id="seedFootMeta" class="nr-seedfootbar">' + seedFootHtml() + '</span><span class="nr-spacer"></span><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="close-seed">关闭</button></div>' +
    '</div>';
  updateSeedModalDynamic();
}
function pauseAllSeedAudio(except) {
  const m = $('seedModal'); if (!m) return;
  m.querySelectorAll('audio[data-seed-audio]').forEach(function (a) { if (a !== except) { try { a.pause(); } catch (e) {} } });
}
function openSeedModal() {
  if (!S.bid) { toast('先从左侧打开一本书', 'warning'); return; }
  S.seed.open = true; S.seed.token += 1;
  S.seed.results = null; S.seed.auditionBusy = false; S.seed.selecting = null; S.seed.resetting = false; S.seed.savingDirect = false;
  S.seed.error = ''; S.seed.directError = ''; S.seed.auditionError = ''; S.seed.status = { kind: 'idle', text: '' };
  S.seed.direct = ''; S.seed.manualDirty = false;
  const inf = seedInfoValid();
  S.seed.manual = inf ? String(inf.seed) : '';
  if (!S.seed.text) S.seed.text = '';
  renderSeedModal();
  showModalEl($('seedModal'), '#seedText');
  if (!inf) refreshSeedInfo();
}
function closeSeedModal() {
  const m = $('seedModal'); if (!m) return;
  S.seed.open = false; S.seed.token += 1; S.seed.auditionBusy = false; S.seed.selecting = null; S.seed.resetting = false; S.seed.savingDirect = false;
  m.querySelectorAll('audio').forEach(function (a) { try { a.pause(); a.removeAttribute('src'); a.load(); } catch (e) {} });
  hideModalEl(m);
  m.innerHTML = '';
  S.seed.results = null; S.seed.error = ''; S.seed.directError = ''; S.seed.auditionError = ''; S.seed.status = { kind: 'idle', text: '' };
}
function applySeedInfo(r, bid) {
  const b = bid || S.bid;
  if (!r || !b) return;
  S.seedInfo = Object.assign({}, r, { _bid: b });
  S.seedInfoLoading = false; S.seedInfoError = '';
  if (S.bid === b) {
    if (S.seed.open && !S.seed.manualDirty) S.seed.manual = String(r.seed);
    updateBatchSeedUI();
    if (S.seed.open) updateSeedModalDynamic();
    if (S.qseed.open) updateQseedDynamic();
    if (S.cseed.open) updateChatseedDynamic();
  }
}
async function refreshSeedInfo() {
  const bid = S.bid; if (!bid) return;
  S.seedInfoLoading = true; S.seedInfoError = '';
  updateBatchSeedUI();
  if (S.seed.open) updateSeedModalDynamic();
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/seed');
    if (S.bid !== bid) return;
    applySeedInfo(r, bid);
  } catch (e) {
    if (S.bid !== bid) return;
    S.seedInfoLoading = false; S.seedInfoError = e.message;
    updateBatchSeedUI();
    if (S.seed.open) updateSeedModalDynamic();
    if (!S.seed.open) toast('读取种子信息失败：' + e.message, 'error');
  }
}
async function selectBookSeed(seed, jobId) {
  if (!S.bid) return false;
  if (S.seed.selecting != null) return false;
  const bid = S.bid;
  S.seed.selecting = seed; S.seed.error = '';
  if (S.seed.open) updateSeedModalDynamic(); else updateBatchSeedUI();
  try {
    const body = { seed: seed };
    if (jobId) body.job_id = jobId;
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/seed', { method: 'POST', body: body });
    S.seed.selecting = null;
    S.seed.manual = String(r.seed); S.seed.manualDirty = false;
    applySeedInfo(r, bid);
    toast(r.invalidated ? '已选用种子 ' + r.seed + '；旧章节合成已作废，重新合成后生效' : '已选用种子 ' + r.seed, r.invalidated ? 'warning' : 'success');
    if (r.invalidated) { refreshBook(true); refreshSynthLibrary(false); }
    updateBatchSeedUI();
    if (S.seed.open) updateSeedModalDynamic();
    return true;
  } catch (e) {
    S.seed.selecting = null;
    toast('设置种子失败：' + e.message, 'error');
    if (S.seed.open) updateSeedModalDynamic();
    return false;
  }
}
async function useSeedFromResult(seed) {
  if (!S.bid) return;
  const info = seedInfoValid();
  if (info && Number(info.seed) === Number(seed)) { toast('当前已是该种子', 'info'); return; }
  const synthDone = Number((S.book && S.book.summary && S.book.summary.synth_done) || 0);
  if (synthDone > 0) {
    const ok = await confirmDlg({
      title: '选用种子 ' + seed + '？',
      body: '本书已合成的 ' + synthDone + ' 章音频将全部作废，需要重新合成后生效。',
      okText: '使用此种子', danger: true
    });
    if (!ok) return;
  }
  const jobId = (S.gseed && S.gseed.job && S.gseed.job.job_id) ? S.gseed.job.job_id : '';
  await selectBookSeed(Number(seed), jobId);
}
async function setSeedDirect() {
  if (!S.bid) { toast('先打开一本书', 'warning'); return; }
  if (S.seed.savingDirect) return;
  const raw = String(S.seed.direct || '').trim();
  if (!/^\d+$/.test(raw)) {
    S.seed.directError = '种子必须是 0 ~ 2147483647 的整数';
    updateSeedModalDynamic();
    toast('种子必须是 0 ~ 2147483647 的整数', 'warning');
    const inp = $('seedDirectInput'); if (inp) { inp.setAttribute('aria-invalid', 'true'); inp.focus(); }
    return;
  }
  const n = Number(raw);
  if (!Number.isSafeInteger(n) || n < 0 || n > 2147483647) {
    S.seed.directError = '种子范围 0 ~ 2147483647';
    updateSeedModalDynamic();
    toast('种子范围 0 ~ 2147483647', 'warning');
    const inp = $('seedDirectInput'); if (inp) { inp.setAttribute('aria-invalid', 'true'); inp.focus(); }
    return;
  }
  const info = seedInfoValid();
  if (info && Number(info.seed) === n) {
    S.seed.directError = '';
    updateSeedModalDynamic();
    toast('当前已是该种子', 'info');
    return;
  }
  const synthDone = Number((S.book && S.book.summary && S.book.summary.synth_done) || 0);
  if (synthDone > 0) {
    const ok = await confirmDlg({
      title: '将种子设置为 ' + n + '？',
      body: '本书已合成的 ' + synthDone + ' 章音频将全部作废，需要重新合成。',
      okText: '设置种子', danger: true
    });
    if (!ok) return;
  }
  const bid = S.bid;
  S.seed.savingDirect = true; S.seed.directError = '';
  updateSeedModalDynamic();
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/seed', { method: 'POST', body: { seed: n } });
    S.seed.savingDirect = false;
    if (S.bid === bid) { S.seed.direct = ''; S.seed.manual = String(r.seed); S.seed.manualDirty = false; }
    applySeedInfo(r, bid);
    toast(r.invalidated ? '已选用种子 ' + r.seed + '；旧章节合成已作废，重新合成后生效' : '已选用种子 ' + r.seed, r.invalidated ? 'warning' : 'success');
    if (r.invalidated) { refreshBook(true); refreshSynthLibrary(false); }
    updateBatchSeedUI();
    if (S.seed.open) updateSeedModalDynamic();
  } catch (e) {
    S.seed.savingDirect = false;
    S.seed.directError = '设置种子失败：' + e.message;
    toast('设置种子失败：' + e.message, 'error');
    updateSeedModalDynamic();
  }
}
async function resetBookSeed() {
  if (!S.bid || S.seed.resetting) return;
  const info = seedInfoValid();
  if (!info) { toast('种子信息未加载', 'warning'); return; }
  if (!info.custom) { toast('当前已是默认种子', 'info'); return; }
  const d = info.default_seed;
  const synthDone = Number((S.book && S.book.summary && S.book.summary.synth_done) || 0);
  const bodyTxt = synthDone > 0
    ? '自选种子将被清除；本书已合成的 ' + synthDone + ' 章音频将全部作废，需要重新合成。'
    : '自选种子将被清除，本书将恢复为默认种子 ' + d + '。';
  const ok = await confirmDlg({ title: '恢复默认种子 ' + d + '？', body: bodyTxt, okText: '恢复默认', danger: true });
  if (!ok) return;
  const bid = S.bid;
  S.seed.resetting = true; updateSeedModalDynamic();
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/seed', { method: 'POST', body: { seed: null } });
    S.seed.resetting = false;
    S.seed.manual = String(r.seed); S.seed.manualDirty = false;
    applySeedInfo(r, bid);
    toast('已恢复默认种子 ' + r.seed + (r.invalidated ? '；旧章节合成已作废，重新合成后生效' : ''), 'success');
    if (r.invalidated) { refreshBook(true); refreshSynthLibrary(false); }
    updateBatchSeedUI();
    if (S.seed.open) updateSeedModalDynamic();
  } catch (e) {
    S.seed.resetting = false;
    toast('恢复默认种子失败：' + e.message, 'error');
    if (S.seed.open) updateSeedModalDynamic();
  }
}
function seedStatusSet(kind, text) {
  S.seed.status = { kind: kind, text: text || '' };
  if (S.seed.open) updateSeedModalDynamic();
}
function seedTuneStep(delta) {
  if (!S.bid || S.seed.auditionBusy) return;
  const inf = seedInfoValid();
  const raw = String(S.seed.manual || '').trim();
  const base = /^\d+$/.test(raw) ? Number(raw) : (inf ? Number(inf.seed) : NaN);
  if (!Number.isSafeInteger(base) || base < 0 || base > 2147483647) {
    S.seed.auditionError = '种子必须是 0 ~ 2147483647 的整数';
    updateSeedModalDynamic(); toast(S.seed.auditionError, 'warning');
    const el = $('seedManual'); if (el) el.focus();
    return;
  }
  const next = Math.max(0, Math.min(2147483647, base + (Number(delta) || 0)));
  S.seed.manual = String(next);
  S.seed.manualDirty = true;
  S.seed.auditionError = '';
  updateSeedModalDynamic();
  if (!String(S.seed.text || '').trim()) {
    toast('种子已调到 ' + next + '，填写试听文本后点“开始试听”', 'info');
    const el = $('seedText'); if (el) el.focus();
    return;
  }
  runSeedAudition();
}
async function runSeedAudition() {
  if (!S.bid) { toast('先打开一本书', 'warning'); return; }
  if (S.seed.auditionBusy) return;
  const text = String(S.seed.text || '').trim();
  if (!text) {
    S.seed.auditionError = '先粘贴一句要试听的文字';
    updateSeedModalDynamic();
    toast('先粘贴一句要试听的文字', 'warning');
    const el = $('seedText'); if (el) el.focus();
    return;
  }
  const rawSeed = String(S.seed.manual || '').trim();
  if (!/^\d+$/.test(rawSeed)) {
    S.seed.auditionError = '种子必须是 0 ~ 2147483647 的整数';
    updateSeedModalDynamic(); toast(S.seed.auditionError, 'warning');
    const el = $('seedManual'); if (el) el.focus();
    return;
  }
  const seedNum = Number(rawSeed);
  if (!Number.isSafeInteger(seedNum) || seedNum < 0 || seedNum > 2147483647) {
    S.seed.auditionError = '种子必须是 0 ~ 2147483647 的整数';
    updateSeedModalDynamic(); toast(S.seed.auditionError, 'warning');
    const el = $('seedManual'); if (el) el.focus();
    return;
  }
  const body = { text: text, seeds: [seedNum] };
  const bid = S.bid;
  const token = ++S.seed.token;
  S.seed.auditionBusy = true; S.seed.auditionError = ''; S.seed.results = null;
  S.seed.status = { kind: 'loading', text: '正在合成种子 ' + seedNum + ' 的试听，请稍候（一次语音合成）…' };
  updateSeedModalDynamic();
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/seed/audition', { method: 'POST', body: body });
    if (token !== S.seed.token || !S.seed.open || S.bid !== bid) return;
    S.seed.auditionBusy = false;
    applySeedInfo({ seed: r.seed, default_seed: r.default_seed, custom: r.custom, voice: r.voice, engine: r.engine }, bid);
    const items = r.items || [];
    S.seed.results = items;
    S.seed.results.engine = r.engine || '';
    const okCount = items.filter(function (it) { return it.url && !it.error; }).length;
    S.seed.status = { kind: 'ok', text: '试听完成：' + okCount + '/' + items.length + ' 个种子 · 引擎 ' + (r.engine || '—') };
    updateSeedModalDynamic();
  } catch (e) {
    if (token !== S.seed.token || !S.seed.open || S.bid !== bid) return;
    S.seed.auditionBusy = false;
    S.seed.results = null;
    S.seed.status = { kind: 'err', text: '试听失败：' + e.message };
    S.seed.auditionError = '试听失败：' + e.message;
    updateSeedModalDynamic();
  }
}

/* ---------------- 快速找种子（样板比对） ---------------- */
function qseedTestOverlap() {
  const q = S.qseed;
  const norm = function (s) { return String(s || '').replace(/[^\u4e00-\u9fffA-Za-z0-9]/g, ''); };
  const t = norm(q.testText), r = norm(q.refText);
  if (!t || !r) return { same: false, overlap: false };
  if (t === r || (r.indexOf(t) >= 0 && r.length - t.length < 8) || (t.indexOf(r) >= 0 && t.length - r.length < 8)) return { same: true, overlap: true };
  let n = 0;
  while (n < t.length && n < r.length && t[n] === r[n]) n++;
  return { same: false, overlap: n >= 12 || t.indexOf(r) >= 0 };
}
function qseedSampleItem() {
  const q = S.qseed;
  return (q.samples || []).find(function (x) { return x.name === q.sample; }) || null;
}
function qseedFixedHtml() {
  const q = S.qseed;
  const info = seedInfoValid();
  const chips = [
    ['音色', (q.voice || '—') + (q.voiceLabel ? ' · ' + q.voiceLabel : '')],
    ['情绪', '平静（默认，固定）'],
    ['实际模型', q.modelLabel || q.model || '—'],
    ['采样率', '24000 Hz 单声道'],
    ['时长上限', '按字数自动留余量（最高 650 秒）'],
    ['音高守卫', '只检测告警，不重合成、不换种子'],
    ['本书当前种子', info ? (info.seed + (info.custom ? '（自选）' : '（默认）')) : '—']
  ];
  return '<div class="nr-qseed-fixed">' + chips.map(function (c) {
    return '<span class="nr-qseed-chip">' + esc(c[0]) + ' <b>' + esc(c[1]) + '</b></span>';
  }).join('') + '</div>';
}
function qseedFootHtml() {
  const q = S.qseed;
  const info = seedInfoValid();
  return '引擎 ' + esc(q.engine || '—') + ' · 实际模型 ' + esc(q.modelLabel || '—') + ' · 音色 ' + esc((q.voice || '—') + (q.voiceLabel ? '（' + q.voiceLabel + '）' : '')) +
    (info ? ' · 本书当前种子 ' + esc(info.seed) + '（' + (info.custom ? '自选' : '默认') + '）' : '');
}
function qseedRefInfoHtml() {
  const job = S.qseed.job;
  const r = job && job.ref;
  if (!r || !r.sample) return '样板参照：尚未批量比对。选定样板后会自动测算它的时长、基频和语速。';
  return '上批所用样板：' + esc(r.sample) + '（' + esc(String(r.duration_s)) + ' 秒 · 有效语音 ' + esc(String(r.voiced_s)) + ' 秒 · 基频 ' + esc(String(r.f0 != null ? r.f0 : '—')) + ' Hz · 语速 ' + esc(String(r.rate)) + ' 字/秒 · 样板文本 ' + esc(String(r.chars)) + ' 字）';
}
function qseedProgressHtml() {
  const q = S.qseed, job = q.job;
  if (q.loading) return '<span class="nr-seedstatus is-loading"><span class="nr-led nr-led--warn nr-led--pulse nr-led--sm"></span><span>正在读取样板与本书信息…</span></span>';
  if (!job) return '<span class="nr-seedstatus"><span class="nr-led nr-led--off nr-led--sm"></span><span>准备就绪：选好样板、样板文本和测试文本后开始</span></span>';
  const running = job.status === 'running';
  const cls = running ? 'is-loading' : (job.status === 'done' ? 'is-ok' : (job.status === 'cancelled' ? '' : 'is-err'));
  const led = running ? 'warn' : (job.status === 'done' ? 'ok' : (job.status === 'cancelled' ? 'off' : 'err'));
  const pct = job.total ? Math.round((job.done || 0) * 100 / job.total) : 0;
  return '<div class="nr-qseed-prog"><div class="nr-qseed-prog__row"><span class="nr-seedstatus ' + cls + '" role="status" aria-live="polite"><span class="nr-led nr-led--' + led + (running ? ' nr-led--pulse' : '') + ' nr-led--sm"></span><span>' + esc(job.message || (running ? '批量合成中…' : '')) + '</span></span><span class="nr-qseed-prog__num">' + (job.done || 0) + '/' + (job.total || 0) + '</span></div>' +
    '<div class="nr-qseed-prog__bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '"><i style="width:' + pct + '%"></i></div></div>';
}
function qseedScoreCls(s) { return s >= 85 ? 'is-great' : (s >= 75 ? 'is-good' : (s >= 65 ? 'is-mid' : 'is-low')); }
function qseedResultsSig(job) {
  const info = seedInfoValid();
  const curSeed = info ? info.seed : '';
  if (!job) return 'none|' + curSeed;
  const items = job.items || [];
  return [job.job_id, job.status, curSeed, items.map(function (it) {
    return [it.seed, it.score == null ? '-' : it.score, it.error ? 'e' : '', it.url || ''].join(':');
  }).join(',')].join('|');
}
function qseedResultsHtml() {
  const job = S.qseed.job;
  if (!job) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">批量试听结果会显示在这里，并按与样板的相似度排序</div></div>';
  if (job.status === 'error') return '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>' + esc(job.error || job.message || '上一批任务失败，已作废，不展示旧结果') + '</span></div>';
  if (job.status === 'cancelled') return '<div class="nr-hint">上一批任务已停止，结果未完成；请重新开始批量筛选。</div>';
  const items = (job.items || []).slice();
  if (!items.length) {
    if (job.status === 'running') return '<div class="nr-hint">正在等待第一条合成结果…</div>';
    if (job.error) return '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>' + esc(job.error) + '</span></div>';
    return '<div class="nr-hint">没有返回试听音频</div>';
  }
  const info = seedInfoValid();
  const good = items.filter(function (x) { return x.error == null && x.score != null; }).sort(function (a, b) { return (Number(b.score) - Number(a.score)) || (Number(a.seed) - Number(b.seed)); });
  const bad = items.filter(function (x) { return x.error != null || x.score == null; });
  const rows = [];
  good.forEach(function (it, idx) {
    const rank = it.rank || (idx + 1);
    const s = Number(it.score) || 0;
    const isCur = !!(info && Number(info.seed) === Number(it.seed));
    const isDef = !!(info && Number(info.default_seed) === Number(it.seed));
    const busy = S.seed.selecting != null;
    let badges = '';
    if (rank === 1) badges += '<span class="nr-tag nr-tag--ok">首选</span>';
    if (isCur) badges += '<span class="nr-tag nr-tag--seed">当前使用中</span>';
    if (isDef) badges += '<span class="nr-tag">默认</span>';
    if (it.pitch_ok === false) badges += '<span class="nr-tag nr-tag--err" title="基频偏离本节音色判定范围，仅检测告警，不重合成、不换种子">音高越界</span>';
    const sc = it.scores || {};
    const metas = [];
    metas.push('基频 ' + (it.f0 != null ? esc(String(it.f0)) + ' Hz' : '—') + (sc.f0_diff_st != null ? '（与样板差 ' + esc(String(sc.f0_diff_st)) + ' 半音）' : ''));
    metas.push('音色 ' + (sc.timbre_score != null ? esc(String(sc.timbre_score)) + ' 分' : '—'));
    metas.push('语速 ' + (it.rate != null ? esc(String(it.rate)) + ' 字/秒' : '—') + (sc.rate_rel != null ? '（偏 ' + Math.round(Number(sc.rate_rel) * 100) + '%）' : ''));
    metas.push('时长 ' + (it.duration_s != null ? esc(String(it.duration_s)) + ' 秒' : '—'));
    rows.push('<div class="nr-qseedres ' + qseedScoreCls(s) + '"><div class="nr-qseedres__head">' +
      '<span class="nr-qseedres__rank" title="相似度排名">#' + rank + '</span>' +
      '<span class="nr-qseedres__score">' + esc(String(it.score)) + '<small>相似度</small></span>' +
      '<span class="nr-qseedres__seed">种子 ' + esc(String(it.seed)) + '</span>' + badges +
      '<span class="nr-spacer"></span>' +
      '<button class="nr-btn ' + (isCur ? 'nr-btn--secondary' : 'nr-btn--primary') + ' nr-btn--sm" data-action="qseed-use" data-seed="' + esc(String(it.seed)) + '"' + (isCur || busy ? ' disabled' : '') + '>' +
      (S.seed.selecting === it.seed ? '<span class="nr-spin"></span>设置中…' : (isCur ? '当前使用中' : '使用此种子')) + '</button></div>' +
      '<div class="nr-qseedres__meta">' + metas.join(' · ') + '</div>' +
      '<audio controls preload="none" data-qseed-audio="1" data-src="' + esc(it.url) + '" src="' + esc(it.url) + '"></audio></div>');
  });
  bad.forEach(function (it) {
    rows.push('<div class="nr-qseedres is-error"><div class="nr-qseedres__head"><span class="nr-qseedres__seed">种子 ' + esc(String(it.seed)) + '</span><span class="nr-tag nr-tag--err">合成失败</span></div><div class="nr-qseedres__err">' + esc(it.error || '（未返回音频）') + '</div></div>');
  });
  return '<div class="nr-qseedresults">' + rows.join('') + '</div>';
}
function captureQseedAudio() {
  const m = $('qseedModal'); if (!m) return null;
  const a = Array.from(m.querySelectorAll('audio')).find(function (x) { return !x.paused && !x.ended && x.dataset && x.dataset.src; });
  if (!a) return null;
  return { src: a.dataset.src, t: a.currentTime || 0 };
}
function restoreQseedAudio(root, p) {
  if (!p || !root) return;
  const a = Array.from(root.querySelectorAll('audio')).find(function (x) { return x.dataset && x.dataset.src === p.src; });
  if (!a) return;
  try { a.currentTime = p.t || 0; a.play().catch(function () {}); } catch (e) {}
}
function pauseAllQseedAudio(except) {
  const m = $('qseedModal'); if (!m) return;
  m.querySelectorAll('audio').forEach(function (a) { if (a !== except) { try { a.pause(); } catch (e) {} } });
}
function updateQseedDynamic() {
  const m = $('qseedModal'); if (!m || !S.qseed.open) return;
  const q = S.qseed;
  const loadingEl = $('qseedLoading');
  if (loadingEl) {
    loadingEl.hidden = !(q.loading || q.loadError);
    loadingEl.innerHTML = q.loading ? '<span class="nr-seedstatus is-loading"><span class="nr-led nr-led--warn nr-led--pulse nr-led--sm"></span><span>正在读取样板与本书信息…</span></span>'
      : (q.loadError ? '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>读取失败：' + esc(q.loadError) + '</span></div>' : '');
  }
  const running = !!(q.job && q.job.status === 'running');
  const busy = !!(q.starting || q.uploading || running);
  const sel = $('qseedSample');
  if (sel) {
    const sig = (q.samples || []).map(function (x) { return x.name + '|' + (x.ref_text || '').length; }).join('§');
    if (sel.dataset.sig !== sig) {
      sel.dataset.sig = sig;
      sel.innerHTML = (q.samples || []).length ? q.samples.map(function (x) {
        return '<option value="' + esc(x.name) + '">' + esc(x.name) + '（' + esc(fmtSize(x.size)) + '）' + (x.ref_text ? ' · 已存样板文本' : '') + '</option>';
      }).join('') : '<option value="">样本目录里还没有音频文件</option>';
    }
    if (sel.value !== (q.sample || '')) sel.value = q.sample || '';
    sel.disabled = !!busy;
  }
  const dirEl = $('qseedSampleDir'); if (dirEl) dirEl.textContent = q.samplesDir || '';
  const ra = $('qseedRefAudio');
  if (ra) {
    const want = q.sample ? '/api/seed/sample/audio?name=' + encodeURIComponent(q.sample) : '';
    if (ra.dataset.src !== want) {
      ra.dataset.src = want;
      if (want) { ra.src = want; ra.hidden = false; } else { ra.removeAttribute('src'); ra.hidden = true; }
    }
  }
  // 样板文本：只读展示（来自样板元数据），不允许把样板文本当测试文本
  const sampleItem = qseedSampleItem();
  const hasRefText = !!(sampleItem && sampleItem.ref_text);
  const rtv = $('qseedRefTextView');
  if (rtv) {
    rtv.textContent = hasRefText ? sampleItem.ref_text : '（该样板还没有登记样板文本）';
    rtv.classList.toggle('is-empty', !hasRefText);
  }
  const rts = $('qseedRefSource');
  if (rts) rts.textContent = hasRefText ? ('样板文本来源：' + (sampleItem.ref_source || '未标注出处') + ' · 只用于校准样板语速，不参与朗读') : '样板文本只作只读展示，用于校准样板语速。';
  const regBox = $('qseedRefRegBox');
  if (regBox) regBox.hidden = hasRefText || busy;
  const reg = $('qseedRefRegister'); if (reg && document.activeElement !== reg) reg.value = q.refRegister || '';
  const regBtn = $('btnQseedSaveRef');
  if (regBtn) { regBtn.disabled = !!busy || !String(q.refRegister || '').trim(); }
  // 测试文本 + 来源版本
  const tt = $('qseedTestText'); if (tt && document.activeElement !== tt) tt.value = q.testText || '';
  if (tt) tt.disabled = !!busy;
  const ttc = $('qseedTestCount');
  if (ttc) { const n = (q.testText || '').length, mx = q.defaults.test_max_chars || 200; ttc.textContent = n + '/' + mx; ttc.className = 'nr-seedcounter' + (n > mx ? ' is-err' : (n >= mx - 10 ? ' is-warn' : '')); }
  const verSel = $('qseedTestVersion');
  if (verSel) {
    const vs = q.testVersions && q.testVersions.length ? q.testVersions : [{ id: S.bid, title: (q.book && q.book.title) || S.bid, path: (q.book && q.book.source) || '', current: true }];
    const sig = vs.map(function (x) { return x.id + '|' + x.title + '|' + (x.path || ''); }).join('§');
    if (verSel.dataset.sig !== sig) {
      verSel.dataset.sig = sig;
      verSel.innerHTML = vs.map(function (x) {
        return '<option value="' + esc(x.id) + '">' + esc(x.title || x.id) + (x.current ? '（当前打开的书 / 1000字挡位底本）' : '（同书另一版本 · 需你确认才切换）') + '</option>';
      }).join('');
    }
    const want = vs.some(function (x) { return x.id === q.testVersion; }) ? q.testVersion : (vs[0] && vs[0].id) || '';
    if (verSel.value !== want) verSel.value = want;
    verSel.disabled = !!busy;
  }
  const tmeta = $('qseedTestMeta');
  if (tmeta) {
    if (q.testLoading) tmeta.textContent = '正在从本书载入测试文本…';
    else if (q.testMeta && q.testMeta.book_title) {
      const tm = q.testMeta;
      if (tm.source === 'sample_bound') {
        tmeta.textContent = '测试文本版本：《' + tm.book_title + '》' + (tm.source_label || '') + ' · 来源文件：' + (tm.book_source || '—') + ' · 与样本15秒样板文本为同一段原文';
      } else {
        tmeta.textContent = '测试文本版本：《' + tm.book_title + '》' + (tm.is_current_book ? '（当前书 / 1000字挡位底本）' : '（用户确认切换的版本）') +
          ' · 来源文件：' + (tm.book_source || '—') + ' · 第 ' + (tm.chapter || '—') + ' 章「' + (tm.title || '') + '」的' + (tm.source_label || (tm.source === 'script' ? '切段稿' : '原文')) +
          ' · 可朗读 ' + (tm.chars || 0) + ' 字';
      }
    } else if (q.testMeta && q.testMeta.source === 'manual') tmeta.textContent = '手动编辑（' + (q.testMeta.chars || 0) + ' 字）';
    else if (q.testMeta && q.testMeta.source === 'job') tmeta.textContent = '上次任务使用的测试文本（' + (q.testMeta.chars || 0) + ' 字）';
    else tmeta.textContent = '需载入当前小说版本的真实原文段落；建议 60~120 字，最多 200 字';
  }
  const ovl = qseedTestOverlap();
  const warnEl = $('qseedTestWarn');
  if (warnEl) {
    warnEl.hidden = !(ovl.same || ovl.overlap);
    warnEl.classList.toggle('is-ok', !!ovl.same);
    warnEl.innerHTML = ovl.same
      ? icon('check-circle', 13) + '<span>样板文本与测试文本同为第9023章/《白洁.txt》引子开头这一段原文（已确认），将按该段合成测试。</span>'
      : (ovl.overlap ? icon('alert-triangle', 13) + '<span>提醒：测试文本开头与样板文本重合较多，请确认这是你选定的原文段落。</span>' : '');
  }
  const fixed = $('qseedFixed'); if (fixed) fixed.innerHTML = qseedFixedHtml();
  const cnt = $('qseedCount'); if (cnt) { if (document.activeElement !== cnt) cnt.value = q.count; cnt.disabled = !!busy; }
  const lo = q.defaults.seed_min || 10, hi = q.defaults.seed_max || 20, cur = parseInt(q.count, 10) || 0;
  const dec = $('qseedCountDec'), inc = $('qseedCountInc');
  if (dec) dec.disabled = !!busy || cur <= lo;
  if (inc) inc.disabled = !!busy || cur >= hi;
  const chint = $('qseedCountHint'); if (chint) chint.textContent = '每批随机 ' + lo + '~' + hi + ' 个种子，只变化种子；当前 ' + (cur || '—') + ' 个';
  const btnLoad = $('btnQseedLoadTest'); if (btnLoad) btnLoad.disabled = !!busy || !!q.testLoading;
  const btnUp = $('btnQseedUpload');
  if (btnUp) { btnUp.disabled = !!busy; btnUp.innerHTML = q.uploading ? '<span class="nr-spin"></span><span>上传中…</span>' : icon('upload', 12) + '<span>上传样板</span>'; }
  const btnStart = $('btnQseedStart');
  if (btnStart) {
    const screenRunning = !!(q.screen && q.screen.status === 'running');
    btnStart.disabled = !!(q.starting || running || screenRunning || q.loading || !q.sample || !hasRefText);
    btnStart.title = !hasRefText ? '请先登记该样板的样板文本' : (screenRunning ? '十批筛选进行中，等它结束或先停止' : '');
    btnStart.innerHTML = q.starting ? '<span class="nr-spin"></span><span>正在启动…</span>' : (running ? '<span class="nr-spin"></span><span>批量合成中 ' + (q.job.done || 0) + '/' + (q.job.total || 0) + '…</span>' : icon('zap', 12) + '<span>开始批量合成</span>');
  }
  const btnStop = $('btnQseedStop');
  if (btnStop) {
    btnStop.hidden = !running;
    btnStop.disabled = !!q.stopping;
    btnStop.innerHTML = q.stopping ? '<span class="nr-spin"></span><span>停止中…</span>' : icon('stop', 11) + '<span>停止</span>';
  }
  const errEl = $('qseedErr');
  if (errEl) { const msg = q.error || (q.job && q.job.status === 'error' ? (q.job.error || '批量试听失败') : ''); errEl.hidden = !msg; errEl.innerHTML = msg ? icon('alert-circle', 13) + '<span>' + esc(msg) + '</span>' : ''; }
  const stEl = $('qseedStatus'); if (stEl) stEl.innerHTML = qseedProgressHtml();
  const riEl = $('qseedRefInfo'); if (riEl) riEl.textContent = qseedRefInfoHtml();
  const resEl = $('qseedResults');
  if (resEl) {
    const sig = qseedResultsSig(q.job);
    if (resEl.dataset.sig !== sig) {
      const playing = captureQseedAudio();
      resEl.dataset.sig = sig;
      resEl.innerHTML = qseedResultsHtml();
      restoreQseedAudio(resEl, playing);
    }
  }
  const foot = $('qseedFootMeta'); if (foot) foot.innerHTML = qseedFootHtml();
  updateQseedDeepDynamic();
  updateQseedScreenDynamic();
}
function renderQseedModal() {
  const m = $('qseedModal'); if (!m || !S.qseed.open) return;
  const q = S.qseed;
  const title = S.book ? ((S.book.meta && (S.book.meta.display_title || S.book.meta.title)) || S.bid) : '';
  m.innerHTML = '<div class="nr-dialog nr-dialog--qseed" role="dialog" aria-modal="true" aria-labelledby="qseedTitle" tabindex="-1">' +
    '<div class="nr-dialog__head"><h3 class="nr-dialog__title" id="qseedTitle">快速找种子（样板比对）</h3><span class="nr-dialog__meta" title="' + esc(title) + '">' + esc(title) + '</span><span class="nr-spacer"></span><button class="nr-iconbtn nr-iconbtn--sm" data-action="close-qseed" aria-label="关闭快速找种子" data-tip="关闭">' + icon('x', 13) + '</button></div>' +
    '<div class="nr-dialog__body">' +
      '<div id="qseedLoading" class="nr-hint" hidden></div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('waveform', 13) + '① 样板音频（提供目标音色与语速参照）</div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">样板</span><select id="qseedSample" class="nr-select nr-qseed-grow" data-change="qseed-sample" aria-label="选择样板音频"></select><button id="btnQseedUpload" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="qseed-upload">上传样板</button><input type="file" id="qseedSampleFile" class="nr-offscreen" accept=".mp3,.wav,.m4a,.flac,.ogg,.aac,.wma" tabindex="-1" aria-hidden="true" data-change="qseed-sample-file"></div>' +
        '<div class="nr-seedrow"><audio id="qseedRefAudio" controls preload="metadata" data-qseed-audio="1" hidden></audio></div>' +
        '<div class="nr-seedgroup__hint">样本目录：<span id="qseedSampleDir"></span>。样板只用于和候选种子合成结果做比对，不会改动原文件。</div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('edit', 13) + '② 样板文本（只读展示 · 仅校准样板语速，不参与朗读）</div>' +
        '<div id="qseedRefTextView" class="nr-qseed-readonly"></div>' +
        '<div id="qseedRefSource" class="nr-seedgroup__hint nr-mt4"></div>' +
        '<div id="qseedRefRegBox" class="nr-mt6" hidden><textarea id="qseedRefRegister" class="nr-textarea" rows="2" maxlength="400" placeholder="该样板还没有登记样板文本；首次登记后改为只读展示……" aria-label="登记样板文本"></textarea><div class="nr-seedrow nr-seedrow--end"><button id="btnQseedSaveRef" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="qseed-save-ref">' + icon('check', 11) + '<span>登记样板文本</span></button></div></div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('file-text', 13) + '③ 测试文本（与样板文本同段 · 第9023章/《白洁.txt》引子开头）</div>' +
        '<div id="qseedTestMeta" class="nr-seedgroup__hint nr-mt4"></div>' +
        '<textarea id="qseedTestText" class="nr-textarea nr-mt4" rows="4" maxlength="200" placeholder="测试文本……" aria-label="测试文本"></textarea>' +
        '<div class="nr-seedrow nr-seedrow--end"><span id="qseedTestCount" class="nr-seedcounter">0/200</span></div>' +
        '<div id="qseedTestWarn" class="nr-qseed-warn" role="alert" hidden></div>' +
        '<div class="nr-seedgroup__hint">测试文本与样板文本同为第9023章原文（《白洁.txt》引子开头、与15秒样板一致），不再使用《少妇白洁》多字异文；批量时只变化种子，音色、文本和其他合成参数保持不变。</div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('sliders', 13) + '④ 固定参数（只变化采样种子）</div><div id="qseedFixed"></div></div>' +
      '<div class="nr-seedgroup" id="qsDeepGroup"><div class="nr-seedgroup__title">' + icon('waveform', 13) + '⑤ 15秒样板深度分析（第一条原则：先分析并确认基准，才允许批量筛选）</div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">当前样板</span><span id="qsDeepSample" class="nr-hint"></span><span class="nr-spacer"></span>' +
          '<button id="btnQsDeepAnalyze" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="qs-deep-analyze">' + icon('search', 12) + '<span>分析 / 重新分析样板</span></button>' +
          '<button id="btnQsDeepConfirm" class="nr-btn nr-btn--primary nr-btn--sm" data-action="qs-deep-confirm">' + icon('check', 12) + '<span>确认样板基准，允许批量筛选</span></button></div>' +
        '<div id="qsDeepStatus" class="nr-mt6"></div>' +
        '<div id="qsDeepErr" class="nr-inlineerr" role="alert" hidden></div>' +
        '<div id="qsDeepBody" class="nr-qscreen-analysis"></div>' +
        '<div class="nr-seedgroup__hint">深度分析可复用于任意样板与小说：逐段/逐句时间映射、基频轮廓与微抖动、滑升滑降事件、共振峰 F1~F3、频谱质心/滚降/平坦度、HNR/过零率/噪声底、语气轻重动态范围、停顿节奏、四等分情绪演变、波形统计。未分析或未确认时，后端拒绝启动任何批量合成。</div>' +
      '</div>' +
      '<div class="nr-seedgroup" id="qscreenGroup"><div class="nr-seedgroup__title">' + icon('list', 13) + '⑥ 十批筛选 · 逐级精筛（每批取前三 → 多级精筛 → 最终只突出保留候选）</div>' +
        '<div class="nr-qscreen-cfg">' +
          '<label class="nr-qscreen-field"><span>每批种子数（10~20）</span><input id="qscreenPerBatch" type="number" min="10" max="20" step="1" data-change="qscreen-cfg" data-field="per_batch" aria-label="每批种子数量"></label>' +
          '<label class="nr-qscreen-field"><span>批数（最多10）</span><input id="qscreenBatches" type="number" min="1" max="10" step="1" data-change="qscreen-cfg" data-field="batch_count" aria-label="批数"></label>' +
          '<label class="nr-qscreen-field"><span>最后保留几个</span><input id="qscreenFinal" type="number" min="1" max="20" step="1" data-change="qscreen-cfg" data-field="final_keep" aria-label="最后保留数量"></label>' +
          '<span class="nr-qseed-chip">基准方向 <b>2号种子 1441136385</b></span>' +
        '</div>' +
        '<div class="nr-seedgroup__hint">沿用 ①~④ 的样板、同段测试文本、音色、模型和情绪，只变化种子。批次以 2 号种子邻域逐批扩大（第1批 ±11，第2批 ±30 … 第10批全范围探索）。每批按联合分取前三，再逐级精筛到最终保留数；终选候选默认置顶试听，全部批次与淘汰原因可展开查看。</div>' +
        '<div class="nr-qseed-fixed" id="qscreenFixedParams">' +
          '<span class="nr-qseed-chip">十批生成参数 <b>temperature 0.92 · top_p 0.98 · top_k 50 · repetition_penalty 1.05 · max_seconds 60</b></span>' +
          '<span class="nr-qseed-chip">code_predictor <b>默认（不显式发送）</b></span>' +
          '<span class="nr-qseed-chip">声纹边界 <b>serena 预置声纹，非样板声纹克隆</b></span>' +
        '</div>' +
        '<div class="nr-seedgroup__hint">十批筛选仅生成后对比：模型只接收固定采样参数与种子，不传 ref_audio/speed，也不发送 instructions；样板仅用于生成后的波形与声学特征对比。</div>' +
        '<div class="nr-seedrow"><button id="btnQscreenStart" class="nr-btn nr-btn--primary nr-btn--sm" data-action="qscreen-start">' + icon('zap', 12) + '<span>开始十批筛选</span></button><button id="btnQscreenStop" class="nr-btn nr-btn--danger nr-btn--sm" data-action="qscreen-stop" hidden>' + icon('stop', 11) + '<span>停止筛选</span></button></div>' +
        '<div id="qscreenStatus" class="nr-mt6"></div>' +
        '<div id="qscreenErr" class="nr-inlineerr" role="alert" hidden></div>' +
        '<div id="qscreenFunnel" class="nr-qscreen-funnel"></div>' +
        '<div id="qscreenResults" class="nr-qscreen-results"></div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('zap', 13) + '⑦ 单批快速合成（保留原功能·每批 10~20 个）</div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">每批数量</span><div class="nr-stepper"><button id="qseedCountDec" data-action="qseed-count" data-delta="-1" aria-label="减少随机种子数量">−</button><input id="qseedCount" type="number" min="10" max="20" step="1" value="' + esc(q.count) + '" aria-label="每批随机种子数量"><button id="qseedCountInc" data-action="qseed-count" data-delta="1" aria-label="增加随机种子数量">+</button></div><span id="qseedCountHint" class="nr-hint"></span></div>' +
        '<div class="nr-seedrow"><button id="btnQseedStart" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="qseed-start">' + icon('zap', 12) + '<span>开始单批合成</span></button><button id="btnQseedStop" class="nr-btn nr-btn--danger nr-btn--sm" data-action="qseed-stop" hidden>' + icon('stop', 11) + '<span>停止</span></button></div>' +
        '<div id="qseedStatus" class="nr-mt6"></div>' +
        '<div id="qseedErr" class="nr-inlineerr" role="alert" hidden></div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('headphones', 13) + '⑧ 最近单批试听结果（按联合分排序）</div>' +
        '<div id="qseedRefInfo" class="nr-seedgroup__hint"></div>' +
        '<div id="qseedResults" class="nr-qseedresults"></div>' +
        '<div class="nr-seedgroup__hint">联合分 = 多特征 75%（基频中心 25%、基频轮廓 15%、音高稳定 10%、音色 20%、语速 10%、停顿节奏 20%）+ 对齐后波形重叠 25%（分帧相位校准相关 65% + 逐点误差 35%）。只有逐点数字波形完全一致才代表信号完全相同；合成目标是波形高度接近且听觉一致，最终请以试听为准。</div>' +
      '</div>' +
    '</div>' +
    '<div class="nr-dialog__foot"><span id="qseedFootMeta" class="nr-seedfootbar">' + qseedFootHtml() + '</span><span class="nr-spacer"></span><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="close-qseed">关闭</button></div>' +
    '</div>';
  updateQseedDynamic();
}
function applyQseedSampleText() {
  const q = S.qseed;
  const it = qseedSampleItem();
  if (!it) { q.refText = ''; q.refSource = ''; return; }
  q.refText = it.ref_text || '';
  q.refSource = it.ref_source || '';
  q.refRegister = '';
  saveLS('nr_qseed_sample', q.sample);
  // 用户最终确认：测试文本与样板文本使用同一段原文（第9023章 / 《白洁.txt》引子开头）
  if (q.refText) {
    q.testText = q.refText;
    q.testMeta = {
      source: 'sample_bound',
      chapter: '引子',
      title: '前言（引子开头）',
      source_label: '样板对应原文（与样板文本同段）',
      chars: String(q.refText).replace(/[^\u4e00-\u9fffA-Za-z0-9]/g, '').length,
      book_id: '白洁_3e7272c3',
      book_title: '白洁（第9023章）',
      book_source: 'I:\\sekuquanshuzhishiku\\docs\\色酷全书\\B\\白洁.txt',
      is_current_book: false
    };
  }
}
function onQseedSampleChange(name) {
  const q = S.qseed;
  if (q.starting || q.uploading || (q.job && q.job.status === 'running')) return;
  q.sample = name || '';
  q.error = '';
  applyQseedSampleText();
  q.sampleProfile = null; q.analysisError = '';
  updateQseedDynamic();
  loadQseedSampleProfile(q.token);
}
async function saveQseedRefRegistration() {
  const q = S.qseed;
  if (!q.sample || q.uploading) return;
  const t = String(q.refRegister || '').trim();
  if (!t) { q.error = '请先填写样板文本'; updateQseedDynamic(); return; }
  q.uploading = true; q.error = '';
  try {
    const r = await api('/api/seed/sample/text', { method: 'POST', body: { sample: q.sample, ref_text: t } });
    q.samples = r.items || q.samples;
    applyQseedSampleText();
    toast('样板文本已登记（只读展示）', 'success');
  } catch (e) { q.error = '登记样板文本失败：' + e.message; toast(q.error, 'error'); }
  q.uploading = false;
  updateQseedDynamic();
}
async function onQseedVersionChange(bid) {
  const q = S.qseed;
  if (!bid || bid === q.testVersion) return;
  const v = (q.testVersions || []).find(function (x) { return x.id === bid; });
  if (bid !== S.bid) {
    const ok = await confirmDlg({
      title: '切换测试底本到《' + ((v && v.title) || bid) + '》？',
      body: '当前 1000 字挡位底本仍是已打开的《' + ((q.book && q.book.title) || S.bid) + '》。切换后测试文本将从你选择的这个版本载入，且会标明来源版本；不会修改书库或已合成成品。',
      okText: '用这个版本测试'
    });
    if (!ok) { updateQseedDynamic(); return; }
  }
  q.testVersion = bid;
  updateQseedDynamic();
  await loadQseedTestText(true);
}
async function loadQseedTestText(force) {
  const q = S.qseed, bid = S.bid;
  if (!bid) return;
  if (!force && q.testText) return;
  q.testLoading = true; q.error = '';
  updateQseedDynamic();
  try {
    let url = '/api/book/' + encodeURIComponent(bid) + '/quickseed/testtext?';
    if (q.testVersion && q.testVersion !== bid) {
      // 切换到用户确认的样板对应版本（白洁.txt）：不跳过样板句，测试文本就是该版引子/正文开头
      url += 'source_bid=' + encodeURIComponent(q.testVersion);
    } else {
      url += 'sample=' + encodeURIComponent(q.sample || '');
    }
    const r = await api(url);
    if (S.bid !== bid || !q.open) { q.testLoading = false; return; }
    q.testText = r.text || '';
    q.testMeta = { chapter: r.chapter, title: r.title, source: r.source, source_label: r.source_label, chars: r.chars, book_id: r.book_id, book_title: r.book_title, book_source: r.book_source, is_current_book: r.is_current_book };
    q.testLoading = false;
    updateQseedDynamic();
  } catch (e) {
    if (S.bid !== bid) return;
    q.testLoading = false;
    q.error = '载入测试文本失败：' + e.message;
    updateQseedDynamic();
  }
}
function clampQseedCount() {
  const q = S.qseed;
  const lo = q.defaults.seed_min || 10, hi = q.defaults.seed_max || 20;
  let c = parseInt(q.count, 10);
  if (!(c >= lo)) c = lo;
  if (c > hi) c = hi;
  q.count = String(c);
  return c;
}
async function loadQseedState(token) {
  const q = S.qseed, bid = S.bid;
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/quickseed');
    if (token !== q.token || !q.open || S.bid !== bid) return;
    q.loading = false; q.loadError = '';
    q.defaults = Object.assign({}, q.defaults, r.defaults || {});
    q.samples = r.samples || [];
    q.samplesDir = r.samples_dir || '';
    q.voice = r.voice || ''; q.voiceLabel = r.voice_label || ''; q.engine = r.engine || ''; q.modelLabel = r.model_label || '';
    q.book = r.book || { id: bid, title: '', source: '' };
    q.testVersions = r.test_versions || [];
    // 用户已确认：样板对应底本为《白洁.txt》版本（第9023章/引子开头段落），默认选中该版本；默认不选当前《少妇白洁》多字异文
    if (!q.testVersion || !q.testVersions.some(function (x) { return x.id === q.testVersion; })) {
      const chosen = (q.testVersions || []).find(function (x) { return !x.current && /^白洁$/.test(String(x.title || '').replace(/\s/g, '')); });
      q.testVersion = chosen ? chosen.id : bid;
    }
    q.job = r.job && r.job.job_id ? r.job : null;
    const names = q.samples.map(function (x) { return x.name; });
    if (!q.sample || names.indexOf(q.sample) < 0) {
      const ls = readLS('nr_qseed_sample', '');
      q.sample = names.indexOf(ls) >= 0 ? ls : (names.find(function (n) { return n.indexOf('3到18') >= 0; }) || names[0] || '');
    }
    applyQseedSampleText();
    clampQseedCount();
    // 只有已完成且未作废的任务才沿用它的测试文本；作废/失败任务不沿用
    if (q.job && q.job.status === 'done' && q.job.params && q.job.params.test_text && !q.testText) {
      q.testText = q.job.params.test_text;
      q.testMeta = { source: 'job', chars: q.job.params.test_chars || 0 };
    }
    updateQseedDynamic();
    if (!q.testText) loadQseedTestText(false);
    await loadQseedScreen(token);
    await loadQseedSampleProfile(token);
    if (q.job && q.job.status === 'running') startQseedPoll();
  } catch (e) {
    if (token !== q.token || !q.open) return;
    q.loading = false; q.loadError = e.message;
    updateQseedDynamic();
  }
}
function stopQseedPoll() {
  const q = S.qseed;
  if (q.pollTimer) { clearInterval(q.pollTimer); q.pollTimer = null; }
}
function startQseedPoll() {
  const q = S.qseed;
  stopQseedPoll();
  const job = q.job;
  if (!job || !job.job_id || job.status !== 'running') return;
  const bid = S.bid, jid = job.job_id;
  q.pollTimer = setInterval(async function () {
    if (!q.open || S.bid !== bid) { stopQseedPoll(); return; }
    try {
      const r = await api('/api/book/' + encodeURIComponent(bid) + '/quickseed?job=' + encodeURIComponent(jid));
      if (!q.open || S.bid !== bid || !q.job || q.job.job_id !== jid) return;
      const prevStatus = q.job.status;
      if (r.job && r.job.job_id === jid) {
        q.job = r.job;
        q.voice = r.voice || q.voice; q.voiceLabel = r.voice_label || q.voiceLabel;
        q.engine = r.engine || q.engine; q.modelLabel = r.model_label || q.modelLabel;
        updateQseedDynamic();
        if (r.job.status !== 'running') {
          stopQseedPoll();
          if (prevStatus === 'running') {
            if (r.job.status === 'done') toast('批量试听完成，已按相似度排序', 'success');
            else if (r.job.status === 'cancelled') toast('已停止批量试听', 'info');
            else if (r.job.status === 'error') toast('批量试听失败：' + (r.job.error || ''), 'error');
          }
        }
      }
    } catch (e) { /* 网络抖动时下一轮再取 */ }
  }, 1200);
}
async function uploadQseedSample(file) {
  const q = S.qseed;
  if (!file || q.uploading) return;
  q.uploading = true; q.error = '';
  updateQseedDynamic();
  try {
    const fd = new FormData();
    fd.append('file', file);
    const r = await fetch('/api/seed/sample/upload', { method: 'POST', body: fd });
    const d = await r.json().catch(function () { return null; });
    if (!r.ok || (d && d.error)) throw new Error((d && d.error) || ('HTTP ' + r.status));
    q.samples = d.items || q.samples;
    q.sample = (d.item && d.item.name) || q.sample;
    q.refText = '';
    saveLS('nr_qseed_sample', q.sample);
    toast('样板已上传：' + q.sample, 'success');
  } catch (e) {
    q.error = '上传样板失败：' + e.message;
    toast(q.error, 'error');
  }
  q.uploading = false;
  updateQseedDynamic();
}
async function startQseedBatch() {
  const q = S.qseed, bid = S.bid;
  if (!bid || q.starting || (q.job && q.job.status === 'running')) return;
  if (!q.sample) { q.error = '请先选择或上传样板音频'; updateQseedDynamic(); toast(q.error, 'warning'); return; }
  const sampleItem = qseedSampleItem();
  if (!q.refText || !String(q.refText).trim()) {
    q.error = '该样板还没有登记样板文本';
    updateQseedDynamic(); toast(q.error, 'warning');
    return;
  }
  const testText = String(q.testText || '').trim();
  const maxTest = q.defaults.test_max_chars || 200;
  if (!testText) {
    q.error = '请先填写测试文本（应与样板文本同为第9023章原文这一段）';
    updateQseedDynamic(); toast(q.error, 'warning');
    const el = $('qseedTestText'); if (el) el.focus();
    return;
  }
  if (testText.length > maxTest) { q.error = '测试文本请控制在 ' + maxTest + ' 字以内'; updateQseedDynamic(); toast(q.error, 'warning'); return; }
  const c = clampQseedCount();
  q.starting = true; q.error = '';
  updateQseedDynamic();
  try {
    const body = { sample: q.sample, ref_text: q.refText, test_text: testText, count: c };
    if (q.testMeta && q.testMeta.book_title) {
      body.test_book_title = q.testMeta.book_title;
      body.test_book_source = q.testMeta.book_source || '';
      body.test_is_current_book = !!q.testMeta.is_current_book;
    }
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/quickseed/start', { method: 'POST', body: body });
    if (S.bid !== bid || !q.open) return;
    q.starting = false;
    q.job = r.job;
    q.voice = r.voice || q.voice; q.voiceLabel = r.voice_label || q.voiceLabel;
    q.engine = r.engine || q.engine; q.modelLabel = r.model_label || q.modelLabel;
    updateQseedDynamic();
    startQseedPoll();
    toast('已开始批量合成 ' + c + ' 个种子，只变化种子、其余参数固定', 'info');
  } catch (e) {
    q.starting = false;
    q.error = e.message;
    toast('开始失败：' + e.message, 'error');
    updateQseedDynamic();
  }
}
async function stopQseedBatch() {
  const q = S.qseed, bid = S.bid;
  if (!bid || q.stopping || !q.job || q.job.status !== 'running') return;
  q.stopping = true; updateQseedDynamic();
  try {
    await api('/api/book/' + encodeURIComponent(bid) + '/quickseed/stop', { method: 'POST', body: {} });
    toast('已请求停止，等当前这条合成结束', 'info');
  } catch (e) {
    toast('停止失败：' + e.message, 'error');
  }
  q.stopping = false; updateQseedDynamic();
}
async function openQseedModal() {
  if (!S.bid) { toast('先从左侧打开一本书', 'warning'); return; }
  const q = S.qseed;
  if (q.open) return;
  q.open = true;
  const token = ++q.token;
  q.loading = true; q.loadError = ''; q.error = ''; q.job = null;
  q.screen = null; q.screenError = ''; q.screenStarting = false; q.screenStopping = false; q._screenCfgTouched = false;
  q.sampleProfile = null; q.analysisLoading = false; q.analysisConfirming = false; q.analysisError = '';
  q.uploading = false; q.starting = false; q.stopping = false;
  if (q.testBid !== S.bid) { q.testText = ''; q.testMeta = null; q.testBid = S.bid; }
  stopQseedPoll();
  stopQseedScreenPoll();
  renderQseedModal();
  showModalEl($('qseedModal'), '#qseedSample');
  await loadQseedState(token);
}
/* ---------------- 十批筛选 + 逐级精筛（页面链路） ---------------- */
function qscreenCfg() {
  const q = S.qseed, c = q.screenCfg || {};
  const d = q.screenDefaults || {};
  return {
    per_batch: clampNum(parseInt(c.per_batch, 10) || d.per_batch || 20, 10, 20),
    batch_count: clampNum(parseInt(c.batch_count, 10) || d.batch_count || 10, 1, 10),
    final_keep: clampNum(parseInt(c.final_keep, 10) || d.final_keep || 10, 1, 20),
    base_seed: Number(c.base_seed) || d.base_seed || 1441136385
  };
}
function qsDeepMetric(label, val) {
  return '<div class="nr-qd-metric"><span>' + esc(label) + '</span><b>' + esc(val == null || val === '' ? '—' : String(val)) + '</b></div>';
}
function qsDeepRender(sp) {
  if (!sp || !sp.exists || !sp.profile) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">该样板尚未分析。点“分析 / 重新分析样板”生成逐段、逐句、波形与语气深度基准。</div></div>';
  const p = sp.profile, r = p.rhythm || {}, f0 = p.f0 || {}, t = p.timbre || {}, it = p.intensity || {}, pe = p.pitch_events || {},
    ws = p.waveform_stats || {}, fm = t.formants || {}, cc = p.cut_check || {};
  let h = '<div class="nr-qd-head">' + (sp.confirmed ? '<span class="nr-tag nr-tag--ok">样板基准已确认</span>' : '<span class="nr-tag nr-tag--warn">分析完成 · 待确认</span>') +
    (sp.fresh === false ? ' <span class="nr-tag nr-tag--err">样板文件已变化，需重新分析</span>' : '') +
    ' <span class="nr-hint">分析时间：' + esc(sp.updated_at ? new Date(sp.updated_at * 1000).toLocaleString('zh-CN') : '—') + '</span></div>';
  h += '<div class="nr-qd-group"><div class="nr-qd-gtitle">起止、时长与切片核对</div><div class="nr-qd-grid">' +
    qsDeepMetric('切片总时长(秒)', r.clip_duration_s) + qsDeepMetric('有效语音起点(秒)', r.speech_onset_s) + qsDeepMetric('有效语音终点(秒)', r.speech_offset_s) +
    qsDeepMetric('语音跨度(秒)', r.speech_span_s) + qsDeepMetric('有效发声(秒)', r.active_speech_s) +
    qsDeepMetric('原文件3~18秒核对相关', cc.checked ? cc.correlation : '未核对') + qsDeepMetric('最佳对齐偏移(秒)', cc.checked ? cc.best_lag_s : '—') + '</div></div>';
  h += '<div class="nr-qd-group"><div class="nr-qd-gtitle">基频轮廓、微抖动与滑升滑降</div><div class="nr-qd-grid">' +
    qsDeepMetric('中位基频(Hz)', f0.median_hz) + qsDeepMetric('均值(Hz)', f0.mean_hz) + qsDeepMetric('P10~P90(Hz)', f0.p10_hz != null ? f0.p10_hz + '~' + f0.p90_hz : null) +
    qsDeepMetric('基频离散(半音)', f0.std_st) + qsDeepMetric('微抖动(半音)', f0.jitter_st) + qsDeepMetric('全句跨度(半音)', f0.range_st) +
    qsDeepMetric('线性趋势(半音/秒)', f0.slope_st_per_s) + qsDeepMetric('上升事件(次)', pe.rise_count != null ? pe.rise_count + '（最大+' + pe.max_rise_st + '）' : null) +
    qsDeepMetric('下降事件(次)', pe.fall_count != null ? pe.fall_count + '（最大-' + pe.max_fall_st + '）' : null) + qsDeepMetric('相邻步进均值(半音)', pe.mean_abs_step_st) + '</div>' +
    '<div class="nr-qd-sub">16 点相对基频轮廓（半音）：' + esc((f0.contour16 || []).join(' / ') || '—') + '</div></div>';
  h += '<div class="nr-qd-group"><div class="nr-qd-gtitle">停顿、节奏与语速</div><div class="nr-qd-grid">' +
    qsDeepMetric('停顿次数', r.pause_count) + qsDeepMetric('停顿总长(秒)', r.pause_total_s) + qsDeepMetric('停顿占比', r.pause_ratio != null ? Math.round(r.pause_ratio * 100) + '%' : null) +
    qsDeepMetric('语段数', r.phrase_count) + qsDeepMetric('段长变异系数', r.phrase_duration_cv) + qsDeepMetric('语段频率(段/秒)', r.phrase_rate_per_s) +
    qsDeepMetric('语速·跨度(字/秒)', r.rate_chars_per_s_span) + qsDeepMetric('语速·有效(字/秒)', r.rate_chars_per_s_active) + qsDeepMetric('每分钟字数', r.rate_chars_per_min) + '</div></div>';
  h += '<div class="nr-qd-group"><div class="nr-qd-gtitle">音色、共振峰、声门与噪声</div><div class="nr-qd-grid">' +
    qsDeepMetric('共振峰F1(Hz)', fm.f1_hz) + qsDeepMetric('共振峰F2(Hz)', fm.f2_hz) + qsDeepMetric('共振峰F3(Hz)', fm.f3_hz) +
    qsDeepMetric('频谱质心(Hz)', t.spectral_centroid_hz) + qsDeepMetric('频谱带宽(Hz)', t.spectral_bandwidth_hz) + qsDeepMetric('85%滚降(Hz)', t.spectral_rolloff85_hz) +
    qsDeepMetric('频谱平坦度', t.spectral_flatness) + qsDeepMetric('谐噪比HNR(dB)', t.hnr_db) + qsDeepMetric('过零率', t.zcr) + '</div></div>';
  h += '<div class="nr-qd-group"><div class="nr-qd-gtitle">语气轻重与动态</div><div class="nr-qd-grid">' +
    qsDeepMetric('弱读P10(dBFS)', it.weak_db) + qsDeepMetric('强读P90(dBFS)', it.strong_db) + qsDeepMetric('动态范围(dB)', it.dynamic_range_db) +
    qsDeepMetric('重音峰率(次/秒)', it.stress_peak_rate) + qsDeepMetric('幅度起伏系数', it.shimmer_cv) +
    qsDeepMetric('噪声底(dBFS)', it.noise_floor_db) + qsDeepMetric('信噪比(dB)', it.snr_db) + '</div></div>';
  h += '<div class="nr-qd-group"><div class="nr-qd-gtitle">整段波形统计</div><div class="nr-qd-grid">' +
    qsDeepMetric('峰值', ws.peak) + qsDeepMetric('总RMS', ws.rms) + qsDeepMetric('波峰因数(dB)', ws.crest_factor_db) + '</div>' +
    '<div class="nr-qd-env" title="16点响度包络">' + (ws.envelope16 || []).map(function (v) {
      const mx = Math.max.apply(null, (ws.envelope16 || [0.01]).concat([0.01]));
      return '<i style="height:' + Math.max(4, Math.round(Number(v) / mx * 48)) + 'px"></i>';
    }).join('') + '</div></div>';
  const phrases = p.phrase_details || [];
  if (phrases.length) {
    h += '<details class="nr-qd-det" open><summary>逐段（停顿分隔）测量：' + phrases.length + ' 段</summary><div class="nr-qd-tablewrap"><table class="nr-qd-table"><thead><tr><th>段</th><th>起止(秒)</th><th>时长</th><th>音量dB</th><th>基频中位/起→止(半音)</th><th>斜率(半音/秒)</th><th>微抖动</th></tr></thead><tbody>' +
      phrases.map(function (x) {
        return '<tr><td>' + esc(String(x.index)) + '</td><td>' + esc(x.start_s + '~' + x.end_s) + '</td><td>' + esc(String(x.dur_s)) + '</td><td>' + esc(String(x.rms_db)) + '</td><td>' + esc(x.f0_med_st + ' / ' + x.f0_start_st + '→' + x.f0_end_st) + '</td><td>' + esc(String(x.f0_slope_st_per_s)) + '</td><td>' + esc(String(x.f0_jitter_st)) + '</td></tr>';
      }).join('') + '</tbody></table></div></details>';
  }
  const clauses = p.clauses || [];
  if (clauses.length) {
    h += '<details class="nr-qd-det"><summary>逐句近似映射（按原文标点分句，按字数比例映射时间，非强制对齐）：' + clauses.length + ' 句</summary><div class="nr-qd-tablewrap"><table class="nr-qd-table"><thead><tr><th>句</th><th>原文</th><th>字数</th><th>约计起止(秒)</th><th>音量dB</th><th>基频中位Hz</th><th>相对音高(半音)</th></tr></thead><tbody>' +
      clauses.map(function (x) {
        return '<tr><td>' + esc(String(x.index)) + '</td><td>' + esc(x.text) + '</td><td>' + esc(String(x.chars)) + '</td><td>' + esc(x.approx_start_s + '~' + x.approx_end_s) + '</td><td>' + esc(String(x.rms_db)) + '</td><td>' + esc(String(x.f0_med_hz)) + '</td><td>' + esc(String(x.f0_shift_st)) + '</td></tr>';
      }).join('') + '</tbody></table></div></details>';
  }
  const quarters = p.quarters || [];
  if (quarters.length) {
    h += '<details class="nr-qd-det" open><summary>四等分情绪演变（测量 + 规则推断）：' + quarters.length + ' 段</summary><div class="nr-qd-tablewrap"><table class="nr-qd-table"><thead><tr><th>时段</th><th>起止(秒)</th><th>音量dB</th><th>音高偏移(半音)</th><th>音高离散</th><th>停顿占比</th><th>推断标签</th></tr></thead><tbody>' +
      quarters.map(function (x) {
        return '<tr><td>第' + esc(String(x.index)) + '段</td><td>' + esc(x.start_s + '~' + x.end_s) + '</td><td>' + esc(String(x.rms_db)) + '</td><td>' + esc(String(x.f0_shift_st)) + '</td><td>' + esc(String(x.f0_std_st)) + '</td><td>' + esc(String(x.pause_ratio)) + '</td><td>' + esc(x.tone_label || '') + '</td></tr>';
      }).join('') + '</tbody></table></div></details>';
  }
  if (sp.report) h += '<details class="nr-qd-det"><summary>查看完整中文分析报告</summary><pre class="nr-qd-report">' + esc(sp.report) + '</pre></details>';
  return h;
}
function updateQseedDeepDynamic() {
  const m = $('qseedModal'); if (!m || !S.qseed.open) return;
  const q = S.qseed, sp = q.sampleProfile;
  const sampleEl = $('qsDeepSample'); if (sampleEl) sampleEl.textContent = q.sample || '（未选择样板）';
  const btnA = $('btnQsDeepAnalyze');
  const screenRunning = !!(q.screen && q.screen.status === 'running');
  if (btnA) {
    btnA.disabled = !!(q.analysisLoading || !q.sample || screenRunning);
    btnA.innerHTML = q.analysisLoading ? '<span class="nr-spin"></span><span>正在分析样板…</span>' : icon('search', 12) + '<span>分析 / 重新分析样板</span>';
  }
  const btnC = $('btnQsDeepConfirm');
  const canConfirm = !!(sp && sp.exists && sp.fresh !== false && !sp.confirmed);
  if (btnC) {
    btnC.disabled = !canConfirm || !!q.analysisConfirming;
    btnC.innerHTML = q.analysisConfirming ? '<span class="nr-spin"></span><span>确认中…</span>' : (sp && sp.confirmed ? icon('check', 12) + '<span>样板基准已确认</span>' : icon('check', 12) + '<span>确认样板基准，允许批量筛选</span>');
  }
  const stEl = $('qsDeepStatus');
  if (stEl) {
    let s = '';
    if (q.analysisLoading) s = '<span class="nr-seedstatus is-loading"><span class="nr-led nr-led--warn nr-led--pulse nr-led--sm"></span><span>正在对样板做逐段/逐音/频谱/波形深度分析，请稍候…</span></span>';
    else if (!sp) s = '<span class="nr-hint">尚未读取该样板的深度分析状态。</span>';
    else if (!sp.exists) s = '<span class="nr-seedstatus is-err"><span class="nr-led nr-led--err nr-led--sm"></span><span>该样板尚未完成深度分析：未确认前不允许启动十批筛选。</span></span>';
    else if (sp.fresh === false) s = '<span class="nr-seedstatus is-err"><span class="nr-led nr-led--err nr-led--sm"></span><span>样板文件已变化，旧分析已失效，请重新分析并确认。</span></span>';
    else if (!sp.confirmed) s = '<span class="nr-seedstatus is-loading"><span class="nr-led nr-led--warn nr-led--sm"></span><span>深度分析已完成，待你确认样板基准；确认后才能启动批量筛选。</span></span>';
    else s = '<span class="nr-seedstatus is-ok"><span class="nr-led nr-led--ok nr-led--sm"></span><span>样板基准已确认，可启动十批筛选（每批20个、10批、最终保留10个）。</span></span>';
    stEl.innerHTML = s;
  }
  const errEl = $('qsDeepErr');
  if (errEl) { errEl.hidden = !q.analysisError; errEl.innerHTML = q.analysisError ? icon('alert-circle', 13) + '<span>' + esc(q.analysisError) + '</span>' : ''; }
  const body = $('qsDeepBody');
  if (body) {
    const sig = sp ? [sp.sample, sp.hash, sp.fresh, sp.confirmed, sp.updated_at].join('|') + '|' + (sp.profile ? (sp.profile.clauses || []).length : 0) : 'none';
    if (body.dataset.sig !== sig) { body.dataset.sig = sig; body.innerHTML = qsDeepRender(sp); }
  }
}
async function loadQseedSampleProfile(token) {
  const q = S.qseed, bid = S.bid;
  if (!q.sample) { q.sampleProfile = null; updateQseedDynamic(); return; }
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/quickseed/sampleprofile?sample=' + encodeURIComponent(q.sample));
    if (token !== q.token || !q.open || S.bid !== bid) return;
    q.sampleProfile = r;
    updateQseedDynamic();
  } catch (e) { /* 下一轮或用户点分析时再取 */ }
}
async function analyzeQseedSample() {
  const q = S.qseed, bid = S.bid;
  if (!q.sample || q.analysisLoading) return;
  q.analysisLoading = true; q.analysisError = '';
  updateQseedDynamic();
  try {
    const sampleItem = qseedSampleItem();
    const text = (sampleItem && sampleItem.ref_text) || q.refText || q.testText || '';
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/quickseed/sampleprofile/analyze', { method: 'POST', body: { sample: q.sample, text: text } });
    if (S.bid !== bid || !q.open) return;
    q.analysisLoading = false;
    q.sampleProfile = r;
    updateQseedDynamic();
    toast('样板深度分析完成，请查看结果并点击“确认样板基准”', 'success');
  } catch (e) {
    q.analysisLoading = false; q.analysisError = '样板深度分析失败：' + e.message;
    updateQseedDynamic();
    toast(q.analysisError, 'error');
  }
}
async function confirmQseedSample() {
  const q = S.qseed, bid = S.bid;
  if (!q.sample || q.analysisConfirming) return;
  q.analysisConfirming = true; q.analysisError = '';
  updateQseedDynamic();
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/quickseed/sampleprofile/confirm', { method: 'POST', body: { sample: q.sample } });
    if (S.bid !== bid || !q.open) return;
    q.analysisConfirming = false;
    q.sampleProfile = r;
    updateQseedDynamic();
    toast('样板基准已确认，现在可以开始十批筛选', 'success');
  } catch (e) {
    q.analysisConfirming = false; q.analysisError = '确认样板基准失败：' + e.message;
    updateQseedDynamic();
    toast(q.analysisError, 'error');
  }
}
function qscreenItemMeta(it) {
  const sc = it.scores || {};
  const arr = [];
  arr.push('基频 ' + (it.f0 != null ? esc(String(it.f0)) + ' Hz' : '—') + (sc.f0_diff_st != null ? '（差 ' + esc(String(sc.f0_diff_st)) + ' 半音）' : ''));
  if (sc.timbre_score != null) arr.push('音色 ' + esc(String(sc.timbre_score)));
  if (sc.contour_score != null) arr.push('轮廓 ' + esc(String(sc.contour_score)) + (sc.contour_rmse_st != null ? '（形差 ' + esc(String(sc.contour_rmse_st)) + ' 半音）' : '') + (sc.slope_diff_st_s != null ? '（滑势差 ' + esc(String(sc.slope_diff_st_s)) + ' 半音/秒）' : ''));
  if (sc.stability_score != null) arr.push('音高稳定 ' + esc(String(sc.stability_score)));
  if (it.rate != null) arr.push('语速 ' + esc(String(it.rate)) + ' 字/秒');
  if (sc.rhythm_score != null) arr.push('停顿节奏 ' + esc(String(sc.rhythm_score)) + (sc.pause_diff != null ? '（停顿差 ' + Math.round(Number(sc.pause_diff) * 100) + '%）' : '') + (sc.dynamic_range_diff_db != null ? '（轻重差 ' + esc(String(sc.dynamic_range_diff_db)) + ' dB）' : ''));
  if (sc.formant_score != null) {
    const fm = it.formants || {};
    arr.push('共振峰 ' + esc(String(sc.formant_score)) + ' 分' + (fm.f1_hz ? '（F1 ' + esc(String(fm.f1_hz)) + ' / F2 ' + esc(String(fm.f2_hz)) + ' / F3 ' + esc(String(fm.f3_hz)) + ' Hz）' : ''));
  }
  if (it.f0_slope_st_per_s != null) arr.push('滑势 ' + esc(String(it.f0_slope_st_per_s)) + ' 半音/秒');
  if (sc.snr_diff_db != null) arr.push('声门噪声差 ' + esc(String(sc.snr_diff_db)) + ' dB');
  if (it.intensity && it.intensity.dynamic_range_db != null) arr.push('语气动态 ' + esc(String(it.intensity.dynamic_range_db)) + ' dB');
  if (sc.waveform_score != null) {
    let w = '波形 ' + esc(String(sc.waveform_score)) + ' 分';
    const wd = [];
    if (sc.wave_local_corr != null) wd.push('相位校准相关 ' + esc(String(sc.wave_local_corr)));
    if (sc.wave_rmse != null) wd.push('逐点误差 ' + esc(String(sc.wave_rmse)));
    if (sc.wave_lag_ms != null) wd.push('时移 ' + esc(String(sc.wave_lag_ms)) + 'ms');
    if (sc.wave_scale_applied) wd.push('已轻微缩放');
    if (sc.wave_identical) wd.push('数字波形完全一致');
    if (wd.length) w += '（' + wd.join(' · ') + '）';
    arr.push(w);
  }
  if (sc.feature_score != null) arr.push('多特征 ' + esc(String(sc.feature_score)));
  if (sc.anchor_score != null) arr.push('与2号接近 ' + esc(String(sc.anchor_score)));
  if (it.score != null) arr.push('联合分 ' + esc(String(it.score)));
  return arr.join(' · ');
}
function qscreenRecheckHtml(it) {
  const rc = it.recheck || {};
  if (!rc.url && !rc.error) return '';
  let s = '';
  if (rc.url) s += '<div class="nr-qscreen-recheck"><span class="nr-kv__k">复核音频</span><audio controls preload="none" data-qseed-audio="1" data-src="' + esc(rc.url) + '" src="' + esc(rc.url) + '"></audio></div>';
  const bits = [];
  if (rc.error) bits.push('复核失败：' + esc(rc.error));
  if (rc.f0_diff_st != null) bits.push('两次基频差 ' + esc(String(rc.f0_diff_st)) + ' 半音');
  if (rc.rate_rel != null) bits.push('两次语速差 ' + Math.round(Number(rc.rate_rel) * 100) + '%');
  if (rc.timbre_cos != null) bits.push('两次音色余弦 ' + esc(String(rc.timbre_cos)));
  if (bits.length) s += '<div class="nr-qscreen-card__reasons">' + bits.join(' · ') + '</div>';
  return s;
}
function qscreenWaveSegsHtml(it) {
  const segs = ((it.scores || {}).wave_segments) || [];
  if (!segs.length) return '';
  return '<details class="nr-qscreen-segs"><summary>逐段波形差异（对齐后重叠区间等分 ' + segs.length + ' 段：相位校准相关 / 逐点误差）</summary><div class="nr-qd-segrow">' +
    segs.map(function (s) {
      const c = Math.max(0, Math.min(1, Number(s.corr) || 0));
      return '<div class="nr-qd-seg"><span>段' + esc(String(s.index)) + ' · ' + esc(String(s.start_s)) + '~' + esc(String(s.end_s)) + '秒</span>' +
        '<div class="nr-qd-segbar"><i style="width:' + Math.round(c * 100) + '%"></i></div>' +
        '<b>相关 ' + esc(String(s.corr)) + ' · 误差 ' + esc(String(s.rmse)) + '</b></div>';
    }).join('') + '</div></details>';
}
function qscreenSeedBadges(it) {
  const info = seedInfoValid();
  const isCur = !!(info && Number(info.seed) === Number(it.seed));
  let b = '';
  if (isCur) b += '<span class="nr-tag nr-tag--seed">当前使用中</span>';
  if (it.pitch_ok === false) b += '<span class="nr-tag nr-tag--err">音高越界</span>';
  if (it.stable === false) b += '<span class="nr-tag nr-tag--err">复核未通过</span>';
  if (it.stable === true) b += '<span class="nr-tag nr-tag--ok">复核通过</span>';
  return b;
}
function qscreenUseBtn(it) {
  const info = seedInfoValid();
  const isCur = !!(info && Number(info.seed) === Number(it.seed));
  const busy = S.seed.selecting != null;
  return '<button class="nr-btn ' + (isCur ? 'nr-btn--secondary' : 'nr-btn--primary') + ' nr-btn--sm" data-action="qseed-use" data-seed="' + esc(String(it.seed)) + '"' + (isCur || busy ? ' disabled' : '') + '>' +
    (S.seed.selecting === it.seed ? '<span class="nr-spin"></span>设置中…' : (isCur ? '当前使用中' : '使用此种子')) + '</button>';
}
function qscreenFinalHtml(screen) {
  const finals = screen.final_candidates || [];
  if (!finals.length) {
    if (screen.status === 'running') return '<div class="nr-qscreen-finalwait">终选候选将在精筛结束后置顶显示（当前阶段：' + esc(screen.phase || '进行中') + '）</div>';
    return '';
  }
  const cards = finals.map(function (it) {
    return '<div class="nr-qscreen-card is-final"><div class="nr-qscreen-card__head">' +
      '<span class="nr-qseedres__rank" title="最终排名">#' + esc(String(it.final_rank || '')) + '</span>' +
      '<span class="nr-qseedres__score">' + esc(String(it.score)) + '<small>联合分</small></span>' +
      '<span class="nr-qseedres__seed">种子 ' + esc(String(it.seed)) + '</span>' +
      '<span class="nr-tag">第 ' + esc(String(it.batch)) + ' 批 · 批内第 ' + esc(String(it.batch_rank)) + '</span>' + qscreenSeedBadges(it) +
      '<span class="nr-spacer"></span>' + qscreenUseBtn(it) + '</div>' +
      '<audio controls preload="none" data-qseed-audio="1" data-src="' + esc(it.url) + '" src="' + esc(it.url) + '"></audio>' + qscreenRecheckHtml(it) + qscreenWaveSegsHtml(it) +
      '<div class="nr-qseedres__meta">' + qscreenItemMeta(it) + '</div>' +
      '<div class="nr-qscreen-card__reasons">' + esc(it.eliminate_reason || '') + '</div></div>';
  }).join('');
  return '<div class="nr-qscreen-final"><div class="nr-qscreen-final__title">' + icon('headphones', 13) + ' 最终 ' + finals.length + ' 个候选（优先试听这几个；点“使用此种子”锁给全书）</div>' +
    '<div class="nr-qscreen-final__grid">' + cards + '</div></div>';
}
function qscreenBatchCard(b) {
  const items = (b.items || []);
  const top3 = items.filter(function (x) { return x.passed; }).sort(function (a, c) { return (a.batch_rank || 99) - (c.batch_rank || 99); });
  const topHtml = top3.length ? top3.map(function (it) {
    return '<div class="nr-qscreen-top"><div class="nr-qscreen-top__head"><span class="nr-qseedres__rank">#' + esc(String(it.batch_rank)) + '</span>' +
      '<span class="nr-qseedres__seed">种子 ' + esc(String(it.seed)) + '</span><span class="nr-qseedres__score">' + esc(String(it.score)) + '<small>联合分</small></span>' +
      '<span class="nr-qscreen-card__reasons">' + esc(it.eliminate_reason || '') + '</span></div>' +
      '<audio controls preload="none" data-qseed-audio="1" data-src="' + esc(it.url) + '" src="' + esc(it.url) + '"></audio>' + qscreenWaveSegsHtml(it) +
      '<div class="nr-qseedres__meta">' + qscreenItemMeta(it) + '</div></div>';
  }).join('') : '<div class="nr-hint">' + (b.status === 'done' ? '本批没有符合条件的前三' : '等待合成…') + '</div>';
  const allHtml = items.length ? items.slice().sort(function (a, c) { return (Number(c.score) || -1) - (Number(a.score) || -1); }).map(function (it) {
    return '<div class="nr-qscreen-row ' + (it.passed ? 'is-pass' : 'is-out') + '"><b>' + esc(String(it.seed)) + '</b>' +
      (it.passed ? ' <span class="nr-tag nr-tag--ok">入选前三</span>' : ' <span class="nr-tag nr-tag--out">淘汰</span>') +
      '<span class="nr-qscreen-row__reason">' + esc(it.eliminate_reason || it.error || '合成中…') + '</span>' +
      '<div class="nr-qscreen-row__meta">' + qscreenItemMeta(it) + '</div></div>';
  }).join('') : '<div class="nr-hint">尚无种子结果</div>';
  return '<details class="nr-qscreen-batch"><summary><b>第 ' + esc(String(b.index)) + ' 批</b> · ' + esc(b.label || '') + ' · ' + esc(String(b.total)) + ' 个种子 · ' +
    (b.status === 'done' ? '已完成，前三：' + esc((b.top3 || []).join('、') || '无') : (b.status === 'running' ? '合成中 ' + (b.done || 0) + '/' + (b.total || 0) : '等待中')) +
    '</summary><div class="nr-qscreen-batch__body">' + topHtml +
    '<details class="nr-qscreen-all"><summary>查看本批全部 ' + items.length + ' 个种子与淘汰原因</summary>' + allHtml + '</details></div></details>';
}
function qscreenStageListHtml(st, rankKey, scoreKey, scoreLabel) {
  const items = (st && st.items) || [];
  if (!items.length) return '';
  const merged = items.slice().sort(function (a, c) { return (Number(a[rankKey]) || 999) - (Number(c[rankKey]) || 999); });
  return merged.map(function (it) {
    const sc = it[scoreKey];
    return '<div class="nr-qscreen-row ' + (it.passed ? 'is-pass' : 'is-out') + '"><b>第 ' + esc(String(it[rankKey] || '—')) + ' 名 · 种子 ' + esc(String(it.seed)) + '</b>' +
      '<span class="nr-tag">第 ' + esc(String(it.batch)) + ' 批</span>' + (it.passed ? '<span class="nr-tag nr-tag--ok">入选</span>' : '<span class="nr-tag nr-tag--out">淘汰</span>') +
      (sc != null ? '<span class="nr-qscreen-row__score">' + scoreLabel + ' ' + esc(String(sc)) + '</span>' : '') +
      '<div class="nr-qscreen-row__reason">' + esc(it.eliminate_reason || '') + '</div>' +
      '<div class="nr-qscreen-row__meta">' + qscreenItemMeta(it) + '</div></div>';
  }).join('');
}
function qscreenHistoryHtml(screen) {
  const st = screen.stages || {};
  const s2 = screen.stage2 || {}, s3 = screen.stage3 || {}, s4 = screen.stage4 || {};
  const batches = (screen.batches || []).slice().sort(function (a, b) { return a.index - b.index; });
  const batchHtml = batches.map(qscreenBatchCard).join('');
  const s2Html = qscreenStageListHtml(s2, 'stage2_rank', 'comp_score', '综合分');
  const s3Html = qscreenStageListHtml(s3, 'stage3_rank', 'fit_score', '2号方向贴合度');
  const s4Html = qscreenStageListHtml(s4, 'final_rank', 'comp_score', '综合分');
  return '<details class="nr-qscreen-det"><summary>查看全部 ' + batches.length + ' 批结果与逐级淘汰历史（中间名单默认折叠）</summary>' +
    '<div class="nr-qscreen-det__body">' +
    '<div class="nr-qscreen-section"><div class="nr-qscreen-subtitle">一级 · 各批结果与前三分批（' + batches.length + ' 批）</div>' + batchHtml + '</div>' +
    '<div class="nr-qscreen-section"><div class="nr-qscreen-subtitle">' + esc(s2.name || '二级精筛') + '</div><div class="nr-qscreen-rule">规则：' + esc(s2.rule || '') + '</div>' + (s2Html || '<div class="nr-hint">尚未开始</div>') + '</div>' +
    '<div class="nr-qscreen-section"><div class="nr-qscreen-subtitle">' + esc(s3.name || '三级精筛') + '</div><div class="nr-qscreen-rule">规则：' + esc(s3.rule || '') + '</div>' + (s3Html || '<div class="nr-hint">尚未开始</div>') + '</div>' +
    '<div class="nr-qscreen-section"><div class="nr-qscreen-subtitle">' + esc(s4.name || '终选复核') + '</div><div class="nr-qscreen-rule">规则：' + esc(s4.rule || '') + '</div>' + (s4Html || '<div class="nr-hint">尚未开始</div>') + '</div>' +
    '</div></details>';
}
function qscreenFunnelHtml(screen) {
  if (!screen || !screen.config) return '';
  const cfg = screen.config, s2 = screen.stage2 || {}, s3 = screen.stage3 || {}, s4 = screen.stage4 || {};
  const bdone = (screen.progress && screen.progress.batches_done) || 0;
  const stop3 = (screen.batches || []).reduce(function (n, b) { return n + ((b.top3 || []).length); }, 0);
  const finals = (screen.final_candidates || []).length;
  const steps = [
    ['① 分批合成', cfg.batch_count + ' 批 × ' + cfg.per_batch + ' 个 = ' + cfg.total_seeds + ' 个（已完成 ' + bdone + '/' + cfg.batch_count + ' 批）'],
    ['② 每批取前三', (cfg.batch_top_n || 3) + ' 名/批 → 已产生 ' + stop3 + ' 个'],
    ['③ ' + (s2.name || '二级精筛'), '入选 ' + ((s2.selected || []).length) + '/' + (cfg.batch_top_n * cfg.batch_count) + ' 个'],
    ['④ ' + (s3.name || '三级精筛'), '入选 ' + ((s3.selected || []).length) + '/' + (s2.selected || []).length + ' 个'],
    ['⑤ ' + (s4.name || '终选复核'), '最终候选 ' + finals + ' 个（保留 ' + cfg.final_keep + ' 个）']
  ];
  return '<div class="nr-qscreen-funnel__title">筛选漏斗</div><div class="nr-qscreen-funnel__steps">' + steps.map(function (s, i) {
    return '<div class="nr-qscreen-funnel__step"><b>' + esc(s[0]) + '</b><span>' + esc(s[1]) + '</span></div>' + (i < steps.length - 1 ? '<span class="nr-qscreen-funnel__arrow">→</span>' : '');
  }).join('') + '</div>';
}
function qscreenSig(screen) {
  if (!screen) return 'none';
  const bs = (screen.batches || []).map(function (b) { return b.index + ':' + b.status + ':' + (b.top3 || []).join('-'); }).join('|');
  return [screen.screen_id, screen.status, screen.phase, bs, screen.stage2 && screen.stage2.status, screen.stage3 && screen.stage3.status,
    screen.stage4 && screen.stage4.status, (screen.final_candidates || []).map(function (x) { return x.seed + '#' + x.final_rank; }).join(',')].join('§');
}
function qscreenProgressHtml(screen) {
  const q = S.qseed;
  if (!screen) return '<span class="nr-hint">尚未开始十批筛选：设置每批数量、批数、最后保留数量后点“开始十批筛选”。</span>';
  const running = screen.status === 'running';
  const prog = screen.progress || {};
  const cls = running ? 'is-loading' : (screen.status === 'done' ? 'is-ok' : (screen.status === 'cancelled' ? '' : 'is-err'));
  const led = running ? 'warn' : (screen.status === 'done' ? 'ok' : (screen.status === 'cancelled' ? 'off' : 'err'));
  const pct = running ? (prog.seeds_total ? Math.round((prog.seeds_done || 0) * 100 / prog.seeds_total) : 0) : (screen.status === 'done' ? 100 : 0);
  const sub = running && screen.phase && screen.phase !== '分批合成' ? '（' + esc(screen.phase) + '）' : '';
  return '<div class="nr-qseed-prog"><div class="nr-qseed-prog__row"><span class="nr-seedstatus ' + cls + '" role="status" aria-live="polite"><span class="nr-led nr-led--' + led + (running ? ' nr-led--pulse' : '') + ' nr-led--sm"></span><span>' + esc(screen.message || (running ? '十批筛选中…' : '')) + sub + '</span></span><span class="nr-qseed-prog__num">' + (prog.seeds_done || 0) + '/' + (prog.seeds_total || 0) + '</span></div>' +
    '<div class="nr-qseed-prog__bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '"><i style="width:' + pct + '%"></i></div></div>';
}
function updateQseedScreenDynamic() {
  const m = $('qseedModal'); if (!m || !S.qseed.open) return;
  const q = S.qseed, screen = q.screen;
  const running = !!(screen && screen.status === 'running');
  const disabled = !!(q.screenStarting || q.screenStopping || running);
  ['per_batch', 'batch_count', 'final_keep'].forEach(function (f) {
    const id = f === 'per_batch' ? 'qscreenPerBatch' : (f === 'batch_count' ? 'qscreenBatches' : 'qscreenFinal');
    const el = $(id);
    if (el && document.activeElement !== el) el.value = q.screenCfg[f];
    if (el) el.disabled = disabled;
  });
  const btnStart = $('btnQscreenStart');
  if (btnStart) {
    const cfg = qscreenCfg();
    const singleRunning = !!(q.job && q.job.status === 'running');
    const sp = q.sampleProfile;
    const confirmed = !!(sp && sp.exists && sp.fresh !== false && sp.confirmed);
    btnStart.disabled = !!(q.screenStarting || running || singleRunning || q.loading || !q.sample || !qseedSampleItem() || !qseedSampleItem().ref_text || !confirmed);
    btnStart.title = confirmed ? '' : '请先完成并确认上方“15秒样板深度分析”基准，才允许启动十批筛选';
    btnStart.innerHTML = q.screenStarting ? '<span class="nr-spin"></span><span>正在启动…</span>' : (running ? '<span class="nr-spin"></span><span>十批筛选中 ' + ((screen.progress && screen.progress.seeds_done) || 0) + '/' + ((screen.progress && screen.progress.seeds_total) || 0) + '…</span>' : icon('zap', 12) + '<span>开始十批筛选（' + cfg.batch_count + '批×' + cfg.per_batch + '个，留' + cfg.final_keep + '个）</span>');
  }
  const btnStop = $('btnQscreenStop');
  if (btnStop) {
    btnStop.hidden = !running;
    btnStop.disabled = !!q.screenStopping;
    btnStop.innerHTML = q.screenStopping ? '<span class="nr-spin"></span><span>停止中…</span>' : icon('stop', 11) + '<span>停止筛选</span>';
  }
  const errEl = $('qscreenErr');
  if (errEl) {
    const msg = q.screenError || (screen && screen.status === 'error' ? (screen.error || '十批筛选失败') : '');
    errEl.hidden = !msg;
    errEl.innerHTML = msg ? icon('alert-circle', 13) + '<span>' + esc(msg) + '</span>' : '';
  }
  const stEl = $('qscreenStatus'); if (stEl) stEl.innerHTML = qscreenProgressHtml(screen);
  const fnEl = $('qscreenFunnel'); if (fnEl) fnEl.innerHTML = qscreenFunnelHtml(screen);
  const resEl = $('qscreenResults');
  if (resEl) {
    const sig = qscreenSig(screen);
    if (resEl.dataset.sig !== sig) {
      const playing = captureQseedAudio();
      resEl.dataset.sig = sig;
      if (!screen) resEl.innerHTML = '';
      else if (screen.status === 'error' && !(screen.batches || []).some(function (b) { return (b.items || []).length; })) resEl.innerHTML = '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>' + esc(screen.error || screen.message || '十批筛选失败') + '</span></div>';
      else if (screen.status === 'cancelled') resEl.innerHTML = '<div class="nr-hint">上一轮十批筛选已停止（已完成 ' + ((screen.progress && screen.progress.seeds_done) || 0) + '/' + ((screen.progress && screen.progress.seeds_total) || 0) + ' 个种子）；已保留部分批次结果，可展开查看，或重新开始。</div>' + qscreenHistoryHtml(screen);
      else resEl.innerHTML = qscreenFinalHtml(screen) + qscreenHistoryHtml(screen);
      restoreQseedAudio(resEl, playing);
    }
  }
}
function stopQseedScreenPoll() {
  const q = S.qseed;
  if (q.screenPollTimer) { clearInterval(q.screenPollTimer); q.screenPollTimer = null; }
}
function startQseedScreenPoll() {
  const q = S.qseed;
  stopQseedScreenPoll();
  const screen = q.screen;
  if (!screen || screen.status !== 'running') return;
  const bid = S.bid, sid = screen.screen_id;
  q.screenPollTimer = setInterval(async function () {
    if (!q.open || S.bid !== bid) { stopQseedScreenPoll(); return; }
    try {
      const r = await api('/api/book/' + encodeURIComponent(bid) + '/quickseed/screen');
      if (!q.open || S.bid !== bid || !q.screen || q.screen.screen_id !== sid) return;
      const prev = q.screen.status;
      q.screen = r.screen && r.screen.screen_id ? r.screen : q.screen;
      updateQseedScreenDynamic();
      if (q.screen.status !== 'running') {
        stopQseedScreenPoll();
        if (prev === 'running') {
          if (q.screen.status === 'done') toast('十批筛选完成：最终保留 ' + ((q.screen.final_candidates || []).length) + ' 个候选，已置顶', 'success');
          else if (q.screen.status === 'cancelled') toast('十批筛选已停止', 'info');
          else if (q.screen.status === 'error') toast('十批筛选失败：' + (q.screen.error || ''), 'error');
        }
      }
    } catch (e) { /* 下一轮再取 */ }
  }, 1600);
}
async function loadQseedScreen(token) {
  const q = S.qseed, bid = S.bid;
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/quickseed/screen');
    if (token !== q.token || !q.open || S.bid !== bid) return;
    if (r.defaults) q.screenDefaults = Object.assign({}, q.screenDefaults, r.defaults);
    q.screen = r.screen && r.screen.screen_id ? r.screen : null;
    if (q.screen && q.screen.config) {
      // 已执行过配置时，回填页面输入框，避免用户看到的默认值与实际历史不一致
      const c = q.screen.config;
      if (!q._screenCfgTouched) {
        q.screenCfg.per_batch = String(c.per_batch || 20);
        q.screenCfg.batch_count = String(c.batch_count || 10);
        q.screenCfg.final_keep = String(c.final_keep || 10);
        q.screenCfg.base_seed = String(c.base_seed || 1441136385);
      }
    }
    updateQseedDynamic();
    if (q.screen && q.screen.status === 'running') startQseedScreenPoll();
  } catch (e) { /* 页面稍后重试 */ }
}
async function startQseedScreen() {
  const q = S.qseed, bid = S.bid;
  if (!bid || q.screenStarting || (q.screen && q.screen.status === 'running')) return;
  if (!q.sample) { q.screenError = '请先选择或上传样板音频'; updateQseedDynamic(); toast(q.screenError, 'warning'); return; }
  const sampleItem = qseedSampleItem();
  if (!sampleItem || !sampleItem.ref_text) { q.screenError = '该样板还没有登记样板文本'; updateQseedDynamic(); toast(q.screenError, 'warning'); return; }
  const sp = q.sampleProfile;
  if (!sp || !sp.exists || sp.fresh === false || !sp.confirmed) {
    q.screenError = '请先在上方“⑤ 15秒样板深度分析”中完成分析并确认样板基准，未确认前不允许启动批量筛选';
    updateQseedDynamic(); toast(q.screenError, 'warning');
    return;
  }
  const testText = String(q.testText || '').trim();
  const maxTest = q.defaults.test_max_chars || 200;
  if (!testText) { q.screenError = '请先填写测试文本（应与样板文本同为第9023章原文这一段）'; updateQseedDynamic(); toast(q.screenError, 'warning'); return; }
  if (testText.length > maxTest) { q.screenError = '测试文本请控制在 ' + maxTest + ' 字以内'; updateQseedDynamic(); toast(q.screenError, 'warning'); return; }
  const cfg = qscreenCfg();
  q.screenCfg.per_batch = String(cfg.per_batch); q.screenCfg.batch_count = String(cfg.batch_count); q.screenCfg.final_keep = String(cfg.final_keep);
  q.screenStarting = true; q.screenError = '';
  updateQseedDynamic();
  try {
    const body = {
      sample: q.sample, ref_text: sampleItem.ref_text, test_text: testText, voice: q.voice,
      base_seed: cfg.base_seed, batch_count: cfg.batch_count, per_batch: cfg.per_batch, final_keep: cfg.final_keep,
      gen_params: { temperature: 0.92, top_p: 0.98, top_k: 50, repetition_penalty: 1.05, max_seconds: 60 },
      accept_posthoc_screening: true
    };
    if (q.testMeta && q.testMeta.book_title) {
      body.test_book_title = q.testMeta.book_title;
      body.test_book_source = q.testMeta.book_source || '';
      body.test_is_current_book = !!q.testMeta.is_current_book;
    }
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/quickseed/screen/start', { method: 'POST', body: body });
    if (S.bid !== bid || !q.open) return;
    q.screenStarting = false;
    q.screen = r.screen || null;
    q.voice = r.voice || q.voice; q.voiceLabel = r.voice_label || q.voiceLabel;
    q.engine = r.engine || q.engine; q.modelLabel = r.model_label || q.modelLabel;
    updateQseedDynamic();
    startQseedScreenPoll();
    toast('已开始十批筛选：' + cfg.batch_count + '批 × 每批' + cfg.per_batch + '个，最终保留' + cfg.final_keep + '个', 'info');
  } catch (e) {
    q.screenStarting = false;
    q.screenError = e.message;
    updateQseedDynamic();
    toast('十批筛选启动失败：' + e.message, 'error');
  }
}
async function stopQseedScreen() {
  const q = S.qseed, bid = S.bid;
  if (!bid || q.screenStopping || !q.screen || q.screen.status !== 'running') return;
  q.screenStopping = true; updateQseedDynamic();
  try {
    await api('/api/book/' + encodeURIComponent(bid) + '/quickseed/screen/stop', { method: 'POST', body: {} });
    toast('已请求停止十批筛选，等当前这条合成结束', 'info');
  } catch (e) { toast('停止失败：' + e.message, 'error'); }
  q.screenStopping = false; updateQseedDynamic();
}
function closeQseedModal() {
  const m = $('qseedModal'); if (!m) return;
  const q = S.qseed;
  q.open = false; q.token += 1;
  stopQseedPoll();
  stopQseedScreenPoll();
  m.querySelectorAll('audio').forEach(function (a) { try { a.pause(); a.removeAttribute('src'); a.load(); } catch (e) {} });
  hideModalEl(m);
  m.innerHTML = '';
  q.uploading = false; q.starting = false; q.stopping = false;
  q.screenStarting = false; q.screenStopping = false;
}

/* ---------------- GPT-SoVITS 专用批量找种子（独立链路，与上面的 Qwen3 快速找种子完全分开） ---------------- */
function gptSeedAvailable() { return !!(S.ov && S.ov.tts_engine === 'sovits'); }
function gseedParamNum(v, fallback) { const n = Number(v); return Number.isFinite(n) ? n : fallback; }
function gseedProgressHtml() {
  const g = S.gseed, job = g.job;
  if (g.loading) return '<span class="nr-seedstatus is-loading"><span class="nr-led nr-led--warn nr-led--pulse nr-led--sm"></span><span>正在读取 GPT 独立配置与固定参考信息…</span></span>';
  if (!job || !job.job_id) return '<span class="nr-seedstatus"><span class="nr-led nr-led--off nr-led--sm"></span><span>准备就绪：填写测试文本与种子后开始（GPT-SoVITS 独立链路）</span></span>';
  const running = job.status === 'running';
  const cls = running ? 'is-loading' : (job.status === 'done' ? 'is-ok' : (job.status === 'cancelled' ? '' : 'is-err'));
  const led = running ? 'warn' : (job.status === 'done' ? 'ok' : (job.status === 'cancelled' ? 'off' : 'err'));
  const pct = job.total ? Math.round((job.done || 0) * 100 / job.total) : 0;
  return '<div class="nr-qseed-prog"><div class="nr-qseed-prog__row"><span class="nr-seedstatus ' + cls + '" role="status" aria-live="polite"><span class="nr-led nr-led--' + led + (running ? ' nr-led--pulse' : '') + ' nr-led--sm"></span><span>' + esc(job.message || (running ? 'GPT 批量合成中…' : '')) + '</span></span><span class="nr-qseed-prog__num">' + (job.done || 0) + '/' + (job.total || 0) + '</span></div>' +
    '<div class="nr-qseed-prog__bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '"><i style="width:' + pct + '%"></i></div></div>';
}
function gseedResultsSig(job) {
  if (!job || !job.job_id) return 'none';
  const items = job.items || [];
  return [job.job_id, job.status, items.map(function (it) { return [it.seed, it.score == null ? '-' : it.score, it.error ? 'e' : '', it.url || ''].join(':'); }).join(',')].join('|');
}
function gseedResultsHtml() {
  const job = S.gseed.job;
  if (!job || !job.job_id) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">GPT 批量试听结果会显示在这里（按与当前参考样本的相似度排序，每条对应真实传 seed 的合成音频）</div></div>';
  if (job.status === 'error') return '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>' + esc(job.error || job.message || '上一批 GPT 任务失败') + '</span></div>';
  if (job.status === 'cancelled') return '<div class="nr-hint">上一批 GPT 任务已停止，结果未完成；请重新开始。</div>';
  const items = (job.items || []).slice();
  if (!items.length) return job.status === 'running' ? '<div class="nr-hint">正在等待第一条合成结果…</div>' : '<div class="nr-hint">没有返回试听音频</div>';
  const info = seedInfoValid();
  const good = items.filter(function (x) { return x.error == null && x.score != null; }).sort(function (a, b) { return (Number(b.score) - Number(a.score)) || (Number(a.seed) - Number(b.seed)); });
  const bad = items.filter(function (x) { return x.error != null || x.score == null; });
  const rows = [];
  good.forEach(function (it, idx) {
    const rank = it.rank || (idx + 1);
    const s = Number(it.score) || 0;
    const isCur = !!(info && Number(info.seed) === Number(it.seed));
    const busy = S.seed.selecting != null;
    // 只在 GPT 链路结果里用 data-action="gseed-use"；不使用 Qwen3 quickseed 的 qseed-use
    let badges = '';
    if (rank === 1) badges += '<span class="nr-tag nr-tag--ok">首选</span>';
    if (isCur) badges += '<span class="nr-tag nr-tag--seed">当前使用中</span>';
    const sc = it.scores || {};
    const metas = [];
    metas.push('基频 ' + (it.f0 != null ? esc(String(it.f0)) + ' Hz' : '—') + (sc.f0_diff_st != null ? '（与样板差 ' + esc(String(sc.f0_diff_st)) + ' 半音）' : ''));
    metas.push('音色 ' + (sc.timbre_score != null ? esc(String(sc.timbre_score)) + ' 分' : '—'));
    metas.push('语速 ' + (it.rate != null ? esc(String(it.rate)) + ' 字/秒' : '—') + (sc.rate_rel != null ? '（偏 ' + Math.round(Number(sc.rate_rel) * 100) + '%）' : ''));
    metas.push('时长 ' + (it.duration_s != null ? esc(String(it.duration_s)) + ' 秒' : '—'));
    if (it.elapsed_s != null) metas.push('合成耗时 ' + esc(String(it.elapsed_s)) + ' 秒');
    rows.push('<div class="nr-qseedres ' + qseedScoreCls(s) + '"><div class="nr-qseedres__head">' +
      '<span class="nr-qseedres__rank" title="相似度排名">#' + rank + '</span>' +
      '<span class="nr-qseedres__score">' + esc(String(it.score)) + '<small>相似度</small></span>' +
      '<span class="nr-qseedres__seed">种子 ' + esc(String(it.seed)) + '</span>' + badges +
      '<span class="nr-spacer"></span>' +
      '<button class="nr-btn ' + (isCur ? 'nr-btn--secondary' : 'nr-btn--primary') + ' nr-btn--sm" data-action="gseed-use" data-seed="' + esc(String(it.seed)) + '"' + (isCur || busy ? ' disabled' : '') + '>' +
      (S.seed.selecting === it.seed ? '<span class="nr-spin"></span>设为全书种子…' : (isCur ? '当前使用中' : '使用此种子')) + '</button></div>' +
      '<div class="nr-qseedres__meta">' + metas.join(' · ') + '</div>' +
      '<audio controls preload="none" data-qseed-audio="1" data-src="' + esc(it.url) + '" src="' + esc(it.url) + '"></audio></div>');
  });
  bad.forEach(function (it) {
    rows.push('<div class="nr-qseedres is-error"><div class="nr-qseedres__head"><span class="nr-qseedres__seed">种子 ' + esc(String(it.seed)) + '</span><span class="nr-tag nr-tag--err">合成失败</span></div><div class="nr-qseedres__err">' + esc(it.error || '（未返回音频）') + '</div></div>');
  });
  return '<div class="nr-qseedresults">' + rows.join('') + '</div>';
}
function gseedParamsSummary() {
  const g = S.gseed, p = g.params || {};
  return '生成随机性（0.05~2.0） ' + esc(String(p.temperature)) + ' · 累计采样范围（0.05~1.0） ' + esc(String(p.top_p)) + ' · 候选词数量（1~200） ' + esc(String(p.top_k)) + ' · 语速（0.5~2.0） ' + esc(String(p.speed)) + ' · 采样步数 8（固定） · 参考引导强度 0.0（固定）';
}
function renderGseedModal() {
  const m = $('gptseedModal'); if (!m || !S.gseed.open) return;
  const g = S.gseed;
  m.innerHTML = '<div class="nr-dialog nr-dialog--qseed" role="dialog" aria-modal="true" aria-labelledby="gseedTitle" tabindex="-1">' +
    '<div class="nr-dialog__head"><h3 class="nr-dialog__title" id="gseedTitle">GPT-SoVITS 批量快速找种子（独立链路）</h3><span class="nr-spacer"></span><button class="nr-iconbtn nr-iconbtn--sm" data-action="close-gseed" aria-label="关闭 GPT 批量找种子" data-tip="关闭">' + icon('x', 13) + '</button></div>' +
    '<div class="nr-dialog__body">' +
      '<div id="gseedLoading" class="nr-hint" hidden></div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('waveform', 13) + '① 参考样本（跟随本书朗读音色 · 来自项目「样本」文件夹 · 中文普通话）</div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">参考样本</span><select id="gseedRefSelect" class="nr-input nr-qseed-grow" data-change="gseed-ref" aria-label="GPT 参考样本"></select><button id="btnGseedRefRefresh" class="nr-btn nr-btn--secondary nr-btn--sm" data-action="gseed-ref-refresh">' + icon('refresh', 11) + '<span>刷新列表</span></button></div>' +
        '<div id="gseedRefSelMsg" class="nr-seedgroup__hint"></div>' +
        '<div class="nr-qseed-fixed">' +
          '<span class="nr-qseed-chip">当前参考音频 <b id="gseedRefAudioChip">—</b></span>' +
          '<span class="nr-qseed-chip">参考语言 <b>中文普通话（zh / all_zh）</b></span>' +
          '<span class="nr-qseed-chip">克隆音色 <b id="gseedVoiceChip">—</b></span>' +
          '<span class="nr-qseed-chip">实际模型 <b id="gseedModelChip">—</b></span>' +
        '</div>' +
        '<div id="gseedRefTextView" class="nr-qseed-readonly nr-mt6"></div>' +
        '<div class="nr-seedgroup__hint">参考样本直接取本书生产音色（主页面「朗读设置 → 音色」保存的同一项），与主页面双向同步：主页面换音色后这里自动跟随；在这里切换也会写回本书音色并使已合成章节失效。样本只从项目 样本 文件夹读取（支持 mp3 / wav / m4a / ogg / flac，含子目录），并按源文件哈希缓存 24kHz WAV 到 .cache\\gptseed\\refs\\；音色失效时明确报错，不再回退到扫描列表第一项，也不读写旧的 .cache\\gptseed\\ref_selection.json。参考文本直接取 ③ 输入框文本。</div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('sliders', 13) + '② GPT-SoVITS 采样参数（与正式生成统一锁定：0.92 / 0.98 / 50 / 1.0）</div>' +
        '<div class="nr-qscreen-cfg">' +
          '<label class="nr-qscreen-field"><span>生成随机性（锁定 0.92）</span><input id="gseedTemp" type="number" step="0.01" data-field="temperature" aria-label="生成随机性" disabled></label>' +
          '<label class="nr-qscreen-field"><span>累计采样范围（锁定 0.98）</span><input id="gseedTopP" type="number" step="0.01" data-field="top_p" aria-label="累计采样范围" disabled></label>' +
          '<label class="nr-qscreen-field"><span>候选词数量（锁定 50）</span><input id="gseedTopK" type="number" step="1" data-field="top_k" aria-label="候选词数量" disabled></label>' +
          '<label class="nr-qscreen-field"><span>语速（锁定 1.0）</span><input id="gseedSpeed" type="number" step="0.01" data-field="speed" aria-label="语速" disabled></label>' +
        '</div>' +
        '<div class="nr-qseed-fixed">' +
          '<span class="nr-qseed-chip">采样步数 <b>8（固定，当前模型实测不影响输出）</b></span>' +
          '<span class="nr-qseed-chip">参考引导强度 <b>0.0（固定，关闭额外引导）</b></span>' +
          '<span class="nr-qseed-chip">种子传递 <b>请求级随机种子 → 服务端固定随机过程</b></span>' +
          '<span class="nr-qseed-chip">配置状态 <b id="gseedSavedChip">—</b></span>' +
        '</div>' +
        '<div class="nr-seedrow nr-seedrow--end"><span id="gseedSavedMsg" class="nr-hint"></span></div>' +
        '<div class="nr-seedgroup__hint">参数已与正式生成统一锁定为 temperature=0.92、top_p=0.98、top_k=50、语速=1.0，不允许改档：种子是在这组完整生成配置下筛出来的，正式合成沿用同一组参数，参考音频与参考文本取选种子时的同一个条件快照，长章朗读文本仍按章节原文；与 9B 标注、Qwen3-TTS 配置保持隔离。</div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('file-text', 13) + '③ 输入文本（直接作为当前参考音频的参考文本 · 同时用于本次试听朗读）</div>' +
        '<textarea id="gseedTestText" class="nr-textarea nr-mt4" rows="8" maxlength="200" style="display:block;width:100%;max-width:100%;min-width:0;box-sizing:border-box;resize:horizontal" placeholder="在此填写与当前参考音频逐字对应的文本（最多 200 字）；这段文本直接作为参考文本，同时也是本次试听朗读的内容，只用于这一批 GPT 种子试听，不修改小说原文、切段稿或生产标注" aria-label="GPT 输入文本"></textarea>' +
        '<div class="nr-seedrow nr-seedrow--end"><span id="gseedTestCount" class="nr-seedcounter">0/200</span></div>' +
        '<div class="nr-seedgroup__hint">输入框里填什么，GPT 就参考什么：这段文本原样作为参考文本（prompt_text）随所选参考音频一起发送，并作为本次试听朗读文本；点「使用此种子」后，这段参考文本与锁定参数会一并作为本书正式生成条件保存，正式合成长章时朗读文本仍按章节原文。</div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('zap', 13) + '④ 批量种子（只换 seed，其他条件固定）</div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">指定种子</span><input id="gseedSeeds" class="nr-input nr-qseed-grow" type="text" placeholder="如 12345, 54321, 777（逗号或空格分隔，最多 20 个）；留空则按右侧数量随机" aria-label="指定种子列表"></div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">随机数量</span><div class="nr-stepper"><button id="gseedCountDec" data-action="gseed-count" data-delta="-1" aria-label="减少随机种子数量">−</button><input id="gseedCount" type="number" min="10" max="20" step="1" data-change="gseed-count" aria-label="随机种子数量"><button id="gseedCountInc" data-action="gseed-count" data-delta="1" aria-label="增加随机种子数量">+</button></div><span id="gseedCountHint" class="nr-hint"></span></div>' +
        '<div class="nr-seedrow"><button id="btnGseedStart" class="nr-btn nr-btn--primary nr-btn--sm" data-action="gseed-start">' + icon('zap', 12) + '<span>开始 GPT 批量找种子</span></button><button id="btnGseedStop" class="nr-btn nr-btn--danger nr-btn--sm" data-action="gseed-stop" hidden>' + icon('stop', 11) + '<span>停止</span></button></div>' +
        '<div id="gseedStatus" class="nr-mt6"></div>' +
        '<div id="gseedErr" class="nr-inlineerr" role="alert" hidden></div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('headphones', 13) + '⑤ GPT 试听结果（按与所选参考样本的相似度排序）</div>' +
        '<div id="gseedRefInfo" class="nr-seedgroup__hint"></div>' +
        '<div id="gseedResults" class="nr-qseedresults"></div>' +
        '<div class="nr-seedgroup__hint">每个种子都以请求级 seed 真实调用 GPT-SoVITS api.py 重新推理（运行日志可查 [seed] 与 POST / 200），文件保存在 work\\&lt;书号&gt;\\gptseed\\jobs\\&lt;任务号&gt;\\gs_&lt;种子&gt;.wav，不复用旧音频；结果只保存在 GPT 单独目录。</div>' +
      '</div>' +
    '</div>' +
    '<div class="nr-dialog__foot"><span id="gseedFootMeta" class="nr-seedfootbar"></span><span class="nr-spacer"></span><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="close-gseed">关闭</button></div>' +
    '</div>';
  updateGseedDynamic();
}
function updateGseedDynamic() {
  const m = $('gptseedModal'); if (!m || !S.gseed.open) return;
  const g = S.gseed;
  const loadingEl = $('gseedLoading');
  if (loadingEl) {
    loadingEl.hidden = !(g.loading || g.loadError);
    loadingEl.innerHTML = g.loading ? '<span class="nr-seedstatus is-loading"><span class="nr-led nr-led--warn nr-led--pulse nr-led--sm"></span><span>正在读取 GPT 独立配置与参考样本信息…</span></span>'
      : (g.loadError ? '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>读取失败：' + esc(g.loadError) + '</span></div>' : '');
  }
  const job = g.job;
  const running = !!(job && job.status === 'running');
  const busy = !!(g.starting || running);
  const refAudioChip = $('gseedRefAudioChip'); if (refAudioChip) refAudioChip.textContent = (g.ref && g.ref.ref_audio_name) || '—';
  const voiceChip = $('gseedVoiceChip'); if (voiceChip) voiceChip.textContent = (g.voice || '—') + (g.voiceLabel ? ' · ' + g.voiceLabel : '');
  const modelChip = $('gseedModelChip'); if (modelChip) modelChip.textContent = g.modelLabel || '—';
  const rtv = $('gseedRefTextView'); if (rtv) rtv.textContent = '参考文本来源：③ 输入框文本（逐字对应当前参考音频，最多 ' + ((g.defaults && g.defaults.ref_text_max_chars) || 200) + ' 字），不再使用固定 62 字文本。';
  // 参考样本下拉：动态来自 样本 文件夹扫描结果（g.ref.samples），用签名避免无谓重建
  const selEl = $('gseedRefSelect');
  if (selEl) {
    const samples = (g.ref && Array.isArray(g.ref.samples)) ? g.ref.samples : [];
    const sig = samples.map(function (x) { return x.rel + ':' + (x.selected ? '1' : '0'); }).join('|');
    if (selEl.dataset.sig !== sig) {
      selEl.dataset.sig = sig;
      selEl.innerHTML = samples.length
        ? samples.map(function (x) { return '<option value="' + esc(x.rel) + '">' + esc(x.rel) + '（' + Math.max(1, Math.round((x.size || 0) / 1024)) + ' KB）</option>'; }).join('')
        : '<option value="">（样本文件夹里没有受支持的音频）</option>';
    }
    const curRel = (g.ref && g.ref.ref_audio_rel) || '';
    if (curRel && Array.prototype.some.call(selEl.options, function (o) { return o.value === curRel; })) selEl.value = curRel;
    selEl.disabled = !!(busy || g.refSaving || g.loading || !samples.length);
  }
  const refMsgEl = $('gseedRefSelMsg');
  if (refMsgEl) {
    let t = '';
    if (g.refSaving) t = '正在切换参考样本（同步为本书朗读音色）并转码 24kHz 缓存…';
    else if (g.refMsg) t = g.refMsg;
    else if (g.ref && g.ref.error) t = g.ref.error;
    else if (g.ref && g.ref.ref_audio_rel) {
      t = '当前参考样本：样本/' + g.ref.ref_audio_rel + '（跟随本书朗读音色） · 24kHz 缓存 ' + (g.ref.ref_wav || '—') + (g.ref.ref_sha1 ? ' · sha1 ' + String(g.ref.ref_sha1).slice(0, 12) : '') + (g.ref.samples ? ' · 共 ' + g.ref.samples.length + ' 个可选样本' : '');
    } else t = '尚未读到本书音色对应的样本；请先在主页面「朗读设置 → 音色」选择样本并保存，或把受支持音频放进 样本 文件夹后点「刷新列表」。';
    refMsgEl.textContent = t;
  }
  const btnRef = $('btnGseedRefRefresh');
  if (btnRef) { btnRef.disabled = !!g.loading; }
  const savedChip = $('gseedSavedChip');
  if (savedChip) {
    savedChip.textContent = '已锁定（与正式生成一致）：T ' + (g.params && g.params.temperature) + ' · p ' + (g.params && g.params.top_p) + ' · k ' + (g.params && g.params.top_k) + ' · speed ' + (g.params && g.params.speed);
  }
  ['temperature', 'top_p', 'top_k', 'speed'].forEach(function (f) {
    const id = f === 'temperature' ? 'gseedTemp' : (f === 'top_p' ? 'gseedTopP' : (f === 'top_k' ? 'gseedTopK' : 'gseedSpeed'));
    const el = $(id);
    if (el) { el.value = String(g.params[f]); el.disabled = true; }
  });
  const tt = $('gseedTestText'); if (tt && document.activeElement !== tt) tt.value = g.testText || '';
  const ttc = $('gseedTestCount');
  if (ttc) { const n = (g.testText || '').length, mx = (g.defaults && g.defaults.test_max_chars) || 200; ttc.textContent = n + '/' + mx; ttc.className = 'nr-seedcounter' + (n > mx ? ' is-err' : (n >= mx - 10 ? ' is-warn' : '')); }
  const sd = $('gseedSeeds'); if (sd && document.activeElement !== sd) sd.value = g.seedsText || '';
  const cnt = $('gseedCount'); if (cnt && document.activeElement !== cnt) cnt.value = g.count;
  const lo = (g.defaults && g.defaults.seed_min) || 10, hi = (g.defaults && g.defaults.seed_max) || 20;
  const chint = $('gseedCountHint');
  if (chint) chint.textContent = '随机 ' + lo + '~' + hi + ' 个；指定种子时忽略随机数量';
  const cdec = $('gseedCountDec'), cinc = $('gseedCountInc');
  if (cdec) cdec.disabled = busy; if (cinc) cinc.disabled = busy;
  const msg = $('gseedSavedMsg'); if (msg) msg.textContent = g.savedMsg || '';
  const btnStart = $('btnGseedStart');
  if (btnStart) {
    const canStart = !!(gptSeedAvailable() && g.testText && String(g.testText).trim());
    btnStart.disabled = !(canStart && !busy && !g.loading);
    btnStart.title = !gptSeedAvailable() ? '当前不是 GPT-SoVITS 模式' : (!String(g.testText || '').trim() ? '请先在此填写本次试听用的输入文本' : '');
    btnStart.innerHTML = g.starting ? '<span class="nr-spin"></span><span>正在启动…</span>' : (running ? '<span class="nr-spin"></span><span>GPT 批量合成中 ' + (job.done || 0) + '/' + (job.total || 0) + '…</span>' : icon('zap', 12) + '<span>开始 GPT 批量找种子</span>');
  }
  const btnStop = $('btnGseedStop');
  if (btnStop) { btnStop.hidden = !running; btnStop.disabled = !!g.stopping; btnStop.innerHTML = g.stopping ? '<span class="nr-spin"></span><span>停止中…</span>' : icon('stop', 11) + '<span>停止</span>'; }
  const errEl = $('gseedErr');
  if (errEl) { const em = g.error || (job && job.status === 'error' ? (job.error || 'GPT 批量试听失败') : ''); errEl.hidden = !em; errEl.innerHTML = em ? icon('alert-circle', 13) + '<span>' + esc(em) + '</span>' : ''; }
  const stEl = $('gseedStatus'); if (stEl) stEl.innerHTML = gseedProgressHtml();
  const riEl = $('gseedRefInfo');
  if (riEl) {
    if (job && job.ref && job.ref.sample) {
      riEl.textContent = '上批参考样本：' + (job.ref.sample_rel || job.ref.sample) + '（' + job.ref.duration_s + ' 秒 · 基频 ' + (job.ref.f0 != null ? job.ref.f0 : '—') + ' Hz · 语速 ' + job.ref.rate + ' 字/秒 · 参考文本 ' + job.ref.chars + ' 字） · 上批测试文本：' + ((job.params && job.params.test_text) || '—');
    } else riEl.textContent = '参考样本跟随本书朗读音色（来自项目 样本 文件夹，mp3 / wav / m4a / ogg / flac），参考文本取 ③ 输入框文本；尚未跑过 GPT 批量任务。';
  }
  const resEl = $('gseedResults');
  if (resEl) {
    const sig = gseedResultsSig(job);
    if (resEl.dataset.sig !== sig) {
      const playing = captureQseedAudio();
      resEl.dataset.sig = sig;
      resEl.innerHTML = gseedResultsHtml();
      restoreQseedAudio(resEl, playing);
    }
  }
  const foot = $('gseedFootMeta');
  if (foot) {
    foot.textContent = 'GPT-SoVITS 链路 · 引擎 ' + (g.adapter || g.engine || 'sovits') + ' · 音色 ' + (g.voice || '—') + '（' + (g.voiceLabel || '') + '） · 锁定参数 ' + (g.params ? ('T' + g.params.temperature + ' p' + g.params.top_p + ' k' + g.params.top_k + ' s' + g.params.speed + '（与正式生成一致）') : '—');
  }
}
async function loadGseedState(token) {  const g = S.gseed, bid = S.bid;
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/gptseed');
    if (token !== g.token || !g.open || S.bid !== bid) return;
    g.loading = false; g.loadError = '';
    g.config = r.config || null;
    g.defaults = r.defaults || {};
    g.ref = r.ref || null;
    g.refSaving = false;
    g.voice = r.voice || ''; g.voiceLabel = r.voice_label || '';
    g.engine = r.engine || 'sovits'; g.adapter = r.adapter || ''; g.model = r.model || ''; g.gptModel = r.gpt_model || ''; g.modelLabel = r.model_label || '';
    if (r.config && r.config.params) {
      g.params = { temperature: String(r.config.params.temperature), top_p: String(r.config.params.top_p), top_k: String(r.config.params.top_k), speed: String(r.config.params.speed) };
      g.savedParams = r.config.saved ? Object.assign({}, r.config.params) : null;
      g.savedAt = r.config.updated_at || 0;
    }
    g.job = r.job && r.job.job_id ? r.job : null;
    if (g.job && g.job.params && g.job.params.test_text && !g.testText) g.testText = g.job.params.test_text;
    g.error = '';
    updateGseedDynamic();
    if (g.job && g.job.status === 'running') startGseedPoll();
  } catch (e) {
    if (token !== g.token || !g.open) return;
    g.loading = false; g.loadError = e.message || String(e);
    updateGseedDynamic();
  }
}
async function refreshGseedSamples(showToast) {
  // 只重新扫描 样本 文件夹并更新参考样本列表/选择状态；不动当前已填的测试文本与未保存参数
  const g = S.gseed, bid = S.bid;
  if (!bid || !g.open) return;
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/gptseed');
    if (!g.open || S.bid !== bid) return;
    g.ref = r.ref || g.ref;
    if (r.voice) { g.voice = r.voice; g.voiceLabel = r.voice_label || ''; }
    if (!g.refSaving) g.refSaving = false;
    updateGseedDynamic();
    if (showToast) toast('已重新扫描 样本 文件夹：' + (((g.ref && g.ref.samples) || []).length) + ' 个可选样本', 'info');
  } catch (e) {
    toast('刷新样本列表失败：' + e.message, 'error');
  }
}
async function saveGseedRef(rel) {
  // 切换 GPT 参考样本 = 同步修改本书生产音色（同一事实源），主页面音色与 GPT 试听保持一致
  const g = S.gseed, bid = S.bid;
  if (!bid || g.refSaving || !rel) return;
  if (g.job && g.job.status === 'running') { toast('GPT 批量任务运行中：等结束或先停止再切换参考样本', 'warning'); updateGseedDynamic(); return; }
  const oldRef = g.ref;
  g.refSaving = true; g.refMsg = ''; g.error = '';
  updateGseedDynamic();
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/gptseed/ref', { method: 'POST', body: { path: rel } });
    if (!g.open || S.bid !== bid) return;
    g.refSaving = false;
    g.ref = r.ref || g.ref;
    if (r.voice) { g.voice = r.voice; g.voiceLabel = r.voice_label || ''; }
    g.refMsg = '已同步为本书朗读音色：样本/' + ((g.ref && g.ref.ref_audio_rel) || rel) + '（24kHz WAV 缓存 ' + ((g.ref && g.ref.ref_wav) || '—') + '）';
    updateGseedDynamic();
    toast('GPT 参考样本已同步为本书音色：' + ((g.ref && g.ref.ref_audio_rel) || rel), 'success');
    await refreshBook(true);
    renderBatchParams();
    if (S.gseed.open) await loadGseedState(++S.gseed.token);
  } catch (e) {
    g.refSaving = false;
    g.ref = oldRef || g.ref;
    g.error = '切换参考样本失败：' + e.message;
    g.refMsg = '';
    updateGseedDynamic(); toast(g.error, 'error');
    await refreshGseedSamples(false);
  }
}
async function openGseedModal() {
  if (!S.bid) { toast('先从左侧打开一本书', 'warning'); return; }
  if (!gptSeedAvailable()) { toast('当前不是 GPT-SoVITS 模式：请先在“朗读设置”里切换 TTS 引擎', 'warning'); return; }
  const g = S.gseed;
  if (g.open) return;
  // 切换到另一本书时重置 GPT 任务状态，避免跨书复用旧结果
  if (g.bid !== S.bid) {
    stopGseedPoll();
    g.bid = S.bid; g.job = null; g.testText = ''; g.error = ''; g.savedMsg = '';
  }
  g.refMsg = ''; g.refSaving = false;
  g.open = true;
  const token = ++g.token;
  g.loading = true; g.loadError = ''; g.starting = false; g.stopping = false;
  renderGseedModal();
  showModalEl($('gptseedModal'), '#gseedTestText');
  await loadGseedState(token);
}
function closeGseedModal() {
  const m = $('gptseedModal'); if (!m) return;
  const g = S.gseed;
  g.open = false; g.token += 1;
  stopGseedPoll();
  m.querySelectorAll('audio').forEach(function (a) { try { a.pause(); a.removeAttribute('src'); a.load(); } catch (e) {} });
  hideModalEl(m);
  m.innerHTML = '';
  g.starting = false; g.stopping = false;
}
function stopGseedPoll() {
  const g = S.gseed;
  if (g.pollTimer) { clearTimeout(g.pollTimer); g.pollTimer = null; }
}
function startGseedPoll() {
  const g = S.gseed;
  stopGseedPoll();
  const job = g.job;
  if (!job || job.status !== 'running') return;
  const bid = S.bid, jid = job.job_id;
  const tick = async function () {
    g.pollTimer = null;
    if (!g.open || S.bid !== bid) return;
    try {
      const ctl = new AbortController();
      const tm = setTimeout(function () { ctl.abort(); }, 8000);
      let r = null;
      try { r = await api('/api/book/' + encodeURIComponent(bid) + '/gptseed', { signal: ctl.signal }); }
      finally { clearTimeout(tm); }
      if (!g.open || S.bid !== bid || !g.job || g.job.job_id !== jid) return;
      const prev = g.job.status;
      const nj = r.job && r.job.job_id === jid ? r.job : null;
      if (nj) g.job = nj;
      updateGseedDynamic();
      if (g.job.status !== 'running') {
        if (prev === 'running') {
          if (g.job.status === 'done') toast('GPT 批量找种子完成：成功 ' + ((g.job.items || []).filter(function (x) { return x.score != null; }).length) + ' 个种子', 'success');
          else if (g.job.status === 'cancelled') toast('GPT 批量找种子已停止', 'info');
          else if (g.job.status === 'error') toast('GPT 批量找种子失败：' + (g.job.error || ''), 'error');
        }
        return;
      }
    } catch (e) { /* 超时或断连：下一轮再取 */ }
    if (g.open && S.bid === bid && g.job && g.job.job_id === jid && g.job.status === 'running')
      g.pollTimer = setTimeout(tick, 1200);
  };
  g.pollTimer = setTimeout(tick, 1200);
}
function gseedParseParams() {
  const g = S.gseed, p = g.params || {};
  const out = {
    temperature: Number(p.temperature), top_p: Number(p.top_p),
    top_k: parseInt(p.top_k, 10), speed: Number(p.speed)
  };
  if (!Number.isFinite(out.temperature)) throw new Error('temperature 必须是数字');
  if (!Number.isFinite(out.top_p)) throw new Error('top_p 必须是数字');
  if (!Number.isFinite(out.top_k)) throw new Error('top_k 必须是整数');
  if (!Number.isFinite(out.speed)) throw new Error('speed 必须是数字');
  return out;
}
async function saveGseedConfig() {
  const g = S.gseed, bid = S.bid;
  if (!bid || g.saving) return;
  let params;
  try { params = gseedParseParams(); } catch (e) { g.error = e.message; updateGseedDynamic(); toast(e.message, 'warning'); return; }
  g.saving = true; g.error = ''; g.savedMsg = '';
  updateGseedDynamic();
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/gptseed/config', { method: 'POST', body: { params: params } });
    if (!g.open) return;
    g.saving = false;
    g.config = r.config || g.config;
    g.savedParams = Object.assign({}, (r.config && r.config.params) || params);
    g.savedAt = (r.config && r.config.updated_at) || 0;
    g.savedMsg = '已保存为 GPT 独立配置（仅 GPT 批量找种子使用）';
    updateGseedDynamic();
    toast('GPT 独立采样参数已保存', 'success');
  } catch (e) {
    g.saving = false; g.error = '保存失败：' + e.message;
    updateGseedDynamic(); toast(g.error, 'error');
  }
}
async function startGseedBatch() {
  const g = S.gseed, bid = S.bid;
  if (!bid || g.starting || (g.job && g.job.status === 'running')) return;
  if (!gptSeedAvailable()) { g.error = '当前不是 GPT-SoVITS 模式：请先在“朗读设置”里切换 TTS 引擎'; updateGseedDynamic(); toast(g.error, 'warning'); return; }
  const testText = String(g.testText || '').trim();
  const maxTest = (g.defaults && g.defaults.test_max_chars) || 200;
  if (!testText) { g.error = '请先在 ③ 输入文本里填写本次试听文本'; updateGseedDynamic(); toast(g.error, 'warning'); const el = $('gseedTestText'); if (el) el.focus(); return; }
  if (testText.length > maxTest) { g.error = '测试文本请控制在 ' + maxTest + ' 字以内'; updateGseedDynamic(); toast(g.error, 'warning'); return; }
  let params;
  try { params = gseedParseParams(); } catch (e) { g.error = e.message; updateGseedDynamic(); toast(e.message, 'warning'); return; }
  let seeds = null;
  const rawSeeds = String(g.seedsText || '').trim();
  if (rawSeeds) {
    const parts = rawSeeds.replace(/[，、;；\s]+/g, ',').split(',').filter(function (x) { return x !== ''; });
    if (!parts.length || parts.length > 20) { g.error = '指定种子 1~20 个'; updateGseedDynamic(); toast(g.error, 'warning'); return; }
    seeds = [];
    for (let i = 0; i < parts.length; i++) {
      if (!/^\d+$/.test(parts[i]) || Number(parts[i]) > 2147483647) { g.error = '种子必须是 0~2147483647 的整数：' + parts[i]; updateGseedDynamic(); toast(g.error, 'warning'); return; }
      const n = Number(parts[i]);
      if (seeds.indexOf(n) < 0) seeds.push(n);
    }
    if (!seeds.length) { g.error = '至少需要 1 个种子'; updateGseedDynamic(); toast(g.error, 'warning'); return; }
  }
  const count = clampNum(parseInt(g.count, 10) || 12, (g.defaults && g.defaults.seed_min) || 10, (g.defaults && g.defaults.seed_max) || 20);
  g.starting = true; g.error = '';
  updateGseedDynamic();
  try {
    const body = { test_text: testText, params: params };
    if (seeds) body.seeds = seeds; else body.count = count;
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/gptseed/start', { method: 'POST', body: body });
    if (S.bid !== bid || !g.open) return;
    g.starting = false;
    g.job = r.job || null;
    if (r.job && r.job.params) {
      const jp = r.job.params;
      g.params = { temperature: String(jp.temperature), top_p: String(jp.top_p), top_k: String(jp.top_k), speed: String(jp.speed) };
    }
    updateGseedDynamic();
    startGseedPoll();
    toast('已开始 GPT 批量找种子：' + ((r.job && r.job.total) || 0) + ' 个种子，只换 seed，其他条件固定', 'info');
  } catch (e) {
    g.starting = false; g.error = e.message;
    updateGseedDynamic(); toast('开始失败：' + e.message, 'error');
  }
}
async function stopGseedBatch() {
  const g = S.gseed, bid = S.bid;
  if (!bid || g.stopping || !g.job || g.job.status !== 'running') return;
  g.stopping = true; updateGseedDynamic();
  try {
    await api('/api/book/' + encodeURIComponent(bid) + '/gptseed/stop', { method: 'POST', body: {} });
    toast('已请求停止，等当前这条 GPT 合成结束', 'info');
  } catch (e) { toast('停止失败：' + e.message, 'error'); }
  g.stopping = false; updateGseedDynamic();
}

/* ---------------- ChatTTS 参数编辑器（找种子 / 随机音色探索共用；说明与范围来自 /api/chattts/lab） ---------------- */
const CL_CORE_KEYS = ['temperature', 'top_p', 'top_k', 'repetition_penalty', 'speed', 'skip_refine'];
function clMeta() { return (S.chatlab && S.chatlab.meta) ? S.chatlab.meta : null; }
function loadChatlabMeta(force) {
  if (!S.chatlab) S.chatlab = { meta: null, loading: null, failed: '', rev: 0 };
  if (!force && S.chatlab.meta) return Promise.resolve(S.chatlab.meta);
  if (!force && S.chatlab.loading) return S.chatlab.loading;
  S.chatlab.failed = '';
  S.chatlab.loading = api('/api/chattts/lab').then(function (m) {
    S.chatlab.meta = m; S.chatlab.loading = null; S.chatlab.rev = (S.chatlab.rev || 0) + 1;
    // 正式配置更新后，如果当前没有改过表单，同步一次默认值
    return m;
  }).catch(function (e) {
    S.chatlab.loading = null; S.chatlab.failed = e.message || String(e);
    throw e;
  });
  return S.chatlab.loading;
}
function clAllParams() {
  const m = clMeta(); if (!m) return [];
  const out = [];
  (m.schema || []).forEach(function (g) { (g.params || []).forEach(function (p) { out.push(p); }); });
  return out;
}
function clInitForm(prefix, holder, params) {
  const all = clAllParams();
  if (!all.length) return;
  const form = {};
  all.forEach(function (p) {
    const v = params && params[p.key] !== undefined ? params[p.key] : ((S.chatlab.meta && S.chatlab.meta.formal && S.chatlab.meta.formal[p.key] !== undefined) ? S.chatlab.meta.formal[p.key] : p.default);
    form[p.key] = p.kind === 'bool' ? (Number(v) ? 1 : 0) : String(v == null ? '' : v);
  });
  holder.paramForm = form;
  holder.paramFormRev = (holder.paramFormRev || 0) + 1;
}
function clFieldHtml(p, form, prefix) {
  const key = p.key, id = 'cl_' + prefix + '_' + key, val = form[key];
  let ctrl;
  if (p.kind === 'bool') {
    ctrl = '<label class="nr-check"><input type="checkbox" id="' + id + '" data-change="clparam" data-clparam="' + esc(key) + '" data-clprefix="' + esc(prefix) + '"' + (Number(val) ? ' checked' : '') + '><span>' + (Number(val) ? '开启（1）' : '关闭（0）') + '</span></label>';
  } else if (p.kind === 'select') {
    ctrl = '<select id="' + id + '" class="nr-select nr-clparam__select" data-change="clparam" data-clparam="' + esc(key) + '" data-clprefix="' + esc(prefix) + '">' +
      (p.options || []).map(function (o) {
        const ov = String(o[0] == null ? '' : o[0]);
        return '<option value="' + esc(ov) + '"' + (ov === String(val) ? ' selected' : '') + '>' + esc(o[1]) + '</option>';
      }).join('') + '</select>';
  } else if (p.kind === 'text') {
    ctrl = '<input type="text" id="' + id + '" class="nr-input nr-clparam__text" data-change="clparam" data-clparam="' + esc(key) + '" data-clprefix="' + esc(prefix) + '" value="' + esc(val) + '" placeholder="留空 = 默认" autocomplete="off" spellcheck="false">';
  } else {
    const step = p.kind === 'float' ? '0.01' : '1';
    ctrl = '<input type="number" id="' + id + '" class="nr-input nr-clparam__num" min="' + esc(p.min) + '" max="' + esc(p.max) + '" step="' + step + '" data-change="clparam" data-clparam="' + esc(key) + '" data-clprefix="' + esc(prefix) + '" value="' + esc(val) + '">';
  }
  let metaTxt;
  if (p.kind === 'int' || p.kind === 'float') metaTxt = '默认 ' + p.default + ' · 范围 ' + p.min + '~' + p.max;
  else if (p.kind === 'bool') metaTxt = '取值 0/1 · 默认 ' + (Number(p.default) ? '1' : '0');
  else if (p.kind === 'select') metaTxt = '默认 ' + (String(p.default) ? p.default : '空（自动）');
  else metaTxt = '自由文本 · 留空 = 默认';
  return '<div class="nr-clparam"><div class="nr-clparam__head"><label class="nr-clparam__label" for="' + id + '">' + esc(p.label) + '<code>' + esc(key) + '</code></label><span class="nr-clparam__ctrl">' + ctrl + '</span><span class="nr-clparam__meta">' + esc(metaTxt) + '</span></div><div class="nr-clparam__desc">' + esc(p.desc) + '</div></div>';
}
function clEditorHtml(prefix, form) {
  const all = clAllParams();
  if (!all.length) {
    if (S.chatlab && S.chatlab.failed) return '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>读取参数说明失败：' + esc(S.chatlab.failed) + '（点「读回正式配置值」重试）</span></div>';
    return '<div class="nr-hint">正在读取 ChatTTS 参数说明…</div>';
  }
  const core = all.filter(function (p) { return CL_CORE_KEYS.indexOf(p.key) >= 0; });
  const adv = all.filter(function (p) { return CL_CORE_KEYS.indexOf(p.key) < 0; });
  function rows(list) { return list.map(function (p) { return clFieldHtml(p, form, prefix); }).join(''); }
  return '<div class="nr-clparam-grid">' + rows(core) + '</div>' +
    '<details class="nr-clparams-adv"><summary>高级参数：切分 / 解码 / 文本规范化 / 文本优化 refine / 流式，共 ' + adv.length + ' 项（点开调整）</summary><div class="nr-clparam-grid">' + rows(adv) + '</div></details>' +
    '<div class="nr-hint">默认值来自当前正式合成配置；这里改只影响本批试听，不改正式配置。调好后点「保存为正式合成配置」才会给正式合成用。</div>';
}
function clRenderEditor(boxId, prefix, holder) {
  const box = $(boxId); if (!box) return;
  if (!clMeta()) {
    if (!S.chatlab || (!S.chatlab.loading && !S.chatlab.failed)) {
      loadChatlabMeta(false).then(function () {
        if (prefix === 'cv') updateChatvoiceDynamic(); else updateChatseedDynamic();
      }).catch(function () { if (prefix === 'cv') updateChatvoiceDynamic(); else updateChatseedDynamic(); });
    }
    const errSig = 'wait|' + ((S.chatlab && S.chatlab.failed) || '');
    if (box.dataset.sig !== errSig) { box.dataset.sig = errSig; box.innerHTML = clEditorHtml(prefix, {}); }
    return;
  }
  if (!holder.paramForm) clInitForm(prefix, holder, (clMeta().formal || {}));
  const sig = String(holder.paramFormRev || 0) + ':' + String(S.chatlab.rev || 0) + ':' + prefix;
  if (box.dataset.sig === sig) return;
  box.dataset.sig = sig;
  box.innerHTML = clEditorHtml(prefix, holder.paramForm);
}
function clCollectParams(prefix) {
  const meta = clMeta(); if (!meta) throw new Error('ChatTTS 参数说明尚未加载完成，请稍后重试');
  const holder = prefix === 'cv' ? S.cv : S.cseed;
  const form = holder.paramForm || {};
  const out = {};
  (meta.schema || []).forEach(function (g) {
    (g.params || []).forEach(function (p) {
      const v = form[p.key];
      if (p.kind === 'bool') { out[p.key] = Number(v) ? 1 : 0; return; }
      if (p.kind === 'select') { out[p.key] = (v == null ? '' : String(v)); return; }
      if (p.kind === 'text') { out[p.key] = (v == null ? '' : String(v)); return; }
      const fv = (meta.formal && meta.formal[p.key] !== undefined) ? meta.formal[p.key] : p.default;
      if (v === '' || v == null) { out[p.key] = fv; return; }
      const n = Number(v);
      if (!isFinite(n)) throw new Error('参数「' + p.label + '」必须是数字');
      if (p.kind === 'int') {
        if (!Number.isInteger(n)) throw new Error('参数「' + p.label + '」必须是整数');
        if (p.min != null && p.max != null && (n < p.min || n > p.max)) throw new Error('参数「' + p.label + '」超出范围 ' + p.min + '~' + p.max);
        out[p.key] = n;
      } else {
        if (p.min != null && p.max != null && (n < p.min || n > p.max)) throw new Error('参数「' + p.label + '」超出范围 ' + p.min + '~' + p.max);
        out[p.key] = n;
      }
    });
  });
  return out;
}
function clParamSummary(prefix) {
  const holder = prefix === 'cv' ? S.cv : S.cseed;
  const f = holder.paramForm || {};
  if (f.temperature === undefined) return '';
  return 'T' + f.temperature + ' · top_p ' + f.top_p + ' · top_k ' + f.top_k + ' · 重复惩罚 ' + f.repetition_penalty + ' · speed ' + f.speed + ' · skip_refine ' + f.skip_refine;
}
function clOnParamInput(t, fromChange) {
  const prefix = t.dataset.clprefix === 'cv' ? 'cv' : 'cs';
  const key = t.dataset.clparam;
  const holder = prefix === 'cv' ? S.cv : S.cseed;
  if (!holder || !key) return;
  if (!holder.paramForm) clInitForm(prefix, holder, (clMeta() && clMeta().formal) || {});
  if (!holder.paramForm) return;
  if (t.type === 'checkbox') {
    holder.paramForm[key] = t.checked ? 1 : 0;
    const sp = t.nextElementSibling; if (sp) sp.textContent = t.checked ? '开启（1）' : '关闭（0）';
  } else {
    holder.paramForm[key] = t.value;
  }
  if (fromChange) {
    if (prefix === 'cv') updateChatvoiceDynamic(); else updateChatseedDynamic();
  } else if (prefix === 'cv') {
    const hint = $('cvFixedHint');
    if (hint) hint.textContent = '本批表单参数：' + (clParamSummary('cv') || '—') + '（只影响本批候选；点「保存为正式合成配置」才会给正式合成用）';
  } else {
    const hint = $('cseedFormHint');
    if (hint) hint.textContent = '本次表单参数：' + (clParamSummary('cs') || '—') + '（只影响本批试听；点「保存为正式合成配置」才会给正式合成用）';
  }
}
async function clResetForm(prefix) {
  let meta;
  try { meta = await loadChatlabMeta(true); } catch (e) { toast('读取正式配置失败：' + e.message, 'error'); return; }
  const holder = prefix === 'cv' ? S.cv : S.cseed;
  clInitForm(prefix, holder, meta.formal || {});
  if (prefix === 'cv') updateChatvoiceDynamic(); else updateChatseedDynamic();
  toast('已读回当前正式合成配置值（尚未保存）', 'info');
}
async function clSaveFormal(prefix) {
  let params;
  try { params = clCollectParams(prefix); } catch (e) { toast(e.message, 'error'); return; }
  const meta = clMeta() || {};
  const formal = meta.formal || {};
  const labelMap = {};
  clAllParams().forEach(function (p) { labelMap[p.key] = p.label; });
  const diffs = [];
  Object.keys(params).forEach(function (k) {
    if (String(formal[k]) !== String(params[k])) diffs.push('· ' + (labelMap[k] || k) + '（' + k + '）：' + formal[k] + ' → ' + params[k]);
  });
  const ok = await confirmDlg({
    title: '把这套参数保存为正式合成配置？',
    body: '保存后正式合成（批量制作）与后续找种子、随机音色任务都用这份配置（写入 .cache\\chattts_formal.json，不改 .env）。\n\n' + (diffs.length ? ('与当前正式配置的差异：\n' + diffs.join('\n')) : '（与当前正式配置相同）'),
    okText: '保存为正式配置'
  });
  if (!ok) return;
  try {
    const r = await api('/api/chattts/lab/formal', { method: 'POST', body: { params: params } });
    if (S.chatlab && S.chatlab.meta) { S.chatlab.meta.formal = r.formal; S.chatlab.meta.formal_saved = true; S.chatlab.rev = (S.chatlab.rev || 0) + 1; }
    if (S.cseed.config) { S.cseed.config.params = r.formal; S.cseed.params = r.formal; }
    if (S.cv.config) S.cv.config.params = r.formal;
    if (S.cseed.paramForm) clInitForm('cs', S.cseed, r.formal);
    if (S.cv.paramForm) clInitForm('cv', S.cv, r.formal);
    toast('已保存为正式合成配置：正式合成、找种子、随机音色任务都会使用它', 'success');
    updateChatseedDynamic(); updateChatvoiceDynamic();
  } catch (e) { toast('保存正式配置失败：' + e.message, 'error'); }
}
function updateChatseedView() {
  const view = (S.cseed && S.cseed.view) || 'seed';
  const ws = $('cseedWorkspace'), vw = $('cvWorkspace');
  if (ws) ws.hidden = view !== 'seed';
  if (vw) vw.hidden = view !== 'voice';
  const p = $('panelChatseed');
  if (p) p.querySelectorAll('.nr-cs-subtab').forEach(function (b) {
    const on = b.dataset.view === view;
    b.classList.toggle('is-on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
}

/* ---------------- ChatTTS 专用找种子（独立面板：不使用白洁样板与相似度评分，只换 text_seed） ---------------- */
function chatSeedAvailable() { return !!(S.ov && S.ov.tts_engine === 'chattts'); }
function cseedProgressHtml() {
  const c = S.cseed, job = c.job;
  if (c.loading) return '<span class="nr-seedstatus is-loading"><span class="nr-led nr-led--warn nr-led--pulse nr-led--sm"></span><span>正在读取 ChatTTS 固定参数与本书音色…</span></span>';
  if (!job || !job.job_id) return '<span class="nr-seedstatus"><span class="nr-led nr-led--off nr-led--sm"></span><span>准备就绪：填写试听文本与种子后开始（ChatTTS 独立链路）</span></span>';
  const running = job.status === 'running';
  const cls = running ? 'is-loading' : (job.status === 'done' ? 'is-ok' : (job.status === 'cancelled' ? '' : 'is-err'));
  const led = running ? 'warn' : (job.status === 'done' ? 'ok' : (job.status === 'cancelled' ? 'off' : 'err'));
  const pct = job.total ? Math.round((job.done || 0) * 100 / job.total) : 0;
  return '<div class="nr-qseed-prog"><div class="nr-qseed-prog__row"><span class="nr-seedstatus ' + cls + '" role="status" aria-live="polite"><span class="nr-led nr-led--' + led + (running ? ' nr-led--pulse' : '') + ' nr-led--sm"></span><span>' + esc(job.message || (running ? 'ChatTTS 批量合成中…' : '')) + '</span></span><span class="nr-qseed-prog__num">' + (job.done || 0) + '/' + (job.total || 0) + '</span></div>' +
    '<div class="nr-qseed-prog__bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '"><i style="width:' + pct + '%"></i></div></div>';
}
function cseedResultsSig(job) {
  if (!job || !job.job_id) return 'none';
  const info = seedInfoValid();
  const curSeed = info ? info.seed : '';
  const items = job.items || [];
  return [job.job_id, job.status, 'cur:' + curSeed, items.map(function (it) { return [it.seed, it.error ? 'e' : '', it.url || '', it.duration_s == null ? '-' : it.duration_s].join(':'); }).join(',')].join('|');
}
function cseedResultsHtml() {
  const job = S.cseed.job;
  if (!job || !job.job_id) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">ChatTTS 试听结果会显示在这里：每个种子对应一条真实传 text_seed 的合成音频，按生成顺序列出，不做样板相似度打分</div></div>';
  if (job.status === 'error') return '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>' + esc(job.error || job.message || '上一批 ChatTTS 任务失败') + '</span></div>';
  if (job.status === 'cancelled') return '<div class="nr-hint">上一批 ChatTTS 任务已停止，结果未完成；请重新开始。</div>';
  const items = (job.items || []).slice();
  if (!items.length) return job.status === 'running' ? '<div class="nr-hint">正在等待第一条合成结果…</div>' : '<div class="nr-hint">没有返回试听音频</div>';
  const info = seedInfoValid();
  const rows = [];
  items.forEach(function (it, idx) {
    if (it.error != null || !it.url) {
      rows.push('<div class="nr-qseedres is-error"><div class="nr-qseedres__head"><span class="nr-qseedres__seed">种子 ' + esc(String(it.seed)) + '</span><span class="nr-tag nr-tag--err">合成失败</span></div><div class="nr-qseedres__err">' + esc(it.error || '（未返回音频）') + '</div></div>');
      return;
    }
    const isCur = !!(info && Number(info.seed) === Number(it.seed));
    const busy = S.seed.selecting != null;
    let badges = '';
    if (isCur) badges += '<span class="nr-tag nr-tag--seed">当前使用中</span>';
    const metas = [];
    metas.push('时长 ' + (it.duration_s != null ? esc(String(it.duration_s)) + ' 秒' : '—'));
    metas.push('语速 ' + (it.rate != null ? esc(String(it.rate)) + ' 字/秒' : '—'));
    metas.push('基频 ' + (it.f0 != null ? esc(String(it.f0)) + ' Hz' : '—'));
    if (it.elapsed_s != null) metas.push('合成耗时 ' + esc(String(it.elapsed_s)) + ' 秒');
    rows.push('<div class="nr-qseedres"><div class="nr-qseedres__head">' +
      '<span class="nr-qseedres__rank" title="生成顺序">' + (idx + 1) + '</span>' +
      '<span class="nr-qseedres__seed">种子 ' + esc(String(it.seed)) + '</span>' + badges +
      '<span class="nr-spacer"></span>' +
      '<button class="nr-btn ' + (isCur ? 'nr-btn--secondary' : 'nr-btn--primary') + ' nr-btn--sm" data-action="cseed-use" data-seed="' + esc(String(it.seed)) + '"' + (isCur || busy ? ' disabled' : '') + '>' +
      (S.seed.selecting === it.seed ? '<span class="nr-spin"></span>设为全书种子…' : (isCur ? '当前使用中' : '使用此种子')) + '</button></div>' +
      '<div class="nr-qseedres__meta">' + metas.join(' · ') + '</div>' +
      '<audio controls preload="none" data-qseed-audio="1" data-src="' + esc(it.url) + '" src="' + esc(it.url) + '"></audio></div>');
  });
  return rows.join('');
}
function renderChatseedModal() {
  const m = $('chatseedModal'); if (!m || !S.cseed.open) return;
  const c = S.cseed;
  m.innerHTML = '<div class="nr-dialog nr-dialog--qseed" role="dialog" aria-modal="true" aria-labelledby="cseedTitle" tabindex="-1">' +
    '<div class="nr-dialog__head"><h3 class="nr-dialog__title" id="cseedTitle">ChatTTS 专用找种子（独立链路）</h3><span class="nr-spacer"></span><button class="nr-iconbtn nr-iconbtn--sm" data-action="close-cseed" aria-label="关闭 ChatTTS 找种子" data-tip="关闭">' + icon('x', 13) + '</button></div>' +
    '<div class="nr-dialog__body">' +
      '<div id="cseedLoading" class="nr-hint" hidden></div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('waveform', 13) + '① 试听音色与固定参数（ChatTTS 预训练多音色 · 不使用样板音频）</div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">试听音色</span><select id="cseedVoice" class="nr-select nr-qseed-grow" data-change="cseed-voice" aria-label="ChatTTS 试听音色"><option value="">正在读取预置音色…</option></select><span id="cseedVoiceHint" class="nr-hint"></span></div>' +
        '<div class="nr-qseed-fixed">' +
          '<span class="nr-qseed-chip">本书当前种子 <b id="cseedCurSeedChip">—</b></span>' +
          '<span class="nr-qseed-chip">本书当前音色 <b id="cseedBookVoiceChip">—</b></span>' +
          '<span class="nr-qseed-chip">实际模型 <b id="cseedModelChip">—</b></span>' +
          '<span class="nr-qseed-chip">温度 temperature（控制语音生成的随机性，越低越稳定、越高变化越明显） <b id="cseedTempChip">—</b></span>' +
          '<span class="nr-qseed-chip">累计采样范围 top_p（按概率从高到低累计到 0.7 的候选词中选择，越小越集中） <b id="cseedTopPChip">—</b></span>' +
          '<span class="nr-qseed-chip">候选词数量 top_k（每一步最多考虑 20 个候选词） <b id="cseedTopKChip">—</b></span>' +
          '<span class="nr-qseed-chip">语速 speed <b id="cseedSpeedChip">—</b></span>' +
          '<span class="nr-qseed-chip">跳过文本改写 skip_refine <b id="cseedRefineChip">—</b></span>' +
          '<span class="nr-qseed-chip">文本字数 <b id="cseedMaxCharsChip">不设上限</b></span>' +
        '</div>' +
        '<div class="nr-qseed-fixed">' +
          '<span class="nr-qseed-chip">种子传递 <b>text_seed 请求级随机种子</b></span>' +
          '<span class="nr-qseed-chip">参考样本 <b>不使用（ChatTTS 不接收参考录音）</b></span>' +
          '<span class="nr-qseed-chip">相似度评分 <b>不做（按耳朵试听比较）</b></span>' +
        '</div>' +
        '<div class="nr-seedgroup__hint">ChatTTS 是预训练多音色种子模型：音色由 speaker 目录的预置说话人向量决定（共 24 个预置音色），本面板可临时选择本次试听用哪个音色，默认跟随本书当前音色；选择只影响本次试听，不改写本书朗读音色（正式合成请在主页面「朗读设置 → 音色」切换）。不会拿白洁样板克隆声音。采样参数与正式合成统一锁定（temperature=0.3、top_p=0.7、top_k=20、speed=5、skip_refine=1 不改写原文），不随页面其他输入框变化。种子只改 text_seed，影响语气、停顿和韵律细节，不会把所选音色变成另一个人。</div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('file-text', 13) + '② 试听文本（原样送 ChatTTS，不改写）</div>' +
        '<textarea id="cseedTestText" class="nr-textarea nr-mt4" rows="6" style="display:block;width:100%;max-width:100%;min-width:0;box-sizing:border-box;resize:horizontal" placeholder="在此填写本次试听的小说正文，不设字数上限；仅用于这一批种子试听，不修改小说原文、切段稿或生产标注" aria-label="ChatTTS 试听文本"></textarea>' +
        '<div class="nr-seedrow nr-seedrow--end"><span id="cseedTestCount" class="nr-seedcounter">0 字</span></div>' +
        '<div class="nr-seedrow"><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="cseed-load-test" id="btnCseedLoadTest">' + icon('file-text', 12) + '<span>从本书取一段正文</span></button><span id="cseedTestMsg" class="nr-hint"></span></div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('zap', 13) + '③ 批量种子（只换 text_seed，音色和采样参数固定）</div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">指定种子</span><input id="cseedSeeds" class="nr-input nr-qseed-grow" type="text" placeholder="如 12345, 54321, 777（逗号或空格分隔，最多 20 个）；留空则按右侧数量随机" aria-label="指定种子列表"></div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">随机数量</span><div class="nr-stepper"><button id="cseedCountDec" data-action="cseed-count" data-delta="-1" aria-label="减少随机种子数量">−</button><input id="cseedCount" type="number" min="10" max="20" step="1" data-change="cseed-count" aria-label="随机种子数量"><button id="cseedCountInc" data-action="cseed-count" data-delta="1" aria-label="增加随机种子数量">+</button></div><span id="cseedCountHint" class="nr-hint"></span></div>' +
        '<div class="nr-seedrow"><button id="btnCseedStart" class="nr-btn nr-btn--primary nr-btn--sm" data-action="cseed-start">' + icon('zap', 12) + '<span>开始 ChatTTS 找种子</span></button><button id="btnCseedStop" class="nr-btn nr-btn--danger nr-btn--sm" data-action="cseed-stop" hidden>' + icon('stop', 11) + '<span>停止</span></button></div>' +
        '<div id="cseedStatus" class="nr-mt6"></div>' +
        '<div id="cseedErr" class="nr-inlineerr" role="alert" hidden></div>' +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('headphones', 13) + '④ 试听结果（按生成顺序列出，不做相似度排名）</div>' +
        '<div id="cseedRefInfo" class="nr-seedgroup__hint"></div>' +
        '<div id="cseedResults" class="nr-qseedresults"></div>' +
        '<div class="nr-seedgroup__hint">每个种子都以 text_seed 真实调用 ChatTTS-ui /tts 重新推理，文件保存在 work\\&lt;书号&gt;\\chatseed\\jobs\\&lt;任务号&gt;\\cs_&lt;种子&gt;.wav，不复用旧音频，也不与 Qwen3 quickseed、GPT gptseed 目录混放。ChatTTS 在 GTX 1080 上逐条推理较慢，10~20 个种子需要几分钟，等整批结束或边出边试听都可以。</div>' +
      '</div>' +
      cvSectionHtml() +
    '</div>' +
    '<div class="nr-dialog__foot"><span id="cseedFootMeta" class="nr-seedfootbar"></span><span class="nr-spacer"></span><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="close-cseed">关闭</button></div>' +
    '</div>';
  updateChatseedDynamic();
  updateChatvoiceDynamic();
}
function renderChatseedPage() {
  const p = $('panelChatseed'); if (!p || !S.cseed.open) return;
  const view = S.cseed.view || 'seed';
  p.innerHTML = '<div class="nr-panel__head">' +
    '<span class="nr-panel__title">' + icon('headphones', 13) + '快速找种子</span>' +
    '<div class="nr-cs-subtabs" role="tablist" aria-label="快速找种子视图">' +
      '<button class="nr-cs-subtab' + (view === 'seed' ? ' is-on' : '') + '" role="tab" aria-selected="' + (view === 'seed') + '" data-action="cseed-view" data-view="seed">找种子（text_seed）</button>' +
      '<button class="nr-cs-subtab' + (view === 'voice' ? ' is-on' : '') + '" role="tab" aria-selected="' + (view === 'voice') + '" data-action="cseed-view" data-view="voice">随机音色探索</button>' +
    '</div>' +
    '<span class="nr-spacer"></span>' +
    '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="goto-batch">前往批量制作</button>' +
    '</div>' +
    '<div id="cseedPageBody" class="nr-panel__body nr-chatseedpage__body">' +
      '<div id="cseedLoading" class="nr-hint" hidden></div>' +
      '<div id="cseedWorkspace" class="nr-cs-work"' + (view === 'seed' ? '' : ' hidden') + '>' +
        '<aside class="nr-cs-side" aria-label="找种子设置">' +
          '<div class="nr-cs-side__scroll">' +
            '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('waveform', 13) + '① 试听音色（ChatTTS 预置 · 不使用样板音频）</div>' +
              '<div class="nr-seedrow"><span class="nr-kv__k">试听音色</span><select id="cseedVoice" class="nr-select nr-qseed-grow" data-change="cseed-voice" aria-label="ChatTTS 试听音色"><option value="">正在读取预置音色…</option></select></div>' +
              '<div id="cseedVoiceHint" class="nr-seedgroup__hint nr-mt4"></div>' +
              '<div class="nr-qseed-fixed nr-mt6">' +
                '<span class="nr-qseed-chip">本书当前种子 <b id="cseedCurSeedChip">—</b></span>' +
                '<span class="nr-qseed-chip">本书当前音色 <b id="cseedBookVoiceChip">—</b></span>' +
                '<span class="nr-qseed-chip">实际模型 <b id="cseedModelChip">—</b></span>' +
                '<span class="nr-qseed-chip">种子传递 <b>text_seed</b></span>' +
                '<span class="nr-qseed-chip">参考样本 <b>不使用</b></span>' +
                '<span class="nr-qseed-chip">相似度评分 <b>不做</b></span>' +
              '</div>' +
              '<div class="nr-seedgroup__hint">ChatTTS 预训练多音色：音色由 speaker 目录的预置说话人向量决定，这里选只影响本次试听，不改本书朗读音色（正式音色在「批量制作 → 朗读设置 → 音色」切换）。不会拿白洁样板克隆声音。</div>' +
            '</div>' +
            '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('file-text', 13) + '② 试听文本（原样送 ChatTTS，不改写）</div>' +
              '<textarea id="cseedTestText" class="nr-textarea nr-mt4" rows="4" style="display:block;width:100%;max-width:100%;min-width:0;box-sizing:border-box;resize:vertical" placeholder="填写本次试听的小说正文，不设字数上限；只用于本批试听，不修改小说原文、切段稿或生产标注" aria-label="ChatTTS 试听文本"></textarea>' +
              '<div class="nr-seedrow nr-seedrow--end"><span id="cseedTestCount" class="nr-seedcounter">0 字</span></div>' +
              '<div class="nr-seedrow"><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="cseed-load-test" id="btnCseedLoadTest">' + icon('file-text', 12) + '<span>从本书取一段正文</span></button><span id="cseedTestMsg" class="nr-hint"></span></div>' +
            '</div>' +
            '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('sliders', 13) + '③ ChatTTS 参数（26 项可自由调整）</div>' +
              '<div id="cseedParamEditor" class="nr-clparams"></div>' +
              '<div class="nr-clparams-actions">' +
                '<button class="nr-btn nr-btn--secondary nr-btn--sm" type="button" data-action="cl-reset" data-prefix="cs">' + icon('refresh', 11) + '<span>读回正式配置值</span></button>' +
                '<button class="nr-btn nr-btn--secondary nr-btn--sm" type="button" data-action="cl-save-formal" data-prefix="cs">' + icon('check', 11) + '<span>保存为正式合成配置</span></button>' +
              '</div>' +
            '</div>' +
            '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('zap', 13) + '④ 批量种子（只换 text_seed，不换音色）</div>' +
              '<div class="nr-seedrow"><span class="nr-kv__k">指定种子</span><input id="cseedSeeds" class="nr-input nr-qseed-grow" type="text" placeholder="如 12345, 54321, 777（逗号或空格分隔，最多 20 个）；留空则按数量随机" aria-label="指定种子列表"></div>' +
              '<div class="nr-seedrow"><span class="nr-kv__k">随机数量</span><div class="nr-stepper"><button id="cseedCountDec" data-action="cseed-count" data-delta="-1" aria-label="减少随机种子数量">−</button><input id="cseedCount" type="number" min="10" max="20" step="1" data-change="cseed-count" aria-label="随机种子数量"><button id="cseedCountInc" data-action="cseed-count" data-delta="1" aria-label="增加随机种子数量">+</button></div><span id="cseedCountHint" class="nr-hint"></span></div>' +
              '<div class="nr-seedgroup__hint">每个种子都以 text_seed 真实调用 ChatTTS-ui /tts 重新推理，音频存 work\\&lt;书号&gt;\\chatseed\\jobs\\&lt;任务号&gt;\\cs_&lt;种子&gt;.wav，不复用旧音频。GTX 1080 上逐条推理较慢，10~20 个种子需要几分钟，可以边出边试听。</div>' +
            '</div>' +
          '</div>' +
          '<div class="nr-cs-side__foot">' +
            '<div class="nr-cs-side__acts"><button id="btnCseedStart" class="nr-btn nr-btn--primary nr-btn--sm" data-action="cseed-start">' + icon('zap', 12) + '<span>开始 ChatTTS 找种子</span></button><button id="btnCseedStop" class="nr-btn nr-btn--danger nr-btn--sm" data-action="cseed-stop" hidden>' + icon('stop', 11) + '<span>停止</span></button></div>' +
            '<div id="cseedFormHint" class="nr-seedgroup__hint"></div>' +
            '<div id="cseedErr" class="nr-inlineerr" role="alert" hidden></div>' +
          '</div>' +
        '</aside>' +
        '<section class="nr-cs-main" aria-label="找种子试听结果">' +
          '<div class="nr-cs-main__head">' +
            '<div class="nr-cs-main__headrow"><span class="nr-panel__title">试听结果</span><span id="cseedResultCount" class="nr-tag">0 条</span><span class="nr-spacer"></span><span class="nr-hint">按生成顺序 · 不做相似度排名</span></div>' +
            '<div id="cseedStatus"></div>' +
            '<div id="cseedRefInfo" class="nr-seedgroup__hint"></div>' +
          '</div>' +
          '<div id="cseedResults" class="nr-cs-results"></div>' +
        '</section>' +
      '</div>' +
      '<div id="cvWorkspace" class="nr-cs-work"' + (view === 'voice' ? '' : ' hidden') + '>' +
        cvWorkspaceHtml() +
      '</div>' +
    '</div>';
  updateChatseedView();
  updateChatseedDynamic();
  updateChatvoiceDynamic();
}
function cseedCaptureAudio() {
  const m = $('chatseedModal'), p = $('panelChatseed');
  const roots = [m, p].filter(function (x) { return !!x; });
  for (let i = 0; i < roots.length; i++) {
    const a = Array.from(roots[i].querySelectorAll('audio')).find(function (x) { return !x.paused && !x.ended && x.dataset && x.dataset.src; });
    if (a) return { src: a.dataset.src, t: a.currentTime || 0 };
  }
  return null;
}
function cseedRestoreAudio(root, p) {
  if (!p || !root) return;
  const a = Array.from(root.querySelectorAll('audio')).find(function (x) { return x.dataset && x.dataset.src === p.src; });
  if (!a) return;
  try { a.currentTime = p.t || 0; a.play().catch(function () {}); } catch (e) {}
}
function updateChatseedDynamic() {
  const pageEl = $('panelChatseed'); if (!pageEl || !S.cseed.open) return;
  const c = S.cseed;
  const loadingEl = $('cseedLoading');
  if (loadingEl) {
    loadingEl.hidden = !(c.loading || c.loadError);
    loadingEl.innerHTML = c.loading ? '<span class="nr-seedstatus is-loading"><span class="nr-led nr-led--warn nr-led--pulse nr-led--sm"></span><span>正在读取 ChatTTS 参数与本书音色…</span></span>'
      : (c.loadError ? '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>读取失败：' + esc(c.loadError) + '</span></div>' : '');
  }
  const job = c.job;
  const running = !!(job && job.status === 'running');
  const busy = !!(c.starting || running);
  const p = c.params || {};
  const voices = c.voices || [];
  const vsel = $('cseedVoice');
  if (vsel) {
    const sig = voices.map(function (v) { return v.id; }).join(',') + '|' + (c.bookVoice || '');
    if (vsel.dataset.sig !== sig) {
      vsel.dataset.sig = sig;
      vsel.innerHTML = voices.length ? voices.map(function (v) {
        return '<option value="' + esc(v.id) + '">' + esc(v.label || v.id) + (v.id === c.bookVoice ? '（本书当前音色）' : '') + '</option>';
      }).join('') : '<option value="">没有可用的 ChatTTS 预置音色</option>';
    }
    if (document.activeElement !== vsel) vsel.value = c.voice || '';
    vsel.disabled = !!(busy || c.loading || !voices.length);
  }
  const vh = $('cseedVoiceHint');
  if (vh) {
    if (c.loading) vh.textContent = '正在读取预置音色…';
    else if (!voices.length) vh.textContent = '未读到 ChatTTS 预置音色';
    else if (!c.bookVoiceOk) vh.textContent = '本书当前音色不是 ChatTTS，仅本次试听使用所选音色；正式合成前请先到朗读设置切换';
    else if (c.voice === c.bookVoice) vh.textContent = '跟随本书当前音色（共 ' + voices.length + ' 个预置音色可选）';
    else vh.textContent = '仅本次试听临时切换（共 ' + voices.length + ' 个预置音色）；正式合成仍用本书音色';
  }
  const curSeedEl = $('cseedCurSeedChip');
  if (curSeedEl) { const si = seedInfoValid(); curSeedEl.textContent = si ? (String(si.seed) + (si.custom ? '（自选）' : '（默认）')) : '—'; }
  const bvc = $('cseedBookVoiceChip');
  if (bvc) bvc.textContent = c.bookVoice ? (c.bookVoice + (c.bookVoiceLabel ? ' · ' + c.bookVoiceLabel : '') + (c.bookVoiceOk ? '' : '（非 ChatTTS）')) : '未设置（非 ChatTTS）';
  const mc = $('cseedModelChip'); if (mc) mc.textContent = c.modelLabel || '—';
  const tc = $('cseedTempChip'); if (tc) tc.textContent = String(p.temperature);
  const pc = $('cseedTopPChip'); if (pc) pc.textContent = String(p.top_p);
  const kc = $('cseedTopKChip'); if (kc) kc.textContent = String(p.top_k);
  const sc = $('cseedSpeedChip'); if (sc) sc.textContent = String(p.speed);
  const rc = $('cseedRefineChip'); if (rc) rc.textContent = String(p.skip_refine) === '1' ? '1（跳过改写，保持原文）' : String(p.skip_refine);
  const xc = $('cseedMaxCharsChip'); if (xc) xc.textContent = '不设上限';
  const tt = $('cseedTestText');
  if (tt) {
    if (document.activeElement !== tt) tt.value = c.testText || '';
    tt.removeAttribute('maxlength');
  }
  const ttc = $('cseedTestCount');
  if (ttc) { const n = (c.testText || '').length; ttc.textContent = n + ' 字'; ttc.className = 'nr-seedcounter'; }
  const tmsg = $('cseedTestMsg'); if (tmsg) tmsg.textContent = c.testLoading ? '正在读取本书正文…' : (c.testMsg || '');
  const blt = $('btnCseedLoadTest'); if (blt) blt.disabled = !!(c.testLoading || busy || c.loading);
  const sd = $('cseedSeeds'); if (sd && document.activeElement !== sd) sd.value = c.seedsText || '';
  const cnt = $('cseedCount'); if (cnt && document.activeElement !== cnt) cnt.value = c.count;
  const lo = (c.defaults && c.defaults.seed_min) || 10, hi = (c.defaults && c.defaults.seed_max) || 20;
  const chint = $('cseedCountHint');
  if (chint) chint.textContent = '随机 ' + lo + '~' + hi + ' 个；指定种子时忽略随机数量';
  const cdec = $('cseedCountDec'), cinc = $('cseedCountInc');
  if (cdec) cdec.disabled = busy; if (cinc) cinc.disabled = busy;
  const btnStart = $('btnCseedStart');
  const voiceOk = !!(c.voice && (c.voices || []).some(function (v) { return v.id === c.voice; }));
  if (btnStart) {
    const canStart = !!(chatSeedAvailable() && voiceOk && c.testText && String(c.testText).trim() && clMeta());
    btnStart.disabled = !(canStart && !busy && !c.loading);
    btnStart.title = !chatSeedAvailable() ? '当前不是 ChatTTS 模式' : (!clMeta() ? 'ChatTTS 参数说明尚未加载完成' : (!voiceOk ? '请先选择本次试听用的 ChatTTS 预置音色' : (!String(c.testText || '').trim() ? '请先填写本次试听文本' : '')));
    btnStart.innerHTML = c.starting ? '<span class="nr-spin"></span><span>正在启动…</span>' : (running ? '<span class="nr-spin"></span><span>ChatTTS 批量合成中 ' + (job.done || 0) + '/' + (job.total || 0) + '…</span>' : icon('zap', 12) + '<span>开始 ChatTTS 找种子</span>');
  }
  const btnStop = $('btnCseedStop');
  if (btnStop) { btnStop.hidden = !running; btnStop.disabled = !!c.stopping; btnStop.innerHTML = c.stopping ? '<span class="nr-spin"></span><span>停止中…</span>' : icon('stop', 11) + '<span>停止</span>'; }
  const errEl = $('cseedErr');
  if (errEl) {
    const em = !chatSeedAvailable() ? '当前不是 ChatTTS 模式：请先在「批量制作 → 朗读设置」里切换 TTS 引擎'
      : (c.error || (job && job.status === 'error' ? (job.error || 'ChatTTS 批量试听失败') : ''));
    errEl.hidden = !em; errEl.innerHTML = em ? icon('alert-circle', 13) + '<span>' + esc(em) + '</span>' : '';
  }
  const stEl = $('cseedStatus'); if (stEl) stEl.innerHTML = cseedProgressHtml();
  const riEl = $('cseedRefInfo');
  if (riEl) {
    if (job && job.params && job.params.test_text) {
      const jp = job.params;
      riEl.textContent = '上批音色：' + (jp.voice || '—') + (jp.voice_label ? '（' + jp.voice_label + '）' : '')
        + ' · 上批参数 T' + jp.temperature + ' top_p ' + jp.top_p + ' top_k ' + jp.top_k + ' 重复惩罚 ' + (jp.repetition_penalty != null ? jp.repetition_penalty : '—') + ' speed ' + jp.speed + ' skip_refine ' + jp.skip_refine
        + ' · 上批试听文本：' + jp.test_text;
    } else riEl.textContent = '试听音色取 ① 下拉框（默认跟随本书当前 ChatTTS 音色），试听文本取 ② 输入框，参数取 ③ 表单（默认当前正式配置，可临时改）；尚未跑过 ChatTTS 找种子任务。';
  }
  const rcEl = $('cseedResultCount');
  if (rcEl) rcEl.textContent = (job && job.job_id ? ((job.items || []).length + ' 条' + (job.total ? ' / 计划 ' + job.total : '')) : '0 条');
  clRenderEditor('cseedParamEditor', 'cs', c);
  const resEl = $('cseedResults');
  if (resEl) {
    const sig = cseedResultsSig(job);
    if (resEl.dataset.sig !== sig) {
      const playing = cseedCaptureAudio();
      resEl.dataset.sig = sig;
      resEl.innerHTML = cseedResultsHtml();
      cseedRestoreAudio(resEl, playing);
    }
  }
  const formHint = $('cseedFormHint');
  if (formHint) formHint.textContent = '本次表单参数：' + (clParamSummary('cs') || '—') + '（只影响本批试听，不改正式配置；调好可点 ③ 里的「保存为正式合成配置」）';
  updateChatvoiceDynamic();
}
async function loadChatseedState(token) {
  const c = S.cseed, bid = S.bid;
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/chatseed');
    if (token !== c.token || !c.open || S.bid !== bid) return;
    c.loading = false; c.loadError = '';
    c.config = r.config || null;
    c.defaults = r.defaults || c.defaults;
    c.fixed = (r.config && r.config.fixed) || null;
    c.voices = r.voices || [];
    c.voiceCount = r.voice_count || c.voices.length;
    c.bookVoice = r.book_voice || '';
    c.bookVoiceLabel = r.book_voice_label || '';
    c.bookVoiceOk = !!r.book_voice_ok;
    c.engine = r.engine || 'chattts'; c.adapter = r.adapter || ''; c.model = r.model || ''; c.modelLabel = r.model_label || '';
    if (r.config && r.config.params) {
      const lp = r.config.params;
      c.params = lp;
      if (!c.paramForm && clMeta()) clInitForm('cs', c, lp);
    }
    c.job = r.job && r.job.job_id ? r.job : null;
    if (c.job && c.job.params && c.job.params.test_text && !c.testText) c.testText = c.job.params.test_text;
    // 试听音色：保留面板已选且仍有效的；否则优先上次任务用的音色；再否则按服务端默认（本书音色或默认预置音色）
    const vids = c.voices.map(function (v) { return v.id; });
    const jobVoice = (c.job && c.job.params && c.job.params.voice) || '';
    const pick = (vids.indexOf(c.voice) >= 0) ? c.voice : (vids.indexOf(jobVoice) >= 0 ? jobVoice : (vids.indexOf(r.voice) >= 0 ? r.voice : (vids[0] || '')));
    c.voice = pick;
    const pickedVoice = c.voices.find(function (v) { return v.id === pick; });
    c.voiceLabel = pickedVoice ? (pickedVoice.label || '') : (pick ? (r.voice_label || '') : '');
    c.error = '';
    if (r.seed_info) applySeedInfo(r.seed_info, bid);
    updateChatseedDynamic();
    if (c.job && c.job.status === 'running') startCseedPoll();
  } catch (e) {
    if (token !== c.token || !c.open) return;
    c.loading = false; c.loadError = e.message || String(e);
    updateChatseedDynamic();
  }
}
async function loadCseedTestText(showToast) {
  const c = S.cseed, bid = S.bid;
  if (!bid || c.testLoading) return;
  c.testLoading = true; c.testMsg = ''; c.error = '';
  updateChatseedDynamic();
  try {
    const ch = (S.readChapter != null ? ('?chapter=' + encodeURIComponent(S.readChapter)) : '');
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/chatseed/testtext' + ch);
    if (S.bid !== bid || !c.open) return;
    c.testLoading = false;
    c.testText = String(r.text || '');
    c.testMsg = '已取：' + (r.title || '') + '（' + (r.source_label || '') + '，' + String(c.testText.length) + ' 字）';
    updateChatseedDynamic();
    if (showToast) toast('已从本书取一段试听文本', 'success');
  } catch (e) {
    if (S.bid !== bid || !c.open) return;
    c.testLoading = false;
    c.testMsg = '取正文失败：' + e.message;
    updateChatseedDynamic();
    if (showToast) toast(c.testMsg, 'error');
  }
}
async function openChatseedPage() {
  if (!S.bid) return;
  const c = S.cseed;
  if (c.open && c.bid === S.bid) {
    if (!$('cseedPageBody')) renderChatseedPage();
    const token = ++c.token;
    await loadChatseedState(token);
    await loadChatvoiceState();
    return;
  }
  // 首次打开或切换到另一本书时重置 ChatTTS 任务状态，避免跨书复用旧结果
  stopCseedPoll();
  c.bid = S.bid; c.job = null; c.testText = ''; c.error = ''; c.testMsg = '';
  c.voices = []; c.voice = ''; c.voiceLabel = ''; c.bookVoice = ''; c.bookVoiceLabel = ''; c.bookVoiceOk = false;
  c.paramForm = null; c.paramFormRev = 0;
  const cv = S.cv;
  stopCvPoll();
  cv.bid = S.bid; cv.job = null; cv.samples = []; cv.sample = ''; cv.sampleText = ''; cv.sampleTextDirty = false;
  cv.error = ''; cv.starting = false; cv.stopping = false; cv.saving = '';
  cv.retestJob = null; cv.retestVoice = ''; cv.retestSeeds = ''; cv.retestCount = ''; cv.retestStarting = false; cv.retestStopping = false; cv.retestError = '';
  cv.paramForm = null; cv.paramFormRev = 0;
  c.open = true;
  const token = ++c.token;
  c.loading = true; c.loadError = ''; c.starting = false; c.stopping = false; c.testLoading = false;
  renderChatseedPage();
  await loadChatseedState(token);
  await loadChatvoiceState();
}
function pauseCseedAudio() {
  const p = $('panelChatseed'); if (!p) return;
  p.querySelectorAll('audio').forEach(function (a) { try { if (!a.paused) a.pause(); } catch (e) {} });
}
function openChatseedModal() {
  // 独立页签后保留旧入口名：批量制作页的“ChatTTS 找种子”按钮直接跳到“快速找种子”页签，不再弹模态框
  if (!S.bid) { toast('先从左侧打开一本书', 'warning'); return; }
  if (!chatSeedAvailable()) { toast('当前不是 ChatTTS 模式：请先在“朗读设置”里切换 TTS 引擎', 'warning'); return; }
  switchTab('chatseed');
}
function closeCseedModal() {
  const m = $('chatseedModal'), p = $('panelChatseed');
  const c = S.cseed;
  c.open = false; c.token += 1;
  stopCseedPoll();
  stopCvPoll();
  [m, p].forEach(function (root) {
    if (!root) return;
    root.querySelectorAll('audio').forEach(function (a) { try { a.pause(); a.removeAttribute('src'); a.load(); } catch (e) {} });
  });
  if (p) p.innerHTML = '';
  if (m) { if (S.modalStack.indexOf(m) >= 0) hideModalEl(m); else m.hidden = true; m.innerHTML = ''; }
  c.starting = false; c.stopping = false; c.testLoading = false;
}
function stopCseedPoll() {
  const c = S.cseed;
  if (c.pollTimer) { clearTimeout(c.pollTimer); c.pollTimer = null; }
}
function startCseedPoll() {
  const c = S.cseed;
  stopCseedPoll();
  const job = c.job;
  if (!job || job.status !== 'running') return;
  const bid = S.bid, jid = job.job_id;
  const tick = async function () {
    c.pollTimer = null;
    if (!c.open || S.bid !== bid) return;
    try {
      const ctl = new AbortController();
      const tm = setTimeout(function () { ctl.abort(); }, 8000);
      let r = null;
      try { r = await api('/api/book/' + encodeURIComponent(bid) + '/chatseed', { signal: ctl.signal }); }
      finally { clearTimeout(tm); }
      if (!c.open || S.bid !== bid || !c.job || c.job.job_id !== jid) return;
      const prev = c.job.status;
      const nj = r.job && r.job.job_id === jid ? r.job : null;
      if (nj) c.job = nj;
      if (r.seed_info) applySeedInfo(r.seed_info, bid);
      updateChatseedDynamic();
      if (c.job.status !== 'running') {
        if (prev === 'running') {
          if (c.job.status === 'done') toast('ChatTTS 找种子完成：成功 ' + ((c.job.items || []).filter(function (x) { return !x.error && x.url; }).length) + ' 个种子，请逐条试听', 'success');
          else if (c.job.status === 'cancelled') toast('ChatTTS 找种子已停止', 'info');
          else if (c.job.status === 'error') toast('ChatTTS 找种子失败：' + (c.job.error || ''), 'error');
        }
        return;
      }
    } catch (e) { /* 超时或断连：下一轮再取 */ }
    if (c.open && S.bid === bid && c.job && c.job.job_id === jid && c.job.status === 'running')
      c.pollTimer = setTimeout(tick, 1200);
  };
  c.pollTimer = setTimeout(tick, 1200);
}
async function startCseedBatch() {
  const c = S.cseed, bid = S.bid;
  if (!bid || c.starting || (c.job && c.job.status === 'running')) return;
  if (!chatSeedAvailable()) { c.error = '当前不是 ChatTTS 模式：请先在“朗读设置”里切换 TTS 引擎'; updateChatseedDynamic(); toast(c.error, 'warning'); return; }
  const testText = String(c.testText || '').trim();
  if (!testText) { c.error = '请先在 ② 试听文本里填写本次试听文本'; updateChatseedDynamic(); toast(c.error, 'warning'); const el = $('cseedTestText'); if (el) el.focus(); return; }
  let seeds = null;
  const rawSeeds = String(c.seedsText || '').trim();
  if (rawSeeds) {
    const parts = rawSeeds.replace(/[，、;；\s]+/g, ',').split(',').filter(function (x) { return x !== ''; });
    if (!parts.length || parts.length > 20) { c.error = '指定种子 1~20 个'; updateChatseedDynamic(); toast(c.error, 'warning'); return; }
    seeds = [];
    for (let i = 0; i < parts.length; i++) {
      if (!/^\d+$/.test(parts[i]) || Number(parts[i]) > 2147483647) { c.error = '种子必须是 0~2147483647 的整数：' + parts[i]; updateChatseedDynamic(); toast(c.error, 'warning'); return; }
      const n = Number(parts[i]);
      if (seeds.indexOf(n) < 0) seeds.push(n);
    }
    if (!seeds.length) { c.error = '至少需要 1 个种子'; updateChatseedDynamic(); toast(c.error, 'warning'); return; }
  }
  const lo = (c.defaults && c.defaults.seed_min) || 10, hi = (c.defaults && c.defaults.seed_max) || 20;
  const count = clampNum(parseInt(c.count, 10) || (c.defaults && c.defaults.seed_default) || 12, lo, hi);
  c.starting = true; c.error = '';
  updateChatseedDynamic();
  let seedParams;
  try { seedParams = clCollectParams('cs'); } catch (e) { c.starting = false; c.error = e.message; updateChatseedDynamic(); toast(e.message, 'error'); return; }
  try {
    const body = { test_text: testText, voice: c.voice, params: seedParams };
    if (seeds) body.seeds = seeds; else body.count = count;
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/chatseed/start', { method: 'POST', body: body });
    if (S.bid !== bid || !c.open) return;
    c.starting = false;
    c.job = r.job || null;
    if (r.voices) { c.voices = r.voices; c.voiceCount = r.voice_count || r.voices.length; }
    if (r.book_voice !== undefined) { c.bookVoice = r.book_voice || ''; c.bookVoiceLabel = r.book_voice_label || ''; c.bookVoiceOk = !!r.book_voice_ok; }
    const jv = (c.job && c.job.params && c.job.params.voice) || '';
    const pv = c.voices.find(function (v) { return v.id === jv; });
    if (jv && pv) { c.voice = jv; c.voiceLabel = pv.label || ''; }
    if (r.model_label) { c.model = r.model || ''; c.modelLabel = r.model_label; }
    updateChatseedDynamic();
    startCseedPoll();
    toast('已开始 ChatTTS 找种子：' + ((r.job && r.job.total) || 0) + ' 个种子，只换 text_seed，音色与参数取当前表单值', 'info');
  } catch (e) {
    c.starting = false; c.error = e.message;
    updateChatseedDynamic(); toast('开始失败：' + e.message, 'error');
  }
}
async function stopCseedBatch() {
  const c = S.cseed, bid = S.bid;
  if (!bid || c.stopping || !c.job || c.job.status !== 'running') return;
  c.stopping = true; updateChatseedDynamic();
  try {
    await api('/api/book/' + encodeURIComponent(bid) + '/chatseed/stop', { method: 'POST', body: {} });
    toast('已请求停止，等当前这条 ChatTTS 合成结束', 'info');
  } catch (e) { toast('停止失败：' + e.message, 'error'); }
  c.stopping = false; updateChatseedDynamic();
}
async function useCseedFromResult(seed) {
  if (!S.bid) return;
  const info = seedInfoValid();
  if (info && Number(info.seed) === Number(seed)) { toast('当前已是该种子', 'info'); return; }
  const c = S.cseed, jp = (c.job && c.job.params) || {};
  const previewVoice = jp.voice || c.voice || '';
  const voiceDiff = !!(previewVoice && c.bookVoice && previewVoice !== c.bookVoice);
  const voiceNote = voiceDiff ? '注意：这批试听用的是音色 ' + previewVoice + '，与本书当前朗读音色 ' + c.bookVoice + ' 不同；选用种子只改全书种子，不改音色（正式合成仍用本书音色，可在「朗读设置 → 音色」修改）。' : '';
  const synthDone = Number((S.book && S.book.summary && S.book.summary.synth_done) || 0);
  if (synthDone > 0) {
    const ok = await confirmDlg({
      title: '选用种子 ' + seed + '？',
      body: '本书已合成的 ' + synthDone + ' 章音频将全部作废，需要重新合成后生效。' + (voiceNote ? '\n' + voiceNote : ''),
      okText: '使用此种子', danger: true
    });
    if (!ok) return;
  }
  // ChatTTS 不使用 GPT 条件快照，不传 job_id（服务端只对 GPT-SoVITS 写条件）
  const ok = await selectBookSeed(Number(seed), '');
  if (ok) {
    if (voiceDiff) toast('种子已设为全书种子；试听音色 ' + previewVoice + ' 未改本书朗读音色 ' + c.bookVoice + '，正式合成按「朗读设置 → 音色」执行', 'info');
    updateChatseedDynamic();
  }
}

/* ---------------- ChatTTS 随机音色探索（随机采样新说话人向量 → 样板文字合成 → 与样板对比排序） ---------------- */
function cvDefaults() {
  const d = (S.cv && S.cv.defaults) || {};
  return {
    count_min: d.count_min || 1, count_max: d.count_max || 200, count_default: d.count_default || 12,
    voice_id_min: d.voice_id_min || 10000, voice_id_max: d.voice_id_max || 2147483647,
    text_seed_min: d.text_seed_min || 1, text_seed_max: d.text_seed_max || 2147483647, text_seed_default: '',
    text_max_chars: d.text_max_chars || 160,
    retest_count_min: d.retest_count_min || 1, retest_count_max: d.retest_count_max || 20,
    retest_count_default: d.retest_count_default || 5, retest_seed_max: d.retest_seed_max || 20
  };
}
function cvSampleItem() {
  const c = S.cv;
  return (c.samples || []).find(function (x) { return x.name === c.sample; }) || null;
}
function cvExplainHtml() {
  const rows = [
    ['“随机采样”是什么', 'ChatTTS 用一组数字（叫“说话人向量”）描述一个人的嗓音。随机采样就是不给任何参考录音，直接从模型学到的声音分布里随机抽一组全新的向量，相当于在模型见过的海量嗓音里随机抽一个人。抽出来可能是男、可能是女、可能年轻也可能老，也可能根本不像样板——这是正常的，只能多抽一些，再用下面的打分和试听来筛。它不会拿样板录音去克隆声音。'],
    ['候选号（也是随机种子）', '每个候选分配一个互不重复的数字编号（默认留空，每次从 10000～2147483647 随机抽取）。这个编号既决定抽到哪一组声音（同一个编号＝同一个人，再跑也是同一组声音，可复现），也是以后保存音色时用的编号。候选号从 10000 起，不会占用 speaker 目录里已有的 24 个预置音色。'],
    ['候选数量（自己填）', '一次要随机抽多少个新音色，自己填任意数字：1 个也行，10 个、15 个、100 个都行（允许范围 1~200，默认 12 只是预填值，随时可改）。每个候选都要单独跑一次完整合成和对比，按条串行不并发，填得越多总耗时越长。'],
    ['起始候选号', '默认留空：每次随机抽取本批候选号，不按顺序递增。填写具体编号后，只把该编号作为本批第一个候选，其余候选仍随机抽取；同一编号＝同一组声音，可复现。'],
    ['文本种子 text_seed', '控制“同一个人读同一句话时”的细微变化：哪里停顿、语气轻重、句尾怎么收。它不会换人——同一个候选音色换文本种子还是同一个声音。默认留空：每个候选各自随机抽取一个文本种子，避免固定一个值持续压制某些音色；填写具体值时，本批所有候选都固定使用该值，便于复现。'],
    ['固定文本种子复测', '在随机结果里看中某个候选（同一音色）后，用「复测文本种子」：候选号固定不变，只换一组固定的文本种子逐条重新合成、打分，比较同一音色在不同文本种子下的朗读表现。可以自己填一串固定种子（逗号或空格分隔，最多 20 个），也可以留空按右侧数量随机抽；结果按总分排序，并给出跨种子的稳定性统计（总分/基频/语速/时长的均值、标准差、极差），配合试听判断该音色稳不稳。复测不改变本书朗读音色，也不会把候选写进 speaker 目录。'],
    ['温度 temperature', '控制每一步发音选择的随机程度：越低（如 0.3）越保守稳定，每次读法接近；越高越发散多变，容易出怪音、破音或跑调。本页参数区（②）可直接改，默认取当前正式合成配置；只影响本批候选，调好后点「保存为正式合成配置」才会给正式合成用。'],
    ['累计采样范围 top_p', '模型每吐一个字，都会给所有可能的下一个字算概率。top_p=0.7 意思是：把候选字按概率从高到低排成一队、概率累计占到 70% 为止，只在这批最可能的字里随机挑，后面长尾的小概率字直接排除。数值越小越稳越保守，越大越发散。在参数区（②）直接改，默认取正式配置。'],
    ['候选词数量 top_k', '在 top_p 之前再加一道限制：每一步最多只在概率最高的 top_k 个候选字里挑，避免生僻字或离谱发音。数值越小越保守，越大越灵活。在参数区（②）直接改，默认取正式配置。'],
    ['语速 speed', 'ChatTTS 的语速档位（1~9，5 是默认速度，数字越大越快）。在参数区（②）直接改，默认取正式配置。'],
    ['跳过文本改写 skip_refine', 'ChatTTS 默认会先让另一个模型把输入文字口语化改写一遍（可能增删字、改标点）。正式配置默认 1＝跳过改写，严格按你给的样板文字原样朗读，这样实测语速和时长才能和样板对得上；在参数区（②）直接改，默认取正式配置。'],
    ['评分怎么算（满分 100）', '每条候选合成后都和样板音频对比：① 特征联合分（占 75%）：音高中心（中位基频与样板相差几个半音）、音高起伏轮廓、音色（共振峰 + 频谱形状 + 频谱质心）、语速、停顿节奏；② 对齐后波形分（占 25%）：先裁掉首尾静音、把两段语音时间轴对齐，再逐点比波形相关度和误差。总分 = 0.75×特征联合分 + 0.25×波形分，按总分从高到低排名。'],
    ['标记与分数的局限', '“基频偏低 / 时长偏短 / 音高偏离”等标记只是按阈值提醒，帮你快速排除明显不像的。注意：分数高只说明客观声学特征接近样板，不等于人耳听起来就像样板；随机采样也不保证能抽到接近白洁的声音，要靠数量加运气，最终请自己试听对比（上方有原样板可播，每条候选也能单独播）。']
  ];
  return '<details class="nr-cv-explain" open><summary>功能与参数说明（这些名词是什么意思、数值代表什么，逐条写在这里）</summary>' +
    rows.map(function (r) {
      return '<div class="nr-cv-explain__row"><span class="nr-cv-explain__k">' + esc(r[0]) + '</span><span class="nr-cv-explain__v">' + esc(r[1]) + '</span></div>';
    }).join('') + '</details>';
}
function cvTextSeedRowHtml(compact) {
  const d = cvDefaults();
  return '<div class="nr-seedrow"><span class="nr-kv__k">文本种子</span>' +
    '<input id="cvTextSeed" class="nr-input" type="number" min="' + d.text_seed_min + '" max="' + d.text_seed_max + '" step="1" style="width:' + (compact ? 110 : 120) + 'px" placeholder="留空 = 每条随机" data-change="cv-text-seed" aria-label="文本种子">' +
    '<span class="nr-hint">默认留空：每个候选各自随机；填写则本批固定</span></div>';
}
function cvRetestGroupHtml() {
  const d = cvDefaults();
  return '<div class="nr-seedgroup" id="cvRetestGroup">' +
    '<div class="nr-seedgroup__title">' + icon('headphones', 13) + '③ 固定文本种子复测（同一音色，只换文本种子）</div>' +
    '<div class="nr-seedgroup__hint">看中某个候选后，点右侧候选卡片的「复测文本种子」自动填入候选号（也可手填）：音色固定不变，只换文本种子逐条重新合成、打分，比较同一音色在不同文本种子下的表现，并统计稳定性。</div>' +
    '<div class="nr-seedrow"><span class="nr-kv__k" title="复测候选号（同一音色）">复测候选</span><input id="cvRetestVoice" class="nr-input" type="number" min="' + d.voice_id_min + '" max="' + d.voice_id_max + '" step="1" style="width:110px" placeholder="点卡片自动填" data-change="cv-retest-voice" aria-label="复测候选号"><span id="cvRetestVoiceHint" class="nr-hint"></span></div>' +
    '<div class="nr-seedrow"><span class="nr-kv__k" title="固定文本种子列表">固定种子</span><input id="cvRetestSeeds" class="nr-input nr-qseed-grow" type="text" placeholder="如 42, 1234, 8888（逗号或空格分隔，最多 ' + d.retest_seed_max + ' 个）；留空则随机抽" data-change="cv-retest-seeds" aria-label="固定文本种子列表"></div>' +
    '<div class="nr-seedrow"><span class="nr-kv__k">随机数量</span><input id="cvRetestCount" class="nr-input" type="number" min="' + d.retest_count_min + '" max="' + d.retest_count_max + '" step="1" style="width:90px" data-change="cv-retest-count" aria-label="随机文本种子数量"><span class="nr-hint">种子列表留空时随机抽几个（' + d.retest_count_min + '~' + d.retest_count_max + '）</span></div>' +
    '<div class="nr-seedrow"><button id="btnCvRetestStart" class="nr-btn nr-btn--primary nr-btn--sm" data-action="cv-retest-start">' + icon('zap', 12) + '<span>开始固定文本种子复测</span></button><button id="btnCvRetestStop" class="nr-btn nr-btn--danger nr-btn--sm" data-action="cv-retest-stop" hidden>' + icon('stop', 11) + '<span>停止</span></button></div>' +
    '<div id="cvRetestStatus" class="nr-mt6"></div>' +
    '<div id="cvRetestErr" class="nr-inlineerr" role="alert" hidden></div>' +
    '</div>';
}
function cvRetestBlockHtml() {
  return '<div id="cvRetestBlock" class="nr-cs-retest">' +
    '<div class="nr-cs-main__headrow"><span class="nr-panel__title">固定文本种子复测</span><span id="cvRetestCountTag" class="nr-tag">0 条</span><span class="nr-spacer"></span><span class="nr-hint">同一音色 · 不同文本种子 · 按总分排序</span></div>' +
    '<div id="cvRetestSummary" class="nr-seedgroup__hint"></div>' +
    '<div id="cvRetestResults" class="nr-cs-results"></div>' +
    '</div>';
}
function cvSectionHtml() {
  const d = cvDefaults();
  return '<div class="nr-seedgroup nr-cv-group" id="cvBlock">' +
    '<div class="nr-seedgroup__title">' + icon('waveform', 13) + '⑤ 随机音色探索（随机抽新说话人向量 → 用样板文字合成 → 与样板对比排序）</div>' +
    '<div class="nr-seedgroup__hint">这一块和上面 ①~④ 独立：不是从 24 个预置音色里选，而是随机抽全新的说话人向量；每个候选用<b>你在下面选的样板音频对应的样板文字</b>整段合成一条，再和这条样板做声学 + 波形对比并打分排名。不会克隆样板；点“设为本书音色”才会改本书朗读音色。</div>' +
    '<div class="nr-seedrow"><span class="nr-kv__k">样板音频</span><select id="cvSample" class="nr-select nr-qseed-grow" data-change="cv-sample" aria-label="选择样板音频"><option value="">正在读取样板列表…</option></select><span id="cvSampleHint" class="nr-hint"></span></div>' +
    '<div class="nr-seedrow"><audio id="cvSampleAudio" controls preload="metadata" hidden></audio></div>' +
    '<div class="nr-seedrow"><span class="nr-kv__k">样板文字</span><textarea id="cvSampleText" class="nr-textarea nr-qseed-grow" rows="3" style="display:block;min-width:220px;resize:vertical" placeholder="填写所选样板音频里实际说的原话（要和录音一致，最多 ' + d.text_max_chars + ' 字）；切换上面样板时会自动带出这条样板已保存的文字"></textarea></div>' +
    '<div class="nr-seedrow nr-seedrow--end"><span id="cvSampleTextCount" class="nr-seedcounter">0 字</span></div>' +
    '<div class="nr-seedrow"><span class="nr-kv__k">候选数量</span><input id="cvCount" class="nr-input" type="number" min="' + d.count_min + '" max="' + d.count_max + '" step="1" style="width:96px" data-change="cv-count" aria-label="候选数量"><span class="nr-hint">自己填想抽几个（' + d.count_min + '~' + d.count_max + '），1 个也行、10 个、15 个、100 个都行；每个单独合成一次</span></div>' +
    '<div class="nr-seedrow"><span class="nr-kv__k">起始候选号</span><input id="cvStartVoice" class="nr-input" type="number" min="' + d.voice_id_min + '" max="' + d.voice_id_max + '" step="1" style="width:120px" data-change="cv-start-voice" aria-label="起始候选号"><span class="nr-hint">默认留空随机抽取；填写后仅固定第一个候选，其余仍随机</span></div>' +
    cvTextSeedRowHtml(false) +
    cvRetestGroupHtml() +
    cvExplainHtml() +
    '<div class="nr-seedrow"><button id="btnCvStart" class="nr-btn nr-btn--primary nr-btn--sm" data-action="cv-start">' + icon('zap', 12) + '<span>开始随机采样并对比</span></button><button id="btnCvStop" class="nr-btn nr-btn--danger nr-btn--sm" data-action="cv-stop" hidden>' + icon('stop', 11) + '<span>停止</span></button><span id="cvFixedHint" class="nr-hint"></span></div>' +
    '<div id="cvStatus" class="nr-mt6"></div>' +
    '<div id="cvErr" class="nr-inlineerr" role="alert" hidden></div>' +
    '<div id="cvSampleInfo" class="nr-seedgroup__hint"></div>' +
    '<div id="cvResults" class="nr-qseedresults nr-mt6"></div>' +
    cvRetestBlockHtml() +
    '<div class="nr-seedgroup__hint">每个候选都以 save_speaker=0 试听，不往 speaker 目录写文件（不会把 24 个预置音色列表灌满候选）；音频保存在 work\\&lt;书号&gt;\\chatvoice\\jobs\\&lt;任务号&gt;\\cv_&lt;候选号&gt;_s&lt;文本种子&gt;.wav。只有你点“设为本书音色”才会把该候选号的说话人向量保存为 speaker\\&lt;候选号&gt;.csv 并切换本书朗读音色（已合成章节会作废）。</div>' +
    '</div>';
}
function cvWorkspaceHtml() {
  const d = cvDefaults();
  return '<aside class="nr-cs-side" aria-label="随机音色探索设置">' +
    '<div class="nr-cs-side__scroll">' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('waveform', 13) + '① 样板与候选（随机抽新说话人向量，不克隆样板）</div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">样板音频</span><select id="cvSample" class="nr-select nr-qseed-grow" data-change="cv-sample" aria-label="选择样板音频"><option value="">正在读取样板列表…</option></select></div>' +
        '<div id="cvSampleHint" class="nr-seedgroup__hint nr-mt4"></div>' +
        '<div class="nr-seedrow nr-mt4"><audio id="cvSampleAudio" controls preload="metadata" hidden></audio></div>' +
        '<div class="nr-seedrow nr-seedrow--top"><span class="nr-kv__k">样板文字</span><textarea id="cvSampleText" class="nr-textarea nr-qseed-grow" rows="3" style="display:block;min-width:0;resize:vertical" placeholder="填写所选样板音频里实际说的原话（要和录音一致，最多 ' + d.text_max_chars + ' 字）；切换样板会自动带出已保存文字"></textarea></div>' +
        '<div class="nr-seedrow nr-seedrow--end"><span id="cvSampleTextCount" class="nr-seedcounter">0 字</span></div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">候选数量</span><input id="cvCount" class="nr-input" type="number" min="' + d.count_min + '" max="' + d.count_max + '" step="1" style="width:90px" data-change="cv-count" aria-label="候选数量"><span class="nr-hint">1~' + d.count_max + ' 自己填</span></div>' +
        '<div class="nr-seedrow"><span class="nr-kv__k">起始候选号</span><input id="cvStartVoice" class="nr-input" type="number" min="' + d.voice_id_min + '" max="' + d.voice_id_max + '" step="1" style="width:110px" data-change="cv-start-voice" aria-label="起始候选号"><span class="nr-hint">留空随机；填写后仅固定第一个</span></div>' +
        cvTextSeedRowHtml(true) +
      '</div>' +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('sliders', 13) + '② ChatTTS 参数（26 项可自由调整）</div>' +
        '<div id="cvParamEditor" class="nr-clparams"></div>' +
        '<div class="nr-clparams-actions">' +
          '<button class="nr-btn nr-btn--secondary nr-btn--sm" type="button" data-action="cl-reset" data-prefix="cv">' + icon('refresh', 11) + '<span>读回正式配置值</span></button>' +
          '<button class="nr-btn nr-btn--secondary nr-btn--sm" type="button" data-action="cl-save-formal" data-prefix="cv">' + icon('check', 11) + '<span>保存为正式合成配置</span></button>' +
        '</div>' +
      '</div>' +
      cvRetestGroupHtml() +
      '<div class="nr-seedgroup"><div class="nr-seedgroup__title">' + icon('file-text', 13) + '④ 功能与参数说明</div>' +
        cvExplainHtml() +
        '<div class="nr-seedgroup__hint">每个候选以 save_speaker=0 试听，不往 speaker 目录写文件；音频保存在 work\\&lt;书号&gt;\\chatvoice\\jobs\\&lt;任务号&gt;\\cv_&lt;候选号&gt;_s&lt;文本种子&gt;.wav。只有点「设为本书音色」才会把该候选号保存为 speaker\\&lt;候选号&gt;.csv 并切换本书朗读音色（已合成章节会作废）。</div>' +
      '</div>' +
    '</div>' +
    '<div class="nr-cs-side__foot">' +
      '<div class="nr-cs-side__acts"><button id="btnCvStart" class="nr-btn nr-btn--primary nr-btn--sm" data-action="cv-start">' + icon('zap', 12) + '<span>开始随机采样并对比</span></button><button id="btnCvStop" class="nr-btn nr-btn--danger nr-btn--sm" data-action="cv-stop" hidden>' + icon('stop', 11) + '<span>停止</span></button></div>' +
      '<div id="cvFixedHint" class="nr-seedgroup__hint"></div>' +
      '<div id="cvErr" class="nr-inlineerr" role="alert" hidden></div>' +
    '</div>' +
  '</aside>' +
  '<section class="nr-cs-main" aria-label="随机音色探索候选结果">' +
    '<div class="nr-cs-main__head">' +
      '<div class="nr-cs-main__headrow"><span class="nr-panel__title">候选排名</span><span id="cvResultCount" class="nr-tag">0 条</span><span class="nr-spacer"></span><span class="nr-hint">按总分从高到低</span></div>' +
      '<div id="cvStatus"></div>' +
      '<div id="cvSampleInfo" class="nr-seedgroup__hint"></div>' +
    '</div>' +
    '<div class="nr-cs-scroll">' +
      '<div id="cvResults" class="nr-cs-results"></div>' +
      cvRetestBlockHtml() +
    '</div>' +
  '</section>';
}
function cvProgressHtml() {
  const c = S.cv, job = c.job;
  if (c.loading) return '<span class="nr-seedstatus is-loading"><span class="nr-led nr-led--warn nr-led--pulse nr-led--sm"></span><span>正在读取样板列表与本书音色…</span></span>';
  if (!job || !job.job_id) return '<span class="nr-seedstatus"><span class="nr-led nr-led--off nr-led--sm"></span><span>准备就绪：选好样板音频、核对样板文字、填好候选数量后开始</span></span>';
  const running = job.status === 'running';
  const cls = running ? 'is-loading' : (job.status === 'done' ? 'is-ok' : (job.status === 'cancelled' ? '' : 'is-err'));
  const led = running ? 'warn' : (job.status === 'done' ? 'ok' : (job.status === 'cancelled' ? 'off' : 'err'));
  const pct = job.total ? Math.round((job.done || 0) * 100 / job.total) : 0;
  return '<div class="nr-qseed-prog"><div class="nr-qseed-prog__row"><span class="nr-seedstatus ' + cls + '" role="status" aria-live="polite"><span class="nr-led nr-led--' + led + (running ? ' nr-led--pulse' : '') + ' nr-led--sm"></span><span>' + esc(job.message || (running ? '随机音色探索中…' : '')) + '</span></span><span class="nr-qseed-prog__num">' + (job.done || 0) + '/' + (job.total || 0) + '</span></div>' +
    '<div class="nr-qseed-prog__bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '"><i style="width:' + pct + '%"></i></div></div>';
}
function cvResultsSig(job) {
  if (!job || !job.job_id) return 'none';
  const items = job.items || [];
  return [job.job_id, job.status, 'bv:' + (S.cv.bookVoice || ''), 'sv:' + (S.cv.saving || '')].concat(
    items.map(function (it) {
      return [it.voice_id, it.text_seed == null ? '-' : it.text_seed, it.error ? 'e' : '', it.score == null ? '-' : it.score, it.rank == null ? '-' : it.rank, it.url || ''].join(':');
    })
  ).join('|');
}
function cvScoreClass(s) {
  s = Number(s) || 0;
  return s >= 80 ? 'is-great' : (s >= 65 ? 'is-good' : (s >= 50 ? 'is-mid' : 'is-low'));
}
function cvResultsHtml() {
  const c = S.cv, job = c.job;
  if (!job || !job.job_id) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">结果会显示在这里：按总分从高到低排名，每条可试听、可看分项分；只有点“设为本书音色”才会改本书朗读音色</div></div>';
  if (job.status === 'error') return '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>' + esc(job.error || job.message || '上一批随机音色探索失败') + '</span></div>';
  if (job.status === 'cancelled') return '<div class="nr-hint">上一批随机音色探索已停止，结果未完成；已出来的候选仍列在下方，可继续试听或重新开始。</div>' + cvItemsHtml(job);
  return cvItemsHtml(job);
}
function cvItemsHtml(job) {
  const c = S.cv;
  const anyRunning = !!((job && job.status === 'running') || (c.retestJob && c.retestJob.status === 'running') || c.starting || c.retestStarting);
  const busy = anyRunning || !!c.saving;
  const items = (job.items || []).slice();
  if (!items.length) return job.status === 'running' ? '<div class="nr-hint">正在等待第一条候选结果（先分析样板、再启动 ChatTTS，第一条可能要等几十秒）…</div>' : '<div class="nr-hint">没有返回试听音频</div>';
  const sample = job.sample || {};
  const rows = [];
  items.forEach(function (it, idx) {
    if (it.error != null || !it.url) {
      rows.push('<div class="nr-qseedres is-error"><div class="nr-qseedres__head"><span class="nr-qseedres__seed">候选号 ' + esc(String(it.voice_id)) + (it.text_seed != null ? ' · 文本种子 ' + esc(String(it.text_seed)) : '') + '</span><span class="nr-tag nr-tag--err">合成失败</span></div><div class="nr-qseedres__err">' + esc(it.error || '（未返回音频）') + '</div></div>');
      return;
    }
    const sc = it.scores || {};
    const rank = it.rank != null ? it.rank : (idx + 1);
    const curBook = String(c.bookVoice || '') === ('ChatTTS:' + it.voice_id) || String((S.book && S.book.voice) || '') === ('ChatTTS:' + it.voice_id);
    const saving = c.saving === it.voice_id;
    let badges = '';
    if (curBook) badges += '<span class="nr-tag nr-tag--seed">当前本书音色</span>';
    (it.warnings || []).forEach(function (w) { badges += '<span class="nr-cv-warn">' + esc(w) + '</span>'; });
    const metas = [];
    metas.push('文本种子 ' + (it.text_seed != null ? esc(String(it.text_seed)) : '—'));
    metas.push('基频 ' + (it.f0 != null ? esc(String(it.f0)) + ' Hz' + (it.f0_diff_st != null ? '（与样板差 ' + esc(String(it.f0_diff_st)) + ' 半音）' : '') : '未测到'));
    metas.push('语速 ' + (it.rate != null ? esc(String(it.rate)) + ' 字/秒' : '—'));
    metas.push('时长 ' + (it.duration_s != null ? esc(String(it.duration_s)) + ' 秒' : '—') + (sample.duration_s != null ? '（样板 ' + esc(String(sample.duration_s)) + ' 秒）' : ''));
    if (it.pauses && it.pauses.ratio != null) metas.push('停顿占比 ' + esc(String(Math.round(Number(it.pauses.ratio) * 100))) + '%');
    if (it.elapsed_s != null) metas.push('合成耗时 ' + esc(String(it.elapsed_s)) + ' 秒');
    const parts = [];
    if (sc.feature_score != null) parts.push('特征联合 ' + esc(String(sc.feature_score)));
    if (sc.pitch_score != null) parts.push('音高 ' + esc(String(sc.pitch_score)));
    if (sc.timbre_score != null) parts.push('音色 ' + esc(String(sc.timbre_score)));
    if (sc.rhythm_score != null) parts.push('节奏 ' + esc(String(sc.rhythm_score)));
    if (sc.contour_score != null) parts.push('音高轮廓 ' + esc(String(sc.contour_score)));
    if (sc.waveform_score != null) parts.push('波形 ' + esc(String(sc.waveform_score)) + (sc.wave_local_corr != null ? '（对齐相关 ' + esc(Number(sc.wave_local_corr).toFixed(2)) + '）' : ''));
    rows.push('<div class="nr-qseedres ' + cvScoreClass(it.score) + '"><div class="nr-qseedres__head">' +
      '<span class="nr-qseedres__rank" title="按总分排名">' + rank + '</span>' +
      '<span class="nr-qseedres__score">' + esc(String(it.score)) + '<small>分</small></span>' +
      '<span class="nr-qseedres__seed">候选号 ' + esc(String(it.voice_id)) + '</span>' + badges +
      '<span class="nr-spacer"></span>' +
      '<button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="cv-retest" data-voice="' + esc(String(it.voice_id)) + '"' + (busy ? ' disabled' : '') + ' title="锁定该候选号（同一音色），只换固定文本种子复测">复测文本种子</button>' +
      '<button class="nr-btn ' + (curBook ? 'nr-btn--secondary' : 'nr-btn--primary') + ' nr-btn--sm" data-action="cv-save-voice" data-voice="' + esc(String(it.voice_id)) + '"' + (curBook || saving || anyRunning ? ' disabled' : '') + '>' +
      (saving ? '<span class="nr-spin"></span>正在保存…' : (curBook ? '当前本书音色' : '设为本书音色')) + '</button></div>' +
      '<div class="nr-qseedres__meta">' + metas.join(' · ') + '</div>' +
      (parts.length ? '<div class="nr-qseedres__meta">分项：' + parts.join(' · ') + '</div>' : '') +
      '<audio controls preload="none" data-qseed-audio="1" data-src="' + esc(it.url) + '" src="' + esc(it.url) + '"></audio></div>');
  });
  return rows.join('');
}
function cvRetestProgressHtml() {
  const c = S.cv, job = c.retestJob;
  if (!job || !job.job_id) return '<span class="nr-seedstatus"><span class="nr-led nr-led--off nr-led--sm"></span><span>准备就绪：填好复测候选号与固定文本种子后开始</span></span>';
  const running = job.status === 'running';
  const cls = running ? 'is-loading' : (job.status === 'done' ? 'is-ok' : (job.status === 'cancelled' ? '' : 'is-err'));
  const led = running ? 'warn' : (job.status === 'done' ? 'ok' : (job.status === 'cancelled' ? 'off' : 'err'));
  const pct = job.total ? Math.round((job.done || 0) * 100 / job.total) : 0;
  return '<div class="nr-qseed-prog"><div class="nr-qseed-prog__row"><span class="nr-seedstatus ' + cls + '" role="status" aria-live="polite"><span class="nr-led nr-led--' + led + (running ? ' nr-led--pulse' : '') + ' nr-led--sm"></span><span>' + esc(job.message || (running ? '固定文本种子复测中…' : '')) + '</span></span><span class="nr-qseed-prog__num">' + (job.done || 0) + '/' + (job.total || 0) + '</span></div>' +
    '<div class="nr-qseed-prog__bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '"><i style="width:' + pct + '%"></i></div></div>';
}
function cvRetestSig(job) {
  if (!job || !job.job_id) return 'none';
  const items = job.items || [];
  return [job.job_id, job.status].concat(
    items.map(function (it) {
      return [it.voice_id, it.text_seed, it.error ? 'e' : '', it.score == null ? '-' : it.score, it.rank == null ? '-' : it.rank, it.url || ''].join(':');
    })
  ).join('|');
}
function cvStabilityText(job) {
  const st = (job && job.stability) || null;
  if (!st || !st.n) return '';
  const parts = [];
  let verdict = '';
  if (st.score) {
    const sd = Number(st.score.std) || 0;
    verdict = sd <= 2 ? '总分波动小（较稳定）' : (sd <= 5 ? '总分波动一般' : '总分波动较大（换种子容易变）');
    parts.push('总分均值 ' + st.score.mean + ' · 标准差 ' + st.score.std + ' · 极差 ' + st.score.range + '（' + st.score.min + '~' + st.score.max + '）');
  }
  if (st.f0) parts.push('基频均值 ' + st.f0.mean + ' Hz · 标准差 ' + st.f0.std + ' Hz · 极差 ' + st.f0.range + ' Hz');
  if (st.duration_s) parts.push('时长均值 ' + st.duration_s.mean + ' 秒 · 标准差 ' + st.duration_s.std + ' 秒');
  if (st.rate) parts.push('语速均值 ' + st.rate.mean + ' 字/秒 · 标准差 ' + st.rate.std);
  if (st.pause_ratio) parts.push('停顿占比均值 ' + Math.round(Number(st.pause_ratio.mean) * 100) + '% · 标准差 ' + Math.round(Number(st.pause_ratio.std) * 100) + '%');
  if (st.feature_score) parts.push('特征联合分标准差 ' + st.feature_score.std);
  if (st.waveform_score) parts.push('波形分标准差 ' + st.waveform_score.std);
  return '稳定性（成功 ' + st.n + ' 个种子）：' + (verdict ? verdict + ' · ' : '') + parts.join(' · ')
    + (st.best_seed != null ? ' · 最高分种子 ' + st.best_seed + '（' + st.best_score + ' 分）' : '')
    + (st.worst_seed != null ? ' · 最低分种子 ' + st.worst_seed + '（' + st.worst_score + ' 分）' : '');
}
function cvRetestItemsHtml(job) {
  const items = (job.items || []).slice();
  if (!items.length) return job.status === 'running' ? '<div class="nr-hint">正在等待第一条复测结果（先分析样板、再启动 ChatTTS，第一条可能要等几十秒）…</div>' : '<div class="nr-hint">没有返回试听音频</div>';
  const rows = [];
  items.forEach(function (it, idx) {
    if (it.error != null || !it.url) {
      rows.push('<div class="nr-qseedres is-error"><div class="nr-qseedres__head"><span class="nr-qseedres__seed">文本种子 ' + esc(String(it.text_seed)) + '</span><span class="nr-tag nr-tag--err">合成失败</span></div><div class="nr-qseedres__err">' + esc(it.error || '（未返回音频）') + '</div></div>');
      return;
    }
    const sc = it.scores || {};
    const rank = it.rank != null ? it.rank : (idx + 1);
    let badges = '';
    (it.warnings || []).forEach(function (w) { badges += '<span class="nr-cv-warn">' + esc(w) + '</span>'; });
    const metas = [];
    metas.push('候选号 ' + esc(String(it.voice_id)));
    metas.push('基频 ' + (it.f0 != null ? esc(String(it.f0)) + ' Hz' + (it.f0_diff_st != null ? '（与样板差 ' + esc(String(it.f0_diff_st)) + ' 半音）' : '') : '未测到'));
    metas.push('语速 ' + (it.rate != null ? esc(String(it.rate)) + ' 字/秒' : '—'));
    metas.push('时长 ' + (it.duration_s != null ? esc(String(it.duration_s)) + ' 秒' : '—'));
    if (it.elapsed_s != null) metas.push('合成耗时 ' + esc(String(it.elapsed_s)) + ' 秒');
    const parts = [];
    if (sc.feature_score != null) parts.push('特征联合 ' + esc(String(sc.feature_score)));
    if (sc.pitch_score != null) parts.push('音高 ' + esc(String(sc.pitch_score)));
    if (sc.timbre_score != null) parts.push('音色 ' + esc(String(sc.timbre_score)));
    if (sc.rhythm_score != null) parts.push('节奏 ' + esc(String(sc.rhythm_score)));
    if (sc.waveform_score != null) parts.push('波形 ' + esc(String(sc.waveform_score)));
    rows.push('<div class="nr-qseedres ' + cvScoreClass(it.score) + '"><div class="nr-qseedres__head">' +
      '<span class="nr-qseedres__rank" title="按总分排名">' + rank + '</span>' +
      '<span class="nr-qseedres__score">' + esc(String(it.score)) + '<small>分</small></span>' +
      '<span class="nr-qseedres__seed">文本种子 ' + esc(String(it.text_seed)) + '</span>' + badges +
      '</div>' +
      '<div class="nr-qseedres__meta">' + metas.join(' · ') + '</div>' +
      (parts.length ? '<div class="nr-qseedres__meta">分项：' + parts.join(' · ') + '</div>' : '') +
      '<audio controls preload="none" data-qseed-audio="1" data-src="' + esc(it.url) + '" src="' + esc(it.url) + '"></audio></div>');
  });
  return rows.join('');
}
function cvRetestResultsHtml() {
  const job = S.cv.retestJob;
  if (!job || !job.job_id) return '<div class="nr-empty nr-empty--small"><div class="nr-empty__desc">复测结果会显示在这里：同一候选号（同一音色）换不同固定文本种子，逐条试听 + 自动评分 + 稳定性统计</div></div>';
  if (job.status === 'error') return '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span>' + esc(job.error || job.message || '上一批复测失败') + '</span></div>';
  if (job.status === 'cancelled') return '<div class="nr-hint">上一批复测已停止，结果未完成；已出来的种子仍列在下方，可继续试听或重新开始。</div>' + cvRetestItemsHtml(job);
  return cvRetestItemsHtml(job);
}
function updateChatvoiceDynamic() {
  const pageEl = $('panelChatseed'); if (!pageEl || !S.cseed.open) return;
  const c = S.cv;
  if (!c) return;
  const d = cvDefaults();
  const job = c.job;
  const retestJob = c.retestJob;
  const running = !!(job && job.status === 'running');
  const retestRunning = !!(retestJob && retestJob.status === 'running');
  const busy = !!(c.starting || c.retestStarting || running || retestRunning);
  const sel = $('cvSample');
  if (sel) {
    const sig = (c.samples || []).map(function (x) { return x.name + '|' + (x.ref_text || '').length; }).join('§');
    if (sel.dataset.sig !== sig) {
      sel.dataset.sig = sig;
      sel.innerHTML = (c.samples || []).length ? c.samples.map(function (x) {
        return '<option value="' + esc(x.name) + '">' + esc(x.name) + '（' + esc(fmtSize(x.size)) + '）' + (x.ref_text ? ' · 已存样板文字' : ' · 未存样板文字') + '</option>';
      }).join('') : '<option value="">样本目录里还没有音频文件</option>';
    }
    if (sel.value !== (c.sample || '')) sel.value = c.sample || '';
    sel.disabled = !!(busy || c.loading);
  }
  const sh = $('cvSampleHint');
  if (sh) {
    if (c.loading) sh.textContent = '正在读取样板列表…';
    else if (!(c.samples || []).length) sh.textContent = '样本目录里还没有音频文件';
    else if (!c.sample) sh.textContent = '请选择一条样板音频';
    else {
      const it = cvSampleItem();
      sh.textContent = it ? ('样本目录：' + (c.samplesDir || '样本') + (it.ref_text ? ' · 这条样板已存样板文字' : ' · 这条样板还没存样板文字，请在下方填写')) : '';
    }
  }
  const ra = $('cvSampleAudio');
  if (ra) {
    const want = c.sample ? '/api/seed/sample/audio?name=' + encodeURIComponent(c.sample) : '';
    if (ra.dataset.src !== want) {
      ra.dataset.src = want;
      if (want) { ra.src = want; ra.hidden = false; } else { ra.removeAttribute('src'); ra.hidden = true; }
    }
    ra.disabled = !want;
  }
  const tt = $('cvSampleText');
  if (tt) {
    if (document.activeElement !== tt) tt.value = c.sampleText || '';
    tt.disabled = busy || c.loading;
  }
  const cnt = $('cvSampleTextCount');
  if (cnt) {
    const n = (c.sampleText || '').length;
    cnt.textContent = n + ' / ' + d.text_max_chars + ' 字';
    cnt.className = 'nr-seedcounter' + (n > d.text_max_chars ? ' is-err' : (n >= d.text_max_chars - 10 ? ' is-warn' : ''));
  }
  const ci = $('cvCount'); if (ci && document.activeElement !== ci) ci.value = c.count || '';
  const si = $('cvStartVoice'); if (si && document.activeElement !== si) si.value = c.startVoice || '';
  const ti = $('cvTextSeed'); if (ti && document.activeElement !== ti) ti.value = c.textSeed || '';
  const cntInput = $('cvCount'); if (cntInput) cntInput.disabled = busy || c.loading;
  if (si) si.disabled = busy || c.loading;
  if (ti) { ti.disabled = busy || c.loading; ti.placeholder = '留空 = 每条随机'; }
  const btnStart = $('btnCvStart');
  const hasSample = !!(c.sample && (c.samples || []).some(function (x) { return x.name === c.sample; }));
  const textOk = !!(String(c.sampleText || '').trim()) && String(c.sampleText || '').trim().length <= d.text_max_chars;
  const nCount = parseInt(c.count, 10);
  const countOk = Number.isFinite(nCount) && nCount >= d.count_min && nCount <= d.count_max;
  if (btnStart) {
    const canStart = !!(chatSeedAvailable() && hasSample && textOk && countOk && clMeta());
    btnStart.disabled = !(canStart && !busy && !c.loading);
    btnStart.title = !chatSeedAvailable() ? '当前不是 ChatTTS 模式' : (!clMeta() ? 'ChatTTS 参数说明尚未加载完成' : (!hasSample ? '请先选择样板音频' : (!textOk ? ('样板文字不能为空，且不超过 ' + d.text_max_chars + ' 字') : (!countOk ? ('候选数量需在 ' + d.count_min + '~' + d.count_max + ' 之间（自己填）') : ''))));
    btnStart.innerHTML = c.starting ? '<span class="nr-spin"></span><span>正在启动…</span>' : (running ? '<span class="nr-spin"></span><span>随机音色探索中 ' + (job.done || 0) + '/' + (job.total || 0) + '…</span>' : icon('zap', 12) + '<span>开始随机采样并对比</span>');
  }
  const btnStop = $('btnCvStop');
  if (btnStop) {
    btnStop.hidden = !running;
    btnStop.disabled = !!c.stopping;
    btnStop.innerHTML = c.stopping ? '<span class="nr-spin"></span><span>停止中…</span>' : icon('stop', 11) + '<span>停止</span>';
  }
  const fh = $('cvFixedHint');
  if (fh) fh.textContent = '本批表单参数：' + (clParamSummary('cv') || '—') + '（只影响本批候选，不改正式配置；调好可点 ② 里的「保存为正式合成配置」）';
  const errEl = $('cvErr');
  if (errEl) {
    const em = !chatSeedAvailable() ? '当前不是 ChatTTS 模式：请先在「批量制作 → 朗读设置」里切换 TTS 引擎'
      : (c.error || (job && job.status === 'error' ? (job.error || '随机音色探索失败') : ''));
    errEl.hidden = !em;
    errEl.innerHTML = em ? icon('alert-circle', 13) + '<span>' + esc(em) + '</span>' : '';
  }
  const stEl = $('cvStatus'); if (stEl) stEl.innerHTML = cvProgressHtml();
  const infoEl = $('cvSampleInfo');
  if (infoEl) {
    const lines = [];
    if (job && job.params && job.params.sample) {
      const jp = job.params;
      const tseeds = Array.isArray(jp.text_seeds) ? jp.text_seeds : [];
      let seedDesc;
      if (jp.text_seed_mode === '固定') {
        const fixedVal = tseeds.length ? tseeds[0] : jp.text_seed;
        seedDesc = '文本种子 固定 ' + (fixedVal != null ? fixedVal : '—') + '（本批所有候选同值）';
      } else if (tseeds.length) {
        seedDesc = '文本种子 每条随机 [' + tseeds.join(', ') + ']';
      } else {
        seedDesc = '文本种子 ' + (jp.text_seed != null ? jp.text_seed : (jp.text_seed_mode || '—'));
      }
      let s = '上批样板：' + (jp.sample || '—') + '（候选 ' + (jp.count || 0) + ' 个 · 起始候选号 ' + (jp.start_voice || '随机') + ' · ' + seedDesc
        + ' · 参数 T' + jp.temperature + ' top_p ' + jp.top_p + ' top_k ' + jp.top_k + ' 重复惩罚 ' + (jp.repetition_penalty != null ? jp.repetition_penalty : '—') + ' speed ' + jp.speed + ' skip_refine ' + jp.skip_refine + '）';
      const sm = job.sample || {};
      if (sm.duration_s != null) s += ' · 样板实测：时长 ' + sm.duration_s + ' 秒 / 基频 ' + (sm.f0 != null ? sm.f0 + ' Hz' : '未测到') + ' / 语速 ' + (sm.rate != null ? sm.rate + ' 字/秒' : '—');
      lines.push(s);
      lines.push('样板文字：' + (jp.sample_text || ''));
    } else {
      lines.push('样板取左侧下拉框（来自样本目录，可换），合成文字取左侧「样板文字」，参数取左侧 ② 表单（默认当前正式配置，可临时改）；尚未跑过随机音色探索任务。');
    }
    infoEl.textContent = lines.join(' ');
  }
  const cvCntEl = $('cvResultCount');
  if (cvCntEl) cvCntEl.textContent = (job && job.job_id ? ((job.items || []).length + ' 条' + (job.total ? ' / 计划 ' + job.total : '')) : '0 条');
  clRenderEditor('cvParamEditor', 'cv', c);
  const resEl = $('cvResults');
  if (resEl) {
    const sig = cvResultsSig(job);
    if (resEl.dataset.sig !== sig) {
      const playing = cseedCaptureAudio();
      resEl.dataset.sig = sig;
      resEl.innerHTML = cvResultsHtml();
      cseedRestoreAudio(resEl, playing);
    }
  }
  // 固定文本种子复测区
  const rv = $('cvRetestVoice'); if (rv && document.activeElement !== rv) rv.value = c.retestVoice || '';
  const rs = $('cvRetestSeeds'); if (rs && document.activeElement !== rs) rs.value = c.retestSeeds || '';
  const rc = $('cvRetestCount'); if (rc && document.activeElement !== rc) rc.value = c.retestCount || '';
  if (rv) rv.disabled = busy || c.loading;
  if (rs) rs.disabled = busy || c.loading;
  if (rc) rc.disabled = busy || c.loading;
  const rvRaw = String(c.retestVoice == null ? '' : c.retestVoice).trim();
  const rvNum = parseInt(rvRaw, 10);
  const retestVidOk = rvRaw !== '' && Number.isFinite(rvNum) && Number.isInteger(Number(rvRaw)) && rvNum >= d.voice_id_min && rvNum <= d.voice_id_max;
  const rvh = $('cvRetestVoiceHint');
  if (rvh) {
    if (rvRaw === '') rvh.textContent = '';
    else if (!retestVidOk) rvh.textContent = '候选号需是 ' + d.voice_id_min + '~' + d.voice_id_max + ' 的整数';
    else {
      const inLast = ((job && job.items) || []).some(function (x) { return Number(x.voice_id) === rvNum && !x.error; });
      rvh.textContent = inLast ? '来自上批候选' : '手动填写（未在上批结果中）';
    }
  }
  const btnRStart = $('btnCvRetestStart');
  if (btnRStart) {
    const seedsRaw = String(c.retestSeeds || '').trim();
    let rtCountOk = true;
    if (!seedsRaw) { const n = parseInt(c.retestCount, 10); rtCountOk = Number.isFinite(n) && n >= d.retest_count_min && n <= d.retest_count_max; }
    const canR = !!(chatSeedAvailable() && hasSample && textOk && retestVidOk && rtCountOk && clMeta());
    btnRStart.disabled = !(canR && !busy && !c.loading);
    btnRStart.title = !chatSeedAvailable() ? '当前不是 ChatTTS 模式' : (!clMeta() ? 'ChatTTS 参数说明尚未加载完成' : (!hasSample ? '请先选择样板音频' : (!textOk ? ('样板文字不能为空，且不超过 ' + d.text_max_chars + ' 字') : (!retestVidOk ? '请填写复测候选号（或点右侧候选卡片的「复测文本种子」）' : (!rtCountOk ? ('随机文本种子数量需在 ' + d.retest_count_min + '~' + d.retest_count_max + ' 之间') : '')))));
    btnRStart.innerHTML = c.retestStarting ? '<span class="nr-spin"></span><span>正在启动…</span>' : (retestRunning ? '<span class="nr-spin"></span><span>复测中 ' + (retestJob.done || 0) + '/' + (retestJob.total || 0) + '…</span>' : icon('zap', 12) + '<span>开始固定文本种子复测</span>');
  }
  const btnRStop = $('btnCvRetestStop');
  if (btnRStop) {
    btnRStop.hidden = !retestRunning;
    btnRStop.disabled = !!c.retestStopping;
    btnRStop.innerHTML = c.retestStopping ? '<span class="nr-spin"></span><span>停止中…</span>' : icon('stop', 11) + '<span>停止</span>';
  }
  const rErrEl = $('cvRetestErr');
  if (rErrEl) {
    const em = !chatSeedAvailable() ? '当前不是 ChatTTS 模式：请先在「批量制作 → 朗读设置」里切换 TTS 引擎'
      : (c.retestError || (retestJob && retestJob.status === 'error' ? (retestJob.error || '固定文本种子复测失败') : ''));
    rErrEl.hidden = !em;
    rErrEl.innerHTML = em ? icon('alert-circle', 13) + '<span>' + esc(em) + '</span>' : '';
  }
  const rStatEl = $('cvRetestStatus'); if (rStatEl) rStatEl.innerHTML = cvRetestProgressHtml();
  const rSumEl = $('cvRetestSummary');
  if (rSumEl) {
    const j = retestJob;
    if (j && j.job_id && j.params && j.params.voice_id != null) {
      const jp = j.params;
      const st = cvStabilityText(j);
      const head = '上批复测：候选 ' + jp.voice_id + ' · 文本种子（' + (jp.text_seed_mode || '—') + '）' + ((jp.text_seeds || []).join(', ') || '—')
        + ' · 参数 T' + jp.temperature + ' top_p ' + jp.top_p + ' top_k ' + jp.top_k + ' speed ' + jp.speed + ' skip_refine ' + jp.skip_refine
        + (jp.voice_id_taken ? ' · 候选已落盘为 speaker 音色（同号同向量）' : ' · 候选为随机采样（未落盘，同号可复现）');
      rSumEl.textContent = head + (st ? ' ｜ ' + st : '');
    } else {
      rSumEl.textContent = '复测锁定同一候选号（同一音色），只换文本种子；固定种子填在左侧「固定文本种子」，留空则按「随机数量」随机抽；音频存 work\\<书号>\\chatvoice\\jobs\\<任务号>\\cv_<候选号>_s<文本种子>.wav。';
    }
  }
  const rTagEl = $('cvRetestCountTag');
  if (rTagEl) rTagEl.textContent = (retestJob && retestJob.job_id ? ((retestJob.items || []).length + ' 条' + (retestJob.total ? ' / 计划 ' + retestJob.total : '')) : '0 条');
  const rResEl = $('cvRetestResults');
  if (rResEl) {
    const sig = cvRetestSig(retestJob);
    if (rResEl.dataset.sig !== sig) {
      const playing = cseedCaptureAudio();
      rResEl.dataset.sig = sig;
      rResEl.innerHTML = cvRetestResultsHtml();
      cseedRestoreAudio(rResEl, playing);
    }
  }
}
async function loadChatvoiceState() {
  const c = S.cv, bid = S.bid;
  if (!c || !bid) return;
  const my = ++c.token;
  c.loading = true; c.loadError = ''; c.error = '';
  updateChatvoiceDynamic();
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/chatvoice');
    if (my !== c.token || !S.cseed.open || S.bid !== bid) return;
    c.loading = false;
    c.defaults = r.defaults || c.defaults;
    c.config = r.config || null;
    if (r.config && r.config.params) {
      c.configParams = r.config.params;
      if (!c.paramForm && clMeta()) clInitForm('cv', c, r.config.params);
    }
    c.samples = r.samples || [];
    c.samplesDir = r.samples_dir || '';
    c.bookVoice = r.book_voice || '';
    const d = cvDefaults();
    if (!c.count) c.count = String(d.count_default);
    if (!c.startVoice) c.startVoice = '';
    if (c.textSeed == null) c.textSeed = '';
    if (!c.retestCount) c.retestCount = String(d.retest_count_default);
    if (c.retestVoice == null) c.retestVoice = '';
    if (c.retestSeeds == null) c.retestSeeds = '';
    c.job = r.job && r.job.job_id ? r.job : null;
    c.retestJob = r.retest_job && r.retest_job.job_id ? r.retest_job : null;
    const names = c.samples.map(function (x) { return x.name; });
    if (c.job && c.job.params && c.job.params.sample && names.indexOf(c.job.params.sample) >= 0) {
      c.sample = c.job.params.sample;
      if (c.job.params.sample_text && !c.sampleTextDirty) c.sampleText = c.job.params.sample_text;
    } else if (!c.sample || names.indexOf(c.sample) < 0) {
      const withText = c.samples.find(function (x) { return x.ref_text; });
      c.sample = (withText && withText.name) || names[0] || '';
      c.sampleText = withText ? (withText.ref_text || '') : '';
      c.sampleTextDirty = false;
    } else if (!c.sampleTextDirty) {
      const it = cvSampleItem();
      if (it && it.ref_text) c.sampleText = it.ref_text;
    }
    if ((c.job && c.job.status === 'running') || (c.retestJob && c.retestJob.status === 'running')) startCvPoll();
    updateChatvoiceDynamic();
  } catch (e) {
    if (my !== c.token) return;
    c.loading = false; c.loadError = e.message || String(e);
    updateChatvoiceDynamic();
  }
}
function onCvSampleChange(name) {
  const c = S.cv, d = cvDefaults();
  if (c.starting || (c.job && c.job.status === 'running')) return;
  c.sample = name || '';
  c.sampleTextDirty = false;
  c.error = '';
  const it = cvSampleItem();
  c.sampleText = it ? (it.ref_text || '') : '';
  updateChatvoiceDynamic();
  void d;
}
function stopCvPoll() {
  const c = S.cv;
  if (c && c.pollTimer) { clearTimeout(c.pollTimer); c.pollTimer = null; }
}
function startCvPoll() {
  const c = S.cv;
  stopCvPoll();
  const runJ = c.job && c.job.status === 'running' ? c.job : null;
  const runR = c.retestJob && c.retestJob.status === 'running' ? c.retestJob : null;
  if (!runJ && !runR) return;
  const bid = S.bid, jid = runJ ? runJ.job_id : '', rid = runR ? runR.job_id : '';
  const tick = async function () {
    c.pollTimer = null;
    if (!S.cseed.open || S.bid !== bid) return;
    try {
      const ctl = new AbortController();
      const tm = setTimeout(function () { ctl.abort(); }, 8000);
      let r = null;
      try { r = await api('/api/book/' + encodeURIComponent(bid) + '/chatvoice', { signal: ctl.signal }); }
      finally { clearTimeout(tm); }
      if (!S.cseed.open || S.bid !== bid) return;
      if (r.samples) c.samples = r.samples;
      if (r.book_voice !== undefined) c.bookVoice = r.book_voice || '';
      if (jid && c.job && c.job.job_id === jid) {
        const prev = c.job.status;
        if (r.job && r.job.job_id === jid) c.job = r.job;
        if (prev === 'running' && c.job.status !== 'running') {
          if (c.job.status === 'done') toast('随机音色探索完成：成功 ' + ((c.job.items || []).filter(function (x) { return !x.error && x.url; }).length) + ' 个候选，已按总分排名', 'success');
          else if (c.job.status === 'cancelled') toast('随机音色探索已停止', 'info');
          else if (c.job.status === 'error') toast('随机音色探索失败：' + (c.job.error || ''), 'error');
        }
      }
      if (rid && c.retestJob && c.retestJob.job_id === rid) {
        const prevR = c.retestJob.status;
        if (r.retest_job && r.retest_job.job_id === rid) c.retestJob = r.retest_job;
        if (prevR === 'running' && c.retestJob.status !== 'running') {
          if (c.retestJob.status === 'done') toast('固定文本种子复测完成：成功 ' + ((c.retestJob.items || []).filter(function (x) { return !x.error && x.url; }).length) + ' 个种子，已给出稳定性统计', 'success');
          else if (c.retestJob.status === 'cancelled') toast('固定文本种子复测已停止', 'info');
          else if (c.retestJob.status === 'error') toast('固定文本种子复测失败：' + (c.retestJob.error || ''), 'error');
        }
      }
      updateChatvoiceDynamic();
    } catch (e) { /* 超时或断连：下一轮再取 */ }
    const still = (c.job && c.job.job_id === jid && c.job.status === 'running')
      || (c.retestJob && c.retestJob.job_id === rid && c.retestJob.status === 'running');
    if (S.cseed.open && S.bid === bid && still) c.pollTimer = setTimeout(tick, 1200);
  };
  c.pollTimer = setTimeout(tick, 1200);
}
async function startCvBatch() {
  const c = S.cv, bid = S.bid;
  if (!bid || c.starting || c.retestStarting || (c.job && c.job.status === 'running') || (c.retestJob && c.retestJob.status === 'running')) return;
  if (!chatSeedAvailable()) { c.error = '当前不是 ChatTTS 模式：请先在“朗读设置”里切换 TTS 引擎'; updateChatvoiceDynamic(); toast(c.error, 'warning'); return; }
  const d = cvDefaults();
  if (!c.sample) { c.error = '请先选择样板音频'; updateChatvoiceDynamic(); toast(c.error, 'warning'); return; }
  const text = String(c.sampleText || '').trim();
  if (!text) { c.error = '请先在“样板文字”里填写所选样板音频中实际朗读的文字'; updateChatvoiceDynamic(); toast(c.error, 'warning'); const el = $('cvSampleText'); if (el) el.focus(); return; }
  if (text.length > d.text_max_chars) { c.error = '样板文字需在 ' + d.text_max_chars + ' 字以内（当前 ' + text.length + ' 字）'; updateChatvoiceDynamic(); toast(c.error, 'warning'); return; }
  const count = parseInt(c.count, 10);
  if (!Number.isFinite(count) || count < d.count_min || count > d.count_max) { c.error = '候选数量请填写 ' + d.count_min + '~' + d.count_max + ' 之间的整数（自己填，1 个也行）'; updateChatvoiceDynamic(); toast(c.error, 'warning'); const el = $('cvCount'); if (el) el.focus(); return; }
  const svRaw = String(c.startVoice == null ? '' : c.startVoice).trim();
  const startVoice = parseInt(svRaw, 10);
  if (svRaw !== '' && (!Number.isFinite(startVoice) || !Number.isInteger(Number(svRaw)) || startVoice < d.voice_id_min || startVoice > d.voice_id_max)) { c.error = '起始候选号需是 ' + d.voice_id_min + '~' + d.voice_id_max + ' 的整数，或留空随机'; updateChatvoiceDynamic(); toast(c.error, 'warning'); const el = $('cvStartVoice'); if (el) el.focus(); return; }
  const tsRaw = String(c.textSeed == null ? '' : c.textSeed).trim();
  const textSeed = tsRaw === '' ? null : parseInt(tsRaw, 10);
  if (tsRaw !== '' && (!Number.isFinite(textSeed) || !Number.isInteger(Number(tsRaw)) || textSeed < d.text_seed_min || textSeed > d.text_seed_max)) { c.error = '文本种子需是 ' + d.text_seed_min + '~' + d.text_seed_max + ' 的整数，或留空每条随机'; updateChatvoiceDynamic(); toast(c.error, 'warning'); const el = $('cvTextSeed'); if (el) el.focus(); return; }
  c.starting = true; c.error = '';
  updateChatvoiceDynamic();
  let cvParams;
  try { cvParams = clCollectParams('cv'); } catch (e) { c.starting = false; c.error = e.message; updateChatvoiceDynamic(); toast(e.message, 'error'); return; }
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/chatvoice/start', {
      method: 'POST',
      body: { sample: c.sample, sample_text: text, count: count, start_voice: svRaw === '' ? null : startVoice, text_seed: textSeed, params: cvParams }
    });
    if (S.bid !== bid || !S.cseed.open) return;
    c.starting = false;
    c.job = r.job || null;
    if (r.samples) c.samples = r.samples;
    updateChatvoiceDynamic();
    startCvPoll();
    const jp = (r.job && r.job.params) || {};
    const seedText = jp.text_seed_mode === '固定' ? ('固定 ' + jp.text_seed) : '每个候选各自随机';
    toast('已开始随机音色探索：' + ((r.job && r.job.total) || count) + ' 个随机候选，文本种子' + seedText + '，完成后按总分排名', 'info');
  } catch (e) {
    c.starting = false; c.error = e.message;
    updateChatvoiceDynamic(); toast('开始失败：' + e.message, 'error');
  }
}
function selectCvRetestTarget(vid) {
  const c = S.cv;
  c.retestVoice = String(vid); c.retestError = '';
  updateChatvoiceDynamic();
  const grp = $('cvRetestGroup'); if (grp && grp.scrollIntoView) { try { grp.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e) {} }
  const el = $('cvRetestSeeds'); if (el) { try { el.focus(); } catch (e) {} }
  toast('已选中候选 ' + vid + ' 作为复测对象（音色固定）：填固定文本种子或留空随机抽，再点「开始固定文本种子复测」', 'info');
}
async function startCvRetest() {
  const c = S.cv, bid = S.bid;
  if (!bid || c.retestStarting || c.starting || (c.job && c.job.status === 'running') || (c.retestJob && c.retestJob.status === 'running')) return;
  if (!chatSeedAvailable()) { c.retestError = '当前不是 ChatTTS 模式：请先在“朗读设置”里切换 TTS 引擎'; updateChatvoiceDynamic(); toast(c.retestError, 'warning'); return; }
  const d = cvDefaults();
  if (!c.sample) { c.retestError = '请先选择样板音频'; updateChatvoiceDynamic(); toast(c.retestError, 'warning'); return; }
  const text = String(c.sampleText || '').trim();
  if (!text) { c.retestError = '请先在“样板文字”里填写所选样板音频中实际朗读的文字'; updateChatvoiceDynamic(); toast(c.retestError, 'warning'); const el = $('cvSampleText'); if (el) el.focus(); return; }
  if (text.length > d.text_max_chars) { c.retestError = '样板文字需在 ' + d.text_max_chars + ' 字以内（当前 ' + text.length + ' 字）'; updateChatvoiceDynamic(); toast(c.retestError, 'warning'); return; }
  const rvRaw = String(c.retestVoice == null ? '' : c.retestVoice).trim();
  const vid = parseInt(rvRaw, 10);
  if (rvRaw === '' || !Number.isFinite(vid) || !Number.isInteger(Number(rvRaw)) || vid < d.voice_id_min || vid > d.voice_id_max) {
    c.retestError = '请填写复测候选号（' + d.voice_id_min + '~' + d.voice_id_max + ' 的整数，或点右侧候选卡片的「复测文本种子」自动填入）';
    updateChatvoiceDynamic(); toast(c.retestError, 'warning'); const el = $('cvRetestVoice'); if (el) el.focus(); return;
  }
  const seedsRaw = String(c.retestSeeds == null ? '' : c.retestSeeds).trim();
  let seedsArr = null;
  if (seedsRaw !== '') {
    const parts = seedsRaw.split(/[\s,，;；、]+/).filter(function (x) { return x !== ''; });
    const out = [], seen = {};
    for (let i = 0; i < parts.length; i++) {
      const s = parts[i], n = Number(s);
      if (!Number.isInteger(n) || n < d.text_seed_min || n > d.text_seed_max) {
        c.retestError = '固定文本种子里的「' + s + '」不是 ' + d.text_seed_min + '~' + d.text_seed_max + ' 的整数';
        updateChatvoiceDynamic(); toast(c.retestError, 'warning'); const el = $('cvRetestSeeds'); if (el) el.focus(); return;
      }
      if (!seen[n]) { seen[n] = 1; out.push(n); }
    }
    if (out.length > d.retest_seed_max) {
      c.retestError = '固定文本种子一次最多 ' + d.retest_seed_max + ' 个（当前 ' + out.length + ' 个）';
      updateChatvoiceDynamic(); toast(c.retestError, 'warning'); const el = $('cvRetestSeeds'); if (el) el.focus(); return;
    }
    seedsArr = out;
  }
  const rcount = parseInt(c.retestCount, 10);
  if (!seedsArr && (!Number.isFinite(rcount) || rcount < d.retest_count_min || rcount > d.retest_count_max)) {
    c.retestError = '随机文本种子数量需在 ' + d.retest_count_min + '~' + d.retest_count_max + ' 之间';
    updateChatvoiceDynamic(); toast(c.retestError, 'warning'); const el = $('cvRetestCount'); if (el) el.focus(); return;
  }
  c.retestStarting = true; c.retestError = '';
  updateChatvoiceDynamic();
  let cvParams;
  try { cvParams = clCollectParams('cv'); } catch (e) { c.retestStarting = false; c.retestError = e.message; updateChatvoiceDynamic(); toast(e.message, 'error'); return; }
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/chatvoice/retest/start', {
      method: 'POST',
      body: { sample: c.sample, sample_text: text, voice_id: vid, seeds: seedsArr, count: seedsArr ? null : rcount, params: cvParams }
    });
    if (S.bid !== bid || !S.cseed.open) return;
    c.retestStarting = false;
    c.retestJob = r.job || null;
    if (r.samples) c.samples = r.samples;
    updateChatvoiceDynamic();
    startCvPoll();
    const jp = (r.job && r.job.params) || {};
    toast('已开始固定文本种子复测：候选 ' + vid + ' · ' + ((r.job && r.job.total) || 0) + ' 个文本种子（' + (jp.text_seed_mode || '') + '），完成后按总分排名并给出稳定性统计', 'info');
  } catch (e) {
    c.retestStarting = false; c.retestError = e.message;
    updateChatvoiceDynamic(); toast('开始复测失败：' + e.message, 'error');
  }
}
async function stopCvRetest() {
  const c = S.cv, bid = S.bid;
  if (!bid || c.retestStopping || !c.retestJob || c.retestJob.status !== 'running') return;
  c.retestStopping = true; updateChatvoiceDynamic();
  try {
    await api('/api/book/' + encodeURIComponent(bid) + '/chatvoice/stop', { method: 'POST', body: {} });
    toast('已请求停止复测，等当前这条合成结束', 'info');
  } catch (e) { toast('停止失败：' + e.message, 'error'); }
  c.retestStopping = false; updateChatvoiceDynamic();
}
async function stopCvBatch() {
  const c = S.cv, bid = S.bid;
  if (!bid || c.stopping || !c.job || c.job.status !== 'running') return;
  c.stopping = true; updateChatvoiceDynamic();
  try {
    await api('/api/book/' + encodeURIComponent(bid) + '/chatvoice/stop', { method: 'POST', body: {} });
    toast('已请求停止，等当前这条候选合成结束', 'info');
  } catch (e) { toast('停止失败：' + e.message, 'error'); }
  c.stopping = false; updateChatvoiceDynamic();
}
async function useCvVoice(vid) {
  if (!S.bid) return;
  const c = S.cv, bid = S.bid;
  const voice = 'ChatTTS:' + vid;
  if (String(c.bookVoice || '') === voice || String((S.book && S.book.voice) || '') === voice) { toast('当前本书音色已是该候选', 'info'); return; }
  const synthDone = Number((S.book && S.book.summary && S.book.summary.synth_done) || 0);
  const lines = [];
  lines.push('将把候选号 ' + vid + ' 的说话人向量保存到 speaker\\' + vid + '.csv，并把本书朗读音色切换为 ChatTTS:' + vid + '。');
  lines.push('该候选是按候选号 ' + vid + ' 复现出来的同一组随机声音（同一数字种子，同一个人）。');
  if (synthDone > 0) lines.push('本书已合成的 ' + synthDone + ' 章音频将全部作废，需要重新合成后生效。');
  const ok = await confirmDlg({ title: '把候选 ' + vid + ' 设为本书朗读音色？', body: lines.join('\n'), okText: '设为本书音色', danger: synthDone > 0 });
  if (!ok) return;
  c.saving = vid; updateChatvoiceDynamic();
  try {
    const r = await api('/api/book/' + encodeURIComponent(bid) + '/chatvoice/save-voice', { method: 'POST', body: { voice_id: vid } });
    toast('已把候选 ' + vid + ' 设为本书朗读音色（' + (r.voice || voice) + '）', 'success');
    await refreshBook(true);
    if (S.cseed.open) {
      await loadChatseedState(++S.cseed.token);
      await loadChatvoiceState();
    }
  } catch (e) {
    toast('设为本书音色失败：' + e.message, 'error');
  }
  c.saving = ''; updateChatvoiceDynamic();
}
function cvOnInput(t) {
  const c = S.cv;
  if (t.id === 'cvSampleText') { c.sampleText = t.value; c.sampleTextDirty = true; c.error = ''; updateChatvoiceDynamic(); return; }
  if (t.id === 'cvCount') { c.count = t.value; return; }
  if (t.id === 'cvStartVoice') { c.startVoice = t.value; return; }
  if (t.id === 'cvTextSeed') { c.textSeed = t.value; return; }
  if (t.id === 'cvRetestVoice') { c.retestVoice = t.value; c.retestError = ''; return; }
  if (t.id === 'cvRetestSeeds') { c.retestSeeds = t.value; c.retestError = ''; return; }
  if (t.id === 'cvRetestCount') { c.retestCount = t.value; c.retestError = ''; return; }
}

/* ---------------- 导入书籍 ---------------- */
function importErrorHtml(prefix) {
  return S.imp.error ? '<div class="nr-inlineerr" role="alert">' + icon('alert-circle', 13) + '<span class="nr-selectable">' + esc(S.imp.error) + '</span></div>' : '';
}
function updateImportButtons() {
  const btn = $('btnImportGo'); if (!btn) return;
  const im = S.imp;
  if (im.tab === 'upload') {
    const dis = im.uploading || !im.file;
    btn.disabled = dis;
    btn.title = !im.file ? '请选择文件' : '';
    btn.innerHTML = im.uploading ? '<span class="nr-spin"></span><span>上传中…</span>' : '上传并打开';
  } else {
    const dis = im.loading || !String(im.path || '').trim();
    btn.disabled = dis;
    btn.title = '';
    btn.innerHTML = im.loading ? '<span class="nr-spin"></span><span>正在打开…</span>' : '打开';
  }
  const tabs = document.querySelectorAll('#importModal .nr-importtabs button');
  tabs.forEach(function (t) { t.disabled = im.uploading || im.loading; });
}
function renderImportModal() {
  const m = $('importModal'); if (!m || !S.imp.open) return;
  const im = S.imp;
  const activeEl = document.activeElement;
  const keepPathFocus = activeEl && activeEl.id === 'impPath';
  const selPath = keepPathFocus ? activeEl.selectionStart : null;
  const tabBtns = '<div class="nr-importtabs" role="tablist" aria-label="导入方式"><button role="tab" id="impTabUpload" data-action="import-tab" data-tab="upload" aria-selected="' + (im.tab === 'upload' ? 'true' : 'false') + '"' + (im.uploading || im.loading ? ' disabled' : '') + '>上传文件</button><button role="tab" id="impTabPath" data-action="import-tab" data-tab="path" aria-selected="' + (im.tab === 'path' ? 'true' : 'false') + '"' + (im.uploading || im.loading ? ' disabled' : '') + '>本地路径</button></div>';
  let body = '';
  if (im.tab === 'upload') {
    if (im.uploading) {
      body = '<div class="nr-uploading"><div class="nr-uploading__bar"><i></i></div><div class="nr-uploading__row"><span class="nr-uploading__name">正在上传并解析…</span><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="import-cancel">取消上传</button></div><div class="nr-hint">' + esc((im.file && im.file.name) || '文件') + ' · ' + esc(fmtSize(im.file ? im.file.size : 0)) + '<br>较大的 EPUB / CHM 解析可能需要几十秒，请勿关闭页面。</div></div>';
    } else {
      body = '<div id="impDropzone" class="nr-dropzone" role="button" tabindex="0" data-action="import-pick" aria-label="选择或拖入书籍文件">' + icon('upload', 30) + '<div class="nr-dropzone__title">拖入文件，或点击选择</div><div class="nr-dropzone__hint">支持 TXT / EPUB / CHM，上传后自动解析</div></div>' +
        '<input type="file" id="impFile" class="nr-offscreen" accept=".txt,.epub,.chm" tabindex="-1" aria-hidden="true" data-change="import-file">' +
        (im.file ? '<div class="nr-filechosen">' + icon('file-text', 14) + '<span class="nr-filechosen__name" title="' + esc(im.file.name) + '">' + esc(im.file.name) + '</span><span class="nr-filechosen__meta">' + esc(fmtSize(im.file.size)) + '</span><button class="nr-iconbtn nr-iconbtn--sm" data-action="import-clear-file" aria-label="移除已选文件" data-tip="移除已选文件">' + icon('x', 12) + '</button></div>' : '');
    }
  } else {
    body = '<div class="nr-importfield"><label for="impPath">本地文件完整路径（可带引号）</label><input id="impPath" class="nr-input" type="text" value="' + esc(im.path) + '" placeholder="I:\\...\\书名.txt / .epub / .chm" aria-label="本地文件路径" autocomplete="off" spellcheck="false"' + (im.loading ? ' disabled' : '') + '><div class="nr-hint">支持 TXT / EPUB / CHM；文件需在本机可访问</div></div>' +
      (im.loading ? '<div class="nr-hint">正在打开并解析，请稍候…</div>' : '');
  }
  m.innerHTML = '<div class="nr-dialog nr-dialog--import" role="dialog" aria-modal="true" aria-labelledby="importTitle" tabindex="-1">' +
    '<div class="nr-dialog__head"><h3 class="nr-dialog__title" id="importTitle">导入书籍</h3><span class="nr-spacer"></span><button class="nr-iconbtn nr-iconbtn--sm" data-action="close-import" aria-label="关闭导入书籍" data-tip="关闭">' + icon('x', 13) + '</button></div>' +
    '<div class="nr-dialog__body">' + tabBtns + importErrorHtml() + body + '</div>' +
    '<div class="nr-dialog__foot"><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="close-import">取消</button><span class="nr-spacer"></span><button id="btnImportGo" class="nr-btn nr-btn--primary nr-btn--sm" data-action="import-go">' + (im.tab === 'upload' ? '上传并打开' : '打开') + '</button></div>' +
    '</div>';
  updateImportButtons();
  if (im.tab === 'path' && !im.loading) {
    const inp = $('impPath');
    if (inp) {
      if (!keepPathFocus) inp.focus();
      else if (selPath != null) { try { inp.setSelectionRange(selPath, selPath); } catch (e) {} }
    }
  }
}
function openImportModal() {
  S.imp = { open: true, tab: 'upload', file: null, uploading: false, ctl: null, token: S.imp.token + 1, path: '', loading: false, error: '', aborted: false };
  renderImportModal();
  showModalEl($('importModal'), '#impDropzone');
}
function closeImport(force) {
  if (S.imp.uploading && !force) return;
  S.imp.token += 1;
  S.imp.open = false; S.imp.uploading = false; S.imp.loading = false; S.imp.ctl = null; S.imp.file = null; S.imp.error = '';
  const m = $('importModal');
  if (m) { hideModalEl(m); m.innerHTML = ''; }
}
function requestCloseImport() {
  if (S.imp.uploading) {
    confirmDlg({ title: '正在上传并解析，确定关闭？', body: '关闭后将中止本次上传，已消耗的时间不会保留进度。', okText: '中止上传并关闭', danger: true }).then(function (ok) {
      if (!ok) return;
      try { if (S.imp.ctl) S.imp.ctl.abort(); } catch (e) {}
      closeImport(true);
      toast('已取消上传', 'info');
    });
    return;
  }
  closeImport(true);
}
function setImportFile(file) {
  const im = S.imp;
  if (!im.open) return;
  im.error = '';
  if (!file) { im.file = null; renderImportModal(); return; }
  const name = String(file.name || '');
  const ext = name.toLowerCase().split('.').pop();
  const inp = $('impFile');
  if (['txt', 'epub', 'chm'].indexOf(ext) < 0) {
    im.error = '仅支持 TXT / EPUB / CHM 文件';
    im.file = null; if (inp) inp.value = '';
    renderImportModal();
    toast('仅支持 TXT / EPUB / CHM 文件', 'warning');
    return;
  }
  if (!file.size) {
    im.error = '文件为空，请重新选择';
    im.file = null; if (inp) inp.value = '';
    renderImportModal();
    toast('文件为空，请重新选择', 'warning');
    return;
  }
  im.file = file;
  renderImportModal();
  const go = $('btnImportGo'); if (go) go.focus();
}
async function uploadImport() {
  const im = S.imp;
  if (!im.open || im.tab !== 'upload' || im.uploading || !im.file) return;
  const bidToken = im.token;
  const ctl = new AbortController();
  im.ctl = ctl; im.uploading = true; im.error = '';
  renderImportModal();
  const fd = new FormData();
  fd.append('file', im.file);
  try {
    let r;
    try { r = await fetch('/api/books/upload', { method: 'POST', body: fd, signal: ctl.signal }); }
    catch (e) {
      if (e && e.name === 'AbortError') throw Object.assign(new Error('aborted'), { aborted: true });
      throw new Error('无法连接网页服务');
    }
    let d = null;
    try { d = await r.json(); } catch (e) {}
    if (!r.ok || (d && d.error)) throw new Error((d && d.error) || ('HTTP ' + r.status));
    if (im.token !== bidToken || !im.open) return;
    im.uploading = false; im.ctl = null;
    const title = (d && d.meta && (d.meta.display_title || d.meta.title)) || (d && d.id) || '未命名';
    closeImport(true);
    if (d && d.id && d.meta) setBook(d.id, d);
    refreshBooks(false);
    toast('已导入：' + title, 'success');
  } catch (e) {
    if (!im.open) return;
    im.uploading = false; im.ctl = null;
    if ((e && e.aborted) || (e && e.name === 'AbortError')) {
      if (im.aborted) { im.aborted = false; return; }
      im.error = '';
      renderImportModal();
      toast('已取消上传', 'info');
      return;
    }
    im.error = '上传失败：' + e.message;
    renderImportModal();
    toast('上传失败：' + e.message, 'error');
  }
}
async function openImportPath() {
  const im = S.imp;
  if (!im.open || im.tab !== 'path' || im.loading) return;
  const path = String(im.path || '').trim();
  if (!path) {
    im.error = '请先填写文件路径';
    renderImportModal();
    toast('请先填写文件路径', 'warning');
    return;
  }
  const token = ++im.token;
  im.loading = true; im.error = '';
  renderImportModal();
  try {
    const d = await api('/api/books/open', { method: 'POST', body: { path: path } });
    if (token !== im.token || !im.open) return;
    im.loading = false;
    const title = (d && d.meta && (d.meta.display_title || d.meta.title)) || (d && d.id) || '未命名';
    closeImport(true);
    if (d && d.id && d.meta) setBook(d.id, d);
    refreshBooks(false);
    toast('已打开：' + title, 'success');
  } catch (e) {
    if (token !== im.token || !im.open) return;
    im.loading = false;
    im.error = '打开失败：' + e.message;
    renderImportModal();
    toast('打开失败：' + e.message, 'error');
  }
}

/* ---------------- 运行日志（单一日志文件、单一窗口） ---------------- */
function renderLogSwitches() {
  const el = $('logSwitches'); if (!el) return;
  const meta = S.logSwitchMeta || [], sw = S.logSwitches || {};
  if (!meta.length) { el.innerHTML = '<span class="nr-logswitches__title">日志开关</span><span class="nr-logswitches__hint">读取中…</span>'; return; }
  el.innerHTML = '<span class="nr-logswitches__title" data-tip="逐类开关：勾选立即生效并保存，重启后沿用；警告和错误始终显示">日志开关</span>' +
    meta.map(function (m) {
      return '<label class="nr-check nr-logswitches__item" data-tip="' + esc(m.desc || '') + '"><input type="checkbox" data-change="log-switch" data-cat="' + esc(m.id) + '"' + (sw[m.id] ? ' checked' : '') + '><span>' + esc(m.label) + '</span></label>';
    }).join('');
}
async function loadLogSwitches() {
  try {
    const r = await api('/api/logs/switches');
    S.logSwitches = r.switches || {};
    S.logSwitchMeta = r.meta || [];
    renderLogSwitches();
  } catch (e) { renderLogSwitches(); }
}
async function setLogSwitch(cat, on) {
  if (!cat) return;
  try {
    const body = {}; body[cat] = !!on;
    const r = await api('/api/logs/switches', { method: 'POST', body: { switches: body } });
    S.logSwitches = r.switches || S.logSwitches || {};
    if (r.meta) S.logSwitchMeta = r.meta;
    renderLogSwitches();
    const m = (S.logSwitchMeta || []).find(function (x) { return x.id === cat; });
    toast((on ? '已开启：' : '已关闭：') + (m ? m.label : cat), 'info', 1800);
    loadLog(false);
  } catch (e) {
    renderLogSwitches();
    toast('切换日志开关失败：' + e.message, 'error');
  }
}
function logRefreshStateInfo() {
  const title = '每 ≥1.5 秒刷新；需同时满足：在本页签、面板可见、窗口可见、在顶部、自动滚动开启';
  if (viewingLogs()) return { led: 'ok', pulse: false, text: '自动刷新中', title: title };
  if (S.logAuto === false) return { led: 'off', pulse: false, text: '自动滚动已关闭', title: title };
  if (document.visibilityState !== 'visible') return { led: 'off', pulse: false, text: '窗口后台已暂停', title: title };
  const lt = $('logText');
  if (lt && lt.scrollTop > 4) return { led: 'warn', pulse: false, text: '已暂停（回到顶部恢复）', title: title };
  return { led: 'off', pulse: false, text: '已暂停', title: title };
}
function updateLogScrollUi() {
  const lt = $('logText'); const atTop = !lt || lt.scrollTop <= 4;
  S.logAtTop = atTop;
  const b1 = $('btnLogLatest'), b2 = $('logLatest');
  if (b1) { b1.disabled = atTop; b1.title = atTop ? '已在最新位置' : '回到最新（顶部）'; }
  if (b2) b2.hidden = atTop;
}
function renderLogShellState() {
  const im = $('logRefreshState');
  if (im) {
    const info = logRefreshStateInfo();
    im.innerHTML = '<span class="nr-led nr-led--' + info.led + (info.pulse ? ' nr-led--pulse' : '') + '"></span><span>' + esc(info.text) + '</span>';
    im.title = info.title;
  }
  const auto = $('logAutoSwitch'); if (auto) auto.checked = S.logAuto !== false;
  const btn = $('btnLogRefresh'); if (btn) btn.classList.toggle('is-spinning', !!S.logLoading);
  const pathEl = $('logPath'); if (pathEl) pathEl.textContent = S.logPath || '';
  const cp = $('btnCopyLogPath');
  if (cp) {
    cp.disabled = !S.logPathReal;
    cp.title = S.logPathReal ? '复制日志路径' : '日志路径未知';
    cp.dataset.tip = cp.title;
  }
  const err = $('logError'); if (err) {
    if (S.logError) {
      err.hidden = false;
      err.innerHTML = icon('alert-triangle', 24) + '<div class="nr-empty__title">日志加载失败</div><div class="nr-empty__desc">' + esc(S.logError.msg) + '</div><button class="nr-btn nr-btn--secondary nr-btn--sm" data-action="log-refresh">重试</button>';
    } else err.hidden = true;
  }
  const load = $('logLoading'); if (load) load.hidden = !S.logLoading;
  const lt = $('logText'); if (lt) lt.hidden = !!S.logError || !!S.logLoading;
  updateLogScrollUi();
}
function classifyLogLine(line) {
  const s = String(line || '');
  if (!s.trim()) return ' nr-log__line--empty';
  if (/错误|失败|异常|Traceback|Exception|\bERROR\b|\[错误\]/.test(s)) return ' nr-log__line--err';
  if (/警告|\bWARN(ING)?\b|\[警告\]/.test(s)) return ' nr-log__line--warn';
  return '';
}
function setLogContent(rawText, emptyText) {
  const el = $('logText'); if (!el) return;
  const text = rawText || '';
  const lines = text ? text.split('\n') : [emptyText || '（暂无日志）'];
  const key = text ? ('t:' + text) : ('e:' + (emptyText || ''));
  if (S.logRenderedText === key) return;
  const oldScroll = el.scrollTop;
  const atTop = oldScroll <= 4;
  const html = lines.map(function (line) {
    const cls = (text ? classifyLogLine(line) : ' nr-log__line--empty');
    return '<span class="nr-log__line' + cls + '">' + esc(line || ' ') + '</span>';
  }).join('');
  S.logRenderedText = key;
  el.innerHTML = html;
  el.scrollTop = atTop ? 0 : oldScroll;
  S.logAtTop = el.scrollTop <= 4;
}
function setLogPlaceholder(emptyText) {
  const el = $('logText'); if (!el) return;
  const key = 'e:' + emptyText;
  if (S.logRenderedText === key) return;
  S.logRenderedText = key;
  el.innerHTML = '<span class="nr-log__line nr-log__line--empty">' + esc(emptyText) + '</span>';
  el.scrollTop = 0;
}
async function loadLog(silent) {
  S.logPullAt = Date.now();
  S.logError = '';
  const token = ++S.logReqToken;
  if (!silent) {
    S.logLoading = true;
    S.logPath = '读取中…';
    S.logPathReal = '';
    loadLogSwitches();
  }
  renderLogShellState();
  try {
    const r = await api('/api/logs?lines=300');
    if (token !== S.logReqToken) return;
    const txt = r.text ? r.text.split('\n').map(zhAppLogLine).join('\n') : '';
    S.logLoading = false; S.logError = '';
    S.logPathReal = r.path || '';
    S.logPath = r.path || '日志路径未知';
    S.logTextRaw = txt;
    if (txt) setLogContent(txt, ''); else setLogPlaceholder('（暂无日志）');
    renderLogShellState();
  } catch (e) {
    if (token !== S.logReqToken) return;
    S.logLoading = false;
    if (silent) { renderLogShellState(); return; }
    S.logError = { msg: e.message };
    renderLogShellState();
  }
}
function viewingLogs() {
  const panel = $('panelLogs'), el = $('logText');
  if (S.tab !== 'logs') return false;
  if (!panel || panel.hidden || panel.style.display === 'none' || !panel.clientHeight) return false;
  if (document.visibilityState !== 'visible') return false;
  if (S.logAuto === false) return false;
  return !el || el.scrollTop <= 4;
}
function setLogAuto(checked) {
  S.logAuto = !!checked;
  renderLogShellState();
  if (S.logAuto && viewingLogs()) loadLog(true);
}

/* ---------------- 检查器 ---------------- */
function synthStateTextOf(c) {
  if (!c) return '—';
  if (!c.script) return '未切段';
  if (c.synth_state === 'lines') return '逐条已合成（待拼接/封装）';
  if (c.synth_state === 'partial') return '逐条 ' + (c.synth_lines_ready || 0) + '/' + (c.synth_lines_total || c.lines || 0);
  if (c.synth) return '已合成';
  return '未合成';
}
function renderInspector() {
  const el = $('inspector'); if (!el) return;
  if (!S.ui.inspectorOpen || S.tab !== 'read' || !S.book) return;
  const idx = S.readIdx;
  const ch = idx != null ? chapterByIndex(idx) : null;
  const rc = S.readChapter;
  const lines = (rc && rc.script && rc.script.lines) || [];
  const total = lines.length;
  const playingHere = P.playing && P.chapter === idx;
  const rowCur = [];
  if (idx != null) rowCur.push('第 ' + idx + ' 章');
  rowCur.push(ch ? ch.title : '—');
  let curLine = '未播放';
  let emoHtml = '—';
  if (P.playing) {
    let qTxt = '';
    if (P.queue && P.queue.length) {
      const qi = P.queue.findIndex(function (x) { return x.ch === P.chapter && x.line === P.line; });
      if (qi >= 0) qTxt = '（队列 ' + (qi + 1) + '/' + P.queue.length + '）';
    }
    curLine = '第 ' + (P.line + 1) + '/' + (chapterByIndex(P.chapter) ? (chapterByIndex(P.chapter).lines || 0) : 0) + ' 条' + qTxt;
    if (P.chapter === idx && lines[P.line]) emoHtml = emoBadge(lines[P.line].emotion || '平静');
  } else if (S.book.progress && S.book.progress.chapter != null) {
    curLine = '上次 ' + S.book.progress.chapter + ' 章 · 第 ' + (Number(S.book.progress.line || 0) + 1) + ' 条';
    if (S.book.progress.chapter === idx && lines[Number(S.book.progress.line || 0)]) emoHtml = emoBadge(lines[Number(S.book.progress.line || 0)].emotion || '平静');
  }
  const cacheHasCur = P.playing && P.cache.has(lineKey(P.chapter, P.line));
  const progTxt = (S.book.progress && S.book.progress.chapter != null) ? ('第 ' + S.book.progress.chapter + ' 章 · 第 ' + (Number(S.book.progress.line || 0) + 1) + ' 条') : '无';
  const statTxt = (P.playing ? (P.paused ? '已暂停' : '朗读中') : '空闲') + (P.queue && P.queue.length ? (function () {
    const qi = P.queue.findIndex(function (x) { return x.ch === P.chapter && x.line === P.line; });
    return qi >= 0 ? ' · 队列 ' + (qi + 1) + '/' + P.queue.length : ' · 队列 ' + P.queue.length + ' 条';
  })() : '');
  const rows = [
    ['当前章', rowCur.join(' · '), ch ? ch.title : ''],
    ['当前条', curLine, ''],
    ['情绪', emoHtml, ''],
    ['合成状态', ch ? synthStateTextOf(ch) : '—', ''],
    ['预生成窗口', '后 ' + P.ahead + ' 条', ''],
    ['内存缓存', P.cache.size + '/' + HOT_KEEP + ' 条' + (cacheHasCur ? ' · 当前条已缓存' : (P.playing ? ' · 当前条未缓存' : '')), ''],
    ['落盘预热', P.warm.size + ' 条', ''],
    ['当前键', (S.bid || '') + ':' + (P.playing ? P.chapter : (idx != null ? idx : '-')) + ':' + (P.playing ? P.line : '-'), ''],
    ['断点', progTxt, ''],
    ['状态', statTxt, '']
  ];
  const html = rows.map(function (r) {
    return '<div class="nr-kv__row"><span class="nr-kv__k">' + esc(r[0]) + '</span><span class="nr-kv__v" title="' + esc(String(r[2] || r[1]).replace(/<[^>]+>/g, '')) + '">' + r[1] + '</span></div>';
  }).join('');
  const sig = html + '|' + P.ahead;
  if (el._sig === sig) return;
  el._sig = sig;
  el.innerHTML = '<div class="nr-panel__head"><span class="nr-panel__title">' + icon('panel-right', 13) + '检查器</span><span class="nr-spacer"></span><button class="nr-iconbtn nr-iconbtn--sm" data-action="toggle-inspector" aria-label="隐藏检查器" data-tip="隐藏检查器">' + icon('x', 12) + '</button></div>' +
    '<div class="nr-panel__body"><div class="nr-kv">' + html + '</div></div>' +
    '<div class="nr-inspector__note">只读；数据来自当前会话与最新一次轮询</div>';
  applyPct(el);
}
function applyInspectorUI() {
  const insp = $('inspector'), panel = $('panelRead'), btn = $('btnInspectorToggle');
  const open = !!S.ui.inspectorOpen && window.innerWidth >= 1200;
  if (insp) insp.hidden = !S.ui.inspectorOpen || S.tab !== 'read';
  if (panel) panel.classList.toggle('is-inspector-open', !!S.ui.inspectorOpen);
  if (btn) {
    btn.setAttribute('aria-pressed', S.ui.inspectorOpen ? 'true' : 'false');
    btn.setAttribute('aria-label', S.ui.inspectorOpen ? '隐藏检查器' : '显示检查器');
    btn.dataset.tip = S.ui.inspectorOpen ? '隐藏检查器' : '显示检查器';
  }
  if (S.ui.inspectorOpen && S.tab === 'read') renderInspector();
}
function toggleInspector() {
  if (window.innerWidth < 1200) return;
  S.ui.inspectorOpen = !S.ui.inspectorOpen;
  applyInspectorUI();
}

/* ---------------- 页签 / 抽屉 / 侧栏 / 主题 ---------------- */
function sanitizeTab(t) { return TABS.indexOf(t) >= 0 ? t : 'read'; }
function setTabButtons() {
  document.querySelectorAll('#tabStrip .nr-tab').forEach(function (b) {
    const on = b.dataset.tab === S.tab;
    b.setAttribute('aria-selected', on ? 'true' : 'false');
    b.tabIndex = on ? 0 : -1;
  });
}
function refreshVisiblePanel() {
  if (!S.book) return;
  if (S.tab === 'read') renderBook();
  else if (S.tab === 'chapters') { renderChaptersPanel(); }
  else if (S.tab === 'batch') { renderBatchParams(); renderJob(S.ov && S.ov.job); }
  else if (S.tab === 'chatseed') { if (!S.cseed.open) openChatseedPage(); else updateChatseedDynamic(); }
  else if (S.tab === 'logs') { loadLog(false); }
}
function switchTab(tab, opts) {
  const prevTab = S.tab;
  tab = sanitizeTab(tab);
  S.tab = tab;
  saveLS(LS_KEYS.tab, tab);
  setTabButtons();
  const panels = { read: $('panelRead'), chapters: $('panelChapters'), batch: $('panelBatch'), chatseed: $('panelChatseed'), logs: $('panelLogs') };
  Object.keys(panels).forEach(function (k) { if (panels[k]) panels[k].hidden = k !== tab; });
  if (prevTab === 'chatseed' && tab !== 'chatseed') pauseCseedAudio();
  applyInspectorUI();
  if (S.book) {
    if (tab === 'read') { renderBook(); }
    else if (tab === 'chapters') { renderChaptersPanel(); renderChapters(); }
    else if (tab === 'batch') { renderBatchParams(); renderJob(S.ov && S.ov.job); }
    else if (tab === 'chatseed') { openChatseedPage(); }
    else if (tab === 'logs') { loadLog(false); }
  }
  updateJobBar(S.ov && S.ov.job);
  if (opts && opts.focusSel) { const f = document.querySelector(opts.focusSel); if (f) try { f.focus(); } catch (e) {} }
}
function applySidebarState() {
  const collapsed = !!S.ui.sidebarCollapsed;
  document.body.classList.toggle('is-sidebar-collapsed', collapsed);
  const b = $('btnSidebar'); if (b) { b.setAttribute('aria-pressed', collapsed ? 'true' : 'false'); b.dataset.tip = collapsed ? '展开资源管理器（Ctrl+B）' : '收起资源管理器（Ctrl+B）'; }
}
function toggleSidebar() {
  if (window.innerWidth <= 1100) {
    S.ui.explorerDrawer = !S.ui.explorerDrawer;
    const ex = $('explorer'), ov = $('drawerOverlay');
    if (ex) ex.classList.toggle('is-open', S.ui.explorerDrawer);
    if (ov) ov.classList.toggle('is-open', S.ui.explorerDrawer || !!S.ui.chapterDrawer);
    if (S.ui.explorerDrawer) {
      const b = $('btnSidebar'); if (b) b.setAttribute('aria-expanded', 'true');
      if (S.ui.explorerTab === 'synth' && !S.synth.loaded) refreshSynthLibrary(false);
      const first = ex ? ex.querySelector('input,button,select') : null; if (first) try { first.focus(); } catch (e) {}
    } else { const b = $('btnSidebar'); if (b) { b.setAttribute('aria-expanded', 'false'); try { b.focus(); } catch (e) {} } }
    return;
  }
  S.ui.sidebarCollapsed = !S.ui.sidebarCollapsed;
  saveLS(LS_KEYS.sidebar, S.ui.sidebarCollapsed ? '1' : '0');
  applySidebarState();
}
function closeExplorerDrawer() {
  if (!S.ui.explorerDrawer) return;
  S.ui.explorerDrawer = false;
  const ex = $('explorer'), ov = $('drawerOverlay');
  if (ex) ex.classList.remove('is-open');
  if (ov) ov.classList.toggle('is-open', !!S.ui.chapterDrawer);
  const b = $('btnSidebar'); if (b) { b.setAttribute('aria-expanded', 'false'); try { b.focus(); } catch (e) {} }
}
function toggleChapterDrawer() {
  S.ui.chapterDrawer = !S.ui.chapterDrawer;
  const cs = $('chapterSide'), ov = $('drawerOverlay');
  if (cs) cs.classList.toggle('is-open', S.ui.chapterDrawer);
  if (ov) ov.classList.toggle('is-open', S.ui.chapterDrawer || !!S.ui.explorerDrawer);
  if (!S.ui.chapterDrawer) { const btn = $('readerHead') && $('readerHead').querySelector('[data-action="toggle-chapter-drawer"]'); if (btn) try { btn.focus(); } catch (e) {} }
}
function closeChapterDrawer() {
  if (!S.ui.chapterDrawer) return;
  S.ui.chapterDrawer = false;
  const cs = $('chapterSide'), ov = $('drawerOverlay');
  if (cs) cs.classList.remove('is-open');
  if (ov) ov.classList.toggle('is-open', !!S.ui.explorerDrawer);
}
function closeDrawers() {
  closeExplorerDrawer(); closeChapterDrawer();
}
function toggleTheme() {
  S.ui.readerTheme = S.ui.readerTheme === 'paper' ? 'dark' : 'paper';
  saveLS(LS_KEYS.theme, S.ui.readerTheme);
  applyReaderTheme();
  if (S.readIdx != null && S.readChapter) renderReaderHead(S.readIdx, chapterByIndex(S.readIdx), S.readChapter);
  // 纸面模式切换后重建当前章 head 按钮图标
  if (S.readIdx != null && !S.readChapter) renderReaderHead(S.readIdx, chapterByIndex(S.readIdx), null);
}

/* ---------------- 书籍总渲染 ---------------- */
function renderBook() {
  if (!S.book) return;
  renderBookHeader();
  syncScopeUI();
  renderChapters();
  renderChaptersPanel();
  if (S.tab === 'read') ensureReader();
  else if (S.readIdx != null) renderReaderHead(S.readIdx, chapterByIndex(S.readIdx), S.readChapter);
  if (S.tab === 'batch') renderBatchParams();
  applyInspectorUI();
  updateJobBar(S.ov && S.ov.job);
}
async function refreshBook(silent) {
  if (!S.bid || S.detailBusy) return;
  S.detailBusy = true;
  const bid = S.bid;
  try {
    const d = await api('/api/book/' + encodeURIComponent(bid));
    if (S.bid !== bid) return;
    const localPr = P.playing && S.book ? S.book.progress : null;
    S.book = d;
    if (localPr) S.book.progress = localPr;
    // 刷新轻量状态：记住新的可朗读清单/断点章，已加载页和分类进度按需重取（保留现有树结构避免闪烁）
    rememberChapters(d.playable);
    if (d.progress_chapter) rememberChapters([d.progress_chapter]);
    const root = S.lazy.nodeMap.get('');
    const rootKids = d.flat ? [] : (((d.tree_root && d.tree_root.children) || []).slice());
    if (root) {
      root.count = Number(d.chapter_count || root.count || 0);
      root.is_leaf = !!d.flat;
      root.children = root.is_leaf ? [] : rootKids.map(function (c) { return Object.assign({}, S.lazy.nodeMap.get(c.path) || {}, c); });
      S.lazy.nodeMap.set('', root);
    }
    rootKids.forEach(function (c) { S.lazy.nodeMap.set(c.path, Object.assign({}, S.lazy.nodeMap.get(c.path) || {}, c)); });
    S.lazy.nodeMap.forEach(function (n, p) { if (p && !n.is_leaf && Array.isArray(n.children)) n._stale = true; });
    S.lazy.pageMap.clear();
    S.lazy.inflight.clear();
    S.lazy.stats = null; S.lazy.statsSig = '';
    S.lastDetailPull = Date.now();
    if (S.tab === 'read' || S.tab === 'chapters') renderBook();
    else if (S.tab === 'batch') renderBatchParams();
  } catch (e) {
    if (!silent) toast(e.message, 'error');
  } finally {
    S.detailBusy = false;
  }
}

/* 高频状态刷新（任务运行期间轮询）：只拉最新统计/逐章状态并原地合并，
   不清空目录节点/分页缓存/请求状态，不重建列表 DOM，不出现骨架屏闪烁。 */
function mergeChapterStatus(dst, src) {
  if (!dst || !src) return dst;
  ['script', 'lines', 'fallback_blocks', 'synth', 'synth_state', 'synth_lines_ready', 'synth_lines_total', 'duration_s', 'blocks'].forEach(function (k) {
    if (src[k] !== undefined) dst[k] = src[k];
  });
  return dst;
}
function chapterStatusChanged(a, b) {
  if (!a || !b) return true;
  return a.script !== b.script || a.lines !== b.lines || a.synth !== b.synth ||
    a.synth_state !== b.synth_state || a.synth_lines_ready !== b.synth_lines_ready ||
    a.synth_lines_total !== b.synth_lines_total || a.duration_s !== b.duration_s;
}
function patchChapterRowsDom(changed) {
  if (!changed || !changed.size) return;
  const pathStr = S.browse.path.join('/');
  const pg = S.tab === 'chapters' ? S.browse.detPage : S.browse.sidePage;
  const payload = S.lazy.pageMap.get(pathStr + '|' + pg);
  const itemOf = function (idx) {
    if (payload && Array.isArray(payload.items)) {
      for (let i = 0; i < payload.items.length; i++) if (Number(payload.items[i].index) === idx) return payload.items[i];
    }
    return S.lazy.chMap.get(idx);
  };
  if (S.tab === 'read') {
    const lbox = $('chapterList');
    if (lbox) {
      lbox.querySelectorAll('.nr-chap[data-idx]').forEach(function (row) {
        const idx = Number(row.dataset.idx);
        if (!changed.has(idx)) return;
        const c = itemOf(idx);
        if (!c) return;
        const tmp = document.createElement('div');
        tmp.innerHTML = chapItemHtml(c);
        const next = tmp.firstElementChild;
        if (next) row.replaceWith(next);
      });
    }
  }
  if (S.tab === 'chapters') {
    const pbody = $('chaptersPanelBody');
    if (pbody) {
      pbody.querySelectorAll('tr.nr-drow[data-idx]').forEach(function (tr) {
        const idx = Number(tr.dataset.idx);
        if (!changed.has(idx)) return;
        const c = itemOf(idx);
        if (!c) return;
        const tmp = document.createElement('tbody');
        tmp.innerHTML = chapterRowHtml(c);
        const next = tmp.firstElementChild;
        if (next) tr.replaceWith(next);
      });
    }
  }
}
function applyBookState(d) {
  if (!d || !S.book) return;
  const changed = new Set();
  const prev = S.book;
  const localPr = P.playing ? prev.progress : null;
  ['summary', 'voice', 'outputs', 'progress_chapter', 'chapter_count', 'flat', 'indices', 'meta', 'playable'].forEach(function (k) {
    if (d[k] !== undefined) prev[k] = d[k];
  });
  if (d.progress && !localPr) prev.progress = d.progress;
  if (localPr) prev.progress = localPr;
  // 逐章状态合并进 chMap：记录真正变化的章节，后续只替换这些行的 DOM
  (d.playable || []).forEach(function (it) {
    const idx = Number(it.index);
    const old = S.lazy.chMap.get(idx);
    if (chapterStatusChanged(old, it)) changed.add(idx);
    S.lazy.chMap.set(idx, it);
  });
  if (d.progress_chapter) {
    const idx = Number(d.progress_chapter.index);
    if (chapterStatusChanged(S.lazy.chMap.get(idx), d.progress_chapter)) changed.add(idx);
    S.lazy.chMap.set(idx, d.progress_chapter);
  }
  // 根节点与已加载分类节点计数原地更新（不重建 children、不打 _stale）
  const root = S.lazy.nodeMap.get('');
  if (root && !d.flat && d.tree_root) {
    root.count = Number(d.chapter_count || root.count || 0);
    (d.tree_root.children || []).forEach(function (c) {
      const cur = S.lazy.nodeMap.get(c.path);
      const apply = function (n) {
        n.count = c.count; n.script_done = c.script_done; n.synth_done = c.synth_done;
        n.child_count = c.child_count; n.is_leaf = c.is_leaf;
      };
      if (cur) apply(cur); else S.lazy.nodeMap.set(c.path, Object.assign({}, c));
      if (Array.isArray(root.children)) {
        const rc = root.children.find(function (x) { return x.path === c.path; });
        if (rc) apply(rc);
      }
    });
  }
  // 已加载分页条目原地合并最新状态（分页缓存本身保留，不触发重新请求/骨架屏）
  S.lazy.pageMap.forEach(function (payload) {
    if (!payload || !Array.isArray(payload.items)) return;
    payload.items.forEach(function (pc) {
      const src = S.lazy.chMap.get(Number(pc.index));
      if (!src) return;
      if (chapterStatusChanged(pc, src)) changed.add(Number(pc.index));
      mergeChapterStatus(pc, src);
    });
  });
  if (S.tab === 'read') {
    renderBookHeader();
    patchChapterRowsDom(changed);
    if (S.readIdx != null) renderReaderHead(S.readIdx, chapterByIndex(S.readIdx), S.readChapter);
    if (S.ui.inspectorOpen) renderInspector();
  } else if (S.tab === 'chapters') {
    renderBookHeader();
    const node = S.lazy.nodeMap.get(S.browse.path.join('/'));
    if (node && !node.is_leaf) renderChaptersPanel();
    else patchChapterRowsDom(changed);
  } else if (S.tab === 'batch') {
    renderBookHeader();
    renderBatchParams();
  }
}
async function refreshBookState(silent) {
  if (!S.bid || S.detailBusy || S.stateBusy) return;
  S.stateBusy = true;
  const bid = S.bid;
  try {
    const d = await api('/api/book/' + encodeURIComponent(bid));
    if (S.bid !== bid || !S.book) return;
    applyBookState(d);
    S.lastDetailPull = Date.now();
  } catch (e) {
    if (!silent) toast(e.message, 'error');
  } finally {
    S.stateBusy = false;
  }
}

/* ---------------- 轮询与启动 ---------------- */
const PID = 'p' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
let pollRunning = false, pollAgain = false, pollTimer = 0;
function renderTop() {
  const ov = S.ov;
  renderCommandBar(ov);
  renderStatusBar();
  updateTabLogLed(ov && ov.job);
  updateJobBar(ov && ov.job);
  renderJob(ov && ov.job);
  if (S.ui.inspectorOpen && S.tab === 'read') renderInspector();
}
async function pollOnce() {
  if (pollRunning) { pollAgain = true; return; }
  pollRunning = true;
  try {
    const r = await fetch('/api/overview?pid=' + encodeURIComponent(PID) + '&vis=' + (document.visibilityState === 'visible' ? '1' : '0'));
    if (r.ok) {
      const ov = await r.json();
      const prevEngine = S.ov && S.ov.tts_engine;
      const prevTtsModel = S.ov && S.ov.tts_model;
      const ttsChanged = prevEngine !== ov.tts_engine || prevTtsModel !== ov.tts_model;
      S.ov = ov;
      renderTop();
      // 首次加载或切换引擎后，批量制作页的 TTS 引擎下拉与顶部模型栏保持同一状态
      if (ttsChanged && S.book && S.tab === 'batch') renderBatchParams();
      if (ttsChanged && S.cseed.open) updateChatseedDynamic();
      const job = ov.job;
      if (job) {
        const st = job.status;
        if (st === 'running' && S.bid && job.book_id === S.bid && Date.now() - S.lastDetailPull > 3000) {
          refreshBookState(true);
        }
        if (S.prevJobStatus === 'running' && st !== 'running') {
          S.jobBar.key = jobKey(job);
          S.jobBar.showUntil = Date.now() + 8000;
          refreshBook(true);
          refreshSynthLibrary(false);
          refreshBooks(false);
          if (S.tab === 'logs') loadLog(true);
          updateJobBar(job);
          if (st === 'done') toast('任务完成：' + (job.kind_label || ''), 'success');
          if (st === 'error') toast('任务出错：' + (job.error || ''), 'error');
          if (S.tab === 'batch') renderJob(job);
          if (S.tab === 'read' || S.tab === 'chapters') renderBook();
        }
        if (S.prevJobStatus !== st && S.book) updatePlayInfo();
        S.prevJobStatus = st;
      } else {
        if (S.prevJobStatus != null && S.book) { updatePlayInfo(); }
        S.prevJobStatus = null;
      }
      if (viewingLogs() && Date.now() - (S.logPullAt || 0) >= 1500) loadLog(true);
      renderLogShellState();
    }
  } catch (e) { /* 网页服务暂时不可达：下一轮再试 */ }
  finally {
    pollRunning = false;
    if (pollTimer) clearTimeout(pollTimer);
    const delay = pollAgain ? 60 : 1200;
    pollAgain = false;
    pollTimer = setTimeout(function () { pollTimer = 0; pollOnce(); }, delay);
  }
}

/* ---------------- 事件委托 ---------------- */
function findAction(el) { return el && el.closest ? el.closest('[data-action]') : null; }
function closePopovers() {
  let closed = false;
  if (S.svcPop.open) { closeSvcPopover(); closed = true; }
  if (S.bookPop.open) { closeBookPopover(); closed = true; }
  return closed;
}
async function restartBackend() {
  const btn = $('btnRestartBackend');
  if (btn) btn.classList.add('is-spinning');
  try {
    await api('/api/system/restart', { method: 'POST' });
    toast('后端正在重启，页面即将自动刷新', 'success');
    const started = Date.now();
    const timer = setInterval(async function () {
      try {
        const r = await fetch('/api/overview?pid=restart-check&vis=1', { cache: 'no-store' });
        if (r.ok) {
          clearInterval(timer);
          location.reload();
        } else if (Date.now() - started > 30000) {
          clearInterval(timer);
          toast('后端重启后未恢复，请手动刷新页面', 'error');
        }
      } catch (e) { /* 旧进程退出期间接口不可用，继续等待新进程 */ }
    }, 1000);
  } catch (e) {
    if (btn) btn.classList.remove('is-spinning');
    toast('重启后端失败：' + e.message, 'error');
  }
}

async function handleAction(action, el, ev) {
  switch (action) {
    case 'confirm-ok': resolveConfirm(true); break;
    case 'confirm-cancel': resolveConfirm(false); break;
    case 'toggle-sidebar': toggleSidebar(); break;
    case 'toggle-book-pop': if (S.bookPop.open) closeBookPopover(); else openBookPopover(); break;
    case 'bookpop-close': closeBookPopover(); break;
    case 'pop-open-library': closeBookPopover(); showExplorerBooks(); break;
    case 'pop-recent-retry': loadRecentBooks(true); break;
    case 'pop-switch-book': { const id = el.dataset.id; if (id) { closeBookPopover(); await onPopSwitchBook(id); } break; }
    case 'open-svc': openSvcPopover(el.dataset.svc, el); break;
    case 'restart-backend': await restartBackend(); break;
    case 'svc-close': closeSvcPopover(); break;
    case 'svc-action': { const act = el.dataset.act; if (act) await svcAction(S.svcPop.which, act); break; }
    case 'svc-log': { closeSvcPopover(); if (S.book) switchTab('logs'); else { S.logError = ''; loadLog(false); } break; }
    case 'switch-explorer': switchExplorerTab(el.dataset.tab); break;
    case 'global-clear': { const q = $('globalQ'); if (q) q.value = ''; applyLibQuery('', true); break; }
    case 'lib-clear': { const q = $('libQ'); if (q) q.value = ''; applyLibQuery('', true); break; }
    case 'lib-search': { const q = $('libQ'); applyLibQuery(q ? q.value : '', true); break; }
    case 'lib-retry': refreshBooks(true, false); break;
    case 'focus-lib-search': if (window.innerWidth <= 1100 && !S.ui.explorerDrawer) toggleSidebar(); switchExplorerTab('books'); { const q = $('libQ'); if (q) q.focus(); } break;
    case 'lib-page': libPage(parseInt(el.dataset.delta, 10) || 0); break;
    case 'synth-refresh': refreshSynthLibrary(true); break;
    case 'toggle-synth-folder': toggleNovelFolder(el.dataset.id); break;
    case 'toggle-synth-chapters': toggleSynthChapters(el.dataset.id); break;
    case 'open-synth-chapter': await openSynthChapter(el.dataset.id, parseInt(el.dataset.idx, 10)); break;
    case 'continue-listen': await continueListening(el.dataset.id); break;
    case 'open-import': openImportModal(); break;
    case 'open-book': { const id = el.dataset.id; if (id) { await openBook(id); closeDrawers(); } break; }
    case 'copy-text': case 'copy-path': { const t = el.dataset.copy || ''; if (t) doCopy(t, action === 'copy-path' ? '已复制文件路径' : '已复制'); break; }
    case 'switch-tab': switchTab(el.dataset.tab); break;
    case 'goto-batch': switchTab('batch'); break;
    case 'goto-chapters': switchTab('chapters'); break;
    case 'search-clear': clearBookSearch(); break;
    case 'do-search': doBookSearch(); break;
    case 'browse-to': browseTo(el.dataset.path || ''); break;
    case 'enter-cat': enterCat(el.dataset.path || ''); break;
    case 'browse-retry': retryBrowsePage(); break;
    case 'side-page': sidePageMove(parseInt(el.dataset.delta, 10) || 0); break;
    case 'det-page': detPageMove(parseInt(el.dataset.delta, 10) || 0); break;
    case 'search-page': searchPageMove(parseInt(el.dataset.delta, 10) || 0); break;
    case 'read-chapter': { const idx = Number(el.dataset.idx); if (Number.isFinite(idx)) readChapter(idx); break; }
    case 'read-retry': { const idx = Number(el.dataset.idx); if (Number.isFinite(idx)) readChapter(idx); break; }
    case 'step-chapter': stepChapter(parseInt(el.dataset.delta, 10) || 0); break;
    case 'toggle-chapter-drawer': toggleChapterDrawer(); break;
    case 'close-chapter-drawer': closeChapterDrawer(); break;
    case 'toggle-inspector': toggleInspector(); break;
    case 'toggle-theme': toggleTheme(); break;
    case 'mark-chapter': { const idx = Number(el.dataset.idx); if (Number.isFinite(idx)) markChapter(idx); break; }
    case 'open-edit': { const idx = Number(el.dataset.idx); if (Number.isFinite(idx)) openEdit(idx); break; }
    case 'redo-script': { const idx = Number(el.dataset.idx); if (Number.isFinite(idx)) redoScript(idx); break; }
    case 'redo-tts': { const idx = Number(el.dataset.idx); if (Number.isFinite(idx)) redoTts(idx); break; }
    case 'open-chapter-row': {
      if (ev.target.closest('button,input,a,select,textarea')) break;
      const idx = Number(el.dataset.idx); if (Number.isFinite(idx)) { await readChapter(idx); switchTab('read'); }
      break;
    }
    case 'scope-all': toggleAll(true); break;
    case 'scope-none': toggleAll(false); break;
    case 'open-scope-modal': openScopeModal(); break;
    case 'close-scope-modal': closeScopeModal(); break;
    case 'scope-goto-chapters': closeScopeModal(); switchTab('chapters'); break;
    case 'scope-modal-all': toggleAll(true); break;
    case 'scope-modal-none': toggleAll(false); break;
    case 'scope-open-book': {
      const b = el.dataset.bid; closeScopeModal();
      if (b) { const ok = await openBook(b); if (ok) switchTab('batch'); }
      break;
    }
    case 'scope-other-empty': {
      const b = el.dataset.bid;
      if (b) {
        try { localStorage.setItem('nr_lite_sel_' + b, '[]'); } catch (e) {}
        if (b === S.bid) { ensureSelForCurrentBook(); S.sel = new Set(); S.selVer += 1; saveSel(); syncScopeUI(); }
        renderScopeModal();
        if (S.tab === 'batch') renderBatchParams();
      }
      break;
    }
    case 'scope-other-all': {
      const b = el.dataset.bid;
      if (b) {
        try { localStorage.removeItem('nr_lite_sel_' + b); } catch (e) {}
        if (b === S.bid) { ensureSelForCurrentBook(); S.sel = null; S.selVer += 1; saveSel(); syncScopeUI(); }
        renderScopeModal();
        if (S.tab === 'batch') renderBatchParams();
      }
      break;
    }
    case 'play-picked': playPicked(); break;
    case 'clear-pick': clearPick(); break;
    case 'play-from': { const idx = Number(el.dataset.idx), li = Number(el.dataset.li); if (Number.isFinite(idx) && Number.isFinite(li)) playFrom(idx, li); break; }
    case 'toggle-play': togglePlay(); break;
    case 'stop-play': stopPlay(false); break;
    case 'locate': locateCurrent(); break;
    case 'prefetch-dec': adjustPrefetch(-1); break;
    case 'prefetch-inc': adjustPrefetch(1); break;
    case 'rate-dec': adjustPlaybackRate(-PLAY_RATE_STEP, true); break;
    case 'rate-inc': adjustPlaybackRate(PLAY_RATE_STEP, true); break;
    case 'batch-action': await batchAction(el.dataset.kind); break;
    case 'job-pause': await jobAction('pause'); break;
    case 'job-resume': await jobAction('resume'); break;
    case 'job-stop': await jobAction('stop'); break;
    case 'view-job-logs': if (S.tab === 'logs') loadLog(false); else switchTab('logs'); break;
    case 'log-refresh': loadLog(false); break;
    case 'log-latest': { const lt = $('logText'); if (lt) lt.scrollTop = 0; S.logAtTop = true; updateLogScrollUi(); renderLogShellState(); loadLog(true); break; }
    case 'log-copy-path': if (S.logPathReal) doCopy(S.logPathReal, '已复制日志路径'); break;
    case 'close-edit': requestCloseEdit(); break;
    case 'save-edit': saveEdit(); break;
    case 'edit-add': editAddLine(); break;
    case 'edit-del': editDelLine(Number(el.dataset.i)); break;
    case 'open-seed': openSeedModal(); break;
    case 'close-seed': closeSeedModal(); break;
    case 'seed-retry': refreshSeedInfo(); break;
    case 'seed-tune': seedTuneStep(parseInt(el.dataset.delta, 10) || 0); break;
    case 'seed-audition': await runSeedAudition(); break;
    case 'seed-use': { const s = Number(el.dataset.seed); if (Number.isFinite(s)) await useSeedFromResult(s); break; }
    case 'seed-direct': await setSeedDirect(); break;
    case 'seed-reset': await resetBookSeed(); break;
    case 'open-qseed': if (gptSeedAvailable()) await openGseedModal(); else if (chatSeedAvailable()) await openChatseedModal(); else await openQseedModal(); break;
    case 'close-qseed': closeQseedModal(); break;
    case 'close-gseed': closeGseedModal(); break;
    case 'gseed-save': await saveGseedConfig(); break;
    case 'gseed-start': await startGseedBatch(); break;
    case 'gseed-stop': await stopGseedBatch(); break;
    case 'gseed-count': { const g = S.gseed, lo = (g.defaults && g.defaults.seed_min) || 10, hi = (g.defaults && g.defaults.seed_max) || 20; let c = parseInt(g.count, 10); if (!(c >= lo)) c = lo; c = clampNum(c + (parseInt(el.dataset.delta, 10) || 0), lo, hi); g.count = String(c); updateGseedDynamic(); break; }
    case 'gseed-use': { const s = Number(el.dataset.seed); if (Number.isFinite(s)) await useSeedFromResult(s); break; }
    case 'gseed-ref-refresh': await refreshGseedSamples(true); break;
    case 'close-cseed': closeCseedModal(); break;
    case 'cseed-start': await startCseedBatch(); break;
    case 'cseed-stop': await stopCseedBatch(); break;
    case 'cseed-count': { const c = S.cseed, lo = (c.defaults && c.defaults.seed_min) || 10, hi = (c.defaults && c.defaults.seed_max) || 20; let n = parseInt(c.count, 10); if (!(n >= lo)) n = lo; n = clampNum(n + (parseInt(el.dataset.delta, 10) || 0), lo, hi); c.count = String(n); updateChatseedDynamic(); break; }
    case 'cseed-use': { const s = Number(el.dataset.seed); if (Number.isFinite(s)) await useCseedFromResult(s); break; }
    case 'cseed-load-test': await loadCseedTestText(true); break;
    case 'cseed-view': { const v = el.dataset.view === 'voice' ? 'voice' : 'seed'; if (S.cseed.view !== v) { S.cseed.view = v; updateChatseedView(); if (v === 'voice' && S.cseed.open && !(S.cv.samples || []).length) loadChatvoiceState(); if (v === 'voice') updateChatvoiceDynamic(); else updateChatseedDynamic(); } break; }
    case 'cl-reset': await clResetForm(el.dataset.prefix === 'cv' ? 'cv' : 'cs'); break;
    case 'cl-save-formal': await clSaveFormal(el.dataset.prefix === 'cv' ? 'cv' : 'cs'); break;
    case 'cv-start': await startCvBatch(); break;
    case 'cv-stop': await stopCvBatch(); break;
    case 'cv-retest': selectCvRetestTarget(btn.dataset.voice); break;
    case 'cv-retest-start': await startCvRetest(); break;
    case 'cv-retest-stop': await stopCvRetest(); break;
    case 'cv-save-voice': { const v = parseInt(el.dataset.voice, 10); if (Number.isFinite(v)) await useCvVoice(v); break; }
    case 'qseed-upload': { const f = $('qseedSampleFile'); if (f) f.click(); break; }
    case 'qseed-load-test': await loadQseedTestText(true); break;
    case 'qseed-count': { const q = S.qseed, lo = q.defaults.seed_min || 10, hi = q.defaults.seed_max || 20; let c = parseInt(q.count, 10); if (!(c >= lo)) c = lo; c = clampNum(c + (parseInt(el.dataset.delta, 10) || 0), lo, hi); q.count = String(c); updateQseedDynamic(); break; }
    case 'qseed-start': await startQseedBatch(); break;
    case 'qseed-stop': await stopQseedBatch(); break;
    case 'qscreen-start': await startQseedScreen(); break;
    case 'qscreen-stop': await stopQseedScreen(); break;
    case 'qs-deep-analyze': await analyzeQseedSample(); break;
    case 'qs-deep-confirm': await confirmQseedSample(); break;
    case 'qseed-use': { const s = Number(el.dataset.seed); if (Number.isFinite(s)) await useSeedFromResult(s); break; }
    case 'import-tab': { const t = el.dataset.tab; if (S.imp.open && !S.imp.uploading && !S.imp.loading && (t === 'upload' || t === 'path')) { S.imp.tab = t; S.imp.error = ''; renderImportModal(); } break; }
    case 'import-pick': { const f = $('impFile'); if (f) f.click(); break; }
    case 'import-clear-file': { S.imp.file = null; S.imp.error = ''; const f = $('impFile'); if (f) f.value = ''; renderImportModal(); break; }
    case 'import-go': if (S.imp.tab === 'upload') await uploadImport(); else await openImportPath(); break;
    case 'import-cancel': { if (S.imp.ctl) { S.imp.aborted = true; try { S.imp.ctl.abort(); } catch (e) {} } break; }
    case 'close-import': requestCloseImport(); break;
    case 'close-modal': break;
    default: break;
  }
}
function locateCurrent() {
  if (!P.playing || S.tab !== 'read' || S.readIdx !== P.chapter) return;
  const el = document.getElementById('rl-' + P.chapter + '-' + P.line);
  if (el) { el.scrollIntoView({ block: 'center', behavior: 'smooth' }); el.classList.add('is-ping'); setTimeout(function () { el.classList.remove('is-ping'); }, 900); }
}
function handleChange(ev) {
  const t = ev.target;
  if (!t) return;
  if (t.id === 'playRate') { commitPlaybackRateInput(t, true); return; }
  if (t.id === 'logAutoSwitch') { setLogAuto(t.checked); return; }
  if (t.dataset && t.dataset.change === 'log-switch') { setLogSwitch(t.dataset.cat, t.checked); return; }
  if (t.id === 'libCat') { S.lib.cat = t.value; S.lib.offset = 0; refreshBooks(false, false); return; }
  if (t.id === 'libSort') { S.lib.sort = t.value; S.lib.offset = 0; refreshBooks(false, false); return; }
  if (!t.dataset) return;
  const kind = t.dataset.change;
  if (kind === 'toggle-one') { const idx = Number(t.dataset.idx); if (Number.isFinite(idx)) toggleOne(idx, t.checked, ev.shiftKey); }
  else if (kind === 'scope-row-toggle') { const idx = Number(t.dataset.idx); if (Number.isFinite(idx)) toggleOne(idx, t.checked, false); }
  else if (t.id === 'svcLlmModelSel') { changeLlmModel(t.value); return; }
  else if (t.id === 'ttsEngineSel') { changeTtsEngine(t.value); return; }
  else if (t.id === 'ttsVoiceSel') { changeBookVoice(t.value); return; }
  else if (kind === 'line-check') { if (t.dataset.key) lineCheck(t.dataset.key, t.checked, ev.shiftKey); }
  else if (kind === 'chk-page-all') { togglePageAll(t.checked); }
  else if (kind === 'fmt') {
    const arr = [];
    const m4 = $('fmtM4b'), mp = $('fmtMp3');
    if (m4 && m4.checked) arr.push('m4b');
    if (mp && mp.checked) arr.push('mp3');
    S.batch.formats = arr;
    updateBatchValidation();
  } else if (kind === 'force') {
    const which = t.dataset.force;
    if (which === 'script') S.batch.forceScript = !!t.checked;
    else if (which === 'tts') S.batch.forceTts = !!t.checked;
    const row = t.closest('.nr-switchrow'); if (row) row.classList.toggle('is-on', !!t.checked);
  } else if (kind === 'prefetch-input') { setPrefetchAhead(t.value); }
  else if (kind === 'log-auto') { setLogAuto(t.checked); }
  else if (kind === 'import-file') { const f = (t.files && t.files[0]) || null; setImportFile(f); }
  else if (kind === 'qseed-sample') { onQseedSampleChange(t.value); }
  else if (kind === 'qscreen-cfg') {
    const q = S.qseed, f = t.dataset.field;
    if (f && q.screenCfg) {
      q._screenCfgTouched = true;
      let v = parseInt(t.value, 10);
      if (!Number.isFinite(v)) v = q.screenDefaults[f] || 1;
      if (f === 'per_batch') v = clampNum(v, 10, 20);
      else if (f === 'batch_count') v = clampNum(v, 1, 10);
      else if (f === 'final_keep') v = clampNum(v, 1, 20);
      q.screenCfg[f] = String(v);
      t.value = String(v);
      updateQseedDynamic();
    }
  }
  else if (kind === 'qseed-sample-file') { const f = (t.files && t.files[0]) || null; if (f) uploadQseedSample(f); t.value = ''; }
  else if (kind === 'gseed-ref') { saveGseedRef(t.value); }
  else if (kind === 'gseed-param') {
    const g = S.gseed, f = t.dataset.field;
    if (f && g.params) { g.params[f] = t.value; g.error = ''; updateGseedDynamic(); }
  }
  else if (kind === 'gseed-count') {
    const g = S.gseed, lo = (g.defaults && g.defaults.seed_min) || 10, hi = (g.defaults && g.defaults.seed_max) || 20;
    let v = parseInt(t.value, 10);
    if (!Number.isFinite(v)) v = (g.defaults && g.defaults.seed_default) || 12;
    v = clampNum(v, lo, hi);
    g.count = String(v); t.value = String(v); updateGseedDynamic();
  }
  else if (kind === 'cseed-voice') {
    const c = S.cseed, v = t.value;
    const hit = (c.voices || []).find(function (x) { return x.id === v; });
    if (hit) { c.voice = v; c.voiceLabel = hit.label || ''; c.error = ''; }
    updateChatseedDynamic();
  }
  else if (kind === 'cseed-count') {
    const c = S.cseed, lo = (c.defaults && c.defaults.seed_min) || 10, hi = (c.defaults && c.defaults.seed_max) || 20;
    let v = parseInt(t.value, 10);
    if (!Number.isFinite(v)) v = (c.defaults && c.defaults.seed_default) || 12;
    v = clampNum(v, lo, hi);
    c.count = String(v); t.value = String(v); updateChatseedDynamic();
  }
  else if (kind === 'cv-sample') { onCvSampleChange(t.value); }
  else if (kind === 'cv-count') { const c = S.cv; c.count = t.value; updateChatvoiceDynamic(); }
  else if (kind === 'cv-start-voice') { const c = S.cv; c.startVoice = t.value; updateChatvoiceDynamic(); }
  else if (kind === 'cv-text-seed') { const c = S.cv; c.textSeed = t.value; updateChatvoiceDynamic(); }
  else if (kind === 'cv-retest-voice') { const c = S.cv; c.retestVoice = t.value; c.retestError = ''; updateChatvoiceDynamic(); }
  else if (kind === 'cv-retest-seeds') { const c = S.cv; c.retestSeeds = t.value; c.retestError = ''; updateChatvoiceDynamic(); }
  else if (kind === 'cv-retest-count') { const c = S.cv; c.retestCount = t.value; c.retestError = ''; updateChatvoiceDynamic(); }
  else if (kind === 'clparam') { clOnParamInput(t, true); }
}
function cseedOnInput(t) {
  const c = S.cseed;
  if (t.id === 'cseedTestText') {
    c.testText = t.value; c.error = '';
    updateChatseedDynamic();
    return;
  }
  if (t.id === 'cseedSeeds') { c.seedsText = t.value; return; }
  if (t.id === 'cseedCount') { c.count = t.value; return; }
}
function gseedOnInput(t) {
  const g = S.gseed;
  if (t.id === 'gseedTestText') {
    let v = t.value; const mx = (g.defaults && g.defaults.test_max_chars) || 200;
    if (v.length > mx) { v = v.slice(0, mx); t.value = v; }
    g.testText = v; g.error = '';
    updateGseedDynamic();
    return;
  }
  if (t.id === 'gseedSeeds') { g.seedsText = t.value; return; }
  if (t.id === 'gseedCount') { g.count = t.value; return; }
  if (t.dataset && t.dataset.change === 'gseed-param') {
    const f = t.dataset.field;
    if (f && g.params) { g.params[f] = t.value; g.error = ''; }
  }
}
function handleInput(ev) {
  const t = ev.target;
  if (!t) return;
  if (t.id === 'scopeFilter') {
    if (S.scopeModal && S.scopeModal.open) { S.scopeModal.q = t.value; updateScopeModalList(); }
    return;
  }
  if (t.dataset && t.dataset.change === 'clparam' && t.type !== 'checkbox' && t.tagName !== 'SELECT') { clOnParamInput(t, false); return; }
  if (t.id && (t.id === 'cvSampleText' || t.id === 'cvCount' || t.id === 'cvStartVoice' || t.id === 'cvTextSeed' || t.id === 'cvRetestVoice' || t.id === 'cvRetestSeeds' || t.id === 'cvRetestCount')) { cvOnInput(t); return; }
  if (t.id && t.id.indexOf('gseed') === 0) { gseedOnInput(t); return; }
  if (t.id && t.id.indexOf('cseed') === 0) { cseedOnInput(t); return; }
  if (t.id === 'playRate') { handlePlaybackRateInput(t); return; }
  if (t.id === 'globalQ' || t.id === 'libQ') {
    toggleClearBtn(t, $(t.id === 'globalQ' ? 'globalQClear' : 'libQClear'));
    const q = t.value;
    clearTimeout(handleInput._libTimer);
    handleInput._libTimer = setTimeout(function () {
      if (t.id === 'globalQ' && t.value !== S.lib.q) { /* 两框同步由 applyLibQuery 完成 */ }
      applyLibQuery(q, true);
    }, 260);
    return;
  }
  if (t.id === 'bkSearch') { const c = $('bkSearchClear'); if (c) c.hidden = !t.value; return; }
  if (t.dataset.editField === 'text' || t.dataset.editField === 'emotion') {
    if (!S.edit) return;
    const i = Number(t.dataset.i), field = t.dataset.editField;
    const line = S.edit.lines[i]; if (!line) return;
    if (field === 'text') {
      line.text = t.value;
      autoGrowTextarea(t);
    } else {
      line.emotion = t.value;
      const bar = $('editModal').querySelector('[data-emo-bar="' + i + '"]');
      if (bar) { bar.className = 'nr-edit-emo__bar nr-dot--' + emoClass(t.value); }
      t.title = t.value || '平静';
    }
    S.edit.error = '';
    showEditError();
    updateEditFoot();
    return;
  }
  if (t.id === 'seedText') {
    let v = t.value;
    if (v.length > 160) { v = v.slice(0, 160); t.value = v; }
    S.seed.text = v;
    S.seed.auditionError = '';
    updateSeedModalDynamic();
    return;
  }
  if (t.id === 'seedManual') { S.seed.manual = t.value; S.seed.manualDirty = true; S.seed.auditionError = ''; const e = $('seedAuditionErr'); if (e) e.hidden = true; return; }
  if (t.id === 'seedDirectInput') { S.seed.direct = t.value; t.removeAttribute('aria-invalid'); if (S.seed.directError) { S.seed.directError = ''; updateSeedModalDynamic(); } return; }
  if (t.id === 'impPath') { S.imp.path = t.value; if (S.imp.error) { S.imp.error = ''; renderImportModal(); const inp = $('impPath'); if (inp) { inp.focus(); try { inp.setSelectionRange(inp.value.length, inp.value.length); } catch (e) {} } } else updateImportButtons(); return; }
  if (t.id === 'qseedRefText') {
    let v = t.value; const mx = S.qseed.defaults.ref_text_max_chars || 400;
    if (v.length > mx) { v = v.slice(0, mx); t.value = v; }
    S.qseed.refText = v; S.qseed.error = '';
    updateQseedDynamic();
    return;
  }
  if (t.id === 'qseedTestText') {
    let v = t.value; const mx = S.qseed.defaults.test_max_chars || 200;
    if (v.length > mx) { v = v.slice(0, mx); t.value = v; }
    S.qseed.testText = v;
    S.qseed.testMeta = { source: 'manual', chars: (v.match(/[\u4e00-\u9fffA-Za-z0-9]/g) || []).length };
    S.qseed.error = '';
    updateQseedDynamic();
    return;
  }
  if (t.id === 'qseedCount') { S.qseed.count = t.value; updateQseedDynamic(); return; }
}
function handleBlur(ev) {
  const t = ev.target;
  if (t && t.id === 'playRate') { commitPlaybackRateInput(t, true); return; }
  if (t && t.id === 'prefetchAhead') setPrefetchAhead(t.value);
  else if (t && t.id === 'batchPrefetch') setPrefetchAhead(t.value);
  else if (t && t.id === 'seedManual') { S.seed.manual = t.value; S.seed.manualDirty = true; }
  else if (t && t.id === 'qseedRefText') { S.qseed.refText = t.value; saveQseedRefText(); }
  else if (t && t.id === 'qseedCount') { clampQseedCount(); updateQseedDynamic(); }
}
function handleKeydown(ev) {
  const key = ev.key;
  const active = document.activeElement;
  const topModal = topModalEl();
  // Tab 焦点陷阱
  if (key === 'Tab' && topModal) {
    const list = focusablesIn(topModal);
    if (list.length) {
      const first = list[0], last = list[list.length - 1];
      const cur = active;
      if (ev.shiftKey) {
        if (cur === first || !topModal.contains(cur)) { ev.preventDefault(); last.focus(); }
      } else {
        if (cur === last || !topModal.contains(cur)) { ev.preventDefault(); first.focus(); }
      }
    }
    return;
  }
  // 当前书下拉 Popover 键盘导航
  if (S.bookPop.open && (key === 'ArrowDown' || key === 'ArrowUp' || key === 'Enter')) {
    if (!active || !active.closest || !active.closest('#bookPopover')) {
      if (key === 'ArrowDown') { ev.preventDefault(); bookPopMove(1); return; }
      if (key === 'ArrowUp') { ev.preventDefault(); bookPopMove(-1); return; }
      if (key === 'Enter') {
        const b = bookPopActive();
        if (b) { ev.preventDefault(); b.click(); return; }
      }
    }
  }
  // 播放速率输入：方向键按 0.01 步进，Enter 提交，Esc 还原
  if (active && active.id === 'playRate') {
    if (key === 'ArrowUp') { ev.preventDefault(); adjustPlaybackRate(PLAY_RATE_STEP, true); return; }
    if (key === 'ArrowDown') { ev.preventDefault(); adjustPlaybackRate(-PLAY_RATE_STEP, true); return; }
    if (key === 'Enter') { ev.preventDefault(); commitPlaybackRateInput(active, true); active.blur(); return; }
    if (key === 'Escape') { ev.preventDefault(); syncPlaybackRateUI(true); active.blur(); return; }
  }
  // Esc 优先级
  if (key === 'Escape') {
    if (S.confirmState) { ev.preventDefault(); resolveConfirm(false); return; }
    if (closePopovers()) { return; }
    if (S.ui.explorerDrawer || S.ui.chapterDrawer) { ev.preventDefault(); closeDrawers(); return; }
    if (S.scopeModal && S.scopeModal.open) { ev.preventDefault(); closeScopeModal(); return; }
    if (S.edit) { ev.preventDefault(); requestCloseEdit(); return; }
    if (S.qseed.open) { ev.preventDefault(); closeQseedModal(); return; }
    if (S.gseed.open) { ev.preventDefault(); closeGseedModal(); return; }
    if (S.cseed.open) {
      const cm = $('chatseedModal');
      if (cm && S.modalStack.indexOf(cm) >= 0) { ev.preventDefault(); closeCseedModal(); return; }
    }
    if (S.seed.open) { ev.preventDefault(); closeSeedModal(); return; }
    if (S.imp.open) { ev.preventDefault(); requestCloseImport(); return; }
    if (active && active.id === 'bkSearch') { active.blur(); return; }
    return;
  }
  // Ctrl+S 保存编辑稿
  if ((ev.ctrlKey || ev.metaKey) && (key === 's' || key === 'S')) {
    if (S.edit) { ev.preventDefault(); saveEdit(); }
    return;
  }
  // Ctrl+B 切换资源管理器
  if ((ev.ctrlKey || ev.metaKey) && (key === 'b' || key === 'B')) {
    ev.preventDefault(); toggleSidebar(); return;
  }
  // 页签方向键
  if ((key === 'ArrowRight' || key === 'ArrowLeft' || key === 'Home' || key === 'End') && active && active.getAttribute && active.getAttribute('role') === 'tab') {
    const list = Array.from(active.closest('[role="tablist"]').querySelectorAll('[role="tab"]:not([disabled])'));
    const i = list.indexOf(active);
    if (i >= 0 && list.length) {
      let ni = i;
      if (key === 'ArrowRight') ni = (i + 1) % list.length;
      else if (key === 'ArrowLeft') ni = (i - 1 + list.length) % list.length;
      else if (key === 'Home') ni = 0;
      else ni = list.length - 1;
      ev.preventDefault();
      const target = list[ni]; target.focus(); target.click();
      return;
    }
  }
  // 自定义可交互元素 Enter / Space
  if ((key === 'Enter' || key === ' ') && active && active.matches && active.matches('.nr-book[data-action], tr.nr-drow[data-action], #impDropzone[data-action], .nr-switchbook[data-action]')) {
    if (isTyping(active)) return;
    ev.preventDefault(); active.click(); return;
  }
  // Space 播放/暂停
  if (key === ' ' && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
    if (topModal || S.confirmState || S.svcPop.open || S.bookPop.open) return;
    if (isTyping(active) || isInteractive(active)) return;
    if (!S.bid || !S.book) return;
    ev.preventDefault();
    togglePlay();
  }
  // Enter on search inputs
  if (key === 'Enter') {
    if (active && active.id === 'bkSearch') { ev.preventDefault(); doBookSearch(); }
    else if (active && active.id === 'libQ') { ev.preventDefault(); applyLibQuery(active.value, true); }
    else if (active && active.id === 'globalQ') { ev.preventDefault(); applyLibQuery(active.value, true); }
    else if (active && active.id === 'impPath') { ev.preventDefault(); openImportPath(); }
    else if (active && (active.id === 'prefetchAhead' || active.id === 'batchPrefetch')) { ev.preventDefault(); active.blur(); }
  }
}

/* ---------------- 初始化 ---------------- */
function initJobPointerGuard() {
  const st = S.jobConsole;
  window.addEventListener('pointerdown', function (ev) {
    if (ev.target && ev.target.closest && ev.target.closest('#jobConsole, #jobBar')) st.pointerDown = true;
  }, true);
  const release = function () {
    if (!st.pointerDown) return;
    st.pointerDown = false;
    setTimeout(function () {
      if (st.pointerDown) return;
      if (st.pending) {
        st.pending = false;
        const j = st.pendingJob || (S.ov && S.ov.job);
        st.pendingJob = null;
        updateJobBar(j);
        renderJob(j);
      }
    }, 0);
  };
  window.addEventListener('pointerup', release, true);
  window.addEventListener('pointercancel', release, true);
  window.addEventListener('blur', release, true);
}
function initImportDnD() {
  function zone(ev) { return ev.target && ev.target.closest ? ev.target.closest('#impDropzone') : null; }
  document.addEventListener('dragenter', function (ev) { const z = zone(ev); if (z) { ev.preventDefault(); z.classList.add('is-drag'); } });
  document.addEventListener('dragover', function (ev) { const z = zone(ev); if (z) { ev.preventDefault(); if (ev.dataTransfer) ev.dataTransfer.dropEffect = 'copy'; z.classList.add('is-drag'); } });
  document.addEventListener('dragleave', function (ev) { const z = zone(ev); if (z && (!ev.relatedTarget || !z.contains(ev.relatedTarget))) z.classList.remove('is-drag'); });
  document.addEventListener('drop', function (ev) {
    const z = zone(ev); if (!z) return;
    ev.preventDefault(); z.classList.remove('is-drag');
    const f = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
    if (f) setImportFile(f);
  });
}
function initSeedAudioExclusive() {
  document.addEventListener('play', function (ev) {
    const t = ev.target;
    if (t && t.matches && t.matches('audio[data-seed-audio]')) pauseAllSeedAudio(t);
    if (t && t.matches && t.matches('audio[data-qseed-audio]')) pauseAllQseedAudio(t);
  }, true);
}
function initPlaybackRateSync() {
  document.addEventListener('play', function (ev) {
    const t = ev.target;
    if (!t || t.tagName !== 'AUDIO') return;
    const st = DUTY_STATES.get(t);
    if (st && st.internalPlay) { st.internalPlay = false; return; }
    applyPlaybackRateToAudio(t, P.rate);
    if (P.rate < NATIVE_RATE_MIN - 1e-9) scheduleDuty(t);
  }, true);
  document.addEventListener('pause', function (ev) {
    const t = ev.target;
    if (!t || t.tagName !== 'AUDIO') return;
    const st = DUTY_STATES.get(t);
    if (!st) return;
    if (st.internalPause) { st.internalPause = false; return; }
    stopDuty(t, false);
  }, true);
  document.addEventListener('ended', function (ev) {
    const t = ev.target;
    if (t && t.tagName === 'AUDIO') stopDuty(t, false);
  }, true);
  document.addEventListener('loadedmetadata', function (ev) {
    const t = ev.target;
    if (t && t.tagName === 'AUDIO') applyPlaybackRateToAudio(t, P.rate);
  }, true);
  if (window.MutationObserver && document.body) {
    const mo = new MutationObserver(function (muts) {
      let found = false;
      for (const m of muts) {
        for (const n of m.addedNodes) {
          if (n.nodeType === 1 && (n.tagName === 'AUDIO' || (n.querySelector && n.querySelector('audio')))) { found = true; break; }
        }
        if (found) break;
      }
      if (found) applyPlaybackRateToAudios(document);
    });
    mo.observe(document.body, { childList: true, subtree: true });
  }
}
function initEvents() {
  document.addEventListener('click', function (ev) {
    const t = ev.target;
    if (!t || !t.closest) return;
    if (t.matches('input[type="checkbox"],input[type="radio"],select,textarea')) return;
    const el = t.closest('[data-action]');
    if (!el) {
      // 点空白关闭 Popover
      if (S.svcPop.open && !t.closest('#svcPopover') && !t.closest('#svcBtnLlm') && !t.closest('#svcBtnTts') && !t.closest('#sbLlm') && !t.closest('#sbTts')) closeSvcPopover();
      if (S.bookPop.open && !t.closest('#bookPopover') && !t.closest('#curBookBtn')) closeBookPopover();
      return;
    }
    if (el.disabled) return;
    handleAction(el.dataset.action, el, ev).catch(function (e) { toast('操作失败：' + e.message, 'error'); });
  });
  document.addEventListener('change', handleChange);
  document.addEventListener('input', handleInput);
  document.addEventListener('focusout', handleBlur);
  document.addEventListener('keydown', handleKeydown);
  $('pickAll').addEventListener('change', function (ev) { pickAllInChapter(ev.target.checked); });
  $('prefetchAhead').addEventListener('change', function (ev) { setPrefetchAhead(ev.target.value); });
  $('prefetchAhead').addEventListener('keydown', function (ev) { if (ev.key === 'Enter') { ev.preventDefault(); ev.target.blur(); } });
  const lt = $('logText');
  let logRaf = 0;
  if (lt) lt.addEventListener('scroll', function () {
    if (logRaf) return;
    logRaf = requestAnimationFrame(function () { logRaf = 0; updateLogScrollUi(); renderLogShellState(); });
  });
  $('drawerOverlay').addEventListener('click', function () { closeDrawers(); });
  window.addEventListener('resize', function () {
    if (window.innerWidth > 1100 && (S.ui.explorerDrawer || S.ui.chapterDrawer)) closeDrawers();
    if (window.innerWidth < 1200 || S.tab !== 'read') { if (S.ui.inspectorOpen) applyInspectorUI(); }
  });
  document.addEventListener('visibilitychange', function () {
    renderLogShellState();
    if (document.visibilityState === 'visible') pollOnce();
  });
  window.addEventListener('pagehide', function () {
    try { navigator.sendBeacon('/api/pagehide?pid=' + encodeURIComponent(PID)); } catch (e) {}
  });
  initJobPointerGuard();
  initImportDnD();
  initSeedAudioExclusive();
  initPlaybackRateSync();
}
async function init() {
  hydrateIcons();
  // 本地偏好
  const savedTab = sanitizeTab(readLS(LS_KEYS.tab, 'read'));
  S.tab = savedTab;
  S.ui.sidebarCollapsed = readLS(LS_KEYS.sidebar, '0') === '1';
  const theme = readLS(LS_KEYS.theme, 'dark');
  S.ui.readerTheme = theme === 'paper' ? 'paper' : 'dark';
  S.logAuto = true;
  S.synth.expanded = loadSynthExpanded();
  fillEmoList();
  initEvents();
  bindTooltip();
  applySidebarState();
  renderExplorerTabs();
  applyExplorerPane();
  setTabButtons();
  const panels = { read: $('panelRead'), chapters: $('panelChapters'), batch: $('panelBatch'), chatseed: $('panelChatseed'), logs: $('panelLogs') };
  Object.keys(panels).forEach(function (k) { if (panels[k]) panels[k].hidden = k !== S.tab; });
  applyInspectorUI();
  syncPrefetchUI();
  syncPlaybackRateUI(true);
  // 首次并行加载
  refreshBooks(false, true);
  refreshSynthLibrary(false);
  pollOnce();
  let bid = readLS(LS_KEYS.bid, '');
  if (bid) {
    const ok = await openBook(bid);
    if (!ok) { removeLS(LS_KEYS.bid); S.bid = null; S.book = null; const ev = $('emptyView'), main = $('main'); if (ev) ev.hidden = false; if (main) main.hidden = true; }
  }
  if (S.book) {
    if (S.tab === 'logs') loadLog(false);
    else if (S.tab === 'batch') { renderBatchParams(); renderJob(S.ov && S.ov.job); }
    else if (S.tab === 'chapters') { renderChaptersPanel(); }
  } else if (S.tab === 'logs') {
    loadLog(false);
  }
  renderStatusBar();
}
window.__nr = {
  version: '2.0',
  getState: function () { return S; },
  getPlaybackState: function () {
    const a = P.audio;
    return {
      rate: P.rate,
      audioRate: a ? a.playbackRate : null,
      defaultAudioRate: a ? a.defaultPlaybackRate : null,
      preservesPitch: a ? !!a.preservesPitch : null,
      playing: P.playing,
      paused: P.paused,
      chapter: P.chapter,
      line: P.line
    };
  },
  refreshOverview: function () { return pollOnce(); }
};
init();
})();
