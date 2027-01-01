// 验证「章节勾选严格绑定当前书 + 批量范围只取当前书」：直接抽取 app/static/ui.js 的真实勾选代码在 Node 中跑场景。
// 运行：node tools/verify_scope_selection.js
'use strict';
const fs = require('fs');
const path = require('path');

const srcPath = path.join(__dirname, '..', 'app', 'static', 'ui.js');
const src = fs.readFileSync(srcPath, 'utf8');
const START = '/* ---------------- 章节勾选（严格绑定当前书） ---------------- */';
const END = '/* ---------------- 直接朗读与预取（原逻辑保留） ---------------- */';
const i0 = src.indexOf(START), i1 = src.indexOf(END);
if (i0 < 0 || i1 < 0 || i1 <= i0) { console.error('FAIL 未找到勾选代码区块'); process.exit(1); }
const block = src.slice(i0, i1);

// localStorage 模拟：每次写入都记到 log，便于断言“没有跨书写入”
function makeLS() {
  const map = new Map();
  return {
    get length() { return map.size; },
    key(i) { return Array.from(map.keys())[i] ?? null; },
    getItem(k) { return map.has(k) ? map.get(k) : null; },
    setItem(k, v) { map.set(k, String(v)); },
    removeItem(k) { map.delete(k); },
    _dump() { return Object.fromEntries(map); }
  };
}
const ls = makeLS();
const S = { bid: null, book: null, sel: null, selBid: null, selVer: 0, lastSelIdx: null, tab: 'batch', scopeModal: { open: false, q: '' } };
const chapters = {
  A: Array.from({ length: 50 }, (_, k) => ({ index: k + 1, title: 'A篇' + (k + 1), chars: 100, script: true, synth: false })),
  B: Array.from({ length: 30 }, (_, k) => ({ index: k + 1, title: 'B篇' + (k + 1), chars: 120, script: false, synth: false }))
};
const books = {
  A: { id: 'A', meta: { title: '书A' }, indices: chapters.A.map(c => c.index), chapters: chapters.A },
  B: { id: 'B', meta: { title: '书B' }, indices: chapters.B.map(c => c.index), chapters: chapters.B }
};
const calls = [];
const sandbox = {
  S, localStorage: ls, console,
  document: { querySelectorAll: () => [] },
  $: () => null,
  toast: () => {},
  renderBook: () => { calls.push('renderBook'); },
  renderScopeModal: () => {},
  renderBatchParams: () => { calls.push('renderBatchParams'); },
  syncPanelChecks: () => {},
  chapterByIndex: (idx) => {
    const all = [].concat(chapters.A, chapters.B);
    return all.find(c => c.index === Number(idx)) || null;
  }
};
const factory = new Function(...Object.keys(sandbox),
  block + '\nreturn { resetSelOnBookChange, syncSelAfterBookSet, ensureSelForCurrentBook, isSel, allIndices, selIndices, selResidualCount, pruneSelToBook, selSnapshot, chaptersParam, loadSel, saveSel, selKey, toggleOne, toggleAll, togglePageAll };');
const T = factory(...Object.values(sandbox));

let failed = 0;
function ok(cond, name, extra) {
  if (cond) console.log('PASS ' + name);
  else { failed++; console.log('FAIL ' + name + (extra !== undefined ? ' -> ' + JSON.stringify(extra) : '')); }
}
function openBook(bid) {
  // 与 setBook 相同的两步：先丢弃旧书选择，再按新书重载
  if (S.bid !== bid) T.resetSelOnBookChange();
  S.bid = bid; S.book = books[bid];
  T.syncSelAfterBookSet(bid, books[bid]);
}

// 1) 书A勾选 2,3,4
openBook('A');
T.toggleAll(false);
T.toggleOne(2, true); T.toggleOne(3, true); T.toggleOne(4, true);
ok(JSON.stringify(T.chaptersParam()) === '[2,3,4]', '书A勾选2,3,4 → 提交范围[2,3,4]', T.chaptersParam());
ok(ls._dump()['nr_lite_sel_A'] === '[2,3,4]', '书A勾选写入自己的键 nr_lite_sel_A', ls._dump());

// 2) 换书B（从未勾选过）：整本B全选，不含A的章号
openBook('B');
ok(S.selBid === 'B', '换书后 selBid 跟随书B');
ok(S.sel === null, '书B无记录=整本全选（既有语义）');
ok(T.chaptersParam() === null, '书B提交范围=整本B（null），不是A的[2,3,4]');
ok(T.selIndices().length === 30 && T.selIndices()[0] === 1, '书B范围是B自己的30章');

// 3) 书B只选第10章 → 存储独立，A记录不变
T.toggleAll(false);
T.toggleOne(10, true);
ok(JSON.stringify(T.chaptersParam()) === '[10]', '书B只勾第10章 → 提交范围[10]', T.chaptersParam());
ok(ls._dump()['nr_lite_sel_B'] === '[10]', '书B写入自己的键', ls._dump());
ok(ls._dump()['nr_lite_sel_A'] === '[2,3,4]', '书A记录不被书B写入影响', ls._dump());

// 4) 切回A：只恢复A自己的[2,3,4]，不带B的10
openBook('A');
ok(JSON.stringify(T.chaptersParam()) === '[2,3,4]', '切回书A恢复[2,3,4]，不带书B的10', T.chaptersParam());

// 5) 归属不一致时的兜底：S.sel 残留书A，但当前书已切到B → 自动按B重载，不沿用A
S.bid = 'B'; S.book = books.B; S.sel = new Set([2, 3, 4]); S.selBid = 'A';
ok(JSON.stringify(T.chaptersParam()) === '[10]', '归属不一致时按当前书B重载为[10]，不沿用A的[2,3,4]', T.chaptersParam());
ok(S.selBid === 'B', '兜底后 selBid 修正为B');

// 6) 归属不一致时 saveSel 拒绝写入当前书键
const before = ls._dump()['nr_lite_sel_B'];
S.sel = new Set([2, 3, 4]); S.selBid = 'A';
T.saveSel();
ok(ls._dump()['nr_lite_sel_B'] === before, '归属不一致时 saveSel 拒绝把书A勾选写进书B键', ls._dump());

// 7) 残留章号（不属于当前书）永不进入提交范围，写出时被剔除
S.bid = 'A'; S.book = books.A; S.selBid = 'A'; S.sel = new Set([2, 999]); S.selVer += 1;
ok(JSON.stringify(T.chaptersParam()) === '[2]', '范围外的章号999被过滤，提交只含[2]', T.chaptersParam());
ok(T.selResidualCount() === 1, '残留章号被识别为1个');
T.toggleOne(5, true);
ok(!S.sel.has(999) && S.sel.has(5) && S.sel.has(2), '再次勾选时内存残留被清除');
ok(JSON.stringify(T.chaptersParam()) === '[2,5]', '残留清理后提交[2,5]', T.chaptersParam());

// 8) 存储损坏（非数组/非 JSON）按未勾选处理，不默认整本误跑
ls.setItem('nr_lite_sel_A', '{坏数据');
S.selBid = null;
openBook('A');
ok(S.sel instanceof Set && S.sel.size === 0, '损坏记录按未勾选(空Set)处理，而非整本全选');
ok(JSON.stringify(T.chaptersParam()) === '[]', '损坏记录时不提交整本', T.chaptersParam());

// 9) 换书窗口内 saveSel 不会写错键（reset 后立刻 saveSel）
openBook('B');
T.resetSelOnBookChange();
const snap = ls._dump();
T.saveSel();
ok(JSON.stringify(ls._dump()) === JSON.stringify(snap), '换书清空窗口内 saveSel 不写入任何键', ls._dump());

// 10) 批量范围弹窗渲染：列出本书全部已选章节 + 其它书记录单独标明不参与本次批量
const MOD_START = '/* ---------------- 批量范围明细弹窗（核对/调整本书全部已选章节 + 其它书记录） ---------------- */';
const MOD_END = 'async function redoScript(idx) {';
const m0 = src.indexOf(MOD_START), m1 = src.indexOf(MOD_END);
ok(m0 > 0 && m1 > m0, '找到范围明细弹窗代码区块');
const modalBlock = src.slice(m0, m1);
const fakeEls = {};
function fakeEl(id) {
  if (!fakeEls[id]) fakeEls[id] = { id, innerHTML: '', hidden: true };
  return fakeEls[id];
}
const sandbox2 = Object.assign({}, sandbox, {
  $: fakeEl,
  esc: (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'),
  icon: () => '',
  showModalEl: () => {},
  hideModalEl: () => {}
});
const factory2 = new Function(...Object.keys(sandbox2),
  block + '\n' + modalBlock + '\nreturn { renderScopeModal, openScopeModal, closeScopeModal, updateScopeModalList, selStoreEntries, scopeModalListModel };');
const M = factory2(...Object.values(sandbox2));
// 当前书A勾选[2,3,4]，书B留有[10]记录
openBook('A');
T.toggleAll(false);
T.toggleOne(2, true); T.toggleOne(3, true); T.toggleOne(4, true);
ls.setItem('nr_lite_sel_B', '[10]');
S.scopeModal = { open: true, q: '' };
M.renderScopeModal();
const html = fakeEl('scopeModal').innerHTML;
ok(html.includes('《书A》') && html.includes('本书已选 3/50 章'), '弹窗显示当前书名与已选章数', html.slice(0, 160));
ok(html.includes('第 2 章') && html.includes('第 3 章') && html.includes('第 4 章'), '弹窗列出本书全部已选章节');
ok(html.includes('不参与本次批量') && html.includes('已选 1 章'), '弹窗把其它书B的记录单独标明不参与本次批量');
ok(html.includes('data-action="scope-other-empty"') && html.includes('data-action="scope-open-book"'), '其它书记录提供打开/清理操作');
S.scopeModal.q = 'A篇3';
M.updateScopeModalList();
const rows = fakeEl('scopeList').innerHTML;
ok(rows.includes('第 3 章') && !rows.includes('第 2 章') && !rows.includes('第 4 章'), '筛选框按篇名过滤已选章节');
S.scopeModal.q = '';
M.renderScopeModal();
const others = M.selStoreEntries().filter(e => !e.current).map(e => e.bid);
ok(others.length === 1 && others[0] === 'B', '其它书记录只读展示为B，不混入当前书A');

console.log(failed ? ('\nRESULT: ' + failed + ' FAILED') : '\nRESULT: ALL PASSED');
process.exit(failed ? 1 : 0);
