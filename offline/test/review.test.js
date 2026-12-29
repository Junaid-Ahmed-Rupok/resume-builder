// The website's resume check and spelling helper (static/js/review.js, static/js/spelling.js).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const js = (f) => require(path.join(__dirname, "..", "..", "static", "js", f));
const { review, fieldProblem } = js("review.js");
const { slips, correct } = js("spelling.js");

const good = () => ({
  lang: "en",
  basics: { name: "A B", email: "a@b.com", phone: "1", headline: "Analyst", summary: "Analyst with three years in retail." },
  experience: [{ role: "Analyst", start: "2020", end: "2021", bullets: ["Built 3 dashboards", "Cut costs by 10%"] }],
  education: [{ degree: "B.Sc." }],
  skills: [{ group: "x", items: ["a", "b", "c", "d", "e"] }],
});
const texts = (d, s) => review(d, s).items.map((i) => i.text).join("\n");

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
test("a finding points at the exact line", () => {
  const d = good();
  d.experience[0].bullets = ["Built 3 dashboards", "Responsible for 4 reports"];
  assert.equal(review(d).items[0].path, "experience[0].bullets[1]");
});
test("spelling slips come with their fix and place", () => {
  const d = good();
  d.experience[0].bullets[1] = "Recieved 2 awards for managment";
  const item = review(d).items.find((i) => i.fixes);
  assert.deepEqual(item.fixes.map((f) => [f.path, f.bad, f.good]), [
    ["experience[0].bullets[1]", "Recieved", "Received"], ["experience[0].bullets[1]", "managment", "management"]]);
});
test("our sample's lines in a real resume are caught", () => {
  const sample = good();
  sample.basics.summary = "Short";
  sample.experience[0].bullets = ["Built a sales dashboard used by 40 regional managers"];
  const d = good();
  d.experience[0].bullets.push("Built a sales dashboard used by 40 regional managers");
  assert.match(texts(d, sample), /Replace 1 line from our sample/);
  assert.doesNotMatch(texts(good(), sample), /sample/);
});

test("correct() keeps capitals and leaves the rest alone", () => {
  assert.equal(correct("Recieved the the award, SEPERATE teams , sales,marketing"), "Received the award, SEPARATE teams, sales, marketing");
  assert.equal(correct(correct("alot of phyton")), "a lot of Python");
});
test("addresses, versions and right words are never touched", () => {
  for (const ok of ["github.com/me", "https://linkedin.com/in/a", "my_github", "Organised and organized", "had had", "Store manger duties",
    "latex gloves", "10,000 users", "Labelled, labeled", "HTML,CSS", "Node.js", "commitment's", "Dhaka, Bangladesh"]) {
    assert.deepEqual(slips(ok), [], ok);
  }
});
test("no fix is itself a slip", () => {
  const src = require("node:fs").readFileSync(path.join(__dirname, "..", "..", "static", "js", "spelling.js"), "utf8");
  const pairs = src.match(/[a-z']+:[A-Za-z_.']+(?= )/g);
  assert.ok(pairs.length > 300);
  for (const p of pairs) {
    const right = p.split(":")[1].replace("_", " ");
    assert.equal(correct(right), right, p);
  }
});

test("email typos get a suggestion", () => {
  assert.equal(fieldProblem("email", "ayesha@gmial.com").fix, "ayesha@gmail.com");
  assert.match(fieldProblem("email", "ayesha").text, /@/);
  assert.equal(fieldProblem("email", "ayesha@yahoo.co.uk"), null);
  assert.equal(fieldProblem("email", ""), null);
});
test("an end before its start is caught, however the dates are written", () => {
  for (const [start, end, bad] of [["Mar 2021", "2019", 1], ["03/2021", "02/2021", 1], ["Mar 2021", "2021", 0], ["2021", "2021", 0],
    ["2020", "Present", 0], ["Spring term", "2019", 0], ["Dec 2022", "January 2022", 1]]) {
    assert.equal(!!fieldProblem("end", end, { start }), !!bad, start + " to " + end);
  }
});
test("Bangla digits count in a phone number", () => assert.equal(fieldProblem("phone", "০১৭১১২২৩৩৪৪"), null));
