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
  for (let i = 0; i < 60 && !ready; i++) { const s = await page.evaluate(pageState, A.service); ready = s.input && s.text.length === 0; if (!ready) await sleep(500); }
  if (!ready) throw new Error("new chat not ready (input missing or old answer still shown)");

  const tabsBefore = (await task.tabs()).length;
  const lightTok = A.service === "toktok" && (await page.evaluate(() => !!document.querySelector('textarea[placeholder^="톡톡박사에게"]')));
  if (lightTok) {
    await page.fill('textarea[placeholder^="톡톡박사에게"]', q);
    await sleep(600);
  } else {
    if (!(await page.evaluate(focusInput, A.service))) throw new Error("input not found");
    await page.keyboard.insertText(q);
    await sleep(600);
  }
  rec.started_at = now();
  const tSend = Date.now();
  if (lightTok) await page.press('textarea[placeholder^="톡톡박사에게"]', "Enter");
  else await page.keyboard.press("Enter");

  let lastLen = -1, lastChange = Date.now(), genOffAt = null, done = false, everStarted = false, s;
  while (true) {
    await sleep(1000);
    s = await page.evaluate(pageState, A.service);
    const t = Date.now();
    if (s.text.length !== lastLen) { lastLen = s.text.length; lastChange = t; }
    if (s.generating) genOffAt = null; else if (genOffAt === null) genOffAt = t;
    if (!cfg.okUrl(s.url) || (await task.tabs()).length > tabsBefore) { rec.error = "action_flow"; break; }
    if (s.limitMsg) { rec.error = "limit"; break; }
    if (s.text.length > 0 && !s.generating && t - lastChange >= 6000 && genOffAt !== null && t - genOffAt >= 1000) { done = true; break; }
    if (s.generating || s.text.length > 0) everStarted = true;
    if (!everStarted && t - tSend > 45000) { rec.error = "not_sent"; break; }
    if (t - tSend > 240000) { rec.error = "timeout"; break; }
  }
  rec.finished_at = now();
  rec.latency_s = Math.round((Math.max(lastChange, done ? genOffAt : lastChange) - tSend) / 100) / 10;
  rec.answer_text = s.text;
  rec.tool_info.chat_url = s.url;
  if (rec.error === "limit") rec.tool_info.limit_message = s.limitMsg;

  const shots = await screenshots();
  rec.tool_info.screenshots = shots;

  if (rec.error !== "action_flow") {
    let src = [];
    if (A.service === "adot") src = await page.evaluate(adotSources);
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
