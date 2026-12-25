// Reading pasted resumes and notes (builder/importer.js) against the website importer's own answers
// (test/importer_expected.json, written by tools/export_importer.py from apps/documents/importer.py).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const I = require(path.join(__dirname, "..", "builder", "importer.js"));
const X = JSON.parse(fs.readFileSync(path.join(__dirname, "importer_expected.json"), "utf8"));

for (const [name, c] of Object.entries(X)) {
  test(`same answer as the website: ${name}`, () => {
    assert.deepEqual(I.readText(c.text), c.expected);
  });
}

test("labelled notes give the name and headline", () => {
  const r = I.readPerson("Name: Karim Uddin\nTitle: Sales Executive\nkarim@example.com | 01711-000000\n\nSkills\nNegotiation, CRM, Excel");
  assert.equal(r.doc.basics.name, "Karim Uddin");
  assert.equal(r.doc.basics.headline, "Sales Executive");
  assert.equal(r.doc.basics.email, "karim@example.com");
});

test("a resume written out as text reads back the same", () => {
  const holder = {};
  new Function("window", fs.readFileSync(path.join(__dirname, "..", "builder", "samples.js"), "utf8"))(holder);
  const s = holder.SeamlineSamples.industry;
  const d = I.readText(I.toText(s)).doc;
  assert.equal(d.basics.name, s.basics.name);
  assert.equal(d.basics.email, s.basics.email);
  assert.equal(d.experience.length, s.experience.length);
  assert.deepEqual(d.experience.map((e) => e.role), s.experience.map((e) => e.role));
  assert.deepEqual(d.experience[0].bullets, s.experience[0].bullets);
  assert.equal(d.education[0].school, s.education[0].school);
});

test("too little text is refused", () => {
  assert.throws(() => I.readText("Ayesha"), (e) => e.tooShort);
});
