/* Seamline offline builder: tailor a resume to a pasted job post.
   A JavaScript port of the website's engine (apps/tailoring/engine.py and text.py), using the same
   skills dictionary (skills.js, generated from apps/tailoring/skills.py). No AI and no internet.
   offline/test/tailor.test.js checks it against the website engine's answers.

   It never invents experience: it reorders, uses the job post's wording for things the person
   already wrote, and lists anything else as "add this only if it's true for you". */
(function (root) {
  "use strict";

  var MAX_JD_CHARS = 20000;
  var MAX_KEYWORDS = 40;
  var SEP = "\u0001";

  // ------------------------------------------------------------ text (text.py)

  var REPLACEMENTS = { "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
    "\u2018": "'", "\u2019": "'", "\u201C": '"', "\u201D": '"', "\u00A0": " " };

  function normalise(text) {
    var t = String(text || "").normalize("NFKC");
    return t.replace(/[\u2010-\u2014\u2018\u2019\u201C\u201D\u00A0]/g, function (c) { return REPLACEMENTS[c] || c; });
  }

  function tokenize(text) {
    var re = /\.?[a-z0-9][a-z0-9+#]*(?:\.[a-z0-9+#]+)*/gi, out = [], m;
    while ((m = re.exec(text))) {
      var raw = m[0], start = m.index;
      if (raw.charAt(0) === "." && !(raw.toLowerCase() === ".net" && (start === 0 || " (,/".indexOf(text.charAt(start - 1)) >= 0))) {
        raw = raw.slice(1); start += 1;
      }
      out.push({ text: raw.toLowerCase(), raw: raw, start: start, end: m.index + m[0].length });
    }
    return out;
  }

  function phraseKey(phrase) { return tokenize(normalise(phrase)).map(function (t) { return t.text; }); }
  function rawKey(phrase) { return tokenize(normalise(phrase)).map(function (t) { return t.raw; }); }

  function isLower(s) { return s.toLowerCase() !== s.toUpperCase() && s === s.toLowerCase(); }
  function isLowerChar(c) { return c !== c.toUpperCase() && c === c.toLowerCase(); }
  function strip(s, chars) {
    var a = 0, b = s.length;
    while (a < b && chars.indexOf(s.charAt(a)) >= 0) a++;
    while (b > a && chars.indexOf(s.charAt(b - 1)) >= 0) b--;
    return s.slice(a, b);
  }
  var WS = " \t\n\r\v\f";
  function trim(s) { return strip(s, WS); }
  function escRe(s) { return s.replace(/[.*+?^${}()|[\]\\\/-]/g, "\\$&"); }
  function lowerCmp(a, b) { a = a.toLowerCase(); b = b.toLowerCase(); return a < b ? -1 : a > b ? 1 : 0; }
  /** Python's round(): halves go to the even number. */
  function pyRound(x, digits) {
    var f = Math.pow(10, digits || 0), v = x * f, r = Math.round(v);
    if (Math.abs(v % 1) === 0.5 && r % 2 !== 0) r -= 1;
    return r / f;
  }

  // ------------------------------------------------------------ dictionary (skills.py)

  var DICT = null;

  function buildDictionary(data) {
    var skills = {}, lower = {}, cased = {}, contextOnly = {}, maxLen = 1;
    var needs = {};
    data.needsContext.forEach(function (w) { needs[w] = true; });
    data.skills.forEach(function (row) {
      var s = { term: row[0], label: row[1], category: row[2], group: row[3], aliases: row[4] || [],
        cs: row[5] || [], listy: !!row[6], evidence: row[7] || [] };
      skills[s.term] = s;
    });
    Object.keys(skills).forEach(function (term) {
      var s = skills[term];
      var names = s.cs.length ? s.aliases.slice() : [s.label].concat(s.aliases);
      if (s.cs.length && s.cs.indexOf(s.label) < 0) names.push(s.label);
      names.forEach(function (name) {
        var key = phraseKey(name);
        if (!key.length) return;
        if (key.length === 1 && needs[key[0]]) contextOnly[key[0]] = true;
        var k = key.join(SEP);
        if (!(k in lower)) lower[k] = s.term;
        maxLen = Math.max(maxLen, key.length);
      });
      s.cs.forEach(function (name) {
        var key = rawKey(name);
        cased[key.join(SEP)] = s.term;
        maxLen = Math.max(maxLen, key.length);
      });
    });
    return { skills: skills, lower: lower, cased: cased, contextOnly: contextOnly, maxLen: maxLen, implies: data.implies || {} };
  }

  function dict() {
    if (!DICT) {
      var data = typeof window !== "undefined" && window.SeamlineSkills;
      if (!data) throw new Error("skills.js isn't loaded");
      DICT = buildDictionary(data);
    }
    return DICT;
  }

  // ------------------------------------------------------------ matching

  var LIST_BEFORE = { "and": 1, "or": 1, "in": 1, "with": 1, "using": 1, "&": 1 };
  var LIST_AFTER = { "and": 1, "or": 1 };
  var LIST_CHARS = ",/();|:•·";

  function neighbourChar(text, i, step) {
    while (i >= 0 && i < text.length && text.charAt(i) === " ") i += step;
    return i >= 0 && i < text.length ? text.charAt(i) : "";
  }

  function isListy(text, toks, i, j) {
    var before = neighbourChar(text, toks[i].start - 1, -1);
    var after = neighbourChar(text, toks[j - 1].end, 1);
    if ((before && LIST_CHARS.indexOf(before) >= 0) || (after && LIST_CHARS.indexOf(after) >= 0)) return true;
    var prev = i > 0 && toks[i - 1].end >= toks[i].start - 2 ? toks[i - 1].text : "";
    var next = j < toks.length && toks[j].start <= toks[j - 1].end + 2 ? toks[j].text : "";
    return (LIST_BEFORE[prev] && before === prev.slice(-1)) || (LIST_AFTER[next] && after === next.slice(0, 1)) || false;
  }

  /** All dictionary matches in already-normalised text, longest first, no overlaps. */
  function findMatches(text, d) {
    d = d || dict();
    var toks = tokenize(text), out = [], i = 0, n = toks.length;
    while (i < n) {
      var found = null;
      for (var length = Math.min(d.maxLen, n - i); length > 0; length--) {
        var j = i + length, win = toks.slice(i, j);
        var raw = win.map(function (t) { return t.raw; }).join(SEP);
        var low = win.map(function (t) { return t.text; }).join(SEP);
        if (length === 1 && neighbourChar(text, win[0].end, 1) === "&" && win[0].end < text.length && text.charAt(win[0].end) === "&") break;
        var term = d.cased[raw];
        if (term) {
          var skill = d.skills[term];
          if (!skill.listy || isListy(text, toks, i, j)) { found = [term, j]; break; }
        }
        term = d.lower[low];
        if (term && d.skills[term]) {
          if (length === 1 && d.contextOnly[low] && isLower(win[0].raw)) continue;
          found = [term, j]; break;
        }
      }
      if (found) {
        var s = toks[i].start, e = toks[found[1] - 1].end;
        out.push({ term: found[0], start: s, end: e, surface: text.slice(s, e) });
        i = found[1];
      } else i += 1;
    }
    return out;
  }

  // ------------------------------------------------------------ analyse the job post

  var SECTION_PATTERNS = [
    ["preferred", /^(nice[- ]to[- ]haves?|preferred( qualifications| skills)?|bonus( points)?|desirable|good to have|plus(es)?|additional (skills|qualifications)|it'?s a plus|extra credit)\b/i],
    ["required", /^(requirements?|required( qualifications| skills)?|qualifications?|must[- ]haves?|what (you'?ll|you will) (need|bring)|what we'?re looking for|who you are|skills( and|&)? (experience|qualifications)?|key skills|essential( skills| criteria)?|educational requirements?|experience requirements?|you have|about you|minimum qualifications|job requirements?)\b/i],
    ["duties", /^(responsibilities|key responsibilities|duties|what (you'?ll|you will) do|the role|role overview|job (description|summary|responsibilities)|your impact|day[- ]to[- ]day)\b/i],
    ["company", /^(about (us|the company|the team|[A-Z][\w&.\- ]{1,40})|who we are|benefits|perks|what we offer|compensation|salary|why join|our values|equal opportunity|how to apply|application process|we offer)\b/i]
  ];
  var SECTION_FACTOR = { title: 1.6, required: 1.3, duties: 1.0, intro: 1.0, preferred: 0.6, company: 0.25 };
  var PREFERRED_MARKERS = /\b(nice to have|is a plus|a plus|preferred|bonus|an advantage|advantageous|desirable|ideally|good to have|familiarity with)\b/i;
  var REQUIRED_MARKERS = /\b(must|required|essential|mandatory|strong|proficien\w*|expert\w*|\d+\+? years?)\b/i;
  var CATEGORY_FACTOR = { tool: 1.0, skill: 1.0, qualification: 0.8, domain: 0.7, soft: 0.6 };

  function heading(line) {
    var clean = trim(strip(trim(line), "#*•-–— "));
    if (!clean) return [null, ""];
    var at = clean.indexOf(":"), sep = at >= 0;
    var head = sep ? clean.slice(0, at) : clean, rest = sep ? clean.slice(at + 1) : "";
    var candidate = head;
    if (candidate.length > 60) return [null, line];
    for (var k = 0; k < SECTION_PATTERNS.length; k++) {
      if (SECTION_PATTERNS[k][1].test(trim(candidate))) {
        if (sep || candidate.split(/\s+/).filter(Boolean).length <= 6) return [SECTION_PATTERNS[k][0], rest];
      }
    }
    return [null, line];
  }

  var TITLE_PREFIX = /^(job title|position|role|title|vacancy|we'?re hiring|hiring)\s*[:\-–]\s*/i;
  var COMPANY_LINE = /^(company( name)?|organi[sz]ation|employer)\s*[:\-–]\s*(.+)$/i;
  var AT_COMPANY = /^(.{3,80}?)\s+(at|@|-|–|—|\|)\s+([A-Z][\w&.,'\- ]{1,60})$/;
  var HIRING = /^([A-Z][\w&.'\- ]{1,50}?)\s+(?:is|are)\s+(?:hiring|looking for|seeking)\b/;
  var ABOUT = /^about\s+((?!us\b|the\b|you\b|this\b)[A-Z][\w&.'\- ]{1,40})\s*:?$/i;

  function titleAndCompany(lines) {
    var title = null, company = null, m;
    lines.forEach(function (rawLine) {
      var line = trim(strip(trim(rawLine), "#*• "));
      if (!line) return;
      m = COMPANY_LINE.exec(line);
      if (m && !company) { company = trim(m[3]); return; }
      m = TITLE_PREFIX.exec(line);
      if (m) { title = title || trim(line.slice(m[0].length)).replace(/\.+$/, ""); return; }
      if (title === null && line.length <= 90 && line.slice(-1) !== "." && heading(line)[0] === null) title = line;
      if (company === null) {
        m = HIRING.exec(line) || ABOUT.exec(line);
        if (m) company = trim(m[1]);
      }
    });
    if (title) {
      m = AT_COMPANY.exec(title);
      if (m && (m[2] === "at" || m[2] === "@" || company === null || trim(m[3]).toLowerCase() === company.toLowerCase())) {
        title = trim(m[1]); company = trim(m[3]);
      } else if (company === null) {
        var rest = lines.map(trim).filter(Boolean);
        if (rest.length > 1 && strip(rest[0], "#*• ") === title) {
          var cand = strip(rest[1], "#*• ");
          var last = cand.slice(-1);
          if (cand.length <= 60 && last !== "." && last !== ":" && heading(cand)[0] === null && !HIRING.test(cand)) company = cand;
        }
      }
    }
    if (company) company = trim(company.split(",")[0]);
    return [title, company];
  }

  function splitLines(text) { return text.split(/\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]/); }

  function analyze(jdText, d) {
    d = d || dict();
    var text = normalise(jdText);
    if (text.length > MAX_JD_CHARS) { var err = new Error("too long"); err.tooLong = true; err.length = text.length; err.limit = MAX_JD_CHARS; throw err; }
    var lines = splitLines(text);
    if (lines.length && lines[lines.length - 1] === "") lines.pop();
    var tc = titleAndCompany(lines), title = tc[0], company = tc[1];
    var factors = {}, imps = {}, surfaces = {}, order = [];
    var section = "intro", seenTitle = false;
    lines.forEach(function (line) {
      if (!trim(line)) return;
      var h = heading(line);
      if (h[0]) {
        section = h[0];
        if (!trim(h[1])) return;
        line = h[1];
      }
      var here = section;
      if (!seenTitle) {
        seenTitle = true;
        if (title && line.indexOf(title) >= 0) here = "title";
      }
      var base = SECTION_FACTOR[here];
      if (here === "intro" && HIRING.test(trim(line))) base = 0.4;
      var baseImp = here === "required" || here === "title" ? "required" : here === "preferred" ? "preferred" : "normal";
      var companySpans = [];
      if (company) {
        var cre = new RegExp(escRe(company), "gi"), cm;
        while ((cm = cre.exec(line))) { companySpans.push([cm.index, cm.index + cm[0].length]); if (!cm[0].length) cre.lastIndex++; }
      }
      line.split(/(?<=[;.])\s+/).forEach(function (clause) {
        if (!trim(clause)) return;
        var offset = line.indexOf(clause);
        var f = base, imp = baseImp;
        if (PREFERRED_MARKERS.test(clause) && here !== "title") { f = Math.min(f, 0.6); imp = "preferred"; }
        else if (REQUIRED_MARKERS.test(clause) && here !== "company" && here !== "preferred") { f = f * 1.2; imp = "required"; }
        var seenHere = {};
        findMatches(clause, d).forEach(function (m) {
          var s = m.start + offset, e = m.end + offset;
          if (companySpans.some(function (c) { return c[0] <= s && e <= c[1]; })) return;
          if (!surfaces[m.term]) { surfaces[m.term] = { keys: [], counts: {} }; }
          var sf = surfaces[m.term];
          if (!(m.surface in sf.counts)) { sf.keys.push(m.surface); sf.counts[m.surface] = 0; }
          sf.counts[m.surface] += 1;
          if (seenHere[m.term]) return;
          seenHere[m.term] = true;
          if (!factors[m.term]) { factors[m.term] = []; imps[m.term] = {}; order.push(m.term); }
          factors[m.term].push(f);
          imps[m.term][imp] = true;
        });
      });
    });
    var keywords = [];
    order.forEach(function (term) {
      var fs = factors[term], skill = d.skills[term];
      var top = Math.max.apply(null, fs), sum = fs.reduce(function (a, b) { return a + b; }, 0);
      var weight = (top + 0.3 * (sum - top)) * (1 + 0.15 * Math.log2(fs.length));
      weight *= CATEGORY_FACTOR[skill.category] || 1.0;
      if (weight < 0.3) return;
      var kinds = imps[term];
      var importance = kinds.required ? "required" : kinds.normal ? "normal" : "preferred";
      var sf = surfaces[term], best = sf.keys[0];
      sf.keys.forEach(function (k) { if (sf.counts[k] > sf.counts[best]) best = k; });
      keywords.push({ term: term, label: skill.label, weight: pyRound(weight, 2), category: skill.category,
        importance: importance, jdWording: best, count: fs.length, group: skill.group });
    });
    keywords.sort(function (a, b) { return b.weight - a.weight || lowerCmp(a.label, b.label); });
    return { keywords: keywords.slice(0, MAX_KEYWORDS), title: title, company: company };
  }

  // ------------------------------------------------------------ walking the resume

  var SKIP_KEYS = { schema_version: 1, doc_type: 1, lang: 1, email: 1, phone: 1, url: 1, link: 1, links: 1, start: 1, end: 1,
    date: 1, year: 1, doi: 1, location: 1, name: 1, name_bn: 1, photo: 1, id: 1, template: 1, page_size: 1,
    personal: 1, references: 1, authors: 1, volume: 1, pages: 1, issue: 1 };
  var LISTING_PREFIXES = ["skills", "basics.headline", "basics.summary", "research_interests", "keywords"];

  function startsWithAny(s, list) { return list.some(function (p) { return s.slice(0, p.length) === p; }); }

  function iterFields(resume) {
    var out = [];
    (function walk(node, path) {
      if (typeof node === "string") {
        if (trim(node)) out.push({ path: path, text: node, evidence: !startsWithAny(path, LISTING_PREFIXES) });
      } else if (Array.isArray(node)) {
        node.forEach(function (v, i) { walk(v, path + "[" + i + "]"); });
      } else if (node && typeof node === "object") {
        Object.keys(node).forEach(function (k) {
          if (SKIP_KEYS[k] && !(k === "name" && path.slice(0, 8) === "projects")) return;
          walk(node[k], path ? path + "." + k : k);
        });
      }
    })(resume, "");
    return out;
  }

  function pathParts(path) {
    var re = /([^.\[\]]+)|\[(\d+)\]/g, out = [], m;
    while ((m = re.exec(path))) out.push(m[2] !== undefined ? parseInt(m[2], 10) : m[1]);
    return out;
  }
  function getPath(obj, path) { pathParts(path).forEach(function (p) { obj = obj[p]; }); return obj; }
  function setPath(obj, path, value) {
    var parts = pathParts(path);
    for (var i = 0; i < parts.length - 1; i++) obj = obj[parts[i]];
    obj[parts[parts.length - 1]] = value;
  }

  // ------------------------------------------------------------ score

  var STATUS_VALUE = { matched: 1.0, weak: 0.6, missing: 0.0 };

  function score(analysis, resume, d) {
    d = d || dict();
    var hits = {};
    iterFields(resume).forEach(function (f) {
      var text = normalise(f.text);
      findMatches(text, d).forEach(function (m) {
        (hits[m.term] = hits[m.term] || []).push({ path: f.path, start: m.start, end: m.end, surface: m.surface, evidence: f.evidence });
      });
    });
    var implied = {};
    Object.keys(hits).forEach(function (term) {
      hits[term].forEach(function (h) {
        if (h.evidence) (d.implies[term] || []).forEach(function (t) { (implied[t] = implied[t] || []).push(h.path); });
      });
    });
    var results = [], total = 0, got = 0;
    analysis.keywords.forEach(function (kw) {
      var hs = hits[kw.term] || [];
      var status = hs.some(function (h) { return h.evidence; }) ? "matched" : hs.length ? "weak" : "missing";
      if (status === "weak" && implied[kw.term]) status = "matched";
      var locations = [];
      hs.forEach(function (h) { if (locations.indexOf(h.path) < 0) locations.push(h.path); });
      results.push({ keyword: kw, status: status, locations: locations, hits: hs });
      var w = kw.weight * (kw.importance === "required" ? 1.25 : kw.importance === "preferred" ? 0.7 : 1.0);
      total += w;
      got += w * STATUS_VALUE[status];
    });
    return { score: total ? pyRound(100 * got / total) : 0, results: results };
  }

  // ------------------------------------------------------------ suggestions

  var BULLET_PATH = /(^|\.)bullets\[\d+\]$|^basics\.summary$|^projects\[\d+\]\.description$/;
  var NOT_SURE = "notSure", WORDING = "wording", EVIDENCE = "evidence";

  function alnum(x) { return x.toLowerCase().replace(/[^a-z0-9+#]/g, ""); }
  function sameWords(a, b) {
    function key(x) { return phraseKey(x).map(function (t) { return t.slice(-1) === "s" && t.length > 3 ? t.slice(0, -1) : t; }).join(SEP); }
    return key(a) === key(b);
  }
  function isSpellingVariant(surface, kw) {
    var jd = alnum(kw.jdWording), label = alnum(kw.label), mine = alnum(surface);
    if (jd !== label || sameWords(surface, kw.jdWording)) return false;
    return mine === label || (mine.length >= 4 && label.slice(0, mine.length) === mine);
  }
  function display(kw) {
    if (kw.category === "tool" || kw.category === "qualification") return kw.label;
    var label = kw.label, first = label.split(/\s+/)[0];
    if (label.length > 1 && isLowerChar(label.charAt(1)) && first !== "English" && first !== "Bangla") return label.charAt(0).toLowerCase() + label.slice(1);
    return label;
  }
  function stemOf(text) {
    var t = text.replace(/\s+$/, ""), end = "";
    while (t && ".;".indexOf(t.slice(-1)) >= 0) { end = "."; t = t.slice(0, -1).replace(/\s+$/, ""); }
    return [t, end || "."];
  }
  function evidenceAt(text, stems) {
    var low = text.toLowerCase();
    for (var i = 0; i < stems.length; i++) {
      var m = new RegExp("(?<![a-z])" + escRe(stems[i].toLowerCase())).exec(low);
      if (m) return m.index;
    }
    return null;
  }
  function appendTo(original, kw) {
    var st = stemOf(original), words = display(kw);
    var prefix = kw.category === "tool" ? st[0] + ", using " : st[0] + " (";
    var close = kw.category === "tool" ? "" : ")";
    return [prefix + words + close + st[1], [prefix.length, prefix.length + words.length]];
  }
  function insertAfter(original, at, words, bracket) {
    var rest = original.slice(at), glue, close;
    if (bracket) { glue = " ("; close = ")"; }
    else if (/^\s+(and|or)\s/.test(rest) || rest.charAt(0) === ",") { glue = ", "; close = ""; }
    else { glue = " and "; close = ""; }
    var start = at + glue.length;
    return [original.slice(0, at) + glue + words + close + rest, [start, start + words.length]];
  }
  function afterMatch(text, m) {
    var tail = /^\s*\([^)]{1,40}\)/.exec(text.slice(m.end));
    return tail ? m.end + tail[0].length : m.end;
  }

  function suggest(match, resume, d, opts) {
    d = d || dict();
    opts = opts || {};
    var maxPer = opts.maxPerBullet || 1, maxTotal = opts.maxTotal || 8;
    var bullets = iterFields(resume).filter(function (f) { return f.evidence && BULLET_PATH.test(f.path); });
    var summary = (resume.basics || {}).summary;
    if (summary) bullets.push({ path: "basics.summary", text: summary, evidence: false });
    var texts = {}, matches = {};
    bullets.forEach(function (b) { texts[b.path] = normalise(b.text); matches[b.path] = findMatches(texts[b.path], d); });
    var used = {}, out = [];
    function free(p) { return (used[p] || 0) < maxPer; }
    function sug(path, original, suggested, kw, spans, note, kind) {
      return { path: path, original: original, suggested: suggested, keyword: kw, spans: spans, note: note, kind: kind };
    }
    var ordered = match.results.slice().sort(function (a, b) {
      return ((a.status !== "matched") - (b.status !== "matched")) || (b.keyword.weight - a.keyword.weight) || lowerCmp(a.keyword.label, b.keyword.label);
    });
    for (var r = 0; r < ordered.length; r++) {
      if (out.length >= maxTotal) break;
      var res = ordered[r], kw = res.keyword, skill = d.skills[kw.term];
      if (!skill) continue;
      var s = null, k, b, mm;
      if (kw.category === "tool") {
        for (k = 0; k < res.hits.length; k++) {
          var h = res.hits[k];
          if (free(h.path) && isSpellingVariant(h.surface, kw)) {
            var original = normalise(getPath(resume, h.path));
            s = sug(h.path, original, original.slice(0, h.start) + kw.jdWording + original.slice(h.end), kw,
              [[h.start, h.start + kw.jdWording.length]], WORDING, "wording");
            break;
          }
        }
      }
      if (res.status === "matched") {
        if (s) { used[s.path] = (used[s.path] || 0) + 1; out.push(s); }
        continue;
      }
      if (!s && kw.category === "qualification") {
        if (res.status === "missing") s = sug("education", "", null, kw, [], NOT_SURE, "add");
        else continue;
      }
      if (!s) {
        for (b = 0; b < bullets.length && !s; b++) {
          var bp = bullets[b].path;
          if (!free(bp) || bp === "basics.summary") continue;
          for (k = 0; k < matches[bp].length; k++) {
            mm = matches[bp][k];
            if ((d.implies[mm.term] || []).indexOf(kw.term) >= 0) {
              var ins = insertAfter(texts[bp], afterMatch(texts[bp], mm), display(kw), true);
              s = sug(bp, texts[bp], ins[0], kw, [ins[1]], EVIDENCE, "evidence");
              break;
            }
          }
        }
      }
      if (!s && skill.evidence.length) {
        for (b = 0; b < bullets.length; b++) {
          var bp2 = bullets[b].path;
          if (free(bp2) && evidenceAt(texts[bp2], skill.evidence) !== null) {
            var ap = appendTo(texts[bp2], kw);
            s = sug(bp2, texts[bp2], ap[0], kw, [ap[1]], EVIDENCE, "evidence");
            break;
          }
        }
      }
      if (!s && kw.category === "tool") {
        for (b = 0; b < bullets.length && !s; b++) {
          var bp3 = bullets[b].path;
          if (!free(bp3) || bp3 === "basics.summary") continue;
          for (k = matches[bp3].length - 1; k >= 0; k--) {
            mm = matches[bp3][k];
            var sib = d.skills[mm.term];
            if (!sib || sib.term === skill.term || sib.group !== skill.group) continue;
            if (!(sib.category === "tool" || (sib.category === "skill" && sib.group === "db"))) continue;
            var ins2 = insertAfter(texts[bp3], afterMatch(texts[bp3], mm), display(kw), sib.category === "skill");
            s = sug(bp3, texts[bp3], ins2[0], kw, [ins2[1]], NOT_SURE, "sibling");
            break;
          }
        }
      }
      if (!s) s = sug(kw.category === "tool" || kw.category === "skill" ? "skills" : "experience", "", null, kw, [], NOT_SURE, "add");
      if (s.suggested !== null) used[s.path] = (used[s.path] || 0) + 1;
      out.push(s);
    }
    out.sort(function (a, b) {
      return ((a.suggested === null) - (b.suggested === null)) || (b.keyword.weight - a.keyword.weight) || lowerCmp(a.keyword.label, b.keyword.label);
    });
    return out;
  }

  // ------------------------------------------------------------ the tailored copy

  function clone(x) { return JSON.parse(JSON.stringify(x)); }

  /** How much a piece of text speaks to the job post: the weights of the post's keywords in it. */
  function relevance(text, weights, d) {
    var seen = {}, total = 0;
    findMatches(normalise(text || ""), d).forEach(function (m) {
      if (weights[m.term] && !seen[m.term]) { seen[m.term] = true; total += weights[m.term]; }
    });
    return total;
  }

  function stableSort(arr, keyFn) {
    return arr.map(function (x, i) { return [keyFn(x), i, x]; })
      .sort(function (a, b) { return b[0] - a[0] || a[1] - b[1]; })
      .map(function (p) { return p[2]; });
  }

  function joinList(items, and) {
    if (items.length <= 1) return items.join("");
    return items.slice(0, -1).join(", ") + " " + and + " " + items[items.length - 1];
  }

  /**
   * Plan a tailored copy of `doc` for the job post. Returns the analysis, the honest changes made
   * straight away, and the optional ones the person has to say are true. Nothing is invented.
   */
  function plan(doc, jdText) {
    var d = dict();
    var analysis = analyze(jdText, d);
    var before = score(analysis, doc, d);
    var out = clone(doc);
    out.basics = out.basics || {};
    var weights = {};
    analysis.keywords.forEach(function (kw) {
      weights[kw.term] = kw.weight * (kw.importance === "required" ? 1.25 : kw.importance === "preferred" ? 0.7 : 1);
    });
    var changes = [], options = [];

    // 1. The job post's own wording for things the person already did.
    suggest(before, out, d, { maxTotal: 12 }).forEach(function (s) {
      if (s.suggested === null) return;
      if (s.kind === "wording" || s.kind === "evidence") {
        setPath(out, s.path, s.suggested);
        changes.push({ kind: s.kind, path: s.path, keyword: s.keyword.label, text: s.suggested, spans: s.spans });
      } else {
        options.push({ id: "s" + options.length, kind: "sibling", path: s.path, original: s.original, keyword: s.keyword.label, term: s.keyword.term,
          text: s.suggested, spans: s.spans, weight: weights[s.keyword.term] || 0 });
      }
    });

    // 2. Most relevant bullets first in each job and project; most relevant projects first.
    (out.experience || []).forEach(function (e, i) {
      if (!Array.isArray(e.bullets) || e.bullets.length < 2) return;
      var sorted = stableSort(e.bullets, function (x) { return relevance(x, weights, d); });
      if (sorted.join("\n") !== e.bullets.join("\n")) { e.bullets = sorted; changes.push({ kind: "order", path: "experience[" + i + "]", keyword: e.role || e.company || "" }); }
    });
    if (Array.isArray(out.projects) && out.projects.length > 1) {
      var ps = stableSort(out.projects, function (p) { return relevance([p.name, p.description].concat(p.bullets || []).join(" \n "), weights, d); });
      if (ps.some(function (p, i) { return p !== out.projects[i]; })) { out.projects = ps; changes.push({ kind: "order", path: "projects", keyword: "" }); }
    }

    // 3. Skills that the post asks for first, and the most relevant group first.
    if (Array.isArray(out.skills) && out.skills.length) {
      var moved = false;
      out.skills.forEach(function (g) {
        if (!Array.isArray(g.items) || g.items.length < 2) return;
        var items = stableSort(g.items, function (x) { return relevance(x, weights, d); });
        if (items.join("\n") !== g.items.join("\n")) { g.items = items; moved = true; }
      });
      var groups = stableSort(out.skills, function (g) { return relevance((g.items || []).join(", "), weights, d); });
      if (groups.some(function (g, i) { return g !== out.skills[i]; })) { out.skills = groups; moved = true; }
      if (moved) changes.push({ kind: "skills", path: "skills", keyword: "" });
    }

    // 4. A summary that names the post's skills the resume already shows.
    var mid = score(analysis, out, d);
    var summary = trim(out.basics.summary || "");
    var have = mid.results.filter(function (r) { return r.status !== "missing" && r.keyword.category !== "qualification"; })
      .sort(function (a, b) { return (weights[b.keyword.term] || 0) - (weights[a.keyword.term] || 0); })
      .filter(function (r) { return findMatches(normalise(summary), d).every(function (m) { return m.term !== r.keyword.term; }); })
      .slice(0, 4).map(function (r) { return display(r.keyword); });
    if (have.length) {
      var line = "Skilled in " + joinList(have, "and") + ".";
      if (!summary) {
        var who = trim(out.basics.headline || ((out.experience || [])[0] || {}).role || "");
        out.basics.summary = (who ? who.replace(/[.\s]+$/, "") + ". " : "") + line;
      } else {
        out.basics.summary = summary.replace(/\s*$/, "").replace(/([^.!?])$/, "$1.") + " " + line;
      }
      changes.push({ kind: "summary", path: "basics.summary", keyword: have.join(", "), text: out.basics.summary });
    }

    // 5. Optional: the job title as the headline, and skills the person may have but didn't list.
    var jobTitle = analysis.title && analysis.title.length <= 70 ? trim(analysis.title) : "";
    if (jobTitle && trim(out.basics.headline || "").toLowerCase() !== jobTitle.toLowerCase()) {
      options.unshift({ id: "headline", kind: "headline", path: "basics.headline", keyword: jobTitle, text: jobTitle, on: false });
    }
    var missingAsks = [];
    score(analysis, out, d).results.forEach(function (r) {
      if (r.status !== "missing") return;
      if (options.some(function (o) { return o.term === r.keyword.term; })) return;
      if (r.keyword.category === "tool" || r.keyword.category === "skill") {
        options.push({ id: "k" + options.length, kind: "skill", keyword: r.keyword.label, term: r.keyword.term,
          importance: r.keyword.importance, weight: weights[r.keyword.term] || 0 });
      } else {
        missingAsks.push({ label: r.keyword.label, category: r.keyword.category, importance: r.keyword.importance });
      }
    });
    options.forEach(function (o) { if (o.on === undefined) o.on = false; });

    return { analysis: analysis, before: before.score, base: out, changes: changes, options: options, asks: missingAsks };
  }

  /** The tailored copy with the options the person ticked. */
  function build(p) {
    var d = dict();
    var doc = clone(p.base);
    var added = [];
    p.options.forEach(function (o) {
      if (!o.on) return;
      if (o.kind === "headline") doc.basics.headline = o.text;
      else if (o.kind === "sibling") {
        // Bullets may have moved since the suggestion was made, so find the bullet by its words.
        var f = iterFields(doc).filter(function (x) { return normalise(x.text) === o.original; })[0];
        if (f) setPath(doc, f.path, o.text);
      }
      else if (o.kind === "skill") added.push(o.keyword);
    });
    if (added.length) {
      doc.skills = Array.isArray(doc.skills) ? doc.skills : [];
      if (!doc.skills.length) doc.skills.push({ group: "", items: [] });
      var g = doc.skills[0];
      g.items = (g.items || []).concat(added.filter(function (x) { return g.items.indexOf(x) < 0; }));
    }
    var result = score(p.analysis, doc, d);
    return { doc: doc, score: result.score, results: result.results };
  }

  var api = { analyze: analyze, score: score, suggest: suggest, plan: plan, build: build, findMatches: findMatches,
    normalise: normalise, tokenize: tokenize, buildDictionary: buildDictionary, iterFields: iterFields,
    useSkills: function (data) { DICT = buildDictionary(data); }, MAX_JD_CHARS: MAX_JD_CHARS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.SeamlineTailor = api;
})(typeof window !== "undefined" ? window : this);
