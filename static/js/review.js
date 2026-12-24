/* Resume check: what to fix before sending. Plain rules that run in the browser as you type,
   so nothing leaves the page. Tests: offline/test/review.test.js */
(function (root) {
  "use strict";

  var WEAK = /^(responsible for|duties included|worked on|worked with|helped( to)?|assisted( with| in)?|tasked with|involved in|participated in|in charge of)\b/i;
  var PRONOUN = /\b(I|my|me|we|our)\b/;
  var CLICHE = /\b(hard[- ]?working|team player|go-getter|detail[- ]oriented|self[- ]motivated|results?[- ]driven|think outside the box|fast learner|dynamic individual)\b/i;

  function words(s) { return String(s || "").trim().split(/\s+/).filter(Boolean); }
  function plural(n, one, many) { return n + " " + (n === 1 ? one : many || one + "s"); }

  function review(doc) {
    var b = doc.basics || {}, jobs = doc.experience || [], items = [], good = [];
    var english = (doc.lang || "en") === "en";
    function add(cost, section, text, why) { items.push({ cost: cost, section: section, text: text, why: why }); }

    if (!b.name) add(12, "basics", "Add your name", "It goes at the top of the page.");
    if (!/^\S+@\S+\.\S+$/.test(b.email || "")) add(12, "basics", "Add an email address that works", "It's how most employers reply.");
    if (!b.phone) add(6, "basics", "Add a phone number", "Recruiters often call first.");
    if (!b.headline) add(5, "basics", "Add a headline", "The job title you want, in the words job posts use.");
    if (b.name && b.phone && /^\S+@\S+\.\S+$/.test(b.email || "")) good.push("Employers can reach you");

    var sum = words(b.summary).length;
    if (!sum) add(6, "summary", "Write a two-line summary", "Who you are, what you're good at, what you want next.");
    else if (sum > 70) add(4, "summary", "Shorten your summary to about 50 words", "It's " + sum + " words now, and it gets skimmed.");
    else good.push("Your summary is a good length");

    var bullets = [];
    jobs.concat(doc.projects || []).forEach(function (e) {
      (e.bullets || []).forEach(function (t) { if (String(t).trim()) bullets.push(String(t).trim()); });
    });
    if (!jobs.length && !(doc.projects || []).length) add(18, "experience", "Add a job, internship or project", "This is the part people read most.");
    var bare = jobs.filter(function (j) { return !(j.bullets || []).some(function (t) { return String(t).trim(); }); }).length;
    if (bare) add(8, "experience", plural(bare, "job has", "jobs have") + " no bullet points", "Say what you did there, in two to five lines.");
    var undated = jobs.filter(function (j) { return !j.start && !j.end; }).length;
    if (undated) add(4, "experience", "Add dates to " + plural(undated, "job"), "Readers check the timeline first.");

    if (bullets.length && english) {
      var numbers = bullets.filter(function (t) { return /\d|\b(two|three|four|five|six|seven|eight|nine|ten|dozen|hundred|half)\b/i.test(t); }).length;
      if (numbers / bullets.length < 0.4) add(14, "experience", "Put a number in more bullets", "Only " + numbers + " of " + bullets.length + " have one. How many, how much, how often, how fast?");
      else good.push(numbers + " of " + bullets.length + " bullets show a number");
      var weak = bullets.filter(function (t) { return WEAK.test(t); });
      if (weak.length) add(Math.min(12, 4 * weak.length), "experience", "Start with what you did, not “" + weak[0].match(WEAK)[0] + "”", plural(weak.length, "bullet opens", "bullets open") + " softly. Try Built, Ran, Cut, Taught.");
      else good.push("Every bullet starts strongly");
      var first = {}, repeat = "";
      bullets.forEach(function (t) { var w = words(t)[0].toLowerCase(); first[w] = (first[w] || 0) + 1; if (first[w] >= 3 && w.length > 3) repeat = words(t)[0]; });
      if (repeat) add(4, "experience", "Vary your opening words", "“" + repeat + "” starts three or more bullets.");
      var me = bullets.filter(function (t) { return PRONOUN.test(t); }).length;
      if (me) add(4, "experience", "Drop “I” and “my” from " + plural(me, "bullet"), "Everyone knows it's about you.");
    }
    var long = bullets.filter(function (t) { return words(t).length > 32; }).length;
    if (long) add(5, "experience", "Cut " + plural(long, "long bullet") + " to two lines", "Past 32 words, people stop reading.");
    var cliche = (String(b.summary || "") + " " + bullets.join(" ")).match(CLICHE);
    if (cliche) add(4, b.summary && CLICHE.test(b.summary) ? "summary" : "experience", "Show it instead of saying “" + cliche[0].toLowerCase() + "”", "Everyone writes this. An example says more.");

    var skills = (doc.skills || []).reduce(function (n, s) { return n + (s.items || []).length; }, 0);
    if (skills < 5) add(8, "skills", "List at least five skills", "Hiring software searches this section first.");
    else good.push(skills + " skills listed");
    if (!(doc.education || []).length) add(6, "education", "Add your education", "Many employers filter on it.");

    items.sort(function (x, y) { return y.cost - x.cost; });
    var lost = items.reduce(function (n, i) { return n + i.cost; }, 0);
    return { score: Math.max(5, 100 - lost), items: items, good: good };
  }

  if (typeof module !== "undefined" && module.exports) module.exports = { review: review };
  else root.seamlineReview = review;
})(this);
