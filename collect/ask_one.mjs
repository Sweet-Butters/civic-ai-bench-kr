// One ego-browser round = one question on one service, in a fresh chat.
// Run via run.sh, or directly:
//   ego-browser nodejs -e "globalThis.ARGS={service:'eeum',id:'T2',questions:['D:/.../collect/test_questions.jsonl'],out:'D:/.../results/_test/raw',screens:'D:/.../results/_test/screens'}; await import('file:///D:/.../collect/ask_one.mjs')"
// Prints exactly one line starting with RESULT / SKIP / FATAL.

const fs = await import("node:fs/promises");
const A = globalThis.ARGS || {};
const SPACE = "modoo-ai-feedback";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const now = () => new Date().toISOString();

const SVC = {
  adot: { label: "p8", home: "https://all.adot.ai/modu/home", okUrl: (u) => u.startsWith("https://all.adot.ai/modu/") },
  eeum: { label: "p9", home: "https://eeumcube.daum.net/moai?w=ai", okUrl: (u) => u.startsWith("https://eeumcube.daum.net/moai") },
  toktok: { label: "p7", home: null, okUrl: (u) => /^https:\/\/ai4all\.kakao\.com\/(chat\/[^/?#]+)?([?#].*)?$/.test(u) },
  // 라이너 inside 에이닷올: the chat lives in a cross-origin iframe (adot.dabi.kr), so it is read via page.snapshot(), not evaluate()
  liner: { label: "p16", home: "https://all.adot.ai/liner", okUrl: (u) => u.startsWith("https://all.adot.ai/liner") },
};
const cfg = SVC[A.service];
if (!cfg) throw new Error("unknown service " + A.service);

const outFile = `${A.out}/${A.service}/${A.id}.json`;
let SKIP = false;
try {
  const prev = JSON.parse(await fs.readFile(outFile, "utf8"));
  if (prev && prev.error === null && !A.force) SKIP = true;
} catch {}

// ---------- in-page helpers (passed as functions to evaluate) ----------
function pageState(svc) {
  const vis = (b) => { if (!b) return false; const r = b.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(b).visibility !== "hidden"; };
  let text = "", generating = false, input = false, limitMsg = "";
  if (svc === "adot") {
    const f = [...document.querySelectorAll(".modu-message-list__flow")].pop();
    text = f ? f.innerText : "";
    generating = [...document.querySelectorAll("button")].some((b) => (b.getAttribute("aria-label") || "").startsWith("응답 중지") && vis(b));
    input = !!document.querySelector('textarea[aria-label^="메시지 입력창"]');
  } else if (svc === "eeum") {
    const a = document.querySelector("aurora-ui");
    text = a?.shadowRoot?.firstElementChild?.innerText || "";
    generating = [...document.querySelectorAll("button")].some((b) => (b.getAttribute("aria-label") || "") === "답변 생성 중단" && vis(b));
    input = !!document.querySelector('textarea[placeholder="무엇이든 물어보세요"]');
  } else {
    const sr = document.querySelector("ai-chatkit")?.shadowRoot;
    const b = sr ? [...sr.querySelectorAll(".chat_block.align_stretch .response_block")].pop() : null;
    text = b ? b.innerText : "";
    generating = sr ? [...sr.querySelectorAll("button.btn_stop")].some((x) => !x.classList.contains("hidden") && vis(x)) : false;
    input = !!(sr?.querySelector("textarea") || document.querySelector('textarea[placeholder^="톡톡박사에게"]'));
  }
  // limit / quota messages: look in dialogs + the tail of the visible page text
  const dlg = [...document.querySelectorAll('[role=dialog],[role=alertdialog]')].filter(vis).map((d) => d.innerText).join("\n");
  const hay = dlg + "\n" + (text.length < 400 ? text : "");
  const m = hay.match(/(이용 ?한도|사용 ?한도|한도를 초과|이용 횟수|질문 횟수|횟수를 초과|잠시 후 다시 (시도|이용)|limit (reached|exceeded))/i);
  if (m) limitMsg = m[0];
  return { text, generating, input, limitMsg, url: location.href };
}

function focusInput(svc) {
  let t;
  if (svc === "adot") t = document.querySelector('textarea[aria-label^="메시지 입력창"]');
  else if (svc === "eeum") t = document.querySelector('textarea[placeholder="무엇이든 물어보세요"]');
  else t = document.querySelector("ai-chatkit")?.shadowRoot?.querySelector("textarea") || document.querySelector('textarea[placeholder^="톡톡박사에게"]');
  if (!t) return false;
  t.focus();
  return true;
}

function scrollInfo({ svc, top }) {
  let el;
  if (svc === "adot") el = document.querySelector(".modu-chat__scroll");
  else if (svc === "eeum") el = document.querySelector(".aio-chat-list__scroller");
  else el = document.querySelector("ai-chatkit")?.shadowRoot?.querySelector(".chat_thread");
  if (!el) return null;
  if (top !== null && top !== undefined) el.scrollTop = top;
  const r = el.getBoundingClientRect();
  return { top: el.scrollTop, max: el.scrollHeight - el.clientHeight, ch: el.clientHeight, rect: { x: Math.max(0, r.left), y: Math.max(0, r.top), width: Math.min(r.width, innerWidth), height: Math.min(r.height, innerHeight - Math.max(0, r.top)) } };
}

function adotSources() {
  const out = [];
  const re = /\{"id":"\d+","title":"((?:[^"\\]|\\.)*)","url":"((?:[^"\\]|\\.)*)"/g;
  for (const f of document.querySelectorAll(".modu-template-card iframe")) {
    const s = f.getAttribute("srcdoc") || "";
    let m;
    while ((m = re.exec(s))) {
      try { out.push({ title: JSON.parse('"' + m[1] + '"'), url: JSON.parse('"' + m[2] + '"') }); } catch { out.push({ title: m[1], url: m[2] }); }
    }
  }
  return out;
}

function eeumSources() {
  return [...document.querySelectorAll("a.aio-chat-sourcecard")].map((a) => ({
    url: a.href,
    title: a.innerText.replace(/\(새 창 열림\)/g, "").replace(/\s+/g, " ").trim(),
  }));
}

function toktokOpenSources() {
  const sr = document.querySelector("ai-chatkit")?.shadowRoot;
  const pill = sr ? [...sr.querySelectorAll(".btn_sources_pill")].pop() : null;
  if (!pill) return false;
  pill.click();
  return true;
}
function toktokReadSources() {
  return [...document.querySelectorAll(".bottom-sheet[role=dialog] a.source-list-link")].map((a) => ({
    url: a.href,
    title: (a.querySelector(".source-list-title")?.innerText || a.innerText).replace(/\s+/g, " ").trim(),
  }));
}
function toktokCloseSheet() {
  const b = [...document.querySelectorAll('button[aria-label="닫기"]')].find((x) => x.getBoundingClientRect().width > 0);
  if (b) b.click();
  return !!b;
}

// ---------- liner (node side: parse ego snapshot text, since the iframe is cross-origin) ----------
const LIMIT_RE = /(이용 ?한도|사용 ?한도|한도를 초과|이용 횟수|질문 횟수|횟수를 초과|잠시 후 다시 (시도|이용)|limit (reached|exceeded))/i;
function unq(s) { try { return JSON.parse('"' + s + '"'); } catch { return s; } }
function parseSnap(snap) {
  const root = { kind: "root", children: [], depth: -1 };
  const stack = [root];
  for (const line of snap.split(/\r?\n/)) {
    let m = line.match(/^( *)(\S+)(?: "((?:[^"\\]|\\.)*)")?(?: \[(.*)\])?\s*$/);
    if (!m) { const t = line.match(/^( *)text "(.*)"\s*$/); if (t) m = [line, t[1], "text", t[2], ""]; } // unescaped quotes inside text
    if (!m || line.startsWith("[")) continue;
    const depth = m[1].length / 2;
    const attrs = m[4] || "";
    const locName = (attrs.match(/name\*?=\\?"((?:[^"\\]|\\.)*)\\?"/) || [])[1];
    const n = { kind: m[2], name: m[3] !== undefined ? unq(m[3]) : (locName || ""), ref: (attrs.match(/ref=(\d+)/) || [])[1], url: (attrs.match(/url=([^,\]\s]+)/) || [])[1], depth, children: [] };
    while (stack.length > 1 && stack[stack.length - 1].depth >= depth) stack.pop();
    stack[stack.length - 1].children.push(n);
    stack.push(n);
  }
  return root;
}
function walk(n, f) { f(n); for (const c of n.children) walk(c, f); }
function findAll(n, pred) { const out = []; walk(n, (x) => { if (pred(x)) out.push(x); }); return out; }
function texts(n) { return findAll(n, (x) => x.kind === "text").map((x) => x.name); }
const LINER_BLOCK = new Set(["paragraph", "heading", "list_item", "table_cell"]);
function linerInline(n) {
  if (n.kind === "button") return "";
  if (n.kind === "text") return n.name === "(새 탭에서 열림)" ? "" : n.name;
  if (n.kind === "anchor") { const c = n.name.match(/^출처 (\d+)/); if (c) return `[${c[1]}]`; }
  return n.children.map(linerInline).filter(Boolean).join(" ");
}
function linerBlocks(n, num) {
  if (n.kind === "button") return [];
  if (n.kind === "ordered_list") { let k = 0; return n.children.flatMap((c) => c.kind === "list_item" ? linerBlocks(c, ++k) : linerBlocks(c)); }
  if (n.kind === "table_row") return [n.children.map(linerInline).map((x) => x.trim()).join(" | ")];
  if (LINER_BLOCK.has(n.kind)) {
    const inl = [], rest = [];
    for (const c of n.children) {
      if (["unordered_list", "ordered_list", "table", "paragraph"].includes(c.kind)) rest.push(...linerBlocks(c));
      else inl.push(linerInline(c));
    }
    let line = inl.filter(Boolean).join(" ");
    if (n.kind === "list_item") line = (num ? num + ". " : "- ") + line;
    return [line, ...rest];
  }
  if (n.kind === "text") return linerInline(n) ? [linerInline(n)] : [];
  return n.children.flatMap((c) => linerBlocks(c));
}
function tidy(s) { return s.replace(/[ \t]+/g, " ").replace(/ (?=[,.)\]:;!?])/g, "").replace(/ \[(\d+)\]/g, "[$1]").replace(/\( /g, "(").split("\n").map((l) => l.trim()).filter((l) => l && l !== "-").join("\n"); }
const btnName = (b) => b.name || texts(b).join(" ");

async function linerSnap(scope = "full_page", tries = 6) {
  for (let i = 0; i < tries; i++) {
    try {
      const s = await page.snapshot({ scope });
      // ego sometimes returns another tab's tree while other collectors run: require the liner iframe
      if (/^\s*iframe "liner" \[[^\n]*url=https:\/\/adot\.dabi\.kr/m.test(s)) return s;
    } catch {}
    await sleep(500);
  }
  return null;
}
async function linerState() {
  const snap = await linerSnap();
  const url = await page.url().catch(() => "");
  if (!snap) return { valid: false, text: "", generating: false, input: false, limitMsg: "", url };
  const tree = parseSnap(snap);
  const frame = findAll(tree, (x) => x.kind === "iframe" && x.name === "liner")[0];
  const groups = findAll(frame, (x) => x.kind === "group" && x.name === "라이너 답변");
  const g = groups[groups.length - 1];
  const buttons = findAll(frame, (x) => x.kind === "button");
  const gButtons = g ? findAll(g, (x) => x.kind === "button") : [];
  const text = g ? tidy(linerBlocks(g).join("\n")) : "";
  const generating = buttons.some((b) => /(작업|읽는|검색|찾는|생성) ?중(…|\.\.\.)?$/.test(btnName(b))) || buttons.some((b) => btnName(b) === "작업 중지");
  const statusDone = gButtons.some((b) => /작업 완료/.test(btnName(b)));
  const hasActions = gButtons.some((b) => btnName(b) === "내려받기");
  const pill = gButtons.find((b) => b.children.some((c) => c.kind === "text" && c.name === "출처"));
  const dlg = findAll(frame, (x) => x.kind === "dialog" || x.kind === "alert_dialog").filter((d) => d.name !== "답변에 참고한 출처").map((d) => texts(d).join(" ")).join("\n");
  const m = (dlg + "\n" + (text.length < 400 ? text : "")).match(LIMIT_RE);
  return { valid: true, snap, tree, frame, text, generating, statusDone, hasActions, hasAnswer: !!g, pillRef: pill?.ref, input: /textarea\[name=\\?"input\\?"\]/.test(snap), limitMsg: m ? m[0] : "", url, frameUrl: frame?.url || null, inlineAnchors: g ? findAll(g, (x) => x.kind === "anchor" && x.url) : [] };
}
async function linerScreenshots(dir) {
  const rect = await page.evaluate(() => { const f = document.querySelector('iframe[src*="dabi.kr"]') || document.querySelector('iframe[title="liner"]') || document.querySelector("iframe"); if (!f) return null; const r = f.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: Math.min(r.height, innerHeight - Math.max(0, r.top)) }; });
  if (!rect) { await page.screenshot({ path: `${dir}/${A.id}_01.png` }); return 1; }
  const mx = Math.round(rect.x + rect.w * 0.65), my = Math.round(rect.y + rect.h * 0.45);
  // input events to a background tab occasionally hang (15 s CDP timeout): retry once, never fail the record
  const wheel = async (dy, label) => { for (let k = 0; k < 2; k++) { try { await page.mouse.move(mx, my); await page.mouse.wheel(0, dy, { label }); return true; } catch { rec.tool_info.wheel_errors = (rec.tool_info.wheel_errors || 0) + 1; await sleep(1000); } } return false; };
  for (let i = 0; i < 4; i++) { if (!(await wheel(-20000, "scroll answer to top"))) break; await sleep(150); }
  const step = Math.max(200, Math.round(rect.h - 300));
  const sig = async () => { const s = await linerSnap("only_within_viewport", 4); if (!s) return null; const i = s.search(/^\s*iframe "liner"/m); return s.slice(i).replace(/ref=\d+/g, ""); };
  let n = 0, prev = await sig();
  while (n < 30) {
    await sleep(400);
    n++;
    await page.screenshot({ path: `${dir}/${A.id}_${String(n).padStart(2, "0")}.png` });
    if (!(await wheel(step, "scroll answer down"))) break;
    await sleep(400);
    const cur = await sig();
    if (cur !== null && cur === prev) break;
    prev = cur;
  }
  return n;
}
async function linerSources(st) {
  const out = [];
  if (st.pillRef) {
    try {
      await page.click("@" + st.pillRef, { label: "open answer sources" });
      let d = null;
      for (let i = 0; i < 10 && !d; i++) {
        await sleep(500);
        const s = await linerSnap();
        if (s && s.includes('dialog "답변에 참고한 출처"')) d = findAll(parseSnap(s), (x) => x.kind === "dialog" && x.name === "답변에 참고한 출처")[0];
      }
      if (d) for (const li of findAll(d, (x) => x.kind === "list_item")) {
        const a = findAll(li, (x) => x.kind === "anchor" && x.url)[0];
        if (!a) continue;
        const t = texts(a).filter((x) => x !== "(새 탭에서 열림)");
        out.push({ url: a.url, title: (/^\d+$/.test(t[0] || "") ? t[1] : t[0]) || "" });
      }
    } catch {}
    try { await page.click('loc=css:button[aria-label="출처 닫기"]', { timeout: 2000 }); } catch { await page.keyboard.press("Escape").catch(() => {}); }
  }
  for (const a of st.inlineAnchors || []) out.push({ url: a.url, title: /^출처 \d+/.test(a.name) ? "" : texts(a).filter((x) => x !== "(새 탭에서 열림)").join(" ") });
  return out;
}

// ---------- main ----------
const rec = { id: A.id, service: A.service, question: null, answer_text: "", sources: [], started_at: null, finished_at: null, latency_s: null, tool_info: { chat_url: null }, error: null };
let page, task;

async function writeRec() {
  await fs.mkdir(`${A.out}/${A.service}`, { recursive: true });
  await fs.writeFile(outFile, JSON.stringify(rec, null, 2), "utf8");
}

async function screenshots() {
  const dir = `${A.screens}/${A.service}`;
  await fs.mkdir(dir, { recursive: true });
  // remove stale shots of this id
  for (const f of await fs.readdir(dir)) if (f.startsWith(A.id + "_") && f.endsWith(".png")) await fs.unlink(`${dir}/${f}`);
  if (A.service === "liner") return linerScreenshots(dir);
  let info = await page.evaluate(scrollInfo, { svc: A.service, top: 0 });
  if (!info) { await page.screenshot({ path: `${dir}/${A.id}_01.png` }); return 1; }
  const step = Math.max(200, info.ch - 300);
  let n = 0, top = 0;
  while (n < 30) {
    await sleep(400);
    info = await page.evaluate(scrollInfo, { svc: A.service, top });
    n++;
    await page.screenshot({ path: `${dir}/${A.id}_${String(n).padStart(2, "0")}.png` });
    if (info.top >= info.max - 1) break;
    top = Math.min(info.top + step, info.max);
  }
  return n;
}

async function main() {
  // question text
  let q = null;
  for (const file of A.questions || []) {
    let txt; try { txt = await fs.readFile(file, "utf8"); } catch { continue; }
    for (const line of txt.split(/\r?\n/)) {
      if (!line.trim()) continue;
      try { const o = JSON.parse(line); if (o.id === A.id) { q = o.question; break; } } catch {}
    }
    if (q) break;
  }
  if (!q) throw new Error("question id not found: " + A.id);
  rec.question = q;

  try { task = await useTaskSpace(SPACE); }
  catch (e) { console.log(`FATAL control ${A.service} ${A.id} ${String(e.message || e).replace(/\s+/g, " ").slice(0, 200)}`); process.exitCode = 3; throw "__fatal"; }
  if (task.ownership && task.ownership !== "agent" && !/^agent/.test(task.ownership)) {
    console.log(`FATAL control ${A.service} ${A.id} ownership=${task.ownership}`); process.exitCode = 3; throw "__fatal";
  }
  page = task.page(cfg.label);
  // background tabs get frozen when three run in one window: keep this one active
  try { await page.cdp("Emulation.setFocusEmulationEnabled", { enabled: true }); await page.cdp("Page.setWebLifecycleState", { state: "active" }); } catch {}
  // a JS dialog left open (e.g. by an earlier run) hangs the renderer: dismiss it
  try { await page.dismissDialog(); rec.tool_info.dismissed_dialog_before = true; } catch {}

  // fresh chat
  if (cfg.home) {
    try { await page.goto(cfg.home, { waitUntil: "domcontentloaded", timeout: 30000 }); } catch (e) { /* SPA; poll for input below */ }
  } else {
    // a leftover sources bottom sheet blocks input: close it first
    for (let i = 0; i < 3; i++) {
      const open = await page.evaluate(() => { const sh = [...document.querySelectorAll(".bottom-sheet[role=dialog]")].find((d) => d.getBoundingClientRect().height > 0); if (!sh) return false; const b = [...document.querySelectorAll('button[aria-label="닫기"]')].find((x) => x.getBoundingClientRect().width > 0); if (b) b.click(); return true; });
      if (!open) break;
      await page.keyboard.press("Escape").catch(() => {});
      await sleep(800);
    }
    const clicked = await page.evaluate(() => { const b = document.querySelector('button[aria-label="새 채팅"]'); if (b) { b.click(); return true; } return false; });
    if (!clicked) await page.goto("https://ai4all.kakao.com/", { waitUntil: "domcontentloaded", timeout: 30000 }).catch(() => {});
    await sleep(3000);
  }
  let ready = false;
  if (A.service === "liner") for (let attempt = 0; attempt < 2 && !ready; attempt++) {
    // the liner iframe sometimes stays on its loading skeleton: reload once
    if (attempt > 0) { rec.tool_info.home_reloads = attempt; try { await page.goto(cfg.home, { waitUntil: "domcontentloaded", timeout: 30000 }); } catch {} }
    for (let i = 0; i < 60 && !ready; i++) { const s = await linerState(); ready = s.valid && s.input && !s.hasAnswer; if (!ready) await sleep(500); }
  }
  else for (let i = 0; i < 60 && !ready; i++) { const s = await page.evaluate(pageState, A.service); ready = s.input && s.text.length === 0; if (!ready) await sleep(500); }
  if (!ready) throw new Error("new chat not ready (input missing or old answer still shown)");

  const tabsBefore = (await task.tabs()).length;
  const lightTok = A.service === "toktok" && (await page.evaluate(() => !!document.querySelector('textarea[placeholder^="톡톡박사에게"]')));
  if (A.service === "liner") {
    await page.fill('loc=css:textarea[name="input"]', q);
    await sleep(600);
  } else if (lightTok) {
    await page.fill('textarea[placeholder^="톡톡박사에게"]', q);
    await sleep(600);
  } else {
    if (!(await page.evaluate(focusInput, A.service))) throw new Error("input not found");
    await page.keyboard.insertText(q);
    await sleep(600);
  }
  rec.started_at = now();
  const tSend = Date.now();
  if (A.service === "liner") await page.press('loc=css:textarea[name="input"]', "Enter");
  else if (lightTok) await page.press('textarea[placeholder^="톡톡박사에게"]', "Enter");
  else await page.keyboard.press("Enter");

  let lastLen = -1, lastChange = Date.now(), genOffAt = null, done = false, everStarted = false, s;
  while (true) {
    await sleep(1000);
    const t0 = Date.now();
    if (A.service === "liner") {
      const ls = await linerState();
      if (!ls.valid) { if (!s) s = ls; else s.url = ls.url; if (Date.now() - tSend > 240000) { rec.error = "timeout"; break; } continue; }
      s = ls;
    } else s = await page.evaluate(pageState, A.service);
    const t = A.service === "liner" ? t0 : Date.now();
    if (s.text.length !== lastLen) { lastLen = s.text.length; lastChange = t; }
    if (s.generating) genOffAt = null; else if (genOffAt === null) genOffAt = t;
    if (!cfg.okUrl(s.url) || (await task.tabs()).length > tabsBefore) { rec.error = "action_flow"; break; }
    if (s.limitMsg) { rec.error = "limit"; break; }
    // liner first posts a short "let me look it up" line, pauses, then writes the real answer
    const linerPreamble = A.service === "liner" && s.text.length < 300 && /(찾아|확인해|알아|살펴|검색해|조회해) ?볼게요[.!]?\s*$/.test(s.text);
    if (s.text.length > 0 && !s.generating && t - lastChange >= 6000 && genOffAt !== null && t - genOffAt >= 1000 && (A.service !== "liner" || (s.hasActions && t - lastChange >= 10000 && !linerPreamble))) { done = true; break; }
    if (s.generating || s.text.length > 0) everStarted = true;
    if (!everStarted && t - tSend > 45000) { rec.error = "not_sent"; break; }
    if (t - tSend > 240000) { rec.error = "timeout"; break; }
  }
  rec.finished_at = now();
  rec.latency_s = Math.round((Math.max(lastChange, done ? genOffAt : lastChange) - tSend) / 100) / 10;
  rec.answer_text = s.text;
  rec.tool_info.chat_url = s.url;
  if (A.service === "liner") rec.tool_info.frame_url = s.frameUrl || null;
  if (rec.error === "limit") rec.tool_info.limit_message = s.limitMsg;

  const shots = await screenshots();
  rec.tool_info.screenshots = shots;

  if (rec.error !== "action_flow") {
    let src = [];
    if (A.service === "liner") {
      let st = await linerState();
      for (let i = 0; i < 5 && !st.valid; i++) { await sleep(800); st = await linerState(); }
      if (st.valid) src = await linerSources(st);
    } else if (A.service === "adot") src = await page.evaluate(adotSources);
    else if (A.service === "eeum") {
      await page.evaluate(() => { document.querySelector("button.aio-chat-sourcepanel__more")?.click(); });
      await sleep(1500);
      src = await page.evaluate(eeumSources);
    } else {
      if (await page.evaluate(toktokOpenSources)) {
        for (let i = 0; i < 10 && src.length === 0; i++) { await sleep(500); src = await page.evaluate(toktokReadSources); }
        await page.evaluate(toktokCloseSheet);
      }
    }
    const seen = new Set();
    rec.sources = src.filter((x) => x.url && !/favicon|\.svg$/i.test(x.url) && !seen.has(x.url) && seen.add(x.url));
  }
  await writeRec();
  console.log(`RESULT ${A.service} ${A.id} ${rec.error ? "error=" + rec.error : "ok"} latency=${rec.latency_s} len=${rec.answer_text.length} sources=${rec.sources.length} shots=${shots}`);
}

if (SKIP) console.log(`SKIP ${A.service} ${A.id} done`);
else try { await main(); } catch (e) {
  if (e !== "__fatal") {
    rec.error = "exception: " + String(e && e.message || e).replace(/\s+/g, " ").slice(0, 300);
    rec.finished_at = rec.finished_at || now();
    if (/dialog|unresponsive/i.test(rec.error)) { try { await page.dismissDialog(); rec.tool_info.dismissed_dialog_after = true; } catch {} }
    try { if (page) rec.tool_info.chat_url = await page.url(); } catch {}
    try { if (page) await page.screenshot({ path: `${A.screens}/${A.service}/${A.id}_err.png` }); } catch {}
    await writeRec();
    console.log(`RESULT ${A.service} ${A.id} error=exception ${rec.error.slice(11, 120)}`);
  }
}
