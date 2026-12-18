/* Seamline offline builder: write a resume, pick a template, save a PDF.
   Everything stays on the device (localStorage). Runs inside the Android app, the
   Windows app, or any browser. */
(function () {
  "use strict";

  var STORE = "seamline.offline.v1";
  var R = window.SeamlineRender;
  var TEXT = window.SeamlineText;
  var SAMPLES = window.SeamlineSamples;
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

  function addResume(doc, title, template) {
    var r = { id: uid(), title: title || "", template: template || "modern", updated: Date.now(), doc: normalise(doc) };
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
    var s = document.getElementById("save-state");
    if (s) s.textContent = t.saved;
  }

  // ------------------------------------------------------------ screens

  var app = document.getElementById("app");

  function show() {
    document.documentElement.lang = state.uiLang;
    document.title = current ? (current.title || current.doc.basics.name || t.untitled) + " · Seamline" : "Seamline";
    app.innerHTML = "";
    app.appendChild(current ? editorScreen() : homeScreen());
    window.scrollTo(0, 0);
    updatePreview();
  }

  function homeScreen() {
    var list = el("div", { class: "cards" });
    if (!state.resumes.length) list.appendChild(el("p", { class: "empty", text: t.noResumes }));
    state.resumes.slice().sort(function (a, b) { return b.updated - a.updated; }).forEach(function (r) {
      var name = r.title || r.doc.basics.name || t.untitled;
      list.appendChild(el("div", { class: "card resume-card" }, [
        el("button", { type: "button", class: "card-main", onclick: function () { openResume(r); } }, [
          el("span", { class: "card-title", text: name }),
          el("span", { class: "card-sub", text: tplName(r.template) + " · " + t.edited + " " + when(r.updated) })
        ]),
        el("div", { class: "card-actions" }, [
          button(t.copy, function () {
            var c = addResume(clone(r.doc), (r.title || r.doc.basics.name || t.untitled) + " (2)", r.template);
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
      el("main", { class: "home-main" }, [
        el("section", { class: "hero" }, [
          el("h1", { text: t.myResumes }),
          el("p", { class: "lead", text: t.tagline }),
          el("div", { class: "hero-actions" }, [
            button(t.newResume, function () { openResume(addResume(blankDoc(), "", "modern")); }, "btn primary", "+"),
            button(t.trySample, function () { openResume(addResume(clone(SAMPLES.industry), "", "modern")); }, "btn"),
            button(t.trySampleBd, function () { openResume(addResume(clone(SAMPLES.bd), "", "bd")); }, "btn"),
            el("label", { for: "restore-file", class: "btn ghost", tabindex: "0", role: "button" }, [t.restore]),
            restoreInput
          ])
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
        el("div", { class: "brand" }, [el("span", { class: "logo", "aria-hidden": "true" }), el("span", { text: "Seamline" })]),
        el("div", { class: "bar-actions" }, [langBtn])
      ]);
    }
    return el("header", { class: "bar" }, [
      button(t.back, closeResume, "btn ghost icon-only", "←"),
      el("div", { class: "bar-title" }, [
        el("span", { class: "bar-name", text: resume.title || resume.doc.basics.name || t.untitled }),
        el("span", { class: "bar-sub", id: "save-state", text: t.saved })
      ]),
      el("div", { class: "bar-actions" }, [
        button(t.backup, backupResume, "btn ghost small hide-narrow"),
        button(t.savePdf, savePdf, "btn primary small", "⤓")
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
        el("div", { class: "preview-actions" }, [button(t.savePdf, savePdf, "btn primary", "⤓"), button(t.backup, backupResume, "btn ghost")])
      ])
    ]);
    return el("div", { class: "editor-screen" }, [topBar(current), tabs, body]);
  }

  function group(title, open, kids, hint) {
    return el("details", { class: "group", open: open ? true : null }, [
      el("summary", { text: title }),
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
    return el("div", { class: "form" }, [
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
    return { modern: t.tplModern, classic: t.tplClassic, minimal: t.tplMinimal, bd: t.tplBd }[key] || t.tplModern;
  }

  function designPane() {
    var d = current.doc;
    var tpls = el("div", { class: "tpl-grid", role: "radiogroup", "aria-label": t.template }, R.TEMPLATE_NAMES.map(function (key) {
      var on = current.template === key;
      return el("button", { type: "button", role: "radio", "aria-checked": on ? "true" : "false", class: "tpl" + (on ? " on" : ""),
        onclick: function () {
          current.template = key;
          if (key === "bd" && !current.doc.lang) current.doc.lang = "bn";
          changed(); show();
        } }, [
        el("span", { class: "tpl-swatch tpl-" + key, "aria-hidden": "true" }, [el("i"), el("i"), el("i")]),
        el("span", { class: "tpl-name", text: tplName(key) }),
        el("span", { class: "tpl-desc", text: t["tpl" + key.charAt(0).toUpperCase() + key.slice(1) + "Desc"] })
      ]);
    }));
    var langs = el("div", { class: "seg", role: "radiogroup", "aria-label": t.docLang }, [["en", t.docLangEn], ["bn", t.docLangBn]].map(function (x) {
      var on = (d.lang || "en") === x[0];
      return el("button", { type: "button", role: "radio", "aria-checked": on ? "true" : "false", class: "seg-btn" + (on ? " on" : ""),
        onclick: function () { d.lang = x[0]; changed(); show(); } }, [x[1]]);
    }));
    return el("div", { class: "form" }, [
      el("h2", { class: "pane-title", text: t.template }), tpls,
      el("h2", { class: "pane-title", text: t.docLang }), langs
    ]);
  }

  // ------------------------------------------------------------ preview and PDF

  function docHtml() { return R.render(current.doc, current.template); }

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
  window.addEventListener("resize", fitPaper);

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
        addResume(r.doc, String(r.title || ""), R.TEMPLATE_NAMES.indexOf(r.template) >= 0 ? r.template : "modern");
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
    if (current) { closeResume(); return true; }
    return false;
  };

  window.addEventListener("pagehide", save);
  document.addEventListener("visibilitychange", function () { if (document.hidden) save(); });

  show();
})();
