/* Turns a resume (the website's schema_version 1 JSON) into the HTML of one of the
   four templates: modern, classic, minimal, bd. Ported from templates/documents/*.html
   and apps/documents/localize.py, so a resume looks the same in the app and on the site.
   Everything the person typed is escaped. */
(function (root) {
  "use strict";

  var BN_DIGITS = "০১২৩৪৫৬৭৮৯";
  var MONTHS_BN = {
    jan: "জানুয়ারি", feb: "ফেব্রুয়ারি", mar: "মার্চ", apr: "এপ্রিল", may: "মে", jun: "জুন",
    jul: "জুলাই", aug: "আগস্ট", sep: "সেপ্টেম্বর", oct: "অক্টোবর", nov: "নভেম্বর", dec: "ডিসেম্বর"
  };
  var WORDS_BN = { present: "বর্তমান", current: "বর্তমান", now: "বর্তমান", ongoing: "চলমান", expected: "প্রত্যাশিত" };
  var HEADINGS_BN = {
    "About": "পরিচিতি", "Profile": "প্রোফাইল", "Summary": "সারসংক্ষেপ", "Career Objective": "ক্যারিয়ারের লক্ষ্য",
    "Experience": "অভিজ্ঞতা", "Professional Experience": "পেশাগত অভিজ্ঞতা", "Employment History": "কর্মজীবন",
    "Education": "শিক্ষা", "Academic Qualification": "শিক্ষাগত যোগ্যতা", "Skills": "দক্ষতা", "Projects": "প্রকল্প",
    "Personal Details": "ব্যক্তিগত তথ্য", "Languages": "ভাষা"
  };

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function isBn(lang) { return (lang || "en") === "bn"; }

  function toEnDigits(text) {
    return text.replace(/[০-৯]/g, function (d) { return String(BN_DIGITS.indexOf(d)); });
  }

  function toBnDigits(text) {
    return text.replace(/[0-9]/g, function (d) { return BN_DIGITS[+d]; });
  }

  function heading(text, lang) { return isBn(lang) ? (HEADINGS_BN[text] || text) : text; }

  /** 'Mar 2023' -> 'মার্চ ২০২৩' in Bangla documents; unknown words stay as typed. */
  function dateText(value, lang) {
    var text = value == null ? "" : String(value);
    if (!isBn(lang)) return toEnDigits(text);
    text = text.replace(/\b(jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\.?/gi, function (m, w) {
      return MONTHS_BN[w.toLowerCase().slice(0, 3)];
    });
    text = text.replace(/\b(present|current|now|ongoing|expected)\b/gi, function (m, w) {
      return WORDS_BN[w.toLowerCase()];
    });
    return toBnDigits(text);
  }

  /** Only http(s) and mailto links reach the page. A bare "github.com/x" becomes https. */
  function safeUrl(url) {
    var u = String(url || "").trim();
    if (!u) return "";
    if (/^mailto:/i.test(u)) return u;
    if (/^https?:\/\//i.test(u)) return u;
    if (/^[a-z][a-z0-9+.-]*:/i.test(u)) return "";
    return "https://" + u;
  }

  function list(value) { return Array.isArray(value) ? value : []; }
  function clean(value) { return list(value).filter(function (x) { return String(x || "").trim() !== ""; }); }

  function span(start, end, lang) {
    var s = dateText(start, lang), e = dateText(end, lang);
    if (s && e) return esc(s) + " – " + esc(e);
    return esc(s || e);
  }

  function joinNonEmpty(parts, sep) {
    return parts.filter(function (p) { return p; }).join(sep);
  }

  function contact(b) {
    var bits = [];
    if (b.email) bits.push("<span>" + esc(b.email) + "</span>");
    if (b.phone) bits.push("<span>" + esc(b.phone) + "</span>");
    if (b.location) bits.push("<span>" + esc(b.location) + "</span>");
    list(b.links).forEach(function (l) {
      if (!l || !(l.label || l.url)) return;
      var href = safeUrl(l.url || l.label);
      var text = esc(l.label || l.url);
      bits.push(href ? '<a href="' + esc(href) + '">' + text + "</a>" : "<span>" + text + "</span>");
    });
    return bits.join('<span class="sep"> · </span>');
  }

  function bullets(items) {
    var b = clean(items);
    if (!b.length) return "";
    return '<ul class="bullets">' + b.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>";
  }

  function section(title, lang, body) {
    return '<section class="section"><h2 class="sec-title">' + esc(heading(title, lang)) + "</h2>" + body + "</section>";
  }

  function skillsItems(s) { return clean(s.items).join(", "); }

  function usable(doc) {
    var d = doc || {};
    return {
      lang: d.lang || "en",
      basics: d.basics || {},
      experience: list(d.experience),
      projects: list(d.projects),
      education: list(d.education),
      skills: list(d.skills).filter(function (s) { return s && (s.group || clean(s.items).length); }),
      languages: clean(d.languages),
      personal: list(d.personal).filter(function (p) { return p && (p[0] || p[1]); })
    };
  }

  function header(d, cls) {
    var b = d.basics;
    return '<header class="' + cls + '"><h1 class="name">' + esc(b.name) + "</h1>" +
      (b.headline ? '<p class="headline">' + esc(b.headline) + "</p>" : "") +
      '<p class="contact">' + contact(b) + "</p></header>";
  }

  var templates = {
    modern: function (d) {
      var L = d.lang, out = header(d, "head");
      if (d.basics.summary) out += section("Summary", L, "<p>" + esc(d.basics.summary) + "</p>");
      if (d.experience.length) out += section("Experience", L, d.experience.map(function (e) {
        var org = joinNonEmpty([esc(e.company), esc(e.location)], ", ");
        return '<div class="entry"><div class="row"><p><span class="role">' + esc(e.role) + "</span>" +
          (org ? ' <span class="org">· ' + org + "</span>" : "") + '</p><p class="dates">' + span(e.start, e.end, L) +
          "</p></div>" + bullets(e.bullets) + "</div>";
      }).join(""));
      if (d.projects.length) out += section("Projects", L, d.projects.map(function (p) {
        return '<div class="entry"><div class="row"><p class="role">' + esc(p.name) + '</p><p class="dates">' + esc(p.link) +
          "</p></div>" + bullets(p.bullets) + "</div>";
      }).join(""));
      if (d.education.length) out += section("Education", L, d.education.map(function (e) {
        return '<div class="entry"><div class="row"><p><span class="role">' + esc(e.degree) + "</span>" +
          (e.school ? ' <span class="org">· ' + esc(e.school) + "</span>" : "") + '</p><p class="dates">' + span(e.start, e.end, L) +
          "</p></div>" + (e.details ? '<p class="org">' + esc(e.details) + "</p>" : "") + "</div>";
      }).join(""));
      if (d.skills.length || d.languages.length) {
        var rows = d.skills.map(function (s) { return "<tr><td>" + esc(s.group) + "</td><td>" + esc(skillsItems(s)) + "</td></tr>"; });
        if (d.languages.length) rows.push("<tr><td>" + esc(heading("Languages", L)) + "</td><td>" + esc(d.languages.join(", ")) + "</td></tr>");
        out += section("Skills", L, '<table class="skills">' + rows.join("") + "</table>");
      }
      return out;
    },

    classic: function (d) {
      var L = d.lang, out = header(d, "head");
      if (d.basics.summary) out += section("Profile", L, "<p>" + esc(d.basics.summary) + "</p>");
      if (d.experience.length) out += section("Professional Experience", L, d.experience.map(function (e) {
        var left = '<span class="role">' + esc(e.company) + "</span>" + (e.location ? ", " + esc(e.location) : "");
        return '<div class="entry"><table class="line"><tr><td>' + left + '</td><td class="r">' + span(e.start, e.end, L) +
          '</td></tr><tr><td colspan="2"><em>' + esc(e.role) + "</em></td></tr></table>" + bullets(e.bullets) + "</div>";
      }).join(""));
      if (d.education.length) out += section("Education", L, d.education.map(function (e) {
        var left = '<span class="role">' + esc(e.school) + "</span>" + (e.location ? ", " + esc(e.location) : "");
        return '<div class="entry"><table class="line"><tr><td>' + left + '</td><td class="r">' + span(e.start, e.end, L) +
          '</td></tr><tr><td colspan="2"><em>' + esc(e.degree) + "</em>" + (e.details ? "; " + esc(e.details) : "") +
          "</td></tr></table></div>";
      }).join(""));
      if (d.projects.length) out += section("Projects", L, d.projects.map(function (p) {
        return '<div class="entry"><p><span class="role">' + esc(p.name) + "</span>" + (p.link ? " (" + esc(p.link) + ")" : "") +
          "</p>" + bullets(p.bullets) + "</div>";
      }).join(""));
      if (d.skills.length || d.languages.length) {
        var rows = d.skills.map(function (s) { return '<p><span class="role">' + esc(s.group) + ":</span> " + esc(skillsItems(s)) + "</p>"; });
        if (d.languages.length) rows.push('<p><span class="role">' + esc(heading("Languages", L)) + ":</span> " + esc(d.languages.join(", ")) + "</p>");
        out += section("Skills", L, rows.join(""));
      }
      return out;
    },

    minimal: function (d) {
      var L = d.lang, out = header(d, "");
      function grid(when, body) {
        return '<div class="entry"><table class="grid2"><tr><td class="when">' + when + "</td><td>" + body + "</td></tr></table></div>";
      }
      if (d.basics.summary) out += section("About", L, "<p>" + esc(d.basics.summary) + "</p>");
      if (d.experience.length) out += section("Experience", L, d.experience.map(function (e) {
        return grid(span(e.start, e.end, L), '<p><span class="role">' + esc(e.role) + "</span>" + (e.company ? ", " + esc(e.company) : "") +
          "</p>" + bullets(e.bullets));
      }).join(""));
      if (d.education.length) out += section("Education", L, d.education.map(function (e) {
        return grid(span(e.start, e.end, L), '<p><span class="role">' + esc(e.degree) + "</span>" + (e.school ? ", " + esc(e.school) : "") +
          "</p>" + (e.details ? "<p>" + esc(e.details) + "</p>" : ""));
      }).join(""));
      if (d.projects.length) out += section("Projects", L, d.projects.map(function (p) {
        return grid(esc(p.link), '<p class="role">' + esc(p.name) + "</p>" + bullets(p.bullets));
      }).join(""));
      if (d.skills.length || d.languages.length) {
        var rows = d.skills.map(function (s) { return '<tr><td class="when">' + esc(s.group) + "</td><td>" + esc(skillsItems(s)) + "</td></tr>"; });
        if (d.languages.length) rows.push('<tr><td class="when">' + esc(heading("Languages", L)) + "</td><td>" + esc(d.languages.join(", ")) + "</td></tr>");
        out += section("Skills", L, '<table class="grid2">' + rows.join("") + "</table>");
      }
      return out;
    },

    bd: function (d) {
      var L = d.lang, b = d.basics;
      var photo = /^data:image\/(png|jpe?g|webp);base64,/i.test(b.photo || "")
        ? '<div class="photo"><img src="' + esc(b.photo) + '" alt=""></div>' : "";
      var out = '<header class="head"><div><h1 class="name">' + esc(b.name) + "</h1>" +
        (b.name_bn ? '<p class="name-bn" lang="bn">' + esc(b.name_bn) + "</p>" : "") +
        '<p class="contact">' + contact(b) + "</p></div>" + photo + "</header>";
      if (b.summary) out += section("Career Objective", L, "<p>" + esc(b.summary) + "</p>");
      if (d.experience.length) out += section("Employment History", L, d.experience.map(function (e) {
        var where = joinNonEmpty([esc(e.company), esc(e.location)], ", ");
        var when = span(e.start, e.end, L);
        return '<div class="entry"><p><span class="role">' + esc(e.role) + "</span>" + (where ? ", " + where : "") +
          (when ? ' <span class="dates">(' + when + ")</span>" : "") + "</p>" + bullets(e.bullets) + "</div>";
      }).join(""));
      if (d.education.length) out += section("Academic Qualification", L, '<table class="kv">' + d.education.map(function (e) {
        var end = dateText(e.end, L);
        return '<tr class="entry"><td class="k">' + esc(e.degree) + "</td><td>" + esc(e.school) + (end ? " (" + esc(end) + ")" : "") +
          (e.details ? ", " + esc(e.details) : "") + "</td></tr>";
      }).join("") + "</table>");
      if (d.projects.length) out += section("Projects", L, d.projects.map(function (p) {
        return '<div class="entry"><p><span class="role">' + esc(p.name) + "</span>" + (p.link ? " (" + esc(p.link) + ")" : "") +
          "</p>" + bullets(p.bullets) + "</div>";
      }).join(""));
      if (d.skills.length || d.languages.length) {
        var rows = d.skills.map(function (s) { return '<tr><td class="k">' + esc(s.group) + "</td><td>" + esc(skillsItems(s)) + "</td></tr>"; });
        if (d.languages.length) rows.push('<tr><td class="k">' + esc(heading("Languages", L)) + "</td><td>" + esc(d.languages.join(", ")) + "</td></tr>");
        out += section("Skills", L, '<table class="kv">' + rows.join("") + "</table>");
      }
      if (d.personal.length) out += section("Personal Details", L, '<table class="kv">' + d.personal.map(function (p) {
        return '<tr><td class="k">' + esc(p[0]) + '</td><td class="c">:</td><td>' + esc(p[1]) + "</td></tr>";
      }).join("") + "</table>");
      return out;
    }
  };

  var TEMPLATE_NAMES = ["modern", "classic", "minimal", "bd"];

  function render(doc, template) {
    var name = templates[template] ? template : "modern";
    var d = usable(doc);
    return '<article class="doc doc--' + name + '" lang="' + (isBn(d.lang) ? "bn" : "en") + '">' + templates[name](d) + "</article>";
  }

  var api = { render: render, dateText: dateText, heading: heading, esc: esc, safeUrl: safeUrl, TEMPLATE_NAMES: TEMPLATE_NAMES };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.SeamlineRender = api;
})(this);
