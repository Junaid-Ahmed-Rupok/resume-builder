/* Resume check: what to fix before sending. Plain rules that run in the browser as you type,
   so nothing leaves the page. Every finding says where it is (`path`), so one press goes to the line,
   and spelling slips carry their fix. Tests: offline/test/review.test.js */
(function (root) {
  "use strict";

  var spelling = typeof module !== "undefined" && module.exports ? require("./spelling.js") : root.seamlineSpelling;
  var WEAK = /^(responsible for|duties included|worked on|worked with|helped( to)?|assisted( with| in)?|tasked with|involved in|participated in|in charge of)\b/i;
  var PRONOUN = /\b(I|my|me|we|our)\b/;
  var CLICHE = /\b(hard[- ]?working|team player|go-getter|detail[- ]oriented|self[- ]motivated|results?[- ]driven|think outside the box|fast learner|dynamic individual)\b/i;
  var NUMBER = /\d|\b(two|three|four|five|six|seven|eight|nine|ten|dozen|hundred|half)\b/i;
  var EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@.]{2,}$/;
  var MONTHS = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };
  // Addresses that look right and never arrive.
  var MAIL = { "gmial.com": "gmail.com", "gamil.com": "gmail.com", "gmal.com": "gmail.com", "gmai.com": "gmail.com", "gmail.con": "gmail.com",
    "gmail.co": "gmail.com", "gmail.cm": "gmail.com", "gnail.com": "gmail.com", "gmaill.com": "gmail.com", "gmail.om": "gmail.com",
    "yaho.com": "yahoo.com", "yahooo.com": "yahoo.com", "yahoo.con": "yahoo.com", "yahoo.co": "yahoo.com", "yhaoo.com": "yahoo.com",
    "hotmial.com": "hotmail.com", "hotmal.com": "hotmail.com", "hotmail.con": "hotmail.com", "outlok.com": "outlook.com",
    "outlook.con": "outlook.com", "iclod.com": "icloud.com", "icloud.con": "icloud.com" };

  function words(s) { return String(s || "").trim().split(/\s+/).filter(Boolean); }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many || one + "s"); }

  /* "Mar 2023", "03/2021" or "2019" as months since year 0. A bare year covers `last ? December : January`. */
  function month(text, last) {
    var t = String(text || "").toLowerCase(), y = t.match(/\b(19|20)\d\d\b/);
    if (/present|current|now|ongoing|today/.test(t)) return Infinity;
    if (!y) return null;
    var name = t.match(/\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)/), num = t.match(/\b(0?[1-9]|1[0-2])[/.-](19|20)\d\d/);
    return +y[0] * 12 + (name ? MONTHS[name[1]] : num ? +num[1] : last ? 12 : 1);
  }

  /* What's wrong with one box, or null. Shown when the person leaves the box, never while they type. */
  function fieldProblem(key, value, item) {
    var v = String(value || "").trim();
    if (!v) return null;
    if (key === "email") {
      var domain = v.split("@")[1];
      if (domain && MAIL[domain.toLowerCase()]) {
        var right = v.split("@")[0] + "@" + MAIL[domain.toLowerCase()];
        return { text: "Did you mean " + right + "?", fix: right };
      }
      if (!EMAIL.test(v)) return { text: v.indexOf("@") < 0 ? "An email address needs an @, like you@example.com." : "Check the part after the @. It should look like example.com." };
    }
    if (key === "phone" && v.replace(/[^\d\u09e6-\u09ef]/g, "").length < 7) return { text: "This looks too short for a phone number. Add the country and area code." };
    if ((key === "url") && (/\s/.test(v) || v.indexOf(".") < 0)) return { text: "This isn't a web address. It should look like https://linkedin.com/in/you." };
    if (key === "end" && item && item.start) {
      var from = month(item.start, false), to = month(v, true);
      if (from && to && to < from) return { text: "This is before the start date (" + item.start + ")." };
    }
    return null;
  }

  /* Every sentence worth spell-checking, with its place in the document. */
  function sentences(doc) {
    var out = [], b = doc.basics || {};
    function push(path, section, text) { if (text && String(text).trim()) out.push({ path: path, section: section, text: String(text) }); }
    push("basics.headline", "basics", b.headline);
    push("basics.summary", "summary", b.summary);
    ["experience", "projects"].forEach(function (key) {
      (doc[key] || []).forEach(function (e, i) {
        push(key + "[" + i + "].role", key, e.role);
        (e.bullets || []).forEach(function (t, j) { push(key + "[" + i + "].bullets[" + j + "]", key, t); });
      });
    });
    (doc.education || []).forEach(function (e, i) { push("education[" + i + "].degree", "education", e.degree); });
    (doc.skills || []).forEach(function (s, i) {
      (s.items || []).forEach(function (t, j) { push("skills[" + i + "].items[" + j + "]", "skills", t); });
    });
    return out;
  }

  function review(doc, sample) {
    var b = doc.basics || {}, jobs = doc.experience || [], items = [], good = [];
    var english = (doc.lang || "en") === "en";
    function add(cost, section, text, why, path, more) {
      var item = { cost: cost, section: section, text: text, why: why, path: path || "" };
      if (more) Object.keys(more).forEach(function (k) { item[k] = more[k]; });
      items.push(item);
    }

    // The sample's words left in someone's real resume: the worst thing we could let through.
    if (sample) {
      var theirs = [], left = null, count = 0;
      sentences(sample).forEach(function (s) { if (words(s.text).length > 5) theirs.push(s.text.trim()); });
      sentences(doc).forEach(function (s) { if (theirs.indexOf(s.text.trim()) >= 0) { count++; left = left || s; } });
      if (count) add(20, left.section, "Replace " + plural(count, "line") + " from our sample", "Ayesha did this, not you. An employer may ask about it.", left.path);
    }

    if (!b.name) add(12, "basics", "Add your name", "It goes at the top of the page.", "basics.name");
    var mail = fieldProblem("email", b.email);
    if (!b.email) add(12, "basics", "Add an email address", "It's how most employers reply.", "basics.email");
    else if (mail) add(12, "basics", "Check your email address", mail.text, "basics.email", mail.fix ? { fixes: [{ path: "basics.email", bad: b.email, good: mail.fix }] } : null);
    if (!b.phone) add(6, "basics", "Add a phone number", "Recruiters often call first.", "basics.phone");
    if (!b.headline) add(5, "basics", "Add a headline", "The job title you want, in the words job posts use.", "basics.headline");
    if (b.name && b.phone && b.email && !mail) good.push("Employers can reach you");

    if (english) {
      var fixes = [], seen = {}, where = null;
      sentences(doc).forEach(function (s) {
        spelling.slips(s.text).forEach(function (x) {
          fixes.push({ path: s.path, bad: x.bad, good: x.good });
          seen[x.bad.trim() + " → " + x.good.trim()] = 1;
          where = where || s;
        });
      });
      if (fixes.length) {
        var shown = Object.keys(seen);
        add(Math.min(16, 4 * fixes.length), where.section, "Fix " + plural(fixes.length, "spelling slip"),
          shown.slice(0, 3).join(", ") + (shown.length > 3 ? " and " + (shown.length - 3) + " more" : ""), where.path, { fixes: fixes });
      } else if (jobs.length) good.push("No common spelling slips found");
    }

    var sum = words(b.summary).length;
    if (!sum) add(6, "summary", "Write a two-line summary", "Who you are, what you're good at, what you want next.", "basics.summary");
    else if (sum > 70) add(4, "summary", "Shorten your summary to about 50 words", "It's " + sum + " words now, and it gets skimmed.", "basics.summary");
    else good.push("Your summary is a good length");

    var bullets = [];
    ["experience", "projects"].forEach(function (key) {
      (doc[key] || []).forEach(function (e, i) {
        (e.bullets || []).forEach(function (t, j) {
          if (String(t).trim()) bullets.push({ text: String(t).trim(), path: key + "[" + i + "].bullets[" + j + "]", section: key });
        });
      });
    });
    if (!jobs.length && !(doc.projects || []).length) add(18, "experience", "Add a job, internship or project", "This is the part people read most.");
    var bare = jobs.map(function (j, i) { return (j.bullets || []).some(function (t) { return String(t).trim(); }) ? -1 : i; }).filter(function (i) { return i >= 0; });
    if (bare.length) add(8, "experience", plural(bare.length, "job has", "jobs have") + " no bullet points", "Say what you did there, in two to five lines.", "experience[" + bare[0] + "].role");
    var undated = jobs.map(function (j, i) { return !j.start && !j.end ? i : -1; }).filter(function (i) { return i >= 0; });
    if (undated.length) add(4, "experience", "Add dates to " + plural(undated.length, "job"), "Dates are among the first things recruiters look at.", "experience[" + undated[0] + "].start");
    ["experience", "education"].some(function (key) {
      return (doc[key] || []).some(function (e, i) {
        var wrong = fieldProblem("end", e.end, e);
        if (wrong) add(6, key, "Check the dates of " + (e.role || e.degree || "one entry"), "The end is before the start.", key + "[" + i + "].end");
        return !!wrong;
      });
    });

    if (bullets.length && english) {
      var plain = bullets.filter(function (t) { return !NUMBER.test(t.text); }), numbers = bullets.length - plain.length;
      if (numbers / bullets.length < 0.4) add(14, plain[0].section, "Put a number in more bullets", "Only " + numbers + " of " + bullets.length + " have one. How many, how much, how often, how fast?", plain[0].path);
      else good.push(numbers + " of " + bullets.length + " bullets show a number");
      var weak = bullets.filter(function (t) { return WEAK.test(t.text); });
      if (weak.length) add(Math.min(12, 4 * weak.length), weak[0].section, "Start with what you did, not “" + weak[0].text.match(WEAK)[0] + "”", plural(weak.length, "bullet opens", "bullets open") + " softly. Try Built, Ran, Cut, Taught.", weak[0].path);
      else good.push("Every bullet starts strongly");
      var first = {}, repeat = null;
      bullets.forEach(function (t) { var w = words(t.text)[0].toLowerCase(); first[w] = (first[w] || 0) + 1; if (first[w] >= 3 && w.length > 3) repeat = t; });
      if (repeat) add(4, repeat.section, "Vary your opening words", "“" + words(repeat.text)[0] + "” starts three or more bullets.", repeat.path);
      var me = bullets.filter(function (t) { return PRONOUN.test(t.text); });
      if (me.length) add(4, me[0].section, "Drop “I” and “my” from " + plural(me.length, "bullet"), "Everyone knows it's about you.", me[0].path);
    }
    var long = bullets.filter(function (t) { return words(t.text).length > 32; });
    if (long.length) add(5, long[0].section, "Cut " + plural(long.length, "long bullet") + " to two lines", "Long sentences lose recruiters, who skim first.", long[0].path);
    var texts = [{ text: String(b.summary || ""), path: "basics.summary", section: "summary" }].concat(bullets);
    var cliche = texts.filter(function (t) { return CLICHE.test(t.text); })[0];
    if (cliche) add(4, cliche.section, "Show it instead of saying “" + cliche.text.match(CLICHE)[0].toLowerCase() + "”", "Everyone writes this. An example says more.", cliche.path);

    var skills = (doc.skills || []).reduce(function (n, s) { return n + (s.items || []).length; }, 0);
    if (skills < 5) add(8, "skills", "List at least five skills", "Hiring software searches this section first.");
    else good.push(skills + " skills listed");
    if (!(doc.education || []).length) add(6, "education", "Add your education", "Many employers filter on it.");

    items.sort(function (x, y) { return y.cost - x.cost; });
    var lost = items.reduce(function (n, i) { return n + i.cost; }, 0);
    return { score: Math.max(5, 100 - lost), items: items, good: good };
  }

  if (typeof module !== "undefined" && module.exports) module.exports = { review: review, fieldProblem: fieldProblem };
  else { root.seamlineReview = review; root.seamlineFieldProblem = fieldProblem; }
})(this);
