/* Seamline offline builder: turn pasted resume text, or plain notes about a person, into a resume.
   A JavaScript port of the website's importer (apps/documents/importer.py, read_text): plain rules
   that look for section headings, dates and bullets, no AI and no internet. Lines it can't place come
   back as `leftover`, so the person sees them instead of losing them.
   offline/test/importer.test.js checks it against the website's answers. */
(function (root) {
  "use strict";

  var MAX_CHARS = 40000;

  var HEADINGS = {
    summary: "summary|profile|about|about me|professional summary|career summary|executive summary|personal profile|" +
      "career objective|objective|professional profile|personal statement|সারসংক্ষেপ|ক্যারিয়ারের লক্ষ্য|প্রোফাইল|পরিচিতি",
    experience: "experience|work experience|professional experience|employment|employment history|work history|" +
      "career history|relevant experience|experiences|internship|internships|অভিজ্ঞতা|পেশাগত অভিজ্ঞতা|কর্মজীবন",
    projects: "projects|personal projects|academic projects|selected projects|key projects|project|প্রকল্প",
    education: "education|academic qualification|academic qualifications|educational qualification|" +
      "educational qualifications|academic background|education and training|qualifications|শিক্ষা|শিক্ষাগত যোগ্যতা",
    skills: "skills|technical skills|key skills|core skills|core competencies|skills and tools|skills & tools|" +
      "professional skills|areas of expertise|expertise|technologies|skill|দক্ষতা",
    languages: "languages|language|language proficiency|language skills|ভাষা",
    personal: "personal details|personal information|personal info|ব্যক্তিগত তথ্য",
    contact: "contact|contact details|contact information|contact info|যোগাযোগ",
    other: "references|reference|certifications|certificates|certification|awards|achievements|honors|honours|" +
      "awards and honors|publications|interests|hobbies|volunteering|volunteer experience|training|trainings|" +
      "extracurricular activities|activities|declaration|courses|রেফারেন্স"
  };
  var HEADING = {}, SQUEEZED = {};
  Object.keys(HEADINGS).forEach(function (key) {
    HEADINGS[key].split("|").forEach(function (h) { HEADING[h] = key; });
  });
  Object.keys(HEADING).forEach(function (h) { SQUEEZED[h.replace(/ /g, "")] = HEADING[h]; });

  var MONTH = "(?:jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\\.?";
  var POINT_S = "(?:" + MONTH + "\\s*,?\\s*(?:19|20)\\d\\d|(?:0?[1-9]|1[0-2])[/.](?:19|20)\\d\\d|(?:19|20)\\d\\d)";
  var END_S = "(?:" + POINT_S + "|present|current|now|ongoing|today|till date|to date|continuing)";
  var RANGE = new RegExp("\\(?\\b(" + POINT_S + ")\\s*(?:-|–|—|−|to|until)\\s*(" + END_S + ")\\b\\)?", "i");
  var POINT = new RegExp("\\(?\\b(" + POINT_S + ")\\b\\)?", "i");
  var BULLET_S = "\\s*(?:[•●▪■◦‣∙·○◆➢➤✓✔❖\\uf0b7\\uf0a7]|[-–*](?=\\s)|o(?=\\s+[A-Z]))\\s*";
  var BULLET = new RegExp("^" + BULLET_S);
  var BULLET_FULL = new RegExp("^" + BULLET_S + "$");
  var EMAIL = /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/;
  var PHONE = /(?<![\w/])\+?\(?\d[\d\s().-]{7,17}\d(?!\w)/;
  var LINK_S = "(?:https?://)?(?:www\\.)?(?:[a-z0-9-]+\\.)+(?:com|org|net|io|dev|me|app|bd|edu|co|ai|info|site)(?:/[^\\s|,;•·]*)?";
  var LINK = new RegExp(LINK_S, "i");
  var LINK_FULL = new RegExp("^(?:" + LINK_S + ")$", "i");
  var ROLE_S = "\\b(engineer|developer|analyst|manager|officer|intern|internee|trainee|assistant|associate|teacher|" +
    "lecturer|tutor|instructor|executive|nurse|accountant|designer|consultant|director|specialist|" +
    "coordinator|supervisor|lead|head|administrator|researcher|scientist|architect|representative|writer|" +
    "editor|cashier|driver|technician|doctor|pharmacist|founder|freelancer|volunteer|president|secretary|" +
    "programmer|tester|recruiter|auditor|clerk|agent|operator|chef|professor|fellow|merchandiser)\\b";
  var ROLE = new RegExp(ROLE_S, "i"), ROLE_AT = new RegExp("^(?:" + ROLE_S + ")", "i");
  var DEGREE_S = "\\b(b\\.?\\s?sc|m\\.?\\s?sc|b\\.?\\s?a|m\\.?\\s?a|b\\.?\\s?b\\.?\\s?a|m\\.?\\s?b\\.?\\s?a|b\\.?\\s?com|m\\.?\\s?com|" +
    "b\\.?\\s?tech|m\\.?\\s?tech|b\\.?\\s?s|m\\.?\\s?s|b\\.?\\s?eng|m\\.?\\s?eng|ph\\.?\\s?d|mbbs|ll\\.?b|hsc|ssc|" +
    "h\\.s\\.c|s\\.s\\.c|a[- ]levels?|o[- ]levels?|bachelor\\S*|master\\S*|diploma|doctor\\S*|associate|" +
    "higher secondary|secondary school certificate|dakhil|alim|certificate)\\b";
  var DEGREE = new RegExp(DEGREE_S, "i"), DEGREE_AT = new RegExp("^(?:" + DEGREE_S + ")", "i");
  var SCHOOL_S = "\\b(university|college|school|institute|academy|polytechnic|madrasah?|board|faculty|buet|ruet|" +
    "kuet|cuet|iut|nsu|brac)\\b";
  var SCHOOL = new RegExp(SCHOOL_S, "i");
  var ABBREV = /\b(?:ltd|inc|co|corp|pvt|llc|plc|dept)\.\s*$/i;
  var GRADE_S = "\\b(?:c?gpa|grade|result|marks|percentage|division|class)\\b";
  var GRADE = new RegExp(GRADE_S, "i"), GRADE_AT = new RegExp("^(?:" + GRADE_S + ")", "i");
  var SAFE_URL = /^(https?:\/\/|mailto:)[^\s<>"']+$/i;

  // ------------------------------------------------------------ helpers that behave like Python's

  function strip(s, chars) {
    var a = 0, b = s.length;
    while (a < b && chars.indexOf(s.charAt(a)) >= 0) a++;
    while (b > a && chars.indexOf(s.charAt(b - 1)) >= 0) b--;
    return s.slice(a, b);
  }
  var WS = " \t\n\r\v\f\u001c\u001d\u001e\u001f\u0085\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000";
  function trim(s) { return strip(s, WS); }
  function rtrim(s) { var b = s.length; while (b > 0 && WS.indexOf(s.charAt(b - 1)) >= 0) b--; return s.slice(0, b); }
  function endsWithAny(s, list) { return list.some(function (x) { return s.slice(-x.length) === x; }); }
  function isUpperChar(c) { return c !== c.toLowerCase() && c === c.toUpperCase(); }
  function isLowerChar(c) { return c !== c.toUpperCase() && c === c.toLowerCase(); }
  function isDigitChar(c) { return /^[0-9\u0660-\u0669\u06f0-\u06f9\u0966-\u096f\u09e6-\u09ef]$/.test(c); }
  function isUpper(s) { return s.toLowerCase() !== s.toUpperCase() && s === s.toUpperCase(); }
  function titleCase(s) {
    return s.toLowerCase().replace(/(^|[^A-Za-zÀ-ɏ])([a-zà-ɏ])/g, function (m, a, b) { return a + b.toUpperCase(); });
  }
  function replaceAll(s, find, by) { return find ? s.split(find).join(by) : s; }
  function search(re, s) { var m = re.exec(s); return m; }
  function remove(arr, x) { var i = arr.indexOf(x); if (i >= 0) arr.splice(i, 1); }

  function safeUrl(value) {
    var v = trim(value || "");
    if (v && !/^[a-z][a-z0-9+.-]*:/i.test(v) && v.split("/")[0].indexOf(".") >= 0) v = "https://" + v;
    return SAFE_URL.test(v) ? v : "";
  }

  // ------------------------------------------------------------ lines and headings

  function headingKey(line) {
    var text = strip(trim(line), ":：-–—_=• ").toLowerCase();
    if ((text.match(/ /g) || []).length >= 3 && (text.replace(/ /g, "") in SQUEEZED)) return SQUEEZED[text.replace(/ /g, "")];
    if (text.length > 40) return null;
    var k = text.replace(/\s+/g, " ");
    return Object.prototype.hasOwnProperty.call(HEADING, k) ? HEADING[k] : null;
  }

  function linesOf(text) {
    var out = [];
    text.replace(/\r/g, "\n").replace(/\u00a0/g, " ").replace(/\u200b/g, "").split("\n").forEach(function (raw) {
      var line = strip(raw.replace(/[ \u2000-\u200a]+/g, " "), " ");
      if (!trim(line) || /^(?:(?:page )?\d+(?: of \d+)?|made with .{1,40})$/i.test(trim(line))) return;
      if (out.length && BULLET_FULL.test(out[out.length - 1])) out[out.length - 1] = "• " + trim(line);
      else out.push(line);
    });
    return out;
  }

  function isBullet(line) { return BULLET.test(line); }
  function unbullet(line) { return trim(line.replace(BULLET, "")); }

  function splitParts(text) {
    return text.split(/\s*[·•]\s+|\s*[|\t]\s*|\s+[-–—]\s+|\s+at\s+|\s+@\s+/)
      .map(function (p) { return strip(p, " ,;·|–—-()"); }).filter(Boolean);
  }

  function takeDates(text, single) {
    var m = RANGE.exec(text);
    if (m) return [text.slice(0, m.index) + "\t" + text.slice(m.index + m[0].length), trim(m[1]), trim(m[2])];
    if (single) {
      m = POINT.exec(text);
      if (m) return [text.slice(0, m.index) + "\t" + text.slice(m.index + m[0].length), "", trim(m[1])];
    }
    return [text, "", ""];
  }

  function looksLikeTitle(line) {
    var c = line.slice(0, 1);
    return !isBullet(line) && line.length <= 90 && (!endsWithAny(rtrim(line), [".", ";", ","]) || ABBREV.test(line)) &&
      (isUpperChar(c) || isDigitChar(c) || (c !== "" && c.charCodeAt(0) >= 128));
  }

  function entries(lines, single) {
    function dated(i) {
      if (isBullet(lines[i]) || lines[i].length > 150) return false;
      return !!(RANGE.test(lines[i]) || (single && POINT.test(lines[i]) && !GRADE_AT.test(lines[i])));
    }
    var marked = lines.some(isBullet);
    var heads = [], last = 0;
    for (var i = 0; i < lines.length; i++) {
      if (i < last || !dated(i)) continue;
      var start = i, end = i + 1;
      var rest = splitParts(takeDates(lines[i], single)[0]);
      var back = rest.length ? 1 : 2;
      while (back && start - 1 >= last && looksLikeTitle(lines[start - 1]) && rest.length < 2 && !GRADE_AT.test(lines[start - 1]) &&
        (start - 1 === last || endsWithAny(rtrim(lines[start - 2]), [".", ")"]) || isBullet(lines[start - 2]) ||
          (marked && lines[start - 1].length <= 60) || (start - 2 >= last && looksLikeTitle(lines[start - 2])))) {
        start -= 1;
        back -= 1;
      }
      var known = rest.length + (i - start);
      if (end < lines.length && known < 2 && looksLikeTitle(lines[end]) && !dated(end) && !GRADE_AT.test(lines[end]) && lines[end].length <= 70) end += 1;
      heads.push([start, end]);
      last = end;
    }
    if (!heads.length) return [];
    var out = heads.map(function (h, n) {
      var stop = n + 1 < heads.length ? heads[n + 1][0] : lines.length;
      return { head: lines.slice(h[0], h[1]), body: lines.slice(h[1], stop) };
    });
    out[0].before = lines.slice(0, heads[0][0]);
    return out;
  }

  function bullets(lines) {
    var marked = lines.some(isBullet), out = [];
    lines.forEach(function (line) {
      if (isBullet(line)) out.push(unbullet(line));
      else if (out.length && (marked || isLowerChar(line.slice(0, 1)) || !endsWithAny(out[out.length - 1], [".", "!", ";"]))) {
        var prev = out[out.length - 1];
        out[out.length - 1] = trim(prev + (prev.slice(-1) === "-" ? "" : " ") + line);
      } else out.push(trim(line));
    });
    return out.filter(Boolean);
  }

  function find(arr, fn, dflt) { for (var i = 0; i < arr.length; i++) if (fn(arr[i])) return arr[i]; return dflt; }

  /** Which part is the role (or degree), which the employer (or school). */
  function place(parts, first, firstAt, second) {
    parts = parts.slice();
    var a = find(parts, function (p) { return first.test(p) && !(second && second.test(p) && !firstAt.test(p)); }, null);
    if (a === null && second) {
      var b0 = find(parts, function (p) { return second.test(p); }, null);
      a = find(parts, function (p) { return p !== b0; }, "");
    } else if (a === null) a = parts.length ? parts[0] : "";
    remove(parts, a);
    var b = find(parts, function (p) { return second && second.test(p); }, parts.length ? parts[0] : "");
    remove(parts, b);
    return [a, b, parts];
  }

  function experience(lines) {
    var jobs = [], left = [];
    entries(lines, false).forEach(function (e) {
      left = left.concat(e.before || []);
      var parts = [], start = "", end = "";
      e.head.forEach(function (h) {
        var td = takeDates(h, false);
        start = start || td[1]; end = end || td[2];
        parts = parts.concat(splitParts(td[0]));
      });
      if (parts.length === 1 && parts[0].indexOf(", ") >= 0) {
        var at = parts[0].indexOf(", ");
        parts = [trim(parts[0].slice(0, at)), trim(parts[0].slice(at + 2))];
      }
      var pl = place(parts, ROLE, ROLE_AT, null), role = pl[0], company = pl[1], rest = pl[2];
      var m = /^([^,]+), (.+)$/.exec(role);
      if (m && ROLE.test(m[1]) && !ROLE.test(m[2])) {
        role = m[1]; rest = company ? [company].concat(rest) : rest; company = m[2];
      }
      var location = rest.join(", ");
      if (!location && company.indexOf(", ") >= 0) {
        var c = company.indexOf(", ");
        location = trim(company.slice(c + 2)); company = trim(company.slice(0, c));
        if (/^(?:inc|ltd|llc|limited|plc|co|corp)\b\.?/i.test(location)) { company = company + ", " + location; location = ""; }
      }
      jobs.push({ role: role, company: company, location: location, start: start, end: end, bullets: bullets(e.body) });
    });
    if (!jobs.length && lines.length) jobs = [{ role: "", company: "", location: "", start: "", end: "", bullets: bullets(lines) }];
    return [jobs, left];
  }

  var SCHOOL_AFTER_COMMA = new RegExp(",\\s+(?=[^,]*" + SCHOOL_S + ")", "i");

  function education(lines) {
    var out = [], left = [];
    entries(lines.map(function (x) { return isBullet(x) ? unbullet(x) : x; }), true).forEach(function (e) {
      left = left.concat(e.before || []);
      var parts = [], start = "", end = "", details = [];
      e.head.forEach(function (h) {
        var td = takeDates(h, true);
        start = start || td[1]; end = end || td[2];
        parts = parts.concat(splitParts(td[0]));
      });
      e.body.forEach(function (line) {
        (parts.length < 2 && !GRADE.test(line) && line.length < 80 ? parts : details).push(trim(line));
      });
      var flat = [];
      parts.forEach(function (p) {
        var m = SCHOOL_AFTER_COMMA.exec(p);
        if (m && DEGREE.test(p.slice(0, m.index))) flat.push(p.slice(0, m.index), p.slice(m.index + m[0].length));
        else flat.push(p);
      });
      var grades = flat.filter(function (p) { return GRADE.test(p) && !DEGREE.test(p); });
      var pl = place(flat.filter(function (p) { return grades.indexOf(p) < 0; }), DEGREE, DEGREE_AT, SCHOOL);
      out.push({ degree: pl[0], school: pl[1], location: "", start: start, end: end, details: grades.concat(pl[2], details).join(", ") });
    });
    return [out, out.length ? left : lines];
  }

  function projects(lines) {
    var out = [], marked = lines.some(isBullet);
    lines.forEach(function (line, i) {
      var afterBullet = i && marked && !isBullet(line) && !(looksLikeTitle(line) && i + 1 < lines.length && isBullet(lines[i + 1]));
      var lastP = out[out.length - 1];
      if (out.length && !lastP.link && !lastP.bullets.length && LINK_FULL.test(trim(line))) lastP.link = trim(line);
      else if (isBullet(line) || afterBullet || (!marked && out.length && !looksLikeTitle(line))) {
        if (!out.length) out.push({ name: "", link: "", bullets: [] });
        lastP = out[out.length - 1];
        if (afterBullet && lastP.bullets.length) lastP.bullets[lastP.bullets.length - 1] += " " + line;
        else lastP.bullets.push(unbullet(line));
      } else {
        var parts = splitParts(line), m = LINK.exec(line);
        var link = m ? m[0].replace(/\)+$/, "") : "";
        var name = link ? strip(replaceAll(find(parts, function (p) { return p !== link; }, line), link, ""), " ()\t") : parts.join(" · ");
        out.push({ name: name, link: link, bullets: [] });
      }
    });
    return out;
  }

  function skills(lines) {
    var groups = [], loose = [];
    var text = lines.map(function (x) { return isBullet(x) ? unbullet(x) : x; });
    var table = text.filter(function (x) { return (x.match(/\t/g) || []).length === 1; }).length >= 0.7 * text.length;
    var re = new RegExp("^([^:,\\t]{2,40})" + (table ? "[:\\t]" : ":") + "\\s*(.+)$");
    text.forEach(function (line) {
      var m = re.exec(line);
      var items = strip(m ? m[2] : line, " .").split(/\s*[,;|•·\t]\s*/).filter(Boolean);
      if (m) groups.push({ group: trim(m[1]), items: items });
      else if (groups.length && isLowerChar(line.slice(0, 1))) groups[groups.length - 1].items = groups[groups.length - 1].items.concat(items);
      else loose = loose.concat(items);
    });
    if (loose.length) groups.push({ group: groups.length ? "Other" : "Skills", items: loose });
    return groups;
  }

  function contact(lines) {
    var basics = { name: "", headline: "", email: "", phone: "", location: "", links: [], summary: "" };
    var rest = [];
    lines.forEach(function (line) {
      var had = false, m = EMAIL.exec(line);
      if (m) { basics.email = basics.email || m[0]; line = replaceAll(line, m[0], "\t"); had = true; }
      var links = [], lre = new RegExp(LINK_S, "gi"), lm;
      while ((lm = lre.exec(line))) { links.push(lm[0]); if (!lm[0].length) lre.lastIndex++; }
      links.forEach(function (found) {
        var url = safeUrl(found);
        if (url && basics.links.length < 8) {
          var label = found.split("://").pop();
          if (label.slice(0, 4) === "www.") label = label.slice(4);
          basics.links.push({ label: label, url: url });
          line = replaceAll(line, found, "\t"); had = true;
        }
      });
      m = PHONE.exec(line);
      if (m) {
        var digits = m[0].replace(/\D/g, "").length;
        if (digits >= 8 && digits <= 15) { basics.phone = basics.phone || trim(m[0]); line = replaceAll(line, m[0], "\t"); had = true; }
      }
      line = line.replace(/\b(e-?mail|phone|mobile|cell|tel|address|linkedin|github|website|portfolio)\s*:?(?=\s|$)/gi, "\t");
      var parts = splitParts(line).filter(function (p) { return p.length > 1; });
      if (/^(?:(curriculum vitae|resume|résumé|cv)(\s+of)?)$/i.test(parts.join(" "))) return;
      if (!basics.name && parts.length && !had && parts[0].split(/\s+/).filter(Boolean).length <= 7 && !/\d/.test(parts[0])) {
        basics.name = isUpper(parts[0]) ? titleCase(parts[0]) : parts[0];
        parts = parts.slice(1);
      }
      parts.forEach(function (p) {
        if (!basics.location && (had || p.indexOf(",") >= 0) && p.length < 80 && !ROLE.test(p)) basics.location = p;
        else if (!basics.headline && p.length < 90 && p.slice(-1) !== ".") basics.headline = p;
        else rest.push(p);
      });
    });
    if (rest.length && rest.join(" ").length > 60) { basics.summary = rest.join(" "); rest = []; }
    return [basics, rest];
  }

  function readText(text) {
    text = String(text || "").slice(0, MAX_CHARS);
    if (trim(text).length < 40) { var err = new Error("too short"); err.tooShort = true; throw err; }
    var sections = { top: [] }, here = "top", other = [];
    linesOf(text).forEach(function (line) {
      var key = headingKey(line);
      if (key) {
        here = key;
        if (!sections[key]) sections[key] = [];
        if (key === "other") other.push(trim(line));
      } else if (here === "other") other.push(line);
      else sections[here].push(line);
    });
    var c = contact(sections.top.concat(sections.contact || [])), basics = c[0], leftover = c[1];
    if (sections.summary && sections.summary.length) basics.summary = sections.summary.map(trim).join(" ");
    var ex = experience(sections.experience || []), ed = education(sections.education || []);
    leftover = leftover.concat(ex[1], ed[1], other);
    var bangla = (text.match(/[\u0980-\u09ff]/g) || []).length;
    var doc = {
      schema_version: 1, doc_type: "industry", lang: bangla > text.length / 4 ? "bn" : "en",
      basics: basics, experience: ex[0], education: ed[0],
      projects: projects(sections.projects || []),
      skills: skills(sections.skills || []),
      languages: [].concat.apply([], (sections.languages || []).map(function (line) {
        return (isBullet(line) ? unbullet(line) : line).split(/\s*[,;|·]\s*(?![^(]*\))/).filter(Boolean);
      })),
      personal: (sections.personal || []).filter(function (line) { return /[:\t]/.test(line); }).map(function (line) {
        var m = /\s*[:\t]\s*/.exec(line);
        return [trim(line.slice(0, m.index)), trim(line.slice(m.index + m[0].length))];
      })
    };
    return { doc: doc, leftover: leftover.slice(0, 80) };
  }

  /** Notes about a person, or a pasted resume. "Name: Ayesha Rahman" style labels are allowed too. */
  function readPerson(text) {
    var lines = String(text || "").split(/\r?\n/).map(function (line) {
      var m = /^\s*(?:full name|your name|name|নাম)\s*[:：]\s*(.+)$/i.exec(line);
      if (m) return m[1];
      m = /^\s*(?:job title|title|headline|current role|position|পদবি)\s*[:：]\s*(.+)$/i.exec(line);
      if (m) return m[1];
      return line;
    });
    return readText(lines.join("\n"));
  }

  /** A resume as plain text in the shape readText reads back. */
  function toText(doc) {
    var b = doc.basics || {}, out = [];
    function add(x) { if (x != null && String(x).trim()) out.push(String(x).trim()); }
    add(b.name); add(b.headline);
    add([b.location, b.email, b.phone].concat((b.links || []).map(function (l) { return l.url || l.label; })).filter(Boolean).join(" | "));
    if (b.summary) { out.push("", "Summary"); add(b.summary); }
    if ((doc.experience || []).length) {
      out.push("", "Experience");
      doc.experience.forEach(function (e) {
        add([e.role, e.company, e.location].filter(Boolean).join(" | ") + ((e.start || e.end) ? " | " + [e.start, e.end].filter(Boolean).join(" - ") : ""));
        (e.bullets || []).forEach(function (x) { out.push("• " + x); });
      });
    }
    if ((doc.projects || []).length) {
      out.push("", "Projects");
      doc.projects.forEach(function (p) { add([p.name, p.link].filter(Boolean).join(" | ")); (p.bullets || []).forEach(function (x) { out.push("• " + x); }); });
    }
    if ((doc.education || []).length) {
      out.push("", "Education");
      doc.education.forEach(function (e) {
        add([e.degree, e.school, e.location].filter(Boolean).join(" | ") + ((e.start || e.end) ? " | " + [e.start, e.end].filter(Boolean).join(" - ") : ""));
        add(e.details);
      });
    }
    if ((doc.skills || []).length) {
      out.push("", "Skills");
      doc.skills.forEach(function (s) { add((s.group ? s.group + ": " : "") + (s.items || []).join(", ")); });
    }
    if ((doc.languages || []).length) { out.push("", "Languages"); add(doc.languages.join(", ")); }
    return out.join("\n");
  }

  var api = { readText: readText, readPerson: readPerson, toText: toText, safeUrl: safeUrl, MAX_CHARS: MAX_CHARS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.SeamlineImport = api;
})(typeof window !== "undefined" ? window : this);
