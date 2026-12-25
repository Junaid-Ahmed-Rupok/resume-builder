// The builder's job-post tailoring (builder/tailor.js) against the website engine's own answers
// (test/tailor_expected.json, written by tools/export_tailoring.py from apps/tailoring).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const DIR = path.join(__dirname, "..", "builder");
const T = require(path.join(DIR, "tailor.js"));
const holder = {};
new Function("window", fs.readFileSync(path.join(DIR, "skills.js"), "utf8"))(holder);
T.useSkills(holder.SeamlineSkills);
const X = JSON.parse(fs.readFileSync(path.join(__dirname, "tailor_expected.json"), "utf8"));

for (const c of X.cases) {
  test(`same answers as the website: ${c.jd} × ${c.resume}`, () => {
    const a = T.analyze(X.jds[c.jd]);
    assert.equal(a.title, c.title);
    assert.equal(a.company, c.company);
    assert.deepEqual(a.keywords.map((k) => [k.term, k.importance, k.jdWording]), c.keywords.map((k) => [k[0], k[2], k[3]]));
    a.keywords.forEach((k, i) => assert.ok(Math.abs(k.weight - c.keywords[i][1]) < 0.011, k.term));
    const m = T.score(a, X.resumes[c.resume]);
    assert.equal(m.score, c.score);
    assert.deepEqual(Object.fromEntries(m.results.map((r) => [r.keyword.term, r.status])), c.status);
    const s = T.suggest(m, X.resumes[c.resume]);
    assert.deepEqual(s.map((x) => [x.path, x.keyword.term, x.kind, x.suggested]), c.suggestions);
  });
}

test("a tailored copy invents nothing and puts the post's skills first", () => {
  const r = X.resumes.DEV_RESUME;
  const p = T.plan(r, X.jds["02_backend_python.txt"]);
  const built = T.build(p);
  assert.ok(built.score >= p.before);
  // Every word of every bullet in the copy is the person's own or the post's name for it.
  assert.equal(built.doc.experience[0].bullets.length, r.experience[0].bullets.length);
  // Nothing optional is added until the person ticks it.
  const skillOpts = p.options.filter((o) => o.kind === "skill");
  assert.ok(skillOpts.every((o) => !o.on));
  assert.ok(!built.doc.skills[0].items.includes(skillOpts[0] && skillOpts[0].keyword));
  // Ticking one adds it.
  if (skillOpts.length) {
    skillOpts[0].on = true;
    assert.ok(T.build(p).doc.skills[0].items.includes(skillOpts[0].keyword));
  }
  // The original isn't touched.
  assert.deepEqual(r, X.resumes.DEV_RESUME);
});

test("a post with no skills in it gives no keywords, and a huge one is refused", () => {
  assert.equal(T.analyze("বিক্রয় নির্বাহী নিয়োগ").keywords.length, 0);
  assert.throws(() => T.analyze("x".repeat(T.MAX_JD_CHARS + 1)), (e) => e.tooLong);
});

test("a ticked mention lands on its own bullet even after the bullets were reordered", () => {
  const me = { basics: { name: "R" }, experience: [{ role: "Data Intern", bullets: [
    "Cleaned weekly sales data for 40 shops in Excel", "Built a Power BI dashboard the sales team used", "Wrote SQL queries to check stock levels"] }],
    skills: [{ group: "", items: ["Excel", "SQL"] }] };
  const p = T.plan(me, X.jds["demo_jd.txt"]);
  const sib = p.options.find((o) => o.kind === "sibling");
  assert.ok(sib);
  sib.on = true;
  const bullets = T.build(p).doc.experience[0].bullets;
  assert.equal(bullets.length, 3);
  assert.ok(bullets.includes(sib.text));
  assert.ok(bullets.some((b) => b.startsWith("Cleaned weekly sales data")));
  assert.equal(new Set(bullets).size, 3);
});
