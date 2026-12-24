// The website's resume check (static/js/review.js).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { review } = require(path.join(__dirname, "..", "..", "static", "js", "review.js"));

const good = () => ({
  lang: "en",
  basics: { name: "A B", email: "a@b.com", phone: "1", headline: "Analyst", summary: "Analyst with three years in retail." },
  experience: [{ role: "Analyst", start: "2020", end: "2021", bullets: ["Built 3 dashboards", "Cut costs by 10%"] }],
  education: [{ degree: "B.Sc." }],
  skills: [{ group: "x", items: ["a", "b", "c", "d", "e"] }],
});
const texts = (d) => review(d).items.map((i) => i.text).join("\n");

test("a sound resume scores 100", () => assert.equal(review(good()).score, 100));
test("an empty one gets a floor, not a negative score", () => {
  const r = review({ basics: {} });
  assert.ok(r.score >= 5 && r.score < 40);
  assert.equal(r.items[0].cost, Math.max(...r.items.map((i) => i.cost)));
});
test("soft openings, missing numbers and pronouns are named", () => {
  const d = good();
  d.experience[0].bullets = ["Responsible for reports", "Managed my team", "Wrote documents"];
  assert.match(texts(d), /Responsible for/);
  assert.match(texts(d), /number in more bullets/);
  assert.match(texts(d), /Drop “I”/);
});
test("English-only rules leave Bangla resumes alone", () => {
  const d = good();
  d.lang = "bn"; d.experience[0].bullets = ["বিক্রয় প্রতিবেদন তৈরি করেছি"];
  assert.equal(review(d).score, 100);
});
