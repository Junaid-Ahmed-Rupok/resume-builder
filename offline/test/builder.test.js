// Tests for the offline builder (offline/builder) that runs inside the Android and Windows apps.
// Run: cd offline && npm ci && npm test
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM } = require("jsdom");

const DIR = path.join(__dirname, "..", "builder");
const R = require(path.join(DIR, "render.js"));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function boot(platform) {
  const html = fs.readFileSync(path.join(DIR, "index.html"), "utf8").replace(/<script src="[^"]+"><\/script>/g, "");
  const dom = new JSDOM(html, { runScripts: "outside-only", url: "https://appassets.androidplatform.net/assets/builder/index.html", pretendToBeVisual: true });
  const w = dom.window;
  const errors = [];
  w.addEventListener("error", (e) => errors.push(e.message));
  w.scrollTo = () => {};
  w.HTMLElement.prototype.scrollIntoView = () => {};
  w.TextEncoder = TextEncoder;
  w.document.fonts = { ready: Promise.resolve() };
  w.confirm = () => true;
  const sent = [];
  if (platform === "android") w.SeamlineAndroid = { postMessage: (m) => sent.push(JSON.parse(m)) };
  if (platform === "desktop") {
    w.seamlineDesktop = {
      savePdf: async (name) => { sent.push({ type: "pdf", name }); return true; },
      saveFile: async (name, text) => { sent.push({ type: "file", name, text }); return true; },
    };
  }
  for (const f of ["render.js", "i18n.js", "samples.js", "skills.js", "tailor.js", "importer.js", "app.js"]) w.eval(fs.readFileSync(path.join(DIR, f), "utf8"));
  const $ = (s) => w.document.querySelector(s);
  const $$ = (s) => [...w.document.querySelectorAll(s)];
  const click = (text) => {
    const b = $$("button,label").find((x) => x.textContent.trim() === text || x.getAttribute("aria-label") === text || (x.querySelector(".tpl-name") || {}).textContent === text);
    assert.ok(b, `no button "${text}"`);
    b.click();
  };
  const type = (selector, value) => {
    const box = $(selector);
    box.value = value;
    box.dispatchEvent(new w.Event("input"));
  };
  return { w, $, $$, click, type, sent, errors };
}

test("render escapes what people type and never links to javascript:", () => {
  const html = R.render({ basics: { name: "<img src=x onerror=alert(1)>", links: [{ label: "x", url: "javascript:alert(1)" }] } }, "modern");
  assert.ok(!html.includes("<img src=x"));
  assert.ok(!html.includes("javascript:"));
  assert.ok(html.includes("&lt;img"));
});

test("Bangla dates and headings match the website's", () => {
  assert.equal(R.dateText("Mar 2023 – Present", "bn"), "মার্চ ২০২৩ – বর্তমান");
  assert.equal(R.dateText("২০২১", "en"), "2021");
  const html = R.render({ lang: "bn", experience: [{ role: "A", start: "Jan 2020", end: "Present" }] }, "classic");
  assert.ok(html.includes("পেশাগত অভিজ্ঞতা"));
});

test("every template renders both samples", () => {
  const holder = {};
  new Function("window", fs.readFileSync(path.join(DIR, "samples.js"), "utf8"))(holder);
  for (const name of R.TEMPLATE_NAMES) {
    for (const key of ["industry", "bd"]) {
      const html = R.render(holder.SeamlineSamples[key], name);
      assert.ok(html.includes(`doc--${name}`));
      assert.ok(html.includes("Ayesha Rahman"));
    }
  }
});

test("Android: sample, edit, template, PDF and backup", async () => {
  const app = boot("android");
  assert.equal(app.$("h1").textContent, "Make a resume that gets noticed");
  app.click("Try the sample");
  await sleep(20);
  app.click("Preview");
  await sleep(20);
  assert.ok(app.$("#paper").innerHTML.includes("Ayesha Rahman"));
  app.click("Design");
  app.click("Classic");
  await sleep(20);
  app.click("Content");
  app.type("input[autocomplete='name']", "Test Person");
  app.click("Add a job");
  app.click("Save PDF");
  await sleep(30);
  app.click("Back up");
  await sleep(10);
  assert.deepEqual(app.sent.map((m) => m.type), ["print", "save"]);
  assert.equal(app.sent[0].title, "Test Person - Resume");
  assert.ok(app.$("#print-root").innerHTML.includes("doc--classic"));
  const backup = JSON.parse(Buffer.from(app.sent[1].data, "base64").toString("utf8"));
  assert.equal(backup.resumes[0].doc.basics.name, "Test Person");
  const stored = JSON.parse(app.w.localStorage.getItem("seamline.offline.v1"));
  assert.equal(stored.resumes[0].template, "classic");
  assert.equal(stored.resumes[0].doc.experience.length, 3);
  assert.deepEqual(app.errors, []);
});

test("a PDF needs a name, and an untouched new resume isn't kept", async () => {
  const app = boot("android");
  app.click("New resume");
  app.click("Save PDF");
  await sleep(20);
  assert.equal(app.sent.length, 0);
  assert.match(app.$("#toast").textContent, /name/);
  app.click("Back");
  assert.equal(app.$$(".resume-card").length, 0);
});

test("Windows: PDF and backup go through the desktop bridge", async () => {
  const app = boot("desktop");
  app.click("Bangladesh sample (বাংলা)");
  await sleep(10);
  app.click("Save PDF");
  await sleep(30);
  app.click("Back up");
  await sleep(10);
  assert.deepEqual(app.sent.map((m) => m.type), ["pdf", "file"]);
  assert.equal(app.sent[0].name, "Ayesha Rahman - Resume.pdf");
});

test("Bangla screens, and restoring a backup", async () => {
  const app = boot("browser");
  app.click("বাংলা");
  assert.equal(app.$("h1").textContent, "নজরকাড়া রিজিউমে বানান");
  const payload = JSON.stringify({ seamline_backup: 1, resumes: [{ title: "Old", template: "minimal", doc: { basics: { name: "Restored" } } }] });
  const input = app.$("#restore-file");
  Object.defineProperty(input, "files", { value: [new app.w.File([payload], "b.json", { type: "application/json" })] });
  input.dispatchEvent(new app.w.Event("change"));
  await sleep(100);
  assert.deepEqual(app.$$(".card-title").map((x) => x.textContent), ["Old"]);
  assert.deepEqual(app.errors, []);
});

test("Tailor to a job: paste a post, get a tailored copy, tick what's true, save the PDF", async () => {
  const app = boot("android");
  const post = fs.readFileSync(path.join(__dirname, "..", "..", "apps", "tailoring", "demo_jd.txt"), "utf8");
  const me = fs.readFileSync(path.join(__dirname, "importer_inputs", "notes.txt"), "utf8");
  app.click("Tailor to a job");
  assert.ok(app.$("#person-text") && app.$("#jd-text"), "two boxes");
  app.click("Make my tailored CV");
  assert.ok(app.$("#toast").textContent.includes("Add your details first"));
  app.type("#person-text", me);
  app.click("Make my tailored CV");
  assert.ok(app.$("#toast").textContent.includes("Paste the job post first"));
  app.type("#jd-text", post);
  app.click("Make my tailored CV");
  assert.ok(app.$(".match-card").textContent.includes("Data Analyst at Northwind Retail"));
  const before = parseInt(app.$(".mn.before strong").textContent, 10);
  const now = () => parseInt(app.$("#match-now").textContent, 10);
  assert.ok(now() >= before);
  const store = () => JSON.parse(app.w.localStorage.getItem("seamline.offline.v1"));
  const tailored = store().resumes[0];
  assert.equal(tailored.title, "Data Analyst at Northwind Retail");
  assert.equal(tailored.doc.basics.name, "Rafiq Islam");
  assert.equal(tailored.doc.experience[0].company, "Grameen Foods Ltd.");
  // The details are kept for next time.
  assert.equal(store().personInfo, me);
  // Ticking a skill the person says they have adds it and raises the match.
  const skill = app.$$(".opt input").find((x) => x.id.startsWith("opt-k"));
  assert.ok(skill, "no skill to tick");
  const was = now();
  skill.checked = true;
  skill.dispatchEvent(new app.w.Event("change"));
  assert.ok(now() > was);
  assert.ok(store().resumes[0].doc.skills[0].items.length > tailored.doc.skills[0].items.length);
  app.click("Save PDF");
  await sleep(20);
  assert.equal(app.sent.at(-1).type, "print");
  app.click("Back");
  assert.ok(app.$(".chip.job"));
  assert.deepEqual(app.errors, []);
});

test("Tailor to a job: a post with no skills says so", () => {
  const app = boot("browser");
  app.click("Tailor to a job");
  app.type("#person-text", fs.readFileSync(path.join(__dirname, "importer_inputs", "plain.txt"), "utf8"));
  app.type("#jd-text", "আমরা লোক নিচ্ছি");
  app.click("Make my tailored CV");
  assert.ok(app.$("#toast").textContent.includes("couldn't find any skills"));
  assert.ok(app.$("#jd-text"));
});

test("Tailor to a job: a saved CV can fill the first box and is used as it is", () => {
  const app = boot("browser");
  app.click("Try the sample");
  app.click("Back");
  app.click("Tailor to a job");
  const pick = app.$("select.small-select");
  pick.value = pick.options[1].value;
  pick.dispatchEvent(new app.w.Event("change"));
  assert.ok(app.$("#person-text").value.startsWith("Ayesha Rahman"));
  app.type("#jd-text", fs.readFileSync(path.join(__dirname, "..", "..", "apps", "tailoring", "demo_jd.txt"), "utf8"));
  app.click("Make my tailored CV");
  const saved = JSON.parse(app.w.localStorage.getItem("seamline.offline.v1")).resumes;
  assert.equal(saved[0].doc.basics.name, "Ayesha Rahman");
  assert.equal(saved[0].doc.projects[0].name, saved[1].doc.projects[0].name);
  assert.deepEqual(app.errors, []);
});
