/* Seamline offline builder: write a resume, pick a template, save a PDF.
   Everything stays on the device (localStorage). Runs inside the Android app, the
   Windows app, or any browser. */
(function () {
  "use strict";

  var STORE = "seamline.offline.v1";
  var R = window.SeamlineRender;
  var TEXT = window.SeamlineText;
  var SAMPLES = window.SeamlineSamples;
  var T = window.SeamlineTailor;
  var IMPORT = window.SeamlineImport;
  var MAX_PHOTO_PX = 480;

  // ------------------------------------------------------------ where we run

  var platform = (function () {
    if (window.seamlineDesktop) return "desktop";
    if (window.SeamlineAndroid && typeof window.SeamlineAndroid.postMessage === "function") return "android";
    return "browser";
  })();
  document.documentElement.setAttribute("data-platform", platform);

  function toAndroid(message) { window.SeamlineAndroid.postMessage(JSON.stringify(message)); }

  function base64Utf8(text) {
    var bytes = new TextEncoder().encode(text), bin = "";
    for (var i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return btoa(bin);
  }

  // ------------------------------------------------------------ state

  var state = load();
  var t = TEXT[state.uiLang] || TEXT.en;
  var current = null;   // the resume being edited
  var tailorState = null; // the "Tailor to a job" screen, when it's open
  var tab = "content";
  var saveTimer = null;

  function load() {
    var data = null;
    try { data = JSON.parse(localStorage.getItem(STORE) || "null"); } catch (e) { data = null; }
    if (!data || !Array.isArray(data.resumes)) data = { resumes: [] };
    if (!data.uiLang) data.uiLang = /^bn\b/i.test(navigator.language || "") ? "bn" : "en";
    return data;
  }

  function save() {
    try { localStorage.setItem(STORE, JSON.stringify(state)); } catch (e) { toast(String(e && e.message || e)); }
  }

  function saveSoon() {
    if (current) current.updated = Date.now();
    clearTimeout(saveTimer);
    saveTimer = setTimeout(save, 300);
  }

  function validAccent(c) { return /^#[0-9a-f]{6}$/i.test(c || "") ? c : ""; }

  function uid() { return "r" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7); }
  function clone(x) { return JSON.parse(JSON.stringify(x)); }

  function blankDoc() {
    return {
      schema_version: 1, doc_type: "industry", lang: "en",
      basics: { name: "", headline: "", email: "", phone: "", location: "", links: [], summary: "" },
      experience: [], projects: [], education: [], skills: [], languages: [], personal: []
    };
  }

  function normalise(doc) {
    var d = Object.assign(blankDoc(), doc || {});
    d.basics = Object.assign(blankDoc().basics, d.basics || {});
    ["experience", "projects", "education", "skills", "languages", "personal"].forEach(function (k) {
      if (!Array.isArray(d[k])) d[k] = [];
    });
    if (!Array.isArray(d.basics.links)) d.basics.links = [];
    return d;
  }

  function addResume(doc, title, template, accent) {
    var r = { id: uid(), title: title || "", template: template || "bold", accent: validAccent(accent), updated: Date.now(), doc: normalise(doc) };
    state.resumes.unshift(r);
    save();
    return r;
  }

  // ------------------------------------------------------------ tiny DOM helpers

  function el(tag, attrs, kids) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v == null || v === false) return;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k.slice(0, 2) === "on") node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? "" : v);
    });
    (kids || []).forEach(function (c) { if (c != null) node.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return node;
  }

  function button(label, onClick, cls, icon) {
    return el("button", { type: "button", class: cls || "btn", onclick: onClick, "aria-label": icon ? label : null, title: icon ? label : null },
      [icon ? el("span", { class: "ico", "aria-hidden": "true", text: icon }) : null, icon && cls && cls.indexOf("icon-only") >= 0 ? null : label]);
  }

  /** A labelled text box tied to obj[key]. */
  function input(label, obj, key, opts) {
    opts = opts || {};
    var id = "f" + Math.random().toString(36).slice(2, 9);
    var box = el(opts.multiline ? "textarea" : "input", {
      id: id, class: "input", rows: opts.multiline ? (opts.rows || 4) : null,
      type: opts.multiline ? null : (opts.type || "text"), inputmode: opts.inputmode || null,
      autocomplete: opts.autocomplete || "off", spellcheck: opts.multiline ? "true" : null
    });
    box.value = opts.get ? opts.get() : (obj[key] == null ? "" : obj[key]);
    box.addEventListener("input", function () {
      if (opts.set) opts.set(box.value); else obj[key] = box.value;
      changed();
    });
    return el("div", { class: "field" + (opts.wide ? " wide" : "") }, [
      el("label", { for: id, text: label }), box,
      opts.hint ? el("p", { class: "hint", text: opts.hint }) : null
    ]);
  }

  function lines(arr) { return (arr || []).join("\n"); }
  function splitLines(text) { return text.split("\n").map(function (s) { return s.trim(); }).filter(Boolean); }
  function splitCommas(text) { return text.split(",").map(function (s) { return s.trim(); }).filter(Boolean); }

  var toastTimer = null;
  function toast(text) {
    var node = document.getElementById("toast");
    node.textContent = text;
    node.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { node.classList.remove("show"); }, 3200);
  }

  function changed() {
    saveSoon();
    updatePreview();
    drawStrength();
    drawJobMatch();
    var s = document.getElementById("save-state");
    if (s) s.textContent = t.saved;
  }

  // ------------------------------------------------------------ screens

  var app = document.getElementById("app");

  function show() {
    document.documentElement.lang = state.uiLang;
    document.title = tailorState ? t.tailorTitle + " · Seamline" : current ? (current.title || current.doc.basics.name || t.untitled) + " · Seamline" : "Seamline";
    app.innerHTML = "";
    app.appendChild(tailorState ? tailorScreen() : current ? editorScreen() : homeScreen());
    window.scrollTo(0, 0);
    updatePreview();
    fitThumbs();
  }

  /** Scale each small resume picture to the width of its box. */
  function fitThumbs() {
    Array.prototype.forEach.call(document.querySelectorAll(".thumb"), function (box) {
      var page = box.firstChild;
      if (page) page.style.transform = "scale(" + ((box.clientWidth || 160) / 794) + ")";
    });
  }

  /** A small, real picture of a resume: the document itself, scaled down. */
  function thumb(doc, template, accent, cls) {
    var page = el("div", { class: "thumb-page" });
    page.innerHTML = R.render(doc, template, accent);
    return el("div", { class: "thumb " + (cls || ""), "aria-hidden": "true" }, [page]);
  }

  function tile(title, desc, icon, colour, onClick, labelFor) {
    var kids = [el("span", { class: "tile-ico", "aria-hidden": "true", text: icon }),
      el("span", { class: "tile-title", text: title }), el("span", { class: "tile-desc", text: desc })];
    if (labelFor) return el("label", { for: labelFor, class: "tile tile-" + colour, tabindex: "0", role: "button", "aria-label": title,
      onkeydown: function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); document.getElementById(labelFor).click(); } } }, kids);
    return el("button", { type: "button", class: "tile tile-" + colour, "aria-label": title, onclick: onClick }, kids);
  }

  function homeScreen() {
    var list = el("div", { class: "cards" });
    var sorted = state.resumes.slice().sort(function (a, b) { return b.updated - a.updated; });
    if (!sorted.length) list.appendChild(el("p", { class: "empty", text: t.noResumes }));
    sorted.forEach(function (r) {
      var name = r.title || r.doc.basics.name || t.untitled;
      list.appendChild(el("div", { class: "card resume-card", style: r.accent ? "--card-accent:" + r.accent : null }, [
        el("button", { type: "button", class: "card-main", "aria-label": name, onclick: function () { openResume(r); } }, [
          thumb(r.doc, r.template, r.accent, "card-thumb"),
          el("span", { class: "card-text" }, [
            el("span", { class: "card-title", text: name }),
            el("span", { class: "chips" }, [
              el("span", { class: "chip", text: tplName(r.template) }),
              r.job ? el("span", { class: "chip job", text: t.jobMatch + " " + (r.job.score || 0) + "%" }) : null
            ]),
            el("span", { class: "card-sub", text: t.edited + " " + when(r.updated) })
          ])
        ]),
        el("div", { class: "card-actions" }, [
          button(t.copy, function () {
            var c = addResume(clone(r.doc), (r.title || r.doc.basics.name || t.untitled) + " (2)", r.template, r.accent);
            openResume(c);
          }, "btn ghost small"),
          button(t.remove, function () {
            if (!window.confirm(t.confirmRemove)) return;
            state.resumes = state.resumes.filter(function (x) { return x.id !== r.id; });
            save(); show();
          }, "btn ghost small danger")
        ])
      ]));
    });

    var restoreInput = el("input", { type: "file", accept: "application/json,.json", class: "visually-hidden", id: "restore-file",
      onchange: function (e) { restoreBackup(e.target.files && e.target.files[0]); e.target.value = ""; } });

    return el("div", { class: "home" }, [
      topBar(null),
      el("section", { class: "hero" }, [
        el("div", { class: "hero-text" }, [
          el("p", { class: "kicker", text: t.heroKicker }),
          el("h1", { text: t.heroTitle }),
          el("p", { class: "lead", text: t.tagline })
        ]),
        el("div", { class: "hero-art", "aria-hidden": "true" }, [
          el("span", { class: "sun" }),
          thumb(SAMPLES.industry, "bold", "#E11D48", "hero-thumb back"),
          thumb(SAMPLES.industry, "sidebar", "#006A4E", "hero-thumb front")
        ])
      ]),
      el("main", { class: "home-main" }, [
        el("h2", { class: "section-title", text: t.startTitle }),
        el("button", { type: "button", class: "tailor-banner", "aria-label": t.tailorTitle, onclick: function () { openTailor(null); } }, [
          el("span", { class: "tb-ico", "aria-hidden": "true" }, [el("i")]),
          el("span", { class: "tb-text" }, [el("span", { class: "tb-title", text: t.tailorTitle }), el("span", { class: "tb-desc", text: t.tailorDesc })]),
          el("span", { class: "tb-go", "aria-hidden": "true", text: "→" })
        ]),
        el("div", { class: "tiles" }, [
          tile(t.newResume, t.newResumeDesc, "+", "red", function () { openResume(addResume(blankDoc(), "", "bold", "#E11D48")); }),
          tile(t.trySample, t.trySampleDesc, "★", "violet", function () { openResume(addResume(clone(SAMPLES.industry), "", "bold", "#4338CA")); }),
          tile(t.trySampleBd, t.trySampleBdDesc, "অ", "green", function () { openResume(addResume(clone(SAMPLES.bd), "", "bd", "#006A4E")); }),
          tile(t.restore, t.restoreDesc, "↺", "amber", null, "restore-file"),
          restoreInput
        ]),
        el("div", { class: "list-head" }, [
          el("h2", { class: "section-title", text: t.myResumes }),
          sorted.length ? el("span", { class: "count", text: t.resumeCount.replace("{n}", String(sorted.length)) }) : null
        ]),
        list,
        el("p", { class: "fineprint", text: t.aboutText })
      ])
    ]);
  }

  function topBar(resume) {
    var langBtn = button(state.uiLang === "bn" ? "English" : "বাংলা", function () {
      state.uiLang = state.uiLang === "bn" ? "en" : "bn";
      t = TEXT[state.uiLang];
      save(); show();
    }, "btn ghost small", null);
    langBtn.setAttribute("title", t.language);
    if (!resume) {
      return el("header", { class: "bar" }, [
        el("div", { class: "brand" }, [el("span", { class: "logo", "aria-hidden": "true" }, [el("i")]), el("span", { text: "Seamline" })]),
        el("div", { class: "bar-actions" }, [langBtn])
      ]);
    }
    return el("header", { class: "bar bar-edit" }, [
      button(t.back, closeResume, "btn ghost icon-only", "←"),
      el("div", { class: "bar-title" }, [
        el("span", { class: "bar-name", text: resume.title || resume.doc.basics.name || t.untitled }),
        el("span", { class: "bar-sub", id: "save-state", text: t.saved })
      ]),
      el("div", { class: "bar-actions" }, [
        button(t.backup, backupResume, "btn ghost small hide-narrow"),
        button(t.savePdf, savePdf, "btn hot small", "⤓")
      ])
    ]);
  }

  function openResume(r) { current = r; tab = "content"; show(); }

  function isEmpty(r) {
    var d = r.doc, b = d.basics;
    var typed = [r.title, b.name, b.headline, b.email, b.phone, b.location, b.summary, b.name_bn, b.photo].some(function (x) { return String(x || "").trim(); });
    return !typed && !b.links.length && ["experience", "projects", "education", "skills", "languages", "personal"].every(function (k) { return !d[k].length; });
  }

  /** Leave the editor; a resume nothing was typed into isn't kept. */
  function closeResume() {
    if (current && isEmpty(current)) state.resumes = state.resumes.filter(function (x) { return x !== current; });
    current = null;
    save();
    show();
  }

  function editorScreen() {
    var tabs = el("nav", { class: "tabs", role: "tablist" }, [["content", t.tabContent], ["design", t.tabDesign], ["preview", t.tabPreview]].map(function (x) {
      return el("button", { type: "button", role: "tab", class: "tab" + (tab === x[0] ? " on" : ""), "aria-selected": tab === x[0] ? "true" : "false",
        "data-tab": x[0], onclick: function () { tab = x[0]; show(); } }, [x[1]]);
    }));
    var body = el("div", { class: "editor tab-" + tab }, [
      el("div", { class: "pane pane-form" }, [tab === "design" ? designPane() : contentPane()]),
      el("div", { class: "pane pane-preview" }, [
        el("p", { class: "hint center", text: t.previewHint }),
        el("div", { class: "paper-wrap", id: "paper-wrap" }, [el("div", { class: "paper", id: "paper" })]),
        el("div", { class: "preview-actions" }, [button(t.savePdf, savePdf, "btn hot", "⤓"), button(t.backup, backupResume, "btn ghost")])
      ])
    ]);
    return el("div", { class: "editor-screen", style: "--theme:" + (current.accent || defaultAccent(current.template)) }, [topBar(current), tabs, body]);
  }

  var groupNo = 0;
  function group(title, open, kids, hint) {
    groupNo += 1;
    return el("details", { class: "group g" + ((groupNo - 1) % 6), open: open ? true : null }, [
      el("summary", {}, [el("span", { class: "num", "aria-hidden": "true", text: String(groupNo) }), el("span", { text: title })]),
      el("div", { class: "group-body" }, [hint ? el("p", { class: "hint", text: hint }) : null].concat(kids))
    ]);
  }

  /** A repeatable list (jobs, schools...) with add, move and remove. */
  function repeat(arr, make, addLabel, fields) {
    var wrap = el("div", { class: "repeat" });
    function draw() {
      wrap.innerHTML = "";
      arr.forEach(function (item, i) {
        var tools = el("div", { class: "item-tools" }, [
          i > 0 ? button(t.moveUp, function () { arr.splice(i - 1, 0, arr.splice(i, 1)[0]); changed(); draw(); }, "btn ghost small icon-only", "↑") : null,
          i < arr.length - 1 ? button(t.moveDown, function () { arr.splice(i + 1, 0, arr.splice(i, 1)[0]); changed(); draw(); }, "btn ghost small icon-only", "↓") : null,
          button(t.removeItem, function () { arr.splice(i, 1); changed(); draw(); }, "btn ghost small danger", "✕")
        ]);
        wrap.appendChild(el("div", { class: "item" }, [tools, el("div", { class: "grid" }, fields(item))]));
      });
      wrap.appendChild(button(addLabel, function () { arr.push(make()); changed(); draw(); focusLast(wrap); }, "btn add", "+"));
    }
    draw();
    return wrap;
  }

  function focusLast(wrap) {
    var items = wrap.querySelectorAll(".item");
    var last = items[items.length - 1];
    var box = last && last.querySelector(".input");
    if (box) { box.focus(); box.scrollIntoView({ block: "center", behavior: "smooth" }); }
  }

  function contentPane() {
    var d = current.doc, b = d.basics;
    var links = repeat(b.links, function () { return { label: "", url: "" }; }, t.addLink, function (l) {
      return [input(t.linkLabel, l, "label"), input(t.linkUrl, l, "url", { type: "url", inputmode: "url" })];
    });
    groupNo = 0;
    return el("div", { class: "form" }, [
      strengthMeter(),
      current.job ? jobPanel() : el("button", { type: "button", class: "btn tailor-btn", "aria-label": t.tailorTitle, onclick: function () { openTailor(current.id); } },
        [el("span", { class: "ico", "aria-hidden": "true", text: "◎" }), t.tailorTitle]),
      input(t.resumeTitle, current, "title", { wide: true, set: function (v) { current.title = v; var n = document.querySelector(".bar-name"); if (n) n.textContent = v || b.name || t.untitled; } }),
      group(t.secPersonal, true, [el("div", { class: "grid" }, [
        input(t.name, b, "name", { wide: true, autocomplete: "name" }),
        input(t.headline, b, "headline", { wide: true }),
        input(t.email, b, "email", { type: "email", inputmode: "email", autocomplete: "email" }),
        input(t.phone, b, "phone", { type: "tel", inputmode: "tel", autocomplete: "tel" }),
        input(t.location, b, "location", { wide: true })
      ]), el("h3", { class: "sub", text: t.links }), links]),
      group(t.secSummary, true, [input(t.summary, b, "summary", { multiline: true, rows: 5, wide: true, hint: t.summaryHint })]),
      group(t.secExperience, true, [repeat(d.experience, function () { return { role: "", company: "", location: "", start: "", end: "", bullets: [] }; }, t.addExperience, function (e) {
        return [input(t.role, e, "role"), input(t.company, e, "company"), input(t.place, e, "location"),
          input(t.start, e, "start"), input(t.end, e, "end"),
          input(t.bulletsLabel, e, "bullets", { multiline: true, rows: 5, wide: true, hint: t.bulletsHint,
            get: function () { return lines(e.bullets); }, set: function (v) { e.bullets = splitLines(v); } })];
      })]),
      group(t.secEducation, true, [repeat(d.education, function () { return { degree: "", school: "", location: "", start: "", end: "", details: "" }; }, t.addEducation, function (e) {
        return [input(t.degree, e, "degree"), input(t.school, e, "school"), input(t.place, e, "location"),
          input(t.start, e, "start"), input(t.end, e, "end"), input(t.details, e, "details", { wide: true })];
      })]),
      group(t.secProjects, d.projects.length > 0, [repeat(d.projects, function () { return { name: "", link: "", bullets: [] }; }, t.addProject, function (p) {
        return [input(t.projectName, p, "name"), input(t.projectLink, p, "link"),
          input(t.bulletsLabel, p, "bullets", { multiline: true, rows: 3, wide: true,
            get: function () { return lines(p.bullets); }, set: function (v) { p.bullets = splitLines(v); } })];
      })]),
      group(t.secSkills, true, [repeat(d.skills, function () { return { group: "", items: [] }; }, t.addSkill, function (s) {
        return [input(t.skillGroup, s, "group"), input(t.skillItems, s, "items", { wide: true,
          get: function () { return (s.items || []).join(", "); }, set: function (v) { s.items = splitCommas(v); } })];
      })]),
      group(t.secLanguages, true, [input(t.languagesLabel, d, "languages", { wide: true,
        get: function () { return d.languages.join(", "); }, set: function (v) { d.languages = splitCommas(v); } })]),
      group(t.secBd, current.template === "bd", [
        input(t.nameBn, b, "name_bn", { wide: true }),
        photoField(b),
        repeat(d.personal, function () { return ["", ""]; }, t.addPersonal, function (p) {
          return [input(t.personalKey, p, 0), input(t.personalValue, p, 1)];
        })
      ], t.bdHint)
    ]);
  }

  function photoField(b) {
    var fileInput = el("input", { type: "file", accept: "image/*", class: "visually-hidden", id: "photo-file",
      onchange: function (e) { readPhoto(e.target.files && e.target.files[0], b); e.target.value = ""; } });
    var thumb = b.photo ? el("img", { class: "photo-thumb", src: b.photo, alt: "" }) : el("div", { class: "photo-thumb empty", "aria-hidden": "true", text: "👤" });
    return el("div", { class: "field wide photo-field" }, [
      el("span", { class: "label", text: t.photo }),
      el("div", { class: "photo-row" }, [
        thumb,
        el("label", { for: "photo-file", class: "btn small", tabindex: "0", role: "button" }, [b.photo ? t.changePhoto : t.addPhoto]),
        b.photo ? button(t.removePhoto, function () { b.photo = ""; changed(); show(); }, "btn ghost small danger") : null,
        fileInput
      ])
    ]);
  }

  function readPhoto(file, b) {
    if (!file) return;
    var reader = new FileReader();
    reader.onload = function () {
      var img = new Image();
      img.onload = function () {
        var scale = Math.min(1, MAX_PHOTO_PX / Math.max(img.width, img.height));
        var c = document.createElement("canvas");
        c.width = Math.round(img.width * scale); c.height = Math.round(img.height * scale);
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        b.photo = c.toDataURL("image/jpeg", 0.85);
        changed(); show();
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  }

  function tplName(key) {
    return { bold: t.tplBold, sidebar: t.tplSidebar, modern: t.tplModern, classic: t.tplClassic, minimal: t.tplMinimal, bd: t.tplBd }[key] || t.tplBold;
  }

  function defaultAccent(template) {
    return { bold: "#4338CA", sidebar: "#006A4E", modern: "#4338CA", classic: "#111827", minimal: "#1F2937", bd: "#0F766E" }[template] || "#4338CA";
  }

  /** How complete the resume is, and the next thing worth adding. */
  function strength(d) {
    var b = d.basics, has = function (x) { return String(x || "").trim().length > 0; };
    var checks = [
      [has(b.name), "tipName"], [has(b.headline), "tipHeadline"], [has(b.email) || has(b.phone), "tipContact"],
      [b.summary && b.summary.trim().length >= 40, "tipSummary"], [d.experience.length > 0, "tipExperience"],
      [d.experience.length > 0 && d.experience.every(function (e) { return (e.bullets || []).length > 0; }), "tipBullets"],
      [d.education.length > 0, "tipEducation"], [d.skills.some(function (s) { return (s.items || []).length > 0; }), "tipSkills"]
    ];
    var done = checks.filter(function (c) { return c[0]; }).length;
    var next = checks.filter(function (c) { return !c[0]; })[0];
    return { pct: Math.round(done * 100 / checks.length), tip: next ? next[1] : null };
  }

  function strengthMeter() {
    var box = el("div", { class: "strength", id: "strength" });
    drawStrength(box);
    return box;
  }

  function drawStrength(box) {
    box = box || document.getElementById("strength");
    if (!box || !current) return;
    var s = strength(current.doc);
    box.innerHTML = "";
    box.className = "strength" + (s.pct >= 100 ? " full" : s.pct >= 60 ? " good" : "");
    box.appendChild(el("div", { class: "strength-head" }, [el("span", { text: t.strength }), el("strong", { text: s.pct + "%" })]));
    box.appendChild(el("div", { class: "meter", role: "progressbar", "aria-label": t.strength, "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(s.pct) },
      [el("span", { style: "width:" + s.pct + "%" })]));
    box.appendChild(el("p", { class: "strength-tip", text: s.tip ? t.nextTip + t[s.tip] : t.strengthDone }));
  }

  function designPane() {
    var d = current.doc;
    var accent = current.accent || defaultAccent(current.template);
    var tpls = el("div", { class: "tpl-grid", role: "radiogroup", "aria-label": t.template }, R.TEMPLATE_NAMES.map(function (key) {
      var on = current.template === key;
      return el("button", { type: "button", role: "radio", "aria-checked": on ? "true" : "false", class: "tpl" + (on ? " on" : ""),
        onclick: function () {
          current.template = key;
          if (key === "bd" && !current.doc.lang) current.doc.lang = "bn";
          changed(); show();
        } }, [
        thumb(d, key, current.accent || defaultAccent(key), "tpl-thumb"),
        on ? el("span", { class: "tick", "aria-hidden": "true", text: "✓" }) : null,
        el("span", { class: "tpl-name", text: tplName(key) }),
        el("span", { class: "tpl-desc", text: t["tpl" + key.charAt(0).toUpperCase() + key.slice(1) + "Desc"] })
      ]);
    }));
    var colours = el("div", { class: "swatches", role: "radiogroup", "aria-label": t.colour }, R.COLOURS.map(function (c, i) {
      var on = accent.toLowerCase() === c.toLowerCase();
      return el("button", { type: "button", role: "radio", "aria-checked": on ? "true" : "false", class: "swatch" + (on ? " on" : ""),
        style: "--sw:" + c, "aria-label": t.colourNames[i] || c, title: t.colourNames[i] || c,
        onclick: function () { current.accent = c; changed(); show(); } }, [on ? el("span", { "aria-hidden": "true", text: "✓" }) : null]);
    }));
    var langs = el("div", { class: "seg", role: "radiogroup", "aria-label": t.docLang }, [["en", t.docLangEn], ["bn", t.docLangBn]].map(function (x) {
      var on = (d.lang || "en") === x[0];
      return el("button", { type: "button", role: "radio", "aria-checked": on ? "true" : "false", class: "seg-btn" + (on ? " on" : ""),
        onclick: function () { d.lang = x[0]; changed(); show(); } }, [x[1]]);
    }));
    return el("div", { class: "form" }, [
      el("h2", { class: "pane-title", text: t.colour }), colours,
      el("h2", { class: "pane-title", text: t.template }), tpls,
      el("h2", { class: "pane-title", text: t.docLang }), langs
    ]);
  }

  // ------------------------------------------------------------ tailor to a job

  var jobCache = {};
  function jobAnalysis(r) {
    if (!r.job || !r.job.text) return null;
    if (!jobCache[r.id] || jobCache[r.id].text !== r.job.text) {
      try { jobCache[r.id] = { text: r.job.text, a: T.analyze(r.job.text) }; } catch (e) { return null; }
    }
    return jobCache[r.id].a;
  }

  function jobPanel() {
    var box = el("div", { class: "jobmatch", id: "jobmatch" });
    drawJobMatch(box);
    return box;
  }

  function drawJobMatch(box) {
    box = box || document.getElementById("jobmatch");
    if (!box || !current || !current.job) return;
    var a = jobAnalysis(current), sc = a ? T.score(a, current.doc).score : (current.job.score || 0);
    current.job.score = sc;
    box.innerHTML = "";
    box.appendChild(el("div", { class: "strength-head" }, [el("span", { text: t.jobMatchNow.replace("{x}", current.job.title || t.tailorUntitled) }), el("strong", { text: sc + "%" })]));
    box.appendChild(el("div", { class: "meter", role: "progressbar", "aria-label": t.jobMatch, "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(sc) }, [el("span", { style: "width:" + sc + "%" })]));
    box.appendChild(el("button", { type: "button", class: "btn small light", onclick: function () { openTailor(current.id, current.job.text); } }, [t.tryAnother]));
  }

  function findResume(id) { return state.resumes.filter(function (x) { return x.id === id; })[0] || null; }

  function openTailor(baseId, text) {
    var base = baseId && findResume(baseId);
    tailorState = { step: "input", text: text || "", from: current ? current.id : null,
      person: base ? IMPORT.toText(base.doc) : (state.personInfo || ""), savedId: base ? base.id : null };
    if (base) tailorState.savedText = tailorState.person;
    current = null;
    show();
  }

  function closeTailor() {
    var back = tailorState && tailorState.step === "input" && tailorState.from ? findResume(tailorState.from) : null;
    tailorState = null;
    current = back;
    show();
  }

  function makeTailored() {
    var person = (tailorState.person || "").trim(), text = (tailorState.text || "").trim();
    if (!person) { toast(t.personEmpty); focusBox("person-text"); return; }
    if (!text) { toast(t.tailorEmpty); focusBox("jd-text"); return; }
    // Unchanged text from a saved CV: use that CV as it is. Anything else: read what was typed.
    var saved = tailorState.savedId && tailorState.person === tailorState.savedText ? findResume(tailorState.savedId) : null;
    var base, leftover = [];
    if (saved) base = saved;
    else {
      var read;
      try { read = IMPORT.readPerson(tailorState.person); } catch (e) { toast(e && e.tooShort ? t.personTooShort : String(e && e.message || e)); focusBox("person-text"); return; }
      base = { doc: read.doc, template: "bold", accent: "" };
      leftover = read.leftover;
      state.personInfo = tailorState.person;
    }
    var p;
    try { p = T.plan(normalise(base.doc), text); } catch (e) { toast(e && e.tooLong ? t.tailorTooLong : String(e && e.message || e)); return; }
    if (!p.analysis.keywords.length) { toast(t.tailorNoSkills); focusBox("jd-text"); return; }
    var a = p.analysis;
    var jobName = a.title && a.company ? t.tailorAt.replace("{title}", a.title).replace("{company}", a.company) : (a.title || a.company || t.tailorUntitled);
    var built = T.build(p);
    var r = addResume(built.doc, jobName, base.template, base.accent);
    r.job = { title: jobName, text: text, before: p.before, score: built.score };
    save();
    tailorState = { step: "result", plan: p, id: r.id, leftover: leftover, person: tailorState.person, savedId: tailorState.savedId, savedText: tailorState.savedText, from: null };
    show();
  }

  function focusBox(id) { var b = document.getElementById(id); if (b) b.focus(); }

  function rebuildTailored() {
    var r = findResume(tailorState.id);
    if (!r) return;
    var b = T.build(tailorState.plan);
    r.doc = normalise(b.doc);
    r.job.score = b.score;
    r.updated = Date.now();
    save();
    var n = document.getElementById("match-now"), m = document.getElementById("match-bar");
    if (n) n.textContent = b.score + "%";
    if (m) { m.style.width = b.score + "%"; m.parentNode.setAttribute("aria-valuenow", String(b.score)); }
    var kw = document.getElementById("kw-box");
    if (kw) kw.parentNode.replaceChild(keywordBox(b.results), kw);
  }

  function savePdfFor(r) {
    if (!String(r.doc.basics.name || "").trim()) { tailorState = null; current = r; tab = "content"; show(); toast(t.nameMissing); return; }
    current = r;
    savePdf();
  }

  function highlight(text, spans) {
    var kids = [], at = 0;
    (spans || []).slice().sort(function (a, b) { return a[0] - b[0]; }).forEach(function (sp) {
      if (sp[0] < at) return;
      kids.push(text.slice(at, sp[0]));
      kids.push(el("mark", { text: text.slice(sp[0], sp[1]) }));
      at = sp[1];
    });
    kids.push(text.slice(at));
    return el("q", { class: "quote" }, kids);
  }

  function keywordBox(results) {
    var groups = [["matched", t.kwShown], ["weak", t.kwListed], ["missing", t.kwMissing]];
    return el("section", { class: "t-card", id: "kw-box" }, [el("h2", { class: "pane-title", text: t.kwTitle })].concat(groups.map(function (g) {
      var items = results.filter(function (r) { return r.status === g[0]; });
      if (!items.length) return null;
      return el("div", { class: "kw-group" }, [el("p", { class: "kw-label kw-" + g[0], text: g[1] + " · " + items.length }),
        el("div", { class: "kw-chips" }, items.map(function (r) {
          return el("span", { class: "kw kw-" + g[0] + (r.keyword.importance === "required" ? " req" : ""), text: r.keyword.label });
        }))]);
    })));
  }

  function tailorScreen() {
    var bar = el("header", { class: "bar bar-edit" }, [
      button(t.back, closeTailor, "btn ghost icon-only", "←"),
      el("div", { class: "bar-title" }, [el("span", { class: "bar-name", text: t.tailorTitle })])
    ]);
    return el("div", { class: "tailor" }, [bar, el("main", { class: "tailor-main" }, [tailorState.step === "result" ? tailorResult() : tailorInput()])]);
  }

  function tailorInput() {
    var sorted = state.resumes.slice().sort(function (a, b) { return b.updated - a.updated; });
    var person = el("textarea", { id: "person-text", class: "input jd", rows: 12, placeholder: t.personPlaceholder, spellcheck: "false" });
    person.value = tailorState.person || "";
    person.addEventListener("input", function () { tailorState.person = person.value; });
    var pick = sorted.length ? el("select", { class: "input small-select", "aria-label": t.personFromSaved,
      onchange: function (e) {
        var r = findResume(e.target.value);
        if (!r) return;
        tailorState.savedId = r.id;
        tailorState.person = tailorState.savedText = IMPORT.toText(r.doc);
        person.value = tailorState.person;
        e.target.value = "";
      } }, [el("option", { value: "", text: t.personFromSaved })].concat(sorted.map(function (r) {
        return el("option", { value: r.id, text: r.title || r.doc.basics.name || t.untitled });
      }))) : null;
    var box = el("textarea", { id: "jd-text", class: "input jd", rows: 12, placeholder: t.tailorPlaceholder, spellcheck: "false" });
    box.value = tailorState.text;
    box.addEventListener("input", function () { tailorState.text = box.value; });
    return el("div", { class: "form" }, [
      el("section", { class: "t-hero" }, [el("h1", { text: t.tailorHeading }), el("p", { text: t.tailorIntro })]),
      el("section", { class: "t-card box-person" }, [
        el("div", { class: "box-head" }, [el("span", { class: "step", "aria-hidden": "true", text: "1" }), el("label", { for: "person-text", class: "pane-title", text: t.personTitle })]),
        el("p", { class: "hint", text: t.personHint }), person, pick
      ]),
      el("section", { class: "t-card box-job" }, [
        el("div", { class: "box-head" }, [el("span", { class: "step", "aria-hidden": "true", text: "2" }), el("label", { for: "jd-text", class: "pane-title", text: t.jobTitleBox })]),
        el("p", { class: "hint", text: t.tailorPlaceholder }), box
      ]),
      el("button", { type: "button", class: "btn hot big", "aria-label": t.tailorGo, onclick: makeTailored }, [el("span", { class: "ico", "aria-hidden": "true", text: "◎" }), t.tailorGo])
    ]);
  }

  function tailorResult() {
    var p = tailorState.plan, r = findResume(tailorState.id);
    if (!r) { tailorState = null; return homeScreen(); }
    var built = T.build(p);
    var scoreCard = el("section", { class: "match-card" }, [
      el("p", { class: "kicker", text: t.tailorFor.replace("{x}", r.job.title) }),
      el("div", { class: "match-nums" }, [
        el("div", { class: "mn before" }, [el("span", { text: t.matchBefore }), el("strong", { text: p.before + "%" })]),
        el("span", { class: "mn-arrow", "aria-hidden": "true", text: "→" }),
        el("div", { class: "mn now" }, [el("span", { text: t.matchAfter }), el("strong", { id: "match-now", text: built.score + "%" })])
      ]),
      el("div", { class: "meter", role: "progressbar", "aria-label": t.jobMatch, "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(built.score) },
        [el("span", { id: "match-bar", style: "width:" + built.score + "%" })]),
      el("p", { class: "strength-tip", text: t.matchExplain }),
      el("div", { class: "match-actions" }, [
        button(t.savePdf, function () { savePdfFor(r); }, "btn hot", "⤓"),
        button(t.openEditor, function () { tailorState = null; current = r; tab = "content"; show(); }, "btn light")
      ])
    ]);

    var opts = p.options.map(function (o) {
      var id = "opt-" + o.id;
      var label = o.kind === "headline" ? t.optHeadline.replace("{x}", o.text)
        : o.kind === "sibling" ? t.optSibling.replace("{x}", o.keyword) : t.optSkill.replace("{x}", o.keyword);
      var cb = el("input", { type: "checkbox", id: id, checked: o.on ? true : null, onchange: function (e) { o.on = e.target.checked; rebuildTailored(); } });
      return el("div", { class: "opt" }, [cb, el("label", { for: id }, [
        el("span", { text: label }), o.importance === "required" ? el("span", { class: "req-tag", text: t.required }) : null,
        o.kind === "sibling" ? highlight(o.text, o.spans) : null
      ])]);
    });

    var changes = p.changes.map(function (c) {
      if (c.kind === "order") return el("li", { text: c.path === "projects" ? t.chProjects : t.chOrder.replace("{x}", c.keyword) });
      if (c.kind === "skills") return el("li", { text: t.chSkills });
      if (c.kind === "summary") return el("li", {}, [t.chSummary, highlight(c.text, [])]);
      return el("li", {}, [(c.kind === "wording" ? t.chWording : t.chEvidence).replace("{x}", c.keyword), highlight(c.text, c.spans)]);
    });

    return el("div", { class: "form" }, [
      scoreCard,
      opts.length ? el("section", { class: "t-card" }, [el("h2", { class: "pane-title", text: t.optTitle }), el("p", { class: "hint", text: t.optNote })].concat(opts)) : null,
      el("section", { class: "t-card" }, [el("h2", { class: "pane-title", text: t.changesTitle }),
        changes.length ? el("ul", { class: "changes" }, changes) : el("p", { class: "hint", text: t.chNone })]),
      p.asks.length ? el("section", { class: "t-card" }, [el("h2", { class: "pane-title", text: t.asksTitle }), el("p", { class: "hint", text: t.asksNote }),
        el("div", { class: "kw-chips" }, p.asks.map(function (x) { return el("span", { class: "kw kw-missing" + (x.importance === "required" ? " req" : ""), text: x.label }); }))]) : null,
      keywordBox(built.results),
      (tailorState.leftover || []).length ? el("section", { class: "t-card" }, [el("h2", { class: "pane-title", text: t.leftoverTitle }), el("p", { class: "hint", text: t.leftoverNote }),
        el("ul", { class: "changes" }, tailorState.leftover.map(function (x) { return el("li", { text: x }); }))]) : null,
      el("div", { class: "center-row" }, [button(t.tryAnother, function () {
        var keep = { person: tailorState.person, savedId: tailorState.savedId, savedText: tailorState.savedText };
        tailorState = { step: "input", text: "", from: null, person: keep.person, savedId: keep.savedId, savedText: keep.savedText };
        show();
      }, "btn ghost")])
    ]);
  }

  // ------------------------------------------------------------ preview and PDF

  function docHtml() { return R.render(current.doc, current.template, current.accent || ""); }

  var previewFrame = null;
  function updatePreview() {
    var paper = document.getElementById("paper");
    if (!paper || !current) return;
    cancelAnimationFrame(previewFrame);
    previewFrame = requestAnimationFrame(function () {
      paper.innerHTML = docHtml();
      fitPaper();
    });
  }

  function fitPaper() {
    var wrap = document.getElementById("paper-wrap"), paper = document.getElementById("paper");
    if (!wrap || !paper) return;
    var full = 794; // 210mm at 96 dpi
    var scale = Math.min(1, (wrap.clientWidth || full) / full);
    paper.style.transform = "scale(" + scale + ")";
    wrap.style.height = Math.ceil(paper.offsetHeight * scale) + "px";
  }
  window.addEventListener("resize", function () { fitPaper(); fitThumbs(); });

  function fileBase() {
    var name = (current.doc.basics.name || current.title || "resume").trim();
    return (name.replace(/[\\/:*?"<>|\u0000-\u001f]+/g, " ").replace(/\s+/g, " ").trim() || "resume") + " - Resume";
  }

  function savePdf() {
    if (!String(current.doc.basics.name || "").trim()) {
      toast(t.nameMissing);
      tab = "content"; show();
      var box = document.querySelector(".pane-form .input[autocomplete='name']");
      if (box) box.focus();
      return;
    }
    save();
    var printRoot = document.getElementById("print-root");
    printRoot.innerHTML = docHtml();
    var title = fileBase();
    document.fonts.ready.then(function () {
      if (platform === "android") {
        toAndroid({ type: "print", title: title });
      } else if (platform === "desktop") {
        window.seamlineDesktop.savePdf(title + ".pdf").then(function (ok) { if (ok) toast(t.pdfSaved); });
      } else {
        var old = document.title;
        document.title = title;
        window.print();
        document.title = old;
      }
    });
  }

  function backupResume() {
    save();
    var payload = JSON.stringify({ seamline_backup: 1, saved: new Date().toISOString(), resumes: [current] }, null, 2);
    var name = fileBase().replace(/ - Resume$/, "") + " - Seamline backup.json";
    if (platform === "android") {
      toAndroid({ type: "save", name: name, mime: "application/json", data: base64Utf8(payload) });
    } else if (platform === "desktop") {
      window.seamlineDesktop.saveFile(name, payload).then(function (ok) { if (ok) toast(t.backupSaved); });
    } else {
      var a = el("a", { href: URL.createObjectURL(new Blob([payload], { type: "application/json" })), download: name });
      document.body.appendChild(a); a.click(); a.remove();
      toast(t.backupSaved);
    }
  }

  function restoreBackup(file) {
    if (!file) return;
    var reader = new FileReader();
    reader.onload = function () {
      var data = null;
      try { data = JSON.parse(reader.result); } catch (e) { data = null; }
      var list = data && data.seamline_backup && Array.isArray(data.resumes) ? data.resumes : null;
      if (!list || !list.length) { toast(t.backupFailed); return; }
      list.forEach(function (r) {
        if (!r || typeof r.doc !== "object") return;
        addResume(r.doc, String(r.title || ""), R.TEMPLATE_NAMES.indexOf(r.template) >= 0 ? r.template : "bold", r.accent);
      });
      toast(t.restored);
      show();
    };
    reader.readAsText(file);
  }

  function when(ms) {
    try {
      return new Date(ms).toLocaleDateString(state.uiLang === "bn" ? "bn-BD" : undefined, { day: "numeric", month: "short", year: "numeric" });
    } catch (e) { return new Date(ms).toDateString(); }
  }

  // Android's back button: leave the editor first.
  window.seamlineBack = function () {
    if (tailorState) { closeTailor(); return true; }
    if (current) { closeResume(); return true; }
    return false;
  };

  window.addEventListener("pagehide", save);
  document.addEventListener("visibilitychange", function () { if (document.hidden) save(); });

  show();
})();
