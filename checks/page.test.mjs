// Поведение страницы графа в WebKit. Каждый тест назван тем, что однажды сломалось.
import assert from "node:assert/strict";
import {after, before, describe, test} from "node:test";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {webkit} from "playwright";

/** @type {import("playwright").Browser} */ let browser;
before(async () => { browser = await webkit.launch(); });
after(() => browser.close());

/* Демо-папка: 120 заметок трёх видов, часть без типа, ссылка на несуществующую заметку, тег, противоречие. */
function vault() {
  const files = Array.from({length: 120}, (_, i) => ({path: `${i % 2 ? "проекты/" : ""}заметка-${i}.md`, ctime: 1e12 + i, mtime: 1e12 + i}));
  const p = i => files[i].path, resolvedLinks = {}, titles = {}, types = {};
  files.forEach((f, i) => {
    if (i) resolvedLinks[f.path] = {[p(Math.floor(i / 3))]: 1};
    titles[f.path] = `Заметка ${i}`;
    if (i % 3) types[f.path] = i % 3 === 1 ? "Блог" : "Проект";
  });
  titles[p(7)] = "Очень длинный заголовок про всё сразу ".repeat(8).trim();
  return {title: "Демо", root: "/demo", files, resolvedLinks, unresolvedLinks: {[p(5)]: {"Ненаписанная": 1}}, tags: {[p(4)]: ["#весна"]}, titles, types, typeColors: {},
    conflicts: [{note: p(9), between: [p(1), p(2)], status: "Открыто", severity: "высокая", likely: null, title: "Спор"}]};
}

/* Открывает страницу. Кадры идут только по команде frames(n), сообщения приложению копятся в __sent. */
async function open(t, {shape = "flat", width = 1200, height = 800, app = true, data = vault(), before = () => {}, webgl = true} = {}) {
  const page = await browser.newPage({viewport: {width, height}});
  t.after(() => page.close());
  const errors = []; page.on("pageerror", e => errors.push(String(e)));
  t.after(() => assert.deepEqual(errors, [], "ошибки на странице"));
  await page.addInitScript(({shape, app}) => {
    const queue = []; window.__queue = queue; window.__sent = [];
    window.requestAnimationFrame = f => queue.push(f);
    window.frames_ = n => { let i = 0; for (; i < n && queue.length; i++) queue.splice(0).forEach(f => f(performance.now())); return i; };
    if (app) Object.defineProperty(window, "webkit", {value: {messageHandlers: {graph: {postMessage: m => window.__sent.push(m)}}}});
    localStorage.setItem("obsidian-graph-options", JSON.stringify({shape, brainSeen: true}));
  }, {shape, app});
  await page.addInitScript(before);
  await page.goto(pathToFileURL(resolve("engine/graph.html")).href);
  await page.evaluate(d => { ObsidianGraph.load(d); }, data);
  if (shape === "brain" && webgl) assert.ok(await page.evaluate(() => BRAIN.on()), "вид «Мозг» не включился: в этом WebKit нет WebGL2");
  await settle(page);
  return page;
}
/* Ждёт условия. polling задан явно: по умолчанию Playwright ждёт кадра, а кадры здесь идут только по команде */
const until = (page, f, arg) => page.waitForFunction(f, arg, {timeout: 5000, polling: 30});
/* Доводит физику и камеру до покоя */
const settle = page => page.evaluate(() => { for (let i = 0; i < 250 && sim.alpha > sim.alphaMin; i++) sim.tick(); sim.alpha = 0; frames_(300); });
const point = (page, id) => page.evaluate(id => { const n = R.lookup[id]; return {x: n.x * R.scale + R.panX, y: n.y * R.scale + R.panY}; }, id);
const sent = (page, action) => page.evaluate(a => __sent.filter(m => m.action === a), action);
const search = async (page, q, items) => page.evaluate(({q, items}) => {
  semOpen(); $("semQ").value = q; ObsidianGraph.semanticResults(SEM.seq, items, ""); frames_(2);
}, {q, items});
const overlap = (a, b) => Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x) > 0 && Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y) > 0;
const hits = n => vault().files.slice(0, n).map(f => ({path: f.path, excerpt: "отрывок ".repeat(20), score: 1}));

describe("страница графа", {concurrency: 4}, () => {
/* ---------- кадры и физика ---------- */
for (const shape of ["flat", "brain"]) test(`${shape}: за один кадр экрана граф рисуется один раз, что бы ни звало перерисовку`, async t => {
  const page = await open(t, {shape});
  const most = await page.evaluate(() => {
    let most = 0; R.autoFit = true; sim.alpha = 1;
    for (let i = 0; i < 40; i++) { changedFrame(); fitView(false); changedFrame(); const was = PULSE.frames; frames_(1); most = Math.max(most, PULSE.frames - was); }
    return most;
  });
  assert.equal(most, 1);
});

for (const shape of ["flat", "brain"]) test(`${shape}: без дела в неактивном окне кадры останавливаются`, async t => {
  const page = await open(t, {shape, before: () => { Document.prototype.hasFocus = () => false; }});
  const left = await page.evaluate(() => { changedFrame(); frames_(600); return __queue.length; });
  assert.equal(left, 0);
});

test("физика: пауза короче на время самого шага", async t => {
  const page = await open(t);
  const pauses = await page.evaluate(() => {
    const real = window.setTimeout, pauses = [];
    clearTimeout(simTimer); simTimer = null;
    window.setTimeout = (f, ms) => f === simLoop ? pauses.push(ms) : real(f, ms);
    const tick = sim.tick; sim.tick = () => { const t = performance.now(); while (performance.now() - t < 10); };
    sim.alpha = 1; simLoop(); simTimer = null; sim.tick = () => { const t = performance.now(); while (performance.now() - t < 30); }; simLoop();
    sim.tick = tick; window.setTimeout = real; simTimer = null; return pauses;
  });
  assert.equal(pauses.length, 2);
  assert.ok(pauses[0] <= 1000 / 60 - 9, `после шага в 10 мс пауза ${pauses[0]}`);
  assert.equal(pauses[1], 0);
});

test("физика идёт, даже когда браузер не рисует кадры", async t => {
  const page = await open(t);
  const before = await page.evaluate(() => { __queue.length = 0; sim.kick(1); return sim.alpha; });
  await until(page, a => sim.alpha < a, before);
});

/* ---------- клик ---------- */
test("клик по любому виду узла даёт видимый ответ", async t => {
  const page = await open(t);
  await page.evaluate(() => { ObsidianGraph.setOptions({showTags: true}); });
  await settle(page);
  const kinds = await page.evaluate(() => {
    const seen = {};
    for (const n of [...R.nodes]) {
      if (seen[n.type]) continue;
      const was = [__sent.length, info.innerHTML, opt.search].join("|"); ObsidianGraph.clickNode(n.id);
      seen[n.type] = {id: n.id, silent: [__sent.length, info.innerHTML, opt.search].join("|") === was, asked: __sent.at(-1)?.path};
      ObsidianGraph.setOptions({search: ""});
    }
    return seen;
  });
  assert.deepEqual(Object.keys(kinds).sort(), ["", "tag", "unresolved"]);
  for (const [kind, k] of Object.entries(kinds)) assert.equal(k.silent, false, `молчит узел вида «${kind}»`);
  const files = new Set(vault().files.map(f => f.path));
  for (const m of await sent(page, "open")) assert.ok(files.has(m.path), `просим открыть несуществующий файл ${m.path}`);
  assert.equal(kinds.unresolved.asked, vault().files[5].path, "серый узел открывает заметку, где он упомянут");
});

test("клик мышью попадает в узел под курсором", async t => {
  const page = await open(t), id = vault().files[0].path, at = await point(page, id);
  await page.mouse.click(at.x, at.y);
  assert.equal((await sent(page, "open")).at(-1)?.path, id);
});

/* ---------- раскладка ---------- */
for (const [width, height] of [[760, 560], [1000, 700], [1400, 860], [2200, 1200]]) test(`${width}×${height}: плашка внизу и панель не перекрываются`, async t => {
  const page = await open(t, {width, height});
  await page.evaluate(id => showInfo(R.lookup[id]), vault().files[7].path);
  const info = await page.locator("#info").boundingBox(), panel = await page.locator("#panel").boundingBox();
  assert.ok(info && panel);
  assert.ok(!overlap(info, panel), `плашка ${JSON.stringify(info)} под панелью ${JSON.stringify(panel)}`);
  assert.ok(info.x >= 0 && info.x + info.width <= width && info.y >= 0 && info.y + info.height <= height, "плашка целиком в окне");
});

for (const shape of ["flat", "brain"]) test(`${shape}: результаты поиска не закрывают найденные заметки`, async t => {
  const page = await open(t, {shape, width: 1400, height: 860});
  await search(page, "что угодно", hits(12));
  const first = await page.locator(".sem-box").boundingBox();
  await settle(page); await page.waitForTimeout(450);
  const box = await page.locator(".sem-box").boundingBox(), panel = await page.locator("#panel").boundingBox();
  assert.ok(first && box && panel);
  assert.deepEqual(first, box, "колонка сразу своего размера, без анимации");
  assert.ok(box.x + box.width <= 1400 * 0.4, "колонка у левого края");
  for (const h of hits(12)) { const at = await point(page, h.path); assert.ok(at.x > box.x + box.width && at.x < panel.x && at.y > 0 && at.y < 860, `${h.path} закрыта: ${JSON.stringify(at)}`); }
});

for (const shape of ["flat", "brain"]) test(`${shape}: размер окна меняется — центр графа остаётся в центре`, async t => {
  const page = await open(t, {shape, width: 1200, height: 800});
  // «Мозг» стоит посередине свободного места между панелью и краем, плоский граф — посередине окна
  const off = async () => { await settle(page); return page.evaluate(() => [R.panX - (BRAIN.on() ? freeArea().cx : innerWidth / 2), R.panY - innerHeight / 2 + (BRAIN.on() ? BRAIN.MIDY * R.scale : 0)].map(v => Math.round(v) + 0)); };
  const was = await off(); assert.deepEqual(was, [0, 0]);
  await page.setViewportSize({width: 900, height: 620});
  await until(page, () => R.w === innerWidth && innerWidth === 900);
  assert.deepEqual(await off(), was);
  if (shape === "brain") assert.ok(await page.evaluate(() => Math.abs(R.scale / BRAIN.fitScale() - 1) < 0.02), "«Мозг» вписан в новое окно");
});

/* ---------- поиск ---------- */
test("стрелки выбирают результат и после клика по графу", async t => {
  const page = await open(t);
  await search(page, "что угодно", hits(5));
  await page.mouse.click(600, 790);
  await page.keyboard.press("ArrowDown"); await page.keyboard.press("ArrowDown");
  assert.equal(await page.evaluate(() => SEM.sel), 1);
  await page.keyboard.press("Enter");
  assert.equal((await sent(page, "open")).at(-1)?.path, hits(2)[1].path);
});

for (const how of ["колесо", "перетаскивание"]) test(`${how} во время перелёта камеры: она не возвращается назад`, async t => {
  const page = await open(t);
  await search(page, "что угодно", hits(5));
  await page.evaluate(() => { semPick(2, false); frames_(3); });
  await page.mouse.move(700, 780);
  if (how === "колесо") await page.mouse.wheel(0, -200);
  else { await page.mouse.down(); await page.mouse.move(760, 700, {steps: 4}); await page.mouse.up(); }
  await until(page, () => !R.focusTo);
  if (how === "перетаскивание") {
    const was = await page.evaluate(() => { R.targetScale = R.scale; frames_(1); return [R.panX, R.panY]; });   // зум дотягивается сам, это не возврат
    assert.deepEqual(await page.evaluate(() => { frames_(100); return [R.panX, R.panY]; }), was);
  }
});

test("новая заметка находится по названию, пока DigUp её не прочитал", async t => {
  const page = await open(t);
  const fresh = vault(); fresh.files.push({path: "новая.md", ctime: 2e12, mtime: 2e12}); fresh.titles["новая.md"] = "Удалённый доступ к Mac";
  await page.evaluate(d => ObsidianGraph.update(d), fresh);
  await search(page, "удаленный доступ", hits(3));
  assert.equal(await page.evaluate(() => SEM.items[0].path), "новая.md");
  await search(page, "удаленный доступ", null);
  assert.deepEqual(await page.evaluate(() => SEM.items.map(i => i.path)), ["новая.md"]);
});

test("поиск закрыт — подсветка найденного и противоречия снята", async t => {
  const page = await open(t);
  await search(page, "что угодно", hits(3));
  await page.evaluate(note => confPick(note), vault().conflicts[0].note);
  assert.ok(await page.evaluate(() => R.confSel && R.hits));
  await page.keyboard.press("Escape");
  assert.deepEqual(await page.evaluate(() => [R.hits, R.confSel, R.semSel, document.querySelectorAll(".conf.on").length]), [null, null, null, 0]);
});

test("после возврата из Tolaria ракурс тот же, открытая заметка отмечена", async t => {
  const page = await open(t), id = vault().files[0].path, at = await point(page, id);
  const view = () => page.evaluate(() => [R.scale, R.panX, R.panY]);
  const was = await view();
  await page.mouse.click(at.x, at.y);
  await page.evaluate(() => { R.panX += 300; R.targetScale = R.scale *= 1.7; ObsidianGraph.onReturn(); frames_(200); });
  (await view()).forEach((v, i) => assert.ok(Math.abs(v - was[i]) < 1 + 0.01 * was[0], `ракурс ушёл: ${v} вместо ${was[i]}`));
  assert.deepEqual(await page.evaluate(() => [TRAIL.last, TRAIL.beaconUntil > performance.now()]), [id, true]);
});

/* ---------- типы ---------- */
test("в папке без типов нет пустого блока «Типы»", async t => {
  const page = await open(t, {data: {...vault(), types: {}, conflicts: []}});
  assert.equal(await page.locator("#typesBox").isVisible(), false);
  assert.equal(await page.locator("#confBox").isVisible(), false);
});

test("«Ни одного» скрывает все заметки, в том числе без типа; каждый тип скрывается сам", async t => {
  const page = await open(t);
  const notes = () => page.evaluate(() => R.nodes.filter(isFile).length);
  for (const {k, n} of await page.evaluate(() => TYPE_LIST)) {
    await page.locator("#types .type", {hasText: k}).click();
    assert.equal(await notes(), 120 - n, `тип «${k}» не скрылся`);
    await page.locator("#types .type", {hasText: k}).click();
  }
  await page.locator("#typesNone").click(); assert.equal(await notes(), 0);
  await page.locator("#typesAll").click(); assert.equal(await notes(), 120);
});

/* ---------- «Мозг» ---------- */
test("без WebGL «Мозг» уступает место плоскому графу", async t => {
  const page = await open(t, {shape: "brain", webgl: false, before: () => {
    const real = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (kind, ...a) { return kind === "webgl2" ? null : real.call(this, kind, ...a); };
  }});
  assert.deepEqual(await page.evaluate(() => [BRAIN.on(), $("shape").disabled, R.nodes.length > 100]), [false, true, true]);
});

test("подписи в «Мозге» стоят на целых пикселях экрана", async t => {
  const page = await open(t, {shape: "brain", width: 1400, height: 860});
  await page.evaluate(id => { R.hover = R.lookup[id]; changedFrame(); frames_(60); }, vault().files[0].path);
  const at = await page.evaluate(() => [...document.querySelectorAll("#labels > div:not([hidden])")].map(e => new DOMMatrix(getComputedStyle(e).transform)).flatMap(m => [m.e * R.dpr, m.f * R.dpr]));
  assert.ok(at.length > 0, "подписи есть");
  for (const v of at) assert.ok(Math.abs(v - Math.round(v)) < 0.02, `${v} не на пикселе`);
});
});
