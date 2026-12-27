#!/usr/bin/env python3
"""Достраивает эталонный граф Obsidian (engine/base.html, копия страницы навыка obsidian-graph) под Tolaria и приложение.
Запуск: python3 patch.py          ->  перезаписывает engine/graph.html;
        python3 patch.py --check  ->  ничего не пишет, падает, если graph.html правили руками или забыли пересобрать."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "base.html"   # лежит в репозитории: сборка не зависит от того, что установлено на этом Mac
OUT = HERE / "graph.html"
s = SRC.read_text(encoding="utf-8")


def rep(old, new):
    """Заменяет ровно одно место. Ноль или два совпадения — ошибка, а не тихая замена не там."""
    global s
    n = s.count(old)
    if n != 1:
        sys.exit(f"patch.py: совпадений {n}, а нужно одно: {old[:90]!r}")
    s = s.replace(old, new)


# ---------- панель ----------
rep('<title>Граф заметок</title>', '<title>Граф знаний</title>')
rep('placeholder="Поиск по пути, path:, tag:#…"', 'placeholder="Поиск: слово, type:Блог, tag:#…"')
rep('    <details><summary>Группы</summary>', '''    <details id="typesBox" open hidden><summary>Типы</summary>
      <div class="row"><label>Цвета по типам</label><input id="colorByType" type="checkbox"></div>
      <div class="row" style="justify-content:flex-start;gap:6px"><button id="typesAll">Все</button><button id="typesNone">Ни одного</button></div>
      <div id="types"></div>
    </details>
    <details><summary>Группы</summary>''')
rep('      <button id="btnTimelapse">▶ Анимация роста</button>\n    </details>', '''      <div class="row"><label>Скорость анимации</label><select id="timelapseSpeed" style="width:130px">
        <option value="vslow">очень медленно</option><option value="slow">медленно</option><option value="mid">средне</option>
        <option value="fast">быстро</option><option value="vfast">очень быстро</option></select></div>
      <div class="row" style="justify-content:flex-start;gap:6px"><button id="btnTimelapse">▶ Анимация роста</button><button id="btnFit">Вписать</button></div>
    </details>''')
rep('<div id="drop">Перетащите сюда graph.json</div>',
    '<div id="drop"><div style="text-align:center"><div style="font-size:20px;margin-bottom:14px">Выберите папку с заметками</div>'
    '<button id="btnChoose" style="font-size:15px;padding:8px 16px">Открыть папку…</button>'
    '<div style="margin-top:10px;color:var(--muted);font-size:12px">или ⌘O</div></div></div>')
rep('.group input[type=color]', '''.type{display:flex;align-items:center;gap:7px;padding:2px 4px;border-radius:5px;cursor:pointer;user-select:none}
.type:hover{background:color-mix(in srgb,var(--graph-highlight) 10%,transparent)}
.type .dot{width:9px;height:9px;border-radius:50%;flex:none}
.type .n{margin-left:auto;color:var(--muted);font-size:11px}
.type.off{opacity:.35}
#types{max-height:240px;overflow:auto;margin-top:4px}
.group input[type=color]''')

# ---------- настройки по умолчанию ----------
rep('centerStrength:forceToSlider(0.1), repelStrength:10, linkStrength:forceToSlider(1), linkDistance:250',
    'centerStrength:forceToSlider(0.1), repelStrength:10, linkStrength:forceToSlider(1), linkDistance:250,\n'
    '  colorByType:false, hiddenTypes:[], timelapseSpeed:"mid"')

# ---------- подписи: заголовок H1 вместо имени файла ----------
rep('const displayName = id => id.startsWith("#") ? id : id.split("/").pop().replace(/\\.md$/i, "");',
    'const displayName = id => id.startsWith("#") ? id : ((RAW && RAW.titles && RAW.titles[id]) || id.split("/").pop().replace(/\\.md$/i, ""));\n'
    'const typeOf = p => (RAW && RAW.types && RAW.types[p]) || "";')

# ---------- поиск: по заголовку и type: ----------
rep('''    matchFile: (path, tags) => terms.every(t => {
      if (t.startsWith("tag:"))''', '''    matchFile: (path, tags) => terms.every(t => {
      const hay = (path + " " + displayName(path)).toLowerCase();
      if (t.startsWith("type:")) return typeOf(path).toLowerCase().includes(t.slice(5));
      if (t.startsWith("-")) return !hay.includes(t.slice(1));
      if (!t.startsWith("tag:") && !t.startsWith("path:")) return hay.includes(t);
      if (t.startsWith("tag:"))''')

# ---------- типы: скрытие и цвета ----------
rep('''  const passFile = p => !search || p === o.localFile || search.matchFile(p, tagsOf[p]);''',
    '''  const hidden = new Set(o.hiddenTypes || []);
  const passFile = p => (!hidden.size || !hidden.has(typeOf(p) || "Без типа") || p === o.localFile) && (!search || p === o.localFile || search.matchFile(p, tagsOf[p]));''')
rep('''  const fileColor = (p) => { for (const g of groups) if (g.q.matchFile(p, tagsOf[p])) return g.color; return null; };''',
    '''  const fileColor = (p) => { for (const g of groups) if (g.q.matchFile(p, tagsOf[p])) return g.color; return o.colorByType ? typeColor(typeOf(p)) : null; };''')
rep('const hexToInt = h =>', '''const PALETTE = ["#5b8def","#e8873a","#3fb27f","#d9577a","#9b6bd9","#c9a227","#2fa8b5","#e06c4c","#7d8b99","#6aa84f","#b85fc0","#4f7fbf","#d4865a","#58a6a6","#a3785f","#8f9e3d"];
let TYPE_LIST = [], TYPE_COLOR = {};
function indexTypes(){
  TYPE_LIST = []; TYPE_COLOR = {};
  if (!RAW || !RAW.types || !Object.keys(RAW.types).length) return;
  const cnt = {}; for (const f of RAW.files) if (isMd(f.path)) { const t = typeOf(f.path) || "Без типа"; cnt[t] = (cnt[t] || 0) + 1; }
  TYPE_LIST = Object.keys(cnt).sort((a, b) => cnt[b] - cnt[a]).map(k => ({k, n: cnt[k]}));
  const given = RAW.typeColors || {};
  TYPE_LIST.forEach((t, i) => TYPE_COLOR[t.k] = given[t.k] || PALETTE[i % PALETTE.length]);
}
const typeColor = t => TYPE_COLOR[t || "Без типа"] || null;
const hexToInt = h =>''')

# ---------- отрисовка связей пачками (быстрее на тысячах связей) ----------
rep('''  for (const l of R.links) {
    const a = l.source, b = l.target, touches = a === hl || b === hl;''', '''  const batches = new Map();
  for (const l of R.links) {
    const a = l.source, b = l.target, touches = a === hl || b === hl;''')
rep('''    ctx.globalAlpha = l.alpha;
    ctx.strokeStyle = touches ? R.colors.highlight : R.colors.line; ctx.lineWidth = lw;
    if (drawLine) { ctx.beginPath(); ctx.moveTo(a.x + dx * ra / d, a.y + dy * ra / d); ctx.lineTo(b.x - dx * rb / d, b.y - dy * rb / d); ctx.stroke(); }''',
    '''    if (drawLine) {
      const key = (touches ? "h" : "n") + Math.round(l.alpha * 40);
      let pth = batches.get(key); if (!pth) { pth = {p: new Path2D(), a: Math.round(l.alpha * 40) / 40, h: touches}; batches.set(key, pth); }
      pth.p.moveTo(a.x + dx * ra / d, a.y + dy * ra / d); pth.p.lineTo(b.x - dx * rb / d, b.y - dy * rb / d);
    }''')
rep('''  // узлы
  for (const n of R.nodes) {''', '''  ctx.lineWidth = lw;
  for (const b of [...batches.values()].sort((x, y) => x.h - y.h)) { ctx.globalAlpha = b.a; ctx.strokeStyle = b.h ? R.colors.highlight : R.colors.line; ctx.stroke(b.p); }
  // узлы
  for (const n of R.nodes) {''')

# ---------- клик: открыть заметку (в приложении — Tolaria/Finder) ----------
rep('''  window.dispatchEvent(new CustomEvent("graph:open", {detail: {id: n.id, type: n.type, newTab: e.metaKey || e.ctrlKey}}));''',
    '''  window.dispatchEvent(new CustomEvent("graph:open", {detail: {id: n.id, type: n.type, newTab: e.metaKey || e.ctrlKey}}));
  if (n.type === "tag") { opt.search = "tag:" + n.id; $("search").value = opt.search; render(); saveOptions(); return; }
  let path = n.id, note = "";
  if (n.type === "unresolved") {
    // своей заметки нет: открываем заметку, в которой эта ссылка стоит (самую связанную, если их несколько)
    const src = Object.keys(n.reverse).map(id => R.lookup[id]).filter(m => m && m.type !== "unresolved" && m.type !== "tag")
      .sort((a, b) => b.weight - a.weight)[0];
    if (!src) return;
    path = src.id; note = ` · отдельной заметки нет, открыта «${escapeHtml(displayName(src.id))}», где она упомянута`;
  }
  const native = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph;
  if (native) { native.postMessage({action: "open", path, reveal: !!(e.metaKey || e.altKey)}); if (note) info.innerHTML = `<b>${escapeHtml(displayName(n.id))}</b>${note}`; }
  else { try { navigator.clipboard.writeText(path); } catch (_) {} info.innerHTML = `<b>${escapeHtml(displayName(path))}</b> · путь скопирован<br>${escapeHtml(path)}`; }''')

# ---------- анимация роста: скорость задаётся длительностью ----------
rep('''  progression = 1; const total = render(); const speed = Math.min(100, Math.max(5, 0.5 * Math.sqrt(total))), t0 = performance.now();''',
    '''  progression = 1; const total = render();
  const seconds = {vslow: 90, slow: 45, mid: 22, fast: 10, vfast: 4}[opt.timelapseSpeed] || 22;
  const speed = Math.max(5, total / seconds), t0 = performance.now();
  fitView(true);''')

# ---------- камера: вписать граф ----------
rep('''/* ---------- Мышь и клавиатура ---------- */''', '''function fitView(estimate){
  let r;
  if (estimate || R.nodes.length < 2) r = Math.sqrt(Math.max(30, (RAW ? RAW.files.length : 30)) * 3600 / Math.PI) * 1.15;
  else {
    const d = R.nodes.map(n => Math.hypot(n.x, n.y)).sort((a, b) => a - b);
    r = d[Math.floor(d.length * 0.98)] + 60;
  }
  R.targetScale = Math.min(2, Math.max(1/128, 0.46 * Math.min(R.w, R.h) / r));
  R.zoomX = R.zoomY = null;
  // центр мира — в центр окна
  R.panX = R.w / 2 - 0 * R.scale; R.panY = R.h / 2 - 0 * R.scale;
  changedFrame();
}
/* ---------- Мышь и клавиатура ---------- */''')

# ---------- панель: типы, скорость, кнопки ----------
rep('''function renderGroups(){''', '''function renderTypes(){
  const box = $("typesBox"); box.hidden = !TYPE_LIST.length; if (!TYPE_LIST.length) return;
  $("colorByType").checked = !!opt.colorByType;
  const hidden = new Set(opt.hiddenTypes);
  $("types").innerHTML = TYPE_LIST.map(t => `<div class="type ${hidden.has(t.k) ? "off" : ""}" data-k="${escapeHtml(t.k)}"><span class="dot" style="background:${TYPE_COLOR[t.k]}"></span>${escapeHtml(t.k)}<span class="n">${t.n}</span></div>`).join("");
}
function renderGroups(){''')
rep('''  renderGroups();
}''', '''  renderGroups(); renderTypes(); $("timelapseSpeed").value = opt.timelapseSpeed;
}''')
rep('''$("btnTimelapse").onclick = timelapse;''', '''$("btnTimelapse").onclick = timelapse;
$("btnFit").onclick = () => fitView(false);
$("timelapseSpeed").onchange = e => { opt.timelapseSpeed = e.target.value; saveOptions(); };
$("colorByType").onchange = e => { opt.colorByType = e.target.checked; render(); renderTypes(); saveOptions(); };
$("types").addEventListener("click", e => { const el = e.target.closest(".type"); if (!el) return; const k = el.dataset.k;
  const h = new Set(opt.hiddenTypes);
  if (e.altKey || e.metaKey) { opt.hiddenTypes = TYPE_LIST.map(t => t.k).filter(x => x !== k); }
  else { h.has(k) ? h.delete(k) : h.add(k); opt.hiddenTypes = [...h]; }
  renderTypes(); render(); saveOptions(); });
$("typesAll").onclick = () => { opt.hiddenTypes = []; renderTypes(); render(); saveOptions(); };
$("typesNone").onclick = () => { opt.hiddenTypes = TYPE_LIST.map(t => t.k); renderTypes(); render(); saveOptions(); };
const askNative = action => { const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph; if (h) h.postMessage({action}); };
$("btnChoose").onclick = () => askNative("choose");''')

# ---------- загрузка: типы, вписывание, обновление без сброса ----------
rep('''function load(raw){
  RAW = raw; R.nodes = []; R.links = []; $("localFile").innerHTML = "";''', '''function load(raw){
  RAW = raw; R.nodes = []; R.links = []; $("localFile").innerHTML = ""; indexTypes();
  if (RAW) { const known = new Set(TYPE_LIST.map(t => t.k)); opt.hiddenTypes = (opt.hiddenTypes || []).filter(k => known.has(k)); }''')
rep('''  syncUI(); applyForces(); render();
}''', '''  syncUI(); applyForces(); render(); if (RAW) fitView(true);
}
// Обновление данных той же папки: узлы остаются на местах, новые появляются рядом с соседями
function update(raw){ RAW = raw; indexTypes(); $("localFile").innerHTML = ""; syncUI(); render(); }''')
rep('''window.ObsidianGraph = { load, render,''', '''window.ObsidianGraph = { load, update, fitView, render,
  clickNode(id){ const n = R.lookup[id]; if (n) onNodeClick(n, {}); return !!n; },
  topNode(){ return R.nodes.slice().sort((a, b) => b.weight - a.weight)[0]?.id; },
  async fps(ms = 3000, kick = true){
    if (kick) sim.kick(0.6);
    let n = 0, worst = 0, last = performance.now(); const t0 = last;
    await new Promise(res => { const f = () => { const now = performance.now(); worst = Math.max(worst, now - last); last = now; n++; if (now - t0 < ms) requestAnimationFrame(f); else res(); }; requestAnimationFrame(f); });
    return {fps: +(n / (ms / 1000)).toFixed(1), worstFrameMs: +worst.toFixed(1), scale: +R.scale.toFixed(3), alpha: +sim.alpha.toFixed(3)};
  },
  bench(){
    const T = (f, n) => { const t = performance.now(); for (let i = 0; i < n; i++) f(); return +((performance.now() - t) / n).toFixed(2); };
    const out = {nodes: R.nodes.length, links: R.links.length, dpr: R.dpr, w: R.w, h: R.h};
    const save = {s: R.scale, px: R.panX, py: R.panY, a: sim.alpha};
    out.tick = T(() => sim.tick(), 20);
    out.manyBody = T(() => manyBody(sim.nodes, -1000 * 0.3, 0.81, 900), 10);
    out.collide = T(() => collide(sim.nodes, 60, 0.5), 10);
    for (const sc of [save.s, 0.5, 1, 2]) { R.scale = sc; out["draw@" + sc.toFixed(2)] = T(() => draw(), 8); }
    R.scale = 1; R.hover = R.nodes.slice().sort((a, b) => b.weight - a.weight)[0]; out["drawHover@1"] = T(() => draw(), 8); R.hover = null;
    R.scale = save.s; R.panX = save.px; R.panY = save.py;
    out.pick = T(() => pick(R.w / 2, R.h / 2), 50);
    out.render = T(() => render(), 4);
    sim.alpha = save.a;
    return out;
  },''')

# Перетаскивание JSON в окно не нужно — данные даёт приложение
rep('''window.addEventListener("dragover", e => { e.preventDefault(); document.body.classList.add("dragover"); });''',
    '''window.addEventListener("dragover", e => { e.preventDefault(); });''')
rep('''window.addEventListener("dragleave", () => document.body.classList.remove("dragover"));''', '')


# ---------- автоподгонка камеры, пока граф раскладывается ----------
rep("""  if (sim.alpha <= sim.alphaMin) R.idle++;""", """  if (sim.alpha <= sim.alphaMin) R.idle++;
  if (R.autoFit && R.nodes.length > 1) {
    R.fitTick = (R.fitTick || 0) + 1;
    if (R.fitTick % 4 === 0) fitView(false, true);
    if (sim.alpha < 0.02) { R.autoFit = false; fitView(false, true); }
  }""")
rep("""function fitView(estimate){""", """function fitView(estimate, quiet){""")
rep("""    r = d[Math.floor(d.length * 0.98)] + 60;
  }""", """    r = d[Math.floor(d.length * 0.98)] + 60; R.lastRadius = r;
  }
  if (estimate && R.lastRadius) r = R.lastRadius;""")
rep("""  progression = 1; const total = render();""", """  R.autoFit = false; progression = 1; const total = render();""")
rep("""  syncUI(); applyForces(); render(); if (RAW) fitView(true);""", """  syncUI(); applyForces(); render(); if (RAW) { R.lastRadius = 0; fitView(true); R.autoFit = true; }""")
# любое касание пользователем камеры выключает автоподгонку
rep("""  R.targetScale *= Math.pow(1.5, -d / 120);""", """  R.autoFit = false; R.targetScale *= Math.pow(1.5, -d / 120);""")
rep("""    else { R.panX = down.panX + dx; R.panY = down.panY + dy; }""", """    else { R.autoFit = false; R.panX = down.panX + dx; R.panY = down.panY + dy; }""")

# ---------- одна цепочка кадров: frame() не плодит вторую, если кадр уже заказан ----------
rep("""  if (R.idle < 60) raf = requestAnimationFrame(frame);""", """  if (R.idle < 60 && !raf) raf = requestAnimationFrame(frame);""")
rep("""  R.panX = R.w / 2 - 0 * R.scale; R.panY = R.h / 2 - 0 * R.scale;
  changedFrame();""", """  R.panX = R.w / 2; R.panY = R.h / 2;
  if (!quiet) changedFrame();""")

# ---------- нижняя плашка: переносит строки и не залезает под панель ----------
rep("#info{position:fixed;left:12px;bottom:12px;max-width:calc(100vw - 32px);",
    "#info{position:fixed;left:12px;bottom:12px;max-width:min(760px,calc(100vw - 310px));overflow-wrap:anywhere;word-break:break-word;line-height:1.35;")
rep("""  info.innerHTML = `<b>${escapeHtml(displayName(n.id))}</b> — ${kinds[n.type] || n.type}""",
    """  const hint = n.type === "unresolved" ? " · клик откроет заметку, где она упомянута" : "";
  info.innerHTML = `<b>${escapeHtml(displayName(n.id))}</b> — ${kinds[n.type] || n.type}${hint}""")

# ---------- поиск по смыслу (⌘K): окно как в DigUp, найденное подсвечивается в графе ----------
rep('<div id="info"></div>', """<div id="info"></div>
<div id="sem" hidden>
  <div class="sem-box">
    <div class="sem-row"><span class="sem-ico">⌕</span><input id="semQ" type="text" placeholder="Опишите своими словами, что ищете…" autocomplete="off" spellcheck="false"></div>
    <div id="semStatus"></div>
    <div id="semList"></div>
    <div class="sem-hint">↑↓ выбрать · Enter открыть в Tolaria · Esc закрыть</div>
  </div>
</div>""")
rep('#info{', """#sem{position:fixed;inset:0;z-index:5;display:flex;justify-content:center;align-items:flex-start;padding-top:9vh;pointer-events:none}
#sem[hidden]{display:none}
.sem-box{pointer-events:auto;width:min(680px,calc(100vw - 340px));min-width:380px;background:color-mix(in srgb,var(--panel) 94%,transparent);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border:1px solid var(--border);border-radius:14px;box-shadow:0 24px 60px rgba(0,0,0,.35);overflow:hidden}
.sem-row{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid var(--border)}
.sem-ico{font-size:20px;color:var(--muted)}
#semQ{flex:1;font:400 19px/1.3 ui-sans-serif,-apple-system,system-ui,sans-serif;background:transparent;border:0;outline:0;color:var(--text);padding:2px 0}
#semStatus{padding:6px 16px;color:var(--muted);font-size:12px}
#semStatus:empty{display:none}
#semList{max-height:52vh;overflow:auto;padding:4px 6px}
.sem-item{display:block;padding:8px 10px;border-radius:9px;cursor:pointer}
.sem-item .t{font-weight:600;color:var(--text);display:flex;gap:8px;align-items:center}
.sem-item .t .dot{width:8px;height:8px;border-radius:50%;flex:none}
.sem-item .t .ty{margin-left:auto;font-weight:400;color:var(--muted);font-size:11px;white-space:nowrap}
.sem-item .x{color:var(--muted);font-size:12px;line-height:1.35;margin-top:3px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.sem-item.on{background:color-mix(in srgb,var(--graph-highlight) 16%,transparent)}
.sem-item.on .t{color:var(--graph-highlight)}
.sem-hint{padding:7px 16px;border-top:1px solid var(--border);color:var(--muted);font-size:11px}
#info{""")

# подсветка найденного: соседство при наведении важнее, иначе — найденные узлы
rep("""    const isHl = n === hl, near = !hl || isHl || n.forward[hl.id] || n.reverse[hl.id];""",
    """    const isHl = n === hl, hit = R.hits && R.hits.has(n.id);
    const near = hl ? (isHl || n.forward[hl.id] || n.reverse[hl.id]) : (R.hits ? hit : true);""")
rep("""    const target = (hl && !touches) ? 0.2 : 1;""",
    """    const target = hl ? (touches ? 1 : 0.2) : (R.hits ? (R.hits.has(a.id) && R.hits.has(b.id) ? 0.9 : 0.06) : 1);""")
rep("""    if (isHl) { const sw = Math.max(1, 1 / s / nodeScale) * nodeScale;""",
    """    if (hit && !isHl) { const sw = 2 * Math.max(1, 1 / s / nodeScale) * nodeScale; ctx.globalAlpha = n.fade; ctx.strokeStyle = R.colors.highlight; ctx.lineWidth = sw; ctx.beginPath(); ctx.arc(n.x, n.y, r + sw, 0, Math.PI * 2); ctx.stroke(); }
    if (isHl) { const sw = Math.max(1, 1 / s / nodeScale) * nodeScale;""")
rep("""    const isHl = n === hl; let a = isHl ? 1 : textAlpha * n.fade; if (a <= 0.001) continue;""",
    """    const isHl = n === hl || n === R.semSel; let a = isHl ? 1 : textAlpha * n.fade;
    if (!hl && R.hits && R.hits.has(n.id)) a = Math.max(a, 0.9 * n.fade);
    if (a <= 0.001) continue;""")
# плавный перелёт камеры к узлу или к группе найденного
rep("""  // плавный зум (spec §9)""", """  if (R.focusTo) {
    const f = R.focusTo, tx = R.w / 2 - f.x * R.scale, ty = R.h / 2 - f.y * R.scale;
    R.panX += (tx - R.panX) * 0.16; R.panY += (ty - R.panY) * 0.16; R.idle = 0;
    if (Math.abs(tx - R.panX) < 0.5 && Math.abs(ty - R.panY) < 0.5 && Math.abs(R.scale / R.targetScale - 1) < 0.01) R.focusTo = null;
  }
  // плавный зум (spec §9)""")

rep("""window.ObsidianGraph = { load,""", """/* ---- окно поиска по смыслу ---- */
const SEM = {seq: 0, items: [], sel: -1, timer: null, open: false};
const semNative = () => window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph;
function semOpen(){
  $("sem").hidden = false; SEM.open = true; const q = $("semQ"); q.focus(); q.select();
  if (!q.value) semStatus(semNative() ? "Поиск по смыслу: опишите тему, мысль или вопрос — найдутся заметки, даже если таких слов в них нет." : "Поиск по названиям заметок.");
}
function semClose(){ $("sem").hidden = true; SEM.open = false; R.hits = null; R.semSel = null; R.focusTo = null; changedFrame(); }
function semStatus(t){ $("semStatus").textContent = t || ""; }
function semQuery(){
  const q = $("semQ").value.trim(); clearTimeout(SEM.timer);
  if (!q) { SEM.items = []; semRender(); R.hits = null; changedFrame(); return; }
  SEM.timer = setTimeout(() => {
    const seq = ++SEM.seq;
    if (semNative()) { semStatus("ищу по смыслу…"); semNative().postMessage({action: "semantic", q, seq}); }
    else semResults(seq, R.nodes.filter(n => displayName(n.id).toLowerCase().includes(q.toLowerCase())).slice(0, 40).map(n => ({path: n.id, excerpt: ""})), "");
  }, 350);
}
function semResults(seq, items, status){
  if (seq !== SEM.seq) return;
  // совпадения по названию: все слова запроса есть в названии заметки (ё = е).
  // Нужны и рядом с поиском по смыслу: только что созданную заметку DigUp ещё не проиндексировал.
  const norm = s => s.toLowerCase().replace(/ё/g, "е");
  const words = norm($("semQ").value).split(/[^\\p{L}\\p{N}]+/u).filter(w => w.length > 1);
  const byTitle = words.length ? R.nodes.filter(n => n.type !== "unresolved" && n.type !== "tag" &&
    words.every(w => norm(displayName(n.id)).includes(w))).map(n => ({path: n.id, excerpt: ""})) : [];
  if (items === null) items = byTitle.slice(0, 40);   // поиск по смыслу недоступен: только по названиям
  else {
    const have = new Set(items.map(it => it.path));
    items = byTitle.filter(it => !have.has(it.path)).slice(0, 5).concat(items);
  }
  SEM.items = (items || []).filter(it => R.lookup[it.path]);
  semStatus(status || (SEM.items.length ? "" : "ничего не нашлось"));
  SEM.sel = SEM.items.length ? 0 : -1;
  R.hits = SEM.items.length ? new Set(SEM.items.map(it => it.path)) : null;
  semRender(); semFitHits(); changedFrame();
}
function semRender(){
  $("semList").innerHTML = SEM.items.map((it, i) => {
    const t = typeOf(it.path), c = typeColor(t) || "var(--graph-node)";
    return `<div class="sem-item ${i === SEM.sel ? "on" : ""}" data-i="${i}"><div class="t"><span class="dot" style="background:${c}"></span>${escapeHtml(displayName(it.path))}<span class="ty">${escapeHtml(t)}</span></div>${it.excerpt ? `<div class="x">${escapeHtml(it.excerpt)}</div>` : ""}</div>`;
  }).join("");
  const on = $("semList").querySelector(".on"); if (on) on.scrollIntoView({block: "nearest"});
  R.semSel = SEM.sel >= 0 ? R.lookup[SEM.items[SEM.sel].path] : null;
}
function semFitHits(){
  const ns = SEM.items.map(it => R.lookup[it.path]).filter(Boolean); if (!ns.length) return;
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const n of ns) { x0 = Math.min(x0, n.x); x1 = Math.max(x1, n.x); y0 = Math.min(y0, n.y); y1 = Math.max(y1, n.y); }
  const r = Math.max(x1 - x0, y1 - y0) / 2 + 120;
  R.targetScale = Math.min(1.2, Math.max(1/128, 0.42 * Math.min(R.w, R.h) / r)); R.zoomX = R.zoomY = null;
  R.focusTo = {x: (x0 + x1) / 2, y: (y0 + y1) / 2}; R.autoFit = false;
}
function semPick(i, open){
  if (i < 0 || i >= SEM.items.length) return;
  SEM.sel = i; semRender();
  const n = R.lookup[SEM.items[i].path]; if (!n) return;
  R.focusTo = n; R.targetScale = Math.max(R.scale, 0.9); R.zoomX = R.zoomY = null; R.autoFit = false; changedFrame();
  if (open) { const h = semNative(); if (h) h.postMessage({action: "open", path: n.id, reveal: false}); }
}
$("semQ").addEventListener("input", semQuery);
$("semQ").addEventListener("keydown", e => {
  if (e.key === "ArrowDown") { e.preventDefault(); semPick(Math.min(SEM.items.length - 1, SEM.sel + 1)); }
  else if (e.key === "ArrowUp") { e.preventDefault(); semPick(Math.max(0, SEM.sel - 1)); }
  else if (e.key === "Enter") { e.preventDefault(); semPick(SEM.sel, true); }
  else if (e.key === "Escape") { e.preventDefault(); semClose(); }
});
$("semList").addEventListener("click", e => { const el = e.target.closest(".sem-item"); if (el) semPick(+el.dataset.i, false); });
$("semList").addEventListener("dblclick", e => { const el = e.target.closest(".sem-item"); if (el) semPick(+el.dataset.i, true); });
window.addEventListener("keydown", e => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); SEM.open ? semClose() : semOpen(); } else if (e.key === "Escape" && SEM.open) semClose(); });

window.ObsidianGraph = { load, openSemantic: semOpen, toggleSemantic(){ SEM.open ? semClose() : semOpen(); }, closeSemantic: semClose, semanticResults: semResults,""")

# ---------- поиск по смыслу: результаты уезжают в колонку слева, камера — в свободную середину ----------
rep(".sem-box{pointer-events:auto;", ".sem-box{pointer-events:auto;display:flex;flex-direction:column;")
rep("#sem[hidden]{display:none}", """#sem[hidden]{display:none}
#sem.docked{justify-content:flex-start;padding:12px}
#sem.docked .sem-box{width:min(360px,34vw);min-width:300px;height:calc(100vh - 24px)}
#sem.docked #semQ{font-size:16px}
#sem.docked #semList{max-height:none;flex:1}
#sem.docked .sem-item .x{-webkit-line-clamp:3}""")
rep("""  semRender(); semFitHits(); changedFrame();
}""", """  $("sem").classList.toggle("docked", SEM.items.length > 0);
  semRender(); requestAnimationFrame(() => { semFitHits(); changedFrame(); });
}""")
rep("""function semClose(){ $("sem").hidden = true;""", """function semClose(){ $("sem").classList.remove("docked"); $("sem").hidden = true;""")
# свободная часть экрана: между колонкой результатов и панелью настроек
rep("""function semFitHits(){""", """function freeArea(){
  let l = 0, r = R.w;
  if (SEM.open && $("sem").classList.contains("docked")) l = Math.min(R.w * 0.34, 360) + 24;
  const pn = $("panel"); if (pn && !pn.classList.contains("closed")) r = Math.min(r, pn.getBoundingClientRect().left - 12);
  if (r - l < 200) { l = 0; r = R.w; }
  return {cx: (l + r) / 2, w: r - l};
}
function semFitHits(){""")
rep("""  R.targetScale = Math.min(1.2, Math.max(1/128, 0.42 * Math.min(R.w, R.h) / r)); R.zoomX = R.zoomY = null;""",
    """  R.targetScale = Math.min(1.2, Math.max(1/128, 0.42 * Math.min(freeArea().w, R.h) / r)); R.zoomX = R.zoomY = null;""")
rep("""    const f = R.focusTo, tx = R.w / 2 - f.x * R.scale, ty = R.h / 2 - f.y * R.scale;""",
    """    const f = R.focusTo, tx = freeArea().cx - f.x * R.scale, ty = R.h / 2 - f.y * R.scale;""")
# зум при перелёте держит точку в центре свободной части, а не всего окна
rep("""  R.focusTo = n; R.targetScale = Math.max(R.scale, 0.9); R.zoomX = R.zoomY = null; R.autoFit = false; changedFrame();""",
    """  R.focusTo = n; R.targetScale = Math.max(R.scale, 0.9); R.zoomX = freeArea().cx; R.zoomY = R.h / 2; R.autoFit = false; changedFrame();""")
rep("""  R.focusTo = {x: (x0 + x1) / 2, y: (y0 + y1) / 2}; R.autoFit = false;""",
    """  R.focusTo = {x: (x0 + x1) / 2, y: (y0 + y1) / 2}; R.zoomX = freeArea().cx; R.zoomY = R.h / 2; R.autoFit = false;""")
# пульсирующее кольцо вокруг выбранного в поиске узла
rep("""  // подписи
  ctx.textAlign = "center";""", """  if (R.semSel && SEM.open) {
    const n = R.semSel, t = (performance.now() % 1600) / 1600, r0 = nodeSize(n) * nodeScale;
    ctx.globalAlpha = 0.9 * (1 - t); ctx.strokeStyle = R.colors.highlight; ctx.lineWidth = 2.5 / s;
    ctx.beginPath(); ctx.arc(n.x, n.y, r0 + (6 + 26 * t) / s, 0, Math.PI * 2); ctx.stroke();
    ctx.globalAlpha = 1; ctx.lineWidth = 3 / s; ctx.beginPath(); ctx.arc(n.x, n.y, r0 + 4 / s, 0, Math.PI * 2); ctx.stroke();
    animating = true;
  }
  // подписи
  ctx.textAlign = "center";""")

# ---------- поиск: строка «Общий вид» над результатами, свободный зум ----------
rep(".sem-item.on{", """.sem-all{display:flex;align-items:center;gap:8px;font-weight:600;color:var(--text);border:1px dashed var(--border);margin:2px 0 6px}
.sem-all .n{margin-left:auto;font-weight:400;color:var(--muted);font-size:11px}
.sem-item.on{""")
rep("""  SEM.sel = SEM.items.length ? 0 : -1;""", """  SEM.sel = -1;   // сначала общий вид: все найденные сразу""")
rep("""function semRender(){
  $("semList").innerHTML = SEM.items.map((it, i) => {""", """function semRender(){
  const all = SEM.items.length ? `<div class="sem-item sem-all ${SEM.sel === -1 ? "on" : ""}" data-i="-1">◎ Общий вид<span class="n">все найденные: ${SEM.items.length} · ↑</span></div>` : "";
  $("semList").innerHTML = all + SEM.items.map((it, i) => {""")
rep("""function semPick(i, open){
  if (i < 0 || i >= SEM.items.length) return;""", """function semPick(i, open){
  if (i === -1 && SEM.items.length) { SEM.sel = -1; semRender(); semFitHits(); changedFrame(); return; }
  if (i < 0 || i >= SEM.items.length) return;""")
rep("""  else if (e.key === "ArrowUp") { e.preventDefault(); semPick(Math.max(0, SEM.sel - 1)); }""",
    """  else if (e.key === "ArrowUp") { e.preventDefault(); semPick(Math.max(-1, SEM.sel - 1)); }""")
# колесо и перетаскивание отменяют перелёт камеры — можно спокойно приближать и двигать самому
rep("""  R.autoFit = false; R.targetScale *= Math.pow(1.5, -d / 120);""", """  R.autoFit = false; R.focusTo = null; R.targetScale *= Math.pow(1.5, -d / 120);""")
rep("""    else { R.autoFit = false; R.panX = down.panX + dx; R.panY = down.panY + dy; }""", """    else { R.autoFit = false; R.focusTo = null; R.panX = down.panX + dx; R.panY = down.panY + dy; }""")

# ---------- поиск: стрелки и Enter работают, где бы ни был фокус; после клика по списку фокус возвращается в строку ----------
rep("""$("semQ").addEventListener("keydown", e => {
  if (e.key === "ArrowDown")""", """function semKeys(e){
  if (!SEM.open) return false;
  if (e.key === "ArrowDown")""")
rep("""  else if (e.key === "Escape") { e.preventDefault(); semClose(); }
});""", """  else if (e.key === "Escape") { e.preventDefault(); semClose(); }
  else return false;
  return true;
}
document.addEventListener("keydown", e => {
  if (!SEM.open) return;
  const t = e.target; if (t && t !== $("semQ") && (t.tagName === "INPUT" || t.tagName === "SELECT" || t.tagName === "TEXTAREA")) return;
  if (semKeys(e)) { e.stopImmediatePropagation(); return; }
  // после клика по графу печать снова идёт в строку поиска
  if (t !== $("semQ") && e.key.length === 1 && !e.metaKey && !e.ctrlKey && !e.altKey) $("semQ").focus({preventScroll: true});
}, true);""")
rep("""$("semList").addEventListener("click", e => { const el = e.target.closest(".sem-item"); if (el) semPick(+el.dataset.i, false); });""",
    """$("semList").addEventListener("click", e => { const el = e.target.closest(".sem-item"); if (el) { semPick(+el.dataset.i, false); $("semQ").focus({preventScroll: true}); } });""")

# ---------- след открытых заметок, возврат к последней, подсветка связей при наведении на результат ----------
rep('<div id="info"></div>', '<div id="info"></div>\n<div id="trail" hidden></div>')
rep('#info{', """#trail{position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:4;display:flex;align-items:center;gap:4px;max-width:min(62vw,820px);padding:5px 6px 5px 12px;background:color-mix(in srgb,var(--panel) 92%,transparent);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1px solid var(--border);border-radius:999px;box-shadow:0 8px 24px rgba(0,0,0,.18);font-size:12px;overflow:hidden}
#trail[hidden]{display:none}
#trail .lbl{color:var(--muted);margin-right:4px;white-space:nowrap}
#trail .chip{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:180px;padding:3px 9px;border-radius:999px;cursor:pointer;color:var(--text)}
#trail .chip:hover{background:color-mix(in srgb,var(--graph-highlight) 14%,transparent)}
#trail .chip.last{background:color-mix(in srgb,var(--graph-highlight) 22%,transparent);color:var(--graph-highlight);font-weight:600}
#trail .sep{color:var(--muted);opacity:.6}
#trail .x{margin-left:4px;width:22px;height:22px;display:flex;align-items:center;justify-content:center;border-radius:50%;cursor:pointer;color:var(--muted);flex:none}
#trail .x:hover{background:var(--border);color:var(--text)}
#info{""")

# рисование: тропинка между открытыми заметками, кольца, маяк при возвращении
rep("""  // подписи
  ctx.textAlign = "center";""", """  if (TRAIL.ids.length) {
    const pts = TRAIL.ids.map(id => R.lookup[id]).filter(Boolean), now = performance.now(), beacon = now < TRAIL.beaconUntil;
    ctx.strokeStyle = R.colors.highlight;
    if (pts.length > 1) {
      ctx.save(); ctx.globalAlpha = 0.6; ctx.lineWidth = 2 / s; ctx.setLineDash([7 / s, 6 / s]);
      if (beacon) ctx.lineDashOffset = -(now / 50) / s;
      ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.stroke(); ctx.restore();
    }
    pts.forEach((p, i) => { const last = i === pts.length - 1, r0 = nodeSize(p) * nodeScale;
      ctx.globalAlpha = last ? 1 : 0.55; ctx.lineWidth = (last ? 3 : 1.8) / s;
      ctx.beginPath(); ctx.arc(p.x, p.y, r0 + (last ? 5 : 3.5) / s, 0, Math.PI * 2); ctx.stroke(); });
    const lastN = pts[pts.length - 1];
    if (lastN && beacon) {
      const r0 = nodeSize(lastN) * nodeScale;
      for (const off of [0, 0.5]) { const t = ((now / 1300) + off) % 1; ctx.globalAlpha = 0.8 * (1 - t); ctx.lineWidth = 3 / s;
        ctx.beginPath(); ctx.arc(lastN.x, lastN.y, r0 + (8 + 60 * t) / s, 0, Math.PI * 2); ctx.stroke(); }
      animating = true;
    }
    ctx.globalAlpha = 1;
  }
  // подписи
  ctx.textAlign = "center";""")
rep("""    const isHl = n === hl || n === R.semSel; let a = isHl ? 1 : textAlpha * n.fade;""",
    """    const isHl = n === hl || n === R.semSel; let a = (isHl || n.id === TRAIL.last) ? 1 : textAlpha * n.fade;
    if (hl && n !== hl && hl.weight <= 40 && (n.forward[hl.id] || n.reverse[hl.id])) a = Math.max(a, 0.85 * n.fade);""")
# указатель у края, если подсвеченная заметка за пределами экрана
rep("""  ctx.globalAlpha = 1;
  if (animating) R.idle = 0;""", """  ctx.globalAlpha = 1;
  if (hl) {
    const sx = hl.x * s + R.panX, sy = hl.y * s + R.panY, fa = freeArea();
    const L = fa.cx - fa.w / 2 + 28, Rr = fa.cx + fa.w / 2 - 28, T = 28, B = R.h - 40;
    if (sx < L || sx > Rr || sy < T || sy > B) {
      const cx = Math.min(Rr, Math.max(L, sx)), cy = Math.min(B, Math.max(T, sy)), ang = Math.atan2(sy - cy, sx - cx);
      ctx.setTransform(R.dpr, 0, 0, R.dpr, 0, 0); ctx.globalAlpha = 1; ctx.fillStyle = R.colors.highlight;
      ctx.beginPath(); ctx.arc(cx, cy, 7, 0, Math.PI * 2); ctx.fill();
      ctx.save(); ctx.translate(cx, cy); ctx.rotate(ang); ctx.beginPath(); ctx.moveTo(18, 0); ctx.lineTo(9, -6); ctx.lineTo(9, 6); ctx.closePath(); ctx.fill(); ctx.restore();
      ctx.font = "600 12px ui-sans-serif,-apple-system,system-ui,sans-serif"; ctx.textBaseline = "middle";
      const t = displayName(hl.id), dx = -Math.cos(ang), dy = -Math.sin(ang);   // подпись — внутрь экрана, от стрелки
      ctx.textAlign = Math.abs(dx) < 0.35 ? "center" : (dx > 0 ? "left" : "right");
      ctx.fillStyle = R.colors.text; ctx.fillText(t.length > 40 ? t.slice(0, 39) + "…" : t, cx + dx * 16, cy + dy * 18);
    }
  }
  if (animating) R.idle = 0;""")

# открытие заметки кладёт её в след
rep("""  if (native) { native.postMessage({action: "open", path, reveal: !!(e.metaKey || e.altKey)});""",
    """  if (native) { native.postMessage({action: "open", path, reveal: !!(e.metaKey || e.altKey)}); if (!(e.metaKey || e.altKey)) trailAdd(path);""")
rep("""  if (open) { const h = semNative(); if (h) h.postMessage({action: "open", path: n.id, reveal: false}); }""",
    """  if (open) { const h = semNative(); if (h) { h.postMessage({action: "open", path: n.id, reveal: false}); trailAdd(n.id); } }""")
# наведение на результат поиска — подсветка узла и его связей
rep("""$("semList").addEventListener("dblclick",""", """$("semList").addEventListener("mouseover", e => { const el = e.target.closest(".sem-item"); const it = el && SEM.items[+el.dataset.i]; const n = it ? R.lookup[it.path] : null; if (n !== R.hover) { R.hover = n; changedFrame(); } });
$("semList").addEventListener("mouseleave", () => { if (R.hover) { R.hover = null; changedFrame(); } });
$("semList").addEventListener("dblclick",""")

rep("""window.ObsidianGraph = { load,""", """/* ---- след: какие заметки открывали и в каком порядке ---- */
const TRAIL = {ids: [], last: null, beaconUntil: 0, pending: false};
const trailKey = () => "graf-trail:" + ((RAW && (RAW.root || RAW.title)) || "");
function trailSave(){ try { localStorage.setItem(trailKey(), JSON.stringify(TRAIL.ids)); } catch (_) {} }
function trailLoad(){ try { TRAIL.ids = JSON.parse(localStorage.getItem(trailKey()) || "[]").filter(id => RAW.files.some(f => f.path === id)); } catch (_) { TRAIL.ids = []; } TRAIL.last = TRAIL.ids[TRAIL.ids.length - 1] || null; trailRender(); }
function trailAdd(id){
  TRAIL.ids = TRAIL.ids.filter(x => x !== id); TRAIL.ids.push(id); if (TRAIL.ids.length > 8) TRAIL.ids.shift();
  TRAIL.last = id; TRAIL.pending = true; trailSave(); trailRender(); changedFrame();
}
function trailRender(){
  const box = $("trail"); box.hidden = !TRAIL.ids.length; if (!TRAIL.ids.length) return;
  box.innerHTML = `<span class="lbl">Путь</span>` + TRAIL.ids.map((id, i) =>
    `${i ? '<span class="sep">›</span>' : ""}<span class="chip ${i === TRAIL.ids.length - 1 ? "last" : ""}" data-id="${escapeHtml(id)}" title="${escapeHtml(displayName(id))} · клик: показать, двойной клик: открыть">${escapeHtml(displayName(id))}</span>`).join("") +
    `<span class="x" title="Очистить путь">✕</span>`;
}
function trailFly(id, beacon = 2200){
  const n = R.lookup[id]; if (!n) return;
  R.focusTo = n; R.targetScale = Math.max(R.scale, 0.75); R.zoomX = freeArea().cx; R.zoomY = R.h / 2; R.autoFit = false;
  TRAIL.beaconUntil = performance.now() + beacon; changedFrame();
}
$("trail").addEventListener("click", e => {
  if (e.target.closest(".x")) { TRAIL.ids = []; TRAIL.last = null; trailSave(); trailRender(); changedFrame(); return; }
  const c = e.target.closest(".chip"); if (c) trailFly(c.dataset.id);
});
$("trail").addEventListener("dblclick", e => { const c = e.target.closest(".chip"); const h = semNative(); if (c && h) { h.postMessage({action: "open", path: c.dataset.id, reveal: false}); trailAdd(c.dataset.id); } });
$("trail").addEventListener("mouseover", e => { const c = e.target.closest(".chip"); const n = c ? R.lookup[c.dataset.id] : null; if (n !== R.hover) { R.hover = n; changedFrame(); } });
$("trail").addEventListener("mouseleave", () => { if (R.hover) { R.hover = null; changedFrame(); } });
// вернулись в окно после открытия заметки — камера прилетает к ней, заметка пульсирует
function onReturn(){ if (!TRAIL.pending || !TRAIL.last) return; TRAIL.pending = false; setTimeout(() => trailFly(TRAIL.last, 2800), 120); }
window.addEventListener("focus", onReturn);

window.ObsidianGraph = { load, onReturn,""")
# при загрузке папки — восстановить её путь
rep("""  syncUI(); applyForces(); render(); if (RAW) { R.lastRadius = 0; fitView(true); R.autoFit = true; }""",
    """  syncUI(); applyForces(); render(); if (RAW) { R.lastRadius = 0; fitView(true); R.autoFit = true; trailLoad(); }""")

# ---------- возврат из Tolaria: тот же ракурс, что был до клика; заметка только пульсирует ----------
rep("""  TRAIL.last = id; TRAIL.pending = true; trailSave(); trailRender(); changedFrame();""",
    """  TRAIL.last = id; TRAIL.pending = true; TRAIL.view = {s: R.targetScale, x: R.panX, y: R.panY, w: R.w, h: R.h};
  trailSave(); trailRender(); changedFrame();""")
rep("""function onReturn(){ if (!TRAIL.pending || !TRAIL.last) return; TRAIL.pending = false; setTimeout(() => trailFly(TRAIL.last, 2800), 120); }""",
    """function onReturn(){
  if (!TRAIL.pending || !TRAIL.last) return; TRAIL.pending = false;
  const v = TRAIL.view;
  if (v) {   // ракурс как до клика (поправка, если окно поменяло размер)
    R.focusTo = null; R.autoFit = false; R.zoomX = R.zoomY = null;
    R.scale = R.targetScale = v.s; R.panX = v.x + (R.w - v.w) / 2; R.panY = v.y + (R.h - v.h) / 2;
  }
  TRAIL.beaconUntil = performance.now() + 2800; changedFrame();
}""")
# клик по названию в строке «Путь» — подлёт без приближения, масштаб остаётся вашим
rep("""  R.focusTo = n; R.targetScale = Math.max(R.scale, 0.75); R.zoomX = freeArea().cx; R.zoomY = R.h / 2; R.autoFit = false;
  TRAIL.beaconUntil = performance.now() + beacon; changedFrame();""",
    """  R.focusTo = n; R.targetScale = R.scale; R.zoomX = R.zoomY = null; R.autoFit = false;
  TRAIL.beaconUntil = performance.now() + beacon; changedFrame();""")

# ---------- пульс для отладки (только в приложении при GRAF_PULSE) ----------
rep("""window.ObsidianGraph = { load,""", """let PULSE = {frames: 0, ticks: 0, renders: 0, updates: 0};
window.__pulse = () => { const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph; if (!h) return;
  let last = performance.now();
  setInterval(() => { const now = performance.now(); h.postMessage({action: "log", text: JSON.stringify(Object.assign({dt: Math.round(now - last), alpha: +sim.alpha.toFixed(3), scale: +R.scale.toFixed(3), nodes: R.nodes.length}, PULSE))}); last = now; PULSE = {frames: 0, ticks: 0, renders: 0, updates: 0}; }, 1000); };
window.ObsidianGraph = { load,""")
rep("""function frame(){
  raf = null;""", """function frame(){
  raf = null; PULSE.frames++;""")
rep("""  sim.tick(); changedFrame();""", """  sim.tick(); PULSE.ticks++; changedFrame();""")
rep("""function render(){
  if (!RAW) return;""", """function render(){
  if (!RAW) return; PULSE.renders++; PULSE.from = (new Error().stack || "").split("\\n").slice(1, 4).join(" < ");""")
rep("""function update(raw){ RAW = raw;""", """function update(raw){ PULSE.updates++; RAW = raw;""")

# ---------- физика ровно 60 шагов в секунду: время шага вычитается из паузы ----------
rep("""  sim.tick(); PULSE.ticks++; changedFrame();
  simTimer = setTimeout(simLoop, 1000 / 60);""", """  const t0 = performance.now();
  sim.tick(); PULSE.ticks++; changedFrame();
  simTimer = setTimeout(simLoop, Math.max(0, 1000 / 60 - (performance.now() - t0)));""")

# ---------- противоречия (тип «Противоречие», поле conflicts от Scanner) ----------
rep('    <details id="typesBox" open hidden><summary>Типы</summary>', '''    <details id="confBox" open hidden><summary>Противоречия</summary>
      <div class="row"><label>Показывать противоречия</label><input id="showConflicts" type="checkbox"></div>
      <div class="row"><label>Показывать решенные</label><input id="showResolvedConflicts" type="checkbox"></div>
      <div id="conflicts"></div>
    </details>
    <details id="typesBox" open hidden><summary>Типы</summary>''')
rep('#types{max-height:240px;overflow:auto;margin-top:4px}', '''#types{max-height:240px;overflow:auto;margin-top:4px}
#conflicts{max-height:200px;overflow:auto;margin-top:4px}
.conf{display:flex;align-items:flex-start;gap:7px;padding:3px 4px;border-radius:5px;cursor:pointer;user-select:none;line-height:1.3}
.conf:hover{background:color-mix(in srgb,#ef4444 10%,transparent)}
.conf.on{background:color-mix(in srgb,#ef4444 20%,transparent)}
.conf .dot{width:9px;height:9px;border-radius:50%;flex:none;margin-top:3px;background:#ef4444}
.conf .n{margin-left:auto;color:var(--muted);font-size:11px;white-space:nowrap;padding-left:6px}
.conf.done{opacity:.45}
.conf.done .dot{background:#9ca3af}''')
rep('colorByType:false, hiddenTypes:[], timelapseSpeed:"mid"',
    'colorByType:false, hiddenTypes:[], timelapseSpeed:"mid", showConflicts:true, showResolvedConflicts:false')
rep('const typeColor = t => TYPE_COLOR[t || "Без типа"] || null;', '''const typeColor = t => TYPE_COLOR[t || "Без типа"] || null;
let CONFLICTS = [], CONF_BY_NOTE = {};
const confOpen = c => !c.status || c.status.toLowerCase().replace(/ё/g, "е") === "открыто";
function indexConflicts(){
  CONFLICTS = (RAW && Array.isArray(RAW.conflicts)) ? RAW.conflicts.filter(c => c && Array.isArray(c.between)) : []; CONF_BY_NOTE = {};
  for (const c of CONFLICTS) if (confOpen(c)) for (const p of new Set(c.between)) (CONF_BY_NOTE[p] = CONF_BY_NOTE[p] || []).push(c);
}
const confWord = n => { const a = n % 10, b = n % 100; return n + " " + (a === 1 && b !== 11 ? "противоречие" : a >= 2 && a <= 4 && (b < 12 || b > 14) ? "противоречия" : "противоречий"); };''')
rep('''function indexTypes(){
  TYPE_LIST = []; TYPE_COLOR = {};''', '''function indexTypes(){
  indexConflicts();
  TYPE_LIST = []; TYPE_COLOR = {};''')
# поиск conflict: — только заметки с открытыми противоречиями
rep('''      if (t.startsWith("type:")) return typeOf(path).toLowerCase().includes(t.slice(5));''',
    '''      if (t.startsWith("conflict:")) return !!CONF_BY_NOTE[path];
      if (t.startsWith("type:")) return typeOf(path).toLowerCase().includes(t.slice(5));''')
# линии: красный пунктир напрямую между заметками, толщина по важности; внутри одной заметки — только значок
rep('''  for (const b of [...batches.values()].sort((x, y) => x.h - y.h)) { ctx.globalAlpha = b.a; ctx.strokeStyle = b.h ? R.colors.highlight : R.colors.line; ctx.stroke(b.p); }''',
    '''  for (const b of [...batches.values()].sort((x, y) => x.h - y.h)) { ctx.globalAlpha = b.a; ctx.strokeStyle = b.h ? R.colors.highlight : R.colors.line; ctx.stroke(b.p); }
  if (opt.showConflicts && CONFLICTS.length) {
    ctx.save();
    for (const c of CONFLICTS) {
      const open = confOpen(c); if (!open && !opt.showResolvedConflicts) continue;
      const ids = [...new Set(c.between)], sel = R.confSel === c.note;
      const w = ({"высокая": 4, "средняя": 2.5, "низкая": 1.5}[(c.severity || "").toLowerCase()] || 2.5) * (sel ? 1.6 : 1);
      for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) {
        const a = R.lookup[ids[i]], b = R.lookup[ids[j]]; if (!a || !b) continue;
        const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy), ra = nodeSize(a) * nodeScale, rb = nodeSize(b) * nodeScale;
        if (d <= ra + rb) continue;
        ctx.globalAlpha = sel ? 1 : (hl ? (a === hl || b === hl ? 1 : 0.25) : (R.confSel ? 0.3 : 0.9));
        ctx.strokeStyle = open ? "#ef4444" : "#9ca3af"; ctx.lineWidth = w / s; ctx.setLineDash([8 / s, 6 / s]);
        ctx.beginPath(); ctx.moveTo(a.x + dx * ra / d, a.y + dy * ra / d); ctx.lineTo(b.x - dx * rb / d, b.y - dy * rb / d); ctx.stroke();
      }
    }
    ctx.restore();
  }''')
# значок на узле с открытыми противоречиями: красная обводка и кружок с «!»
rep('''    if (isHl) { const sw = Math.max(1, 1 / s / nodeScale) * nodeScale; ctx.globalAlpha = 1; ctx.strokeStyle = R.colors.circle;''',
    '''    if (opt.showConflicts && CONF_BY_NOTE[n.id]) {
      const sel = R.confSel && CONF_BY_NOTE[n.id].some(c => c.note === R.confSel);
      ctx.globalAlpha = Math.max(n.fade, sel ? 1 : 0); ctx.strokeStyle = "#ef4444"; ctx.lineWidth = (sel ? 3 : 2) / s;
      ctx.beginPath(); ctx.arc(n.x, n.y, r + 2.5 / s, 0, Math.PI * 2); ctx.stroke();
      const br = Math.max(r * 0.42, 5 / s), bx = n.x + r * 0.78, by = n.y - r * 0.78;
      ctx.fillStyle = "#ef4444"; ctx.beginPath(); ctx.arc(bx, by, br, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.font = `700 ${br * 1.5}px ui-sans-serif,-apple-system,system-ui,sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText("!", bx, by + br * 0.05);
    }
    if (isHl) { const sw = Math.max(1, 1 / s / nodeScale) * nodeScale; ctx.globalAlpha = 1; ctx.strokeStyle = R.colors.circle;''')
# подсказка при наведении
rep('''исходящих ${Object.keys(n.forward).length}, входящих ${Object.keys(n.reverse).length}<br>${escapeHtml(n.id)}`;''',
    '''исходящих ${Object.keys(n.forward).length}, входящих ${Object.keys(n.reverse).length}<br>${escapeHtml(n.id)}`;
  if (CONF_BY_NOTE[n.id]) info.innerHTML += `<br><span style="color:#ef4444;font-weight:600">⚠ ${confWord(CONF_BY_NOTE[n.id].length)}</span>`;''')
# панель: блок «Противоречия»
rep('''  renderGroups(); renderTypes(); $("timelapseSpeed").value = opt.timelapseSpeed;''',
    '''  renderGroups(); renderTypes(); renderConflicts(); $("timelapseSpeed").value = opt.timelapseSpeed;''')
rep('''function renderGroups(){''', '''function renderConflicts(){
  const box = $("confBox"); box.hidden = !CONFLICTS.length; if (!CONFLICTS.length) { R.confSel = null; return; }
  $("showConflicts").checked = !!opt.showConflicts; $("showResolvedConflicts").checked = !!opt.showResolvedConflicts;
  if (R.confSel && !CONFLICTS.some(c => c.note === R.confSel)) R.confSel = null;
  const list = CONFLICTS.filter(c => confOpen(c) || opt.showResolvedConflicts)
    .sort((a, b) => confOpen(b) - confOpen(a));
  $("conflicts").innerHTML = list.length ? list.map(c => `<div class="conf ${confOpen(c) ? "" : "done"} ${R.confSel === c.note ? "on" : ""}" data-note="${escapeHtml(c.note)}" title="${escapeHtml(c.between.map(displayName).join(" ↔ "))} · клик: показать, двойной клик: открыть"><span class="dot"></span><span>${escapeHtml(c.title || displayName(c.note))}</span><span class="n">${escapeHtml(confOpen(c) ? (c.severity || "") : (c.status || ""))}</span></div>`).join("")
    : `<div style="color:var(--muted);font-size:12px;padding:3px 4px">Открытых нет</div>`;
}
function confPick(note){
  if (R.confSel === note) { R.confSel = null; R.hits = null; renderConflicts(); changedFrame(); return; }
  const c = CONFLICTS.find(x => x.note === note); if (!c) return;
  R.confSel = note; const ns = [...new Set(c.between)].map(id => R.lookup[id]).filter(Boolean);
  R.hits = ns.length ? new Set(ns.map(n => n.id)) : null; renderConflicts();
  if (ns.length) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const n of ns) { x0 = Math.min(x0, n.x); x1 = Math.max(x1, n.x); y0 = Math.min(y0, n.y); y1 = Math.max(y1, n.y); }
    const r = Math.max(x1 - x0, y1 - y0) / 2 + 160;
    R.targetScale = Math.min(1.5, Math.max(1/128, 0.42 * Math.min(freeArea().w, R.h) / r));
    R.focusTo = {x: (x0 + x1) / 2, y: (y0 + y1) / 2}; R.zoomX = freeArea().cx; R.zoomY = R.h / 2; R.autoFit = false;
  }
  changedFrame();
}
function confClear(){ if (!R.confSel) return; R.confSel = null; R.hits = null; renderConflicts(); changedFrame(); }
function renderGroups(){''')
rep('''$("btnFit").onclick = () => fitView(false);''', '''$("btnFit").onclick = () => fitView(false);
$("showConflicts").onchange = e => { opt.showConflicts = e.target.checked; renderConflicts(); changedFrame(); saveOptions(); };
$("showResolvedConflicts").onchange = e => { opt.showResolvedConflicts = e.target.checked; renderConflicts(); changedFrame(); saveOptions(); };
$("conflicts").addEventListener("click", e => { const el = e.target.closest(".conf"); if (el) confPick(el.dataset.note); });
$("conflicts").addEventListener("dblclick", e => { const el = e.target.closest(".conf"); if (!el) return;
  const path = el.dataset.note, native = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph;
  if (native) { native.postMessage({action: "open", path, reveal: false}); trailAdd(path); }
  else { try { navigator.clipboard.writeText(path); } catch (_) {} info.innerHTML = `<b>${escapeHtml(displayName(path))}</b> · путь скопирован<br>${escapeHtml(path)}`; } });''')
# клик по пустому месту снимает выбор противоречия
rep('''  if (down.click && n) onNodeClick(n, e);''', '''  if (down.click && n) onNodeClick(n, e);
  else if (down.click && !n) confClear();''')
# поиск по смыслу не должен оставлять подсветку выбранного противоречия
rep('''function semClose(){ $("sem").classList.remove("docked");''', '''function semClose(){ R.confSel = null; renderConflicts(); $("sem").classList.remove("docked");''')

# ---------- вид «Мозг» (engine/brain.js, модель в engine/brain-data.js) ----------
rep('</style>', """#stage{z-index:1}
#brain{position:fixed;inset:0;width:100%;height:100%;pointer-events:none}
#brain[hidden],#labels[hidden]{display:none}
#labels{position:fixed;inset:0;overflow:hidden;pointer-events:none;z-index:1;color:var(--text);-webkit-font-smoothing:antialiased}
#labels>div{position:absolute;left:0;top:0;white-space:nowrap}
#labels>div[hidden]{display:none}
#labels .nl{padding:1px 5px;border-radius:5px;background:color-mix(in srgb,var(--bg) 66%,transparent)}
#labels .rl{padding:0 6px;border-radius:6px;box-sizing:border-box}
#labels .rl b,#labels .rl span{display:block;overflow:hidden;text-overflow:ellipsis;line-height:17px}
#labels .rl b{font-size:13.5px;font-weight:600}
#labels .rl span{font-size:12px;font-weight:500}
#labels .rl.l{text-align:right}
body.brain{--bg:#05070d;--panel:#0e121c;--border:#232a3a;--graph-highlight:#ffb547;--graph-circle:#ffb547;--text:#e6ebf7;--muted:#8c97ad;color:var(--text);background:radial-gradient(ellipse 70% 75% at 45% 46%,#121a2c 0%,#090d17 48%,#04060b 100%)}
:root[data-theme="light"] body.brain{--bg:#f3f6fc;--panel:#ffffff;--border:#d9e0ee;--graph-highlight:#c2570c;--graph-circle:#c2570c;--text:#1a2234;--muted:#58647d;background:radial-gradient(ellipse 70% 75% at 45% 46%,#ffffff 0%,#f1f5fc 50%,#e2e9f5 100%)}
</style>""")
rep('<script>\n"use strict";', '<script src="brain-data.js"></script>\n<script src="brain.js"></script>\n<script>\n"use strict";')
rep('      <div class="row"><label>Вид</label><select id="mode"', """      <div class="row"><label>Форма</label><select id="shape" style="width:150px" title="⌘B"><option value="brain">Мозг</option><option value="flat">Плоский граф</option></select></div>
      <div class="row"><label>Тема</label><select id="theme" style="width:150px"><option value="auto">Как в системе</option><option value="light">Светлая</option><option value="dark">Темная</option></select></div>
      <div class="row"><label>Вид</label><select id="mode\"""")
rep('    <details open><summary>Фильтры</summary>', """    <details id="brainBox" open hidden><summary>Мозг</summary>
      <div class="row"><label>Плотность ткани</label><input id="brainSolid" type="range" min="0" max="1" step="0.01"></div>
      <div class="row"><label>Медленно вращать</label><input id="brainSpin" type="checkbox"></div>
      <div class="row"><label>Импульсы по связям</label><input id="brainPulse" type="checkbox"></div>
      <div class="row"><label>Названия областей</label><input id="brainLabels" type="checkbox"></div>
    </details>
    <details open><summary>Фильтры</summary>""")
rep('<details><summary>Силы</summary>', '<details id="forcesBox"><summary>Силы</summary>')
rep('timelapseSpeed:"mid"', 'timelapseSpeed:"mid", shape:"brain", theme:"auto", brainSolid:0, brainSpin:true, brainPulse:false, brainLabels:true')
# настройки, которые Ералы подобрал и утвердил: кнопка сброса возвращает к ним
rep('textFadeMultiplier:0, nodeSizeMultiplier:1, lineSizeMultiplier:1', 'textFadeMultiplier:-0.4, nodeSizeMultiplier:0.48, lineSizeMultiplier:0.1')
rep('colorByType:false', 'colorByType:true')
rep('const cs = getComputedStyle(document.documentElement)', 'const cs = getComputedStyle(document.body)')
# физика плоского графа в этом виде не нужна
rep('  simTimer = null;\n', '  simTimer = null; if (BRAIN.on()) { sim.alpha = 0; return; }\n')
# в «Мозге» участки типов читаются только в цвете: при первом запуске включаем «Цвета по типам» один раз
rep('let saveTimer = null;\n', 'if (!opt.brainSeen) { opt.brainSeen = true; opt.colorByType = true; }\nlet saveTimer = null;\n')
rep('  // плавный зум (spec §9)\n', '  if (BRAIN.on()) BRAIN.step();\n  // плавный зум (spec §9)\n')
rep('function draw(){\n', 'function draw(){\n  if (BRAIN.on()) return BRAIN.draw();\n')
rep('function pick(sx, sy){\n', 'function pick(sx, sy){\n  if (BRAIN.on()) return BRAIN.pick(sx, sy);\n')
rep('function fitView(estimate, quiet){\n', 'function fitView(estimate, quiet){\n  if (BRAIN.on()) return BRAIN.fit();\n')
rep('  if (changed) sim.kick(0.3);\n', '  BRAIN.data();\n  if (changed && !BRAIN.on()) sim.kick(0.3);\n')
rep('  if (n) R.drag = n; canvas', '  if (n && !BRAIN.on()) R.drag = n; canvas')
rep('    else { R.autoFit = false; R.focusTo = null; R.panX = down.panX + dx;', '    else if (BRAIN.on()) { if (!down.click) BRAIN.drag(down, dx, dy, e); }\n    else { R.autoFit = false; R.focusTo = null; R.panX = down.panX + dx;')
rep('  const n = pick(P.x, P.y);\n  if (n !== R.hover)', '  BRAIN.touch();\n  const n = pick(P.x, P.y);\n  if (n !== R.hover)')
rep('  R.autoFit = false; R.focusTo = null; R.targetScale *= Math.pow(1.5, -d / 120);', '  R.autoFit = false; R.focusTo = null; R.targetScale *= Math.pow(1.5, -d / 120);\n  if (BRAIN.on()) { BRAIN.touch(); BRAIN.userView = R.targetScale > BRAIN.fitScale() * 1.15; }')
rep('  // держим центр мира в центре окна при любом изменении размера\n', '  if (BRAIN.on() && !BRAIN.userView && oldW) { BRAIN.fit(); R.scale = R.targetScale; BRAIN.fit(); return; }\n  // держим центр мира в центре окна при любом изменении размера\n')
rep('  R.confSel = note; const ns = [...new Set(c.between)].map(id => R.lookup[id]).filter(Boolean);\n  R.hits = ns.length ? new Set(ns.map(n => n.id)) : null; renderConflicts();\n',
    '  R.confSel = note; const ns = [...new Set(c.between)].map(id => R.lookup[id]).filter(Boolean);\n  R.hits = ns.length ? new Set(ns.map(n => n.id)) : null; renderConflicts();\n  if (ns.length && BRAIN.on()) { BRAIN.show(ns); return; }\n')
rep('const ns = SEM.items.map(it => R.lookup[it.path]).filter(Boolean); if (!ns.length) return;\n', 'const ns = SEM.items.map(it => R.lookup[it.path]).filter(Boolean); if (!ns.length) return;\n  if (BRAIN.on()) { BRAIN.show(ns); return; }\n')
rep('function semClose(){ R.confSel', 'function semClose(){ if (BRAIN.on()) requestAnimationFrame(() => BRAIN.fit()); R.confSel')
rep('· исходящих ${Object.keys(n.forward).length}', '${BRAIN.on() && n.b && n.b.reg >= 0 ? " · " + BRAIN.M.names[n.b.reg] : ""} · исходящих ${Object.keys(n.forward).length}')
rep('  $("search").value = opt.search; $("mode").value', '  $("theme").value = opt.theme; $("shape").value = BRAIN.on() ? "brain" : "flat"; $("brainSolid").value = opt.brainSolid; for (const k of ["brainSpin", "brainPulse", "brainLabels"]) $(k).checked = !!opt[k];\n  $("search").value = opt.search; $("mode").value')
rep('$("btnFit").onclick', '''$("theme").onchange = e => BRAIN.setTheme(e.target.value);
$("shape").onchange = e => BRAIN.toggle(e.target.value);
$("brainSolid").oninput = e => { opt.brainSolid = +e.target.value; changedFrame(); saveOptions(); };
for (const k of ["brainSpin", "brainPulse", "brainLabels"]) $(k).onchange = e => { opt[k] = e.target.checked; BRAIN.lastTouch = 0; changedFrame(); saveOptions(); };
$("btnFit").onclick''')
rep('$("btnToggle").onclick = () => $("panel").classList.toggle("closed");', '$("btnToggle").onclick = () => { $("panel").classList.toggle("closed"); if (BRAIN.on() && !BRAIN.userView) BRAIN.fit(); };')
rep('const keep = {mode: opt.mode, localFile: opt.localFile};', 'const keep = {mode: opt.mode, localFile: opt.localFile, shape: opt.shape, theme: opt.theme};')
rep('  syncUI(); applyForces(); render(); if (RAW) { R.lastRadius = 0;', '  BRAIN.layout(true); BRAIN.apply();\n  syncUI(); applyForces(); render(); if (RAW) { R.lastRadius = 0;')
rep('fitView(true); R.autoFit = true; trailLoad();', 'fitView(true); R.autoFit = !BRAIN.on(); trailLoad();')
rep('RAW = raw; indexTypes(); $("localFile").innerHTML = ""; syncUI(); render(); }', 'RAW = raw; indexTypes(); BRAIN.layout(false); $("localFile").innerHTML = ""; syncUI(); render(); }')
rep('window.ObsidianGraph = { load,', 'window.ObsidianGraph = { load, toggleShape: v => BRAIN.toggle(v), setTheme: v => BRAIN.setTheme(v, true),')
rep('readColors(); resize(); load(RAW);', 'try { BRAIN.init(); } catch (e) { console.error("вид «Мозг» недоступен:", e); BRAIN.ready = false; }\nBRAIN.theme(); BRAIN.tellTheme(); resize(); load(RAW);')

rep('addEventListener("change", () => { readColors(); changedFrame(); });', 'addEventListener("change", () => { BRAIN.theme(); BRAIN.data(); changedFrame(); });')

# ========== типы и единственные точки входа: на них держатся проверки из checks/ ==========
# ---------- состояние страницы с типами (см. checks/types.d.ts) ----------
rep('let RAW = /*GRAPH_DATA*/null;', '/** @type {RawGraph | null} */\nlet RAW = /*GRAPH_DATA*/null;')
rep('const DEFAULTS = {', '/** @type {Options} */\nconst DEFAULTS = {')
rep('const sim = {\n', '/** @type {Simulation} */\nconst sim = {\n')
rep('const R = {\n', '/** @type {Renderer} */\nconst R = {\n')
rep('const SEM = {seq: 0', '/** @type {SearchState} */\nconst SEM = {seq: 0')
rep('const TRAIL = {ids: []', '/** @type {TrailState} */\nconst TRAIL = {ids: []')
rep('let CONFLICTS = [], CONF_BY_NOTE = {};', '/** @type {Conflict[]} */ let CONFLICTS = [];\n/** @type {Record<string, Conflict[]>} */ let CONF_BY_NOTE = {};')
rep('let TYPE_LIST = [], TYPE_COLOR = {};', '/** @type {{k: TypeKey, n: number}[]} */ let TYPE_LIST = [];\n/** @type {Record<string, string>} */ let TYPE_COLOR = {};')
rep('const canvas = document.getElementById("stage"), ctx = canvas.getContext("2d");',
    'const canvas = /** @type {Live<HTMLCanvasElement>} */ (/** @type {unknown} */ (document.getElementById("stage")));\n'
    'const ctx = /** @type {CanvasRenderingContext2D} */ (canvas.getContext("2d"));')
rep('const info = document.getElementById("info");', 'const info = /** @type {HTMLElement} */ (document.getElementById("info"));')
rep('const $ = id => document.getElementById(id);',
    '/** @type {<K extends keyof PageElements>(id: K) => PageElements[K]} */\nconst $ = id => /** @type {any} */ (document.getElementById(id));')
rep('let down = null;\n', '/** @type {any} */ let down = null;\n')
rep('let raf = null;\n', '/** @type {number | null} */ let raf = null;\n')
rep('let simTimer = null;\n', '/** @type {any} */ let simTimer = null;\n')
rep('let searchTimer = null;\n', '/** @type {any} */ let searchTimer = null;\n')
rep('let saveTimer = null;\n', '/** @type {any} */ let saveTimer = null;\n')

# ---------- приложение: одно место, где берётся мост ----------
rep('const askNative = action => { const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph; if (h) h.postMessage({action}); };\n', '')
rep('$("btnChoose").onclick = () => askNative("choose");', '$("btnChoose").onclick = () => native()?.postMessage({action: "choose"});')
rep('const semNative = () => window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph;\n', '')
rep('const isMd = p =>', 'const native = () => window.webkit?.messageHandlers?.graph;   // приложение; в обычном браузере его нет\nconst isMd = p =>')
rep('semStatus(semNative() ? "Поиск по смыслу: опишите', 'semStatus(native() ? "Поиск по смыслу: опишите')
rep('    if (semNative()) { semStatus("ищу по смыслу…"); semNative().postMessage(', '    const app = native();\n    if (app) { semStatus("ищу по смыслу…"); app.postMessage(')
rep('if (open) { const h = semNative(); if (h) { h.postMessage({action: "open", path: n.id, reveal: false}); trailAdd(n.id); } }',
    'if (open) { const h = native(); if (h) { h.postMessage({action: "open", path: SEM.items[i].path, reveal: false}); trailAdd(SEM.items[i].path); } }')
rep('const c = e.target.closest(".chip"); const h = semNative(); if (c && h) { h.postMessage({action: "open", path: c.dataset.id, reveal: false}); trailAdd(c.dataset.id); } });',
    'const c = e.target.closest(".chip"), id = c && TRAIL.ids.find(x => x === c.dataset.id), h = native(); if (id && h) { h.postMessage({action: "open", path: id, reveal: false}); trailAdd(id); } });')
rep('window.__pulse = () => { const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph; if (!h) return;', 'window.__pulse = () => { const h = native(); if (!h) return;')

# ---------- тип заметки: «Без типа» — такой же ключ, как остальные ----------
rep('const typeOf = p => (RAW && RAW.types && RAW.types[p]) || "";',
    'const typeOf = p => (RAW && RAW.types && RAW.types[p]) || "";\n'
    '// для фильтра, цвета и участка мозга: у заметки без типа тоже есть ключ, иначе она выпадает из «Скрыть»\n'
    'const typeKey = p => /** @type {TypeKey} */ (typeOf(p) || "Без типа");')
rep('const cnt = {}; for (const f of RAW.files) if (isMd(f.path)) { const t = typeOf(f.path) || "Без типа"; cnt[t] = (cnt[t] || 0) + 1; }\n  TYPE_LIST = Object.keys(cnt).sort(',
    'const cnt = {}; for (const f of RAW.files) if (isMd(f.path)) { const t = typeKey(f.path); cnt[t] = (cnt[t] || 0) + 1; }\n  TYPE_LIST = /** @type {TypeKey[]} */ (Object.keys(cnt)).sort(')
rep('const typeColor = t => TYPE_COLOR[t || "Без типа"] || null;', '/** @param {TypeKey} t */\nconst typeColor = t => TYPE_COLOR[t] || null;')
rep('return o.colorByType ? typeColor(typeOf(p)) : null; };', 'return o.colorByType ? typeColor(typeKey(p)) : null; };')
rep('!hidden.has(typeOf(p) || "Без типа")', '!hidden.has(typeKey(p))')
rep('const t = typeOf(it.path), c = typeColor(t) || "var(--graph-node)";', 'const t = typeOf(it.path), c = typeColor(typeKey(it.path)) || "var(--graph-node)";')
rep('if (!el) return; const k = el.dataset.k;\n', 'const k = el && TYPE_LIST.find(t => t.k === el.dataset.k)?.k; if (!k) return;\n')

# ---------- кадры: заказывает только askFrame, поэтому вторая цепочка появиться не может ----------
rep('function changedFrame(){ R.idle = 0; if (!raf) raf = requestAnimationFrame(frame); }',
    '// Единственное место, где заказывают frame(): две цепочки кадров когда-то разогнали граф до 2000 кадров в секунду.\n'
    'function askFrame(){ if (!raf) raf = requestAnimationFrame(frame); }\n'
    'function changedFrame(){ R.idle = 0; askFrame(); }')
rep('  if (R.idle < 60 && !raf) raf = requestAnimationFrame(frame);', '  if (R.idle < 60) askFrame();')
# то же для физики: один таймер, время самого шага вычитается из паузы
rep('  simTimer = setTimeout(simLoop, Math.max(0, 1000 / 60 - (performance.now() - t0)));\n}',
    '  askTick(performance.now() - t0);\n}\n'
    '// Единственное место, где заказывают simLoop(). spent — сколько занял прошлый шаг: без вычета физика идёт медленнее 60 шагов.\n'
    '/** @param {number} spent */\n'
    'function askTick(spent){ if (!simTimer) simTimer = setTimeout(simLoop, Math.max(0, 1000 / 60 - spent)); }')
rep('sim.kick = a => { _kick(a); if (!simTimer) simTimer = setTimeout(simLoop, 1000 / 60); };', 'sim.kick = a => { _kick(a); askTick(0); };')

# ---------- клик: сначала решаем, что делать (все виды узлов перечислены), потом делаем ----------
rep('function onNodeClick(n, e){', '''/** @param {GraphNode} n @returns {n is FileNode} */
const isFile = n => n.type !== "unresolved" && n.type !== "tag";
/** Новый вид узла без ветки здесь — ошибка типов: функция обязана вернуть действие для каждого.
    @param {GraphNode} n @returns {ClickAction} */
function clickAction(n){
  switch (n.type) {
    case "": case "focused": case "attachment": return {do: "open", path: n.id, note: ""};
    case "tag": return {do: "filter", query: "tag:" + n.id};
    case "unresolved": {
      // своей заметки нет: открываем заметку, в которой эта ссылка стоит (самую связанную, если их несколько)
      const src = Object.keys(n.reverse).map(id => R.lookup[id]).filter(Boolean).filter(isFile).sort((a, b) => b.weight - a.weight)[0];
      if (!src) return {do: "explain", text: " · такой заметки нет, и ни одна видимая заметка на неё не ссылается"};
      return {do: "open", path: src.id, note: ` · отдельной заметки нет, открыта «${escapeHtml(displayName(src.id))}», где она упомянута`};
    }
  }
}
/** @param {GraphNode} n @param {{metaKey?: boolean, ctrlKey?: boolean, altKey?: boolean}} e */
function onNodeClick(n, e){''')
rep('''  if (n.type === "tag") { opt.search = "tag:" + n.id; $("search").value = opt.search; render(); saveOptions(); return; }
  let path = n.id, note = "";
  if (n.type === "unresolved") {
    // своей заметки нет: открываем заметку, в которой эта ссылка стоит (самую связанную, если их несколько)
    const src = Object.keys(n.reverse).map(id => R.lookup[id]).filter(m => m && m.type !== "unresolved" && m.type !== "tag")
      .sort((a, b) => b.weight - a.weight)[0];
    if (!src) return;
    path = src.id; note = ` · отдельной заметки нет, открыта «${escapeHtml(displayName(src.id))}», где она упомянута`;
  }
  const native = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph;
  if (native) { native.postMessage(''', '''  const act = clickAction(n);
  if (act.do === "filter") { opt.search = act.query; $("search").value = opt.search; render(); saveOptions(); return; }
  if (act.do === "explain") { info.innerHTML = `<b>${escapeHtml(displayName(n.id))}</b>${act.text}`; return; }
  const {path, note} = act, app = native();
  if (app) { app.postMessage(''')
rep('''  const path = el.dataset.note, native = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.graph;
  if (native) { native.postMessage({action: "open", path, reveal: false}); trailAdd(path); }''', '''  const path = CONFLICTS.find(c => c.note === el.dataset.note)?.note, app = native(); if (!path) return;
  if (app) { app.postMessage({action: "open", path, reveal: false}); trailAdd(path); }''')

# ---------- мелочи, которые tsc иначе не может проверить ----------
rep('const BOOL = ["showTags","showAttachments","hideUnresolved","showOrphans","showArrow","localForelinks","localBacklinks","localInterlinks"];',
    'const BOOL = /** @type {const} */ (["showTags","showAttachments","hideUnresolved","showOrphans","showArrow","localForelinks","localBacklinks","localInterlinks"]);')
rep('const NUM_RENDER = ["textFadeMultiplier","nodeSizeMultiplier","lineSizeMultiplier"];', 'const NUM_RENDER = /** @type {const} */ (["textFadeMultiplier","nodeSizeMultiplier","lineSizeMultiplier"]);')
rep('const NUM_FORCE = ["centerStrength","repelStrength","linkStrength","linkDistance"];',
    'const NUM_FORCE = /** @type {const} */ (["centerStrength","repelStrength","linkStrength","linkDistance"]);\nconst BRAIN_BOOL = /** @type {const} */ (["brainSpin", "brainPulse", "brainLabels"]);')
rep('for (const k of NUM_RENDER.concat(NUM_FORCE)) $(k).value', 'for (const k of [...NUM_RENDER, ...NUM_FORCE]) $(k).value')
rep('for (const k of ["brainSpin", "brainPulse", "brainLabels"]) $(k).checked = !!opt[k];', 'for (const k of BRAIN_BOOL) $(k).checked = !!opt[k];')
rep('for (const k of ["brainSpin", "brainPulse", "brainLabels"]) $(k).onchange', 'for (const k of BRAIN_BOOL) $(k).onchange')
rep('$("localJumpsV").textContent = opt.localJumps;\n  $("theme")', '$("localJumpsV").textContent = String(opt.localJumps);\n  $("theme")')
rep('$("localJumpsV").textContent = opt.localJumps; render();', '$("localJumpsV").textContent = String(opt.localJumps); render();')
rep('.sort((a, b) => confOpen(b) - confOpen(a));', '.sort((a, b) => Number(confOpen(b)) - Number(confOpen(a)));')
rep('  const root = {x0, y0, size,', '  /** @type {any} */\n  const root = {x0, y0, size,')
rep('const stack = [root];\n    while (stack.length) {\n      const q = stack.pop(); if (!q.m) continue;', '/** @type {any[]} */ const stack = [root];\n    while (stack.length) {\n      const q = stack.pop(); if (!q.m) continue;')
rep('  let data = g;\n', '  /** @type {GraphDraft} */ let data = g;\n')
rep('  if (!RAW) return; PULSE.renders++;', '  if (!RAW) return 0; PULSE.renders++;')
rep('    let t = null; q.oninput', '    /** @type {any} */ let t = null; q.oninput')
rep('  const f = e.dataTransfer.files[0]; if (!f) return;', '  const f = e.dataTransfer?.files[0]; if (!f) return;')
rep('alert("Не удалось прочитать JSON: " + err.message);', 'alert("Не удалось прочитать JSON: " + err);')
rep('window.addEventListener("keydown", e => {\n  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;',
    'const tagOf = t => t instanceof HTMLElement ? t.tagName : "";\nwindow.addEventListener("keydown", e => {\n  if (tagOf(e.target) === "INPUT" || tagOf(e.target) === "SELECT") return;')
rep('const t = e.target; if (t && t !== $("semQ") && (t.tagName === "INPUT" || t.tagName === "SELECT" || t.tagName === "TEXTAREA")) return;',
    'const t = e.target; if (t && t !== $("semQ") && ["INPUT", "SELECT", "TEXTAREA"].includes(tagOf(t))) return;')
rep('.filter(id => RAW.files.some(f => f.path === id)); }', '.filter(id => RAW?.files.some(f => f.path === id)); }')
rep('await new Promise(res => { const f = () => {', 'await new Promise(/** @param {(v?: unknown) => void} res */ res => { const f = () => {')

rep('if (el) { semPick(+el.dataset.i, false);', 'if (el) { semPick(Number(el.dataset.i), false);')
rep('if (el) semPick(+el.dataset.i, true);', 'if (el) semPick(Number(el.dataset.i), true);')
rep('const it = el && SEM.items[+el.dataset.i];', 'const it = el && SEM.items[Number(el.dataset.i)];')
rep('const c = e.target.closest(".chip"); const n = c ? R.lookup[c.dataset.id] : null;', 'const c = e.target.closest(".chip"); const n = c ? R.lookup[c.dataset.id ?? ""] : null;')

# ---------- типы входных данных и функций, через которые ходят пути файлов ----------
rep('function buildGlobal(raw, o, progression){', '/** @param {RawGraph} raw @param {Options} o @param {number} progression */\nfunction buildGlobal(raw, o, progression){')
rep('  const newNode = (type, color) => {', '  /** @param {NodeType} type */\n  const newNode = (type, color) => {')
rep('function buildLocal(global, o){', '/** @param {GraphDraft} global @param {Options} o */\nfunction buildLocal(global, o){')
rep('function setData(data){', '/** @param {GraphDraft} data */\nfunction setData(data){')
rep('function fillColor(n){', '/** @param {GraphNode} n */\nfunction fillColor(n){')
rep('function load(raw){', '/** @param {RawGraph | null} raw */\nfunction load(raw){')
rep('function update(raw){', '/** @param {RawGraph} raw */\nfunction update(raw){')
rep('function semResults(seq, items, status){', '/** @param {number} seq @param {SearchHit[] | null} items @param {string} status */\nfunction semResults(seq, items, status){')
rep('function trailAdd(id){', '/** @param {FilePath} id */\nfunction trailAdd(id){')
rep('const byTitle = words.length ? R.nodes.filter(n => n.type !== "unresolved" && n.type !== "tag" &&\n    words.every(', 'const byTitle = words.length ? R.nodes.filter(isFile).filter(n =>\n    words.every(')
rep('R.nodes.filter(n => displayName(n.id).toLowerCase().includes(q.toLowerCase()))', 'R.nodes.filter(isFile).filter(n => displayName(n.id).toLowerCase().includes(q.toLowerCase()))')

rep('const groups = (o.colorGroups || []).map(g => ({q: makeQuery(g.query), color: g.color})).filter(g => g.q);',
    'const groups = (o.colorGroups || []).flatMap(g => { const q = makeQuery(g.query); return q ? [{q, color: g.color}] : []; });')
rep('const nodes = {}; let count = 0, stopAt = "";', 'const nodes = {}; let count = 0;\n  /** @type {FilePath | ""} */ let stopAt = "";')
rep('const src = global.nodes, center = o.localFile, out', 'const src = global.nodes, center = o.localFile || "", out')

if "--check" in sys.argv:
    if OUT.read_text(encoding="utf-8") != s:
        sys.exit("patch.py: engine/graph.html не совпадает со сборкой. Правьте patch.py и запустите python3 engine/patch.py")
    print("ok: graph.html собран из base.html")
else:
    OUT.write_text(s, encoding="utf-8")
    print("ok ->", OUT)
