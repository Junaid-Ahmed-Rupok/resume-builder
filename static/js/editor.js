/* Seamline editor (Alpine.js component).
 *
 * The document is one JSON object (schema_version 1). Anonymous work lives
 * only in this browser (localStorage); signed-in documents are also saved to
 * the account. Every change: snapshot for undo, save, and ask the server for
 * a new preview (the htmx form debounces by 300 ms).
 */
(function () {
  "use strict";

  var SCHEMA_VERSION = 1;
  var UNDO_LIMIT = 60;
  var SNAPSHOT_GAP_MS = 900;   // typing within this gap is one undo step
  var SAVE_DELAY_MS = 600;     // local save
  var ACCOUNT_SAVE_DELAY_MS = 1500;

  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  /* Mirror of apps/documents/schema.py upgrade(): keep the two in step. */
  function upgradeDoc(doc) {
    if (!doc || typeof doc !== "object") return null;
    var v = typeof doc.schema_version === "number" ? doc.schema_version : 0;
    if (v > SCHEMA_VERSION) return { tooNew: true };
    if (v < 1) {
      if (doc.work && !doc.experience) { doc.experience = doc.work; delete doc.work; }
      if (typeof doc.skills === "string") {
        doc.skills = [{ group: "Skills", items: doc.skills.split(",").map(function (s) { return s.trim(); }).filter(Boolean) }];
      }
      doc.doc_type = doc.doc_type || "industry";
      doc.schema_version = 1;
    }
    return doc;
  }

  function emptyFor(field) {
    switch (field.type) {
      case "lines": case "csv": case "authors": case "pairs": case "links": return [];
      case "select": return field.options[0][0];
      default: return "";
    }
  }

  function hasContent(v) {
    if (v == null) return false;
    if (Array.isArray(v)) return v.some(hasContent);
    if (typeof v === "object") return Object.keys(v).some(function (k) { return k !== "me" && hasContent(v[k]); });
    return String(v).trim() !== "";
  }

  var NORMALISE = { "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
                   "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u00a0": " " };
  /* Mirror of apps/tailoring/text.py normalise(). */
  function normalise(t) {
    t = (t || "").normalize("NFKC");
    return t.replace(/[\u2010-\u2014\u2018\u2019\u201c\u201d\u00a0]/g, function (c) { return NORMALISE[c] || c; });
  }
  function pathParts(path) {
    var out = [], re = /([^.\[\]]+)|\[(\d+)\]/g, m;
    while ((m = re.exec(path))) out.push(m[2] !== undefined ? +m[2] : m[1]);
    return out;
  }
  function getPath(obj, path) {
    var parts = pathParts(path);
    for (var i = 0; i < parts.length; i++) { if (obj == null) return undefined; obj = obj[parts[i]]; }
    return obj;
  }
  function setPath(obj, path, value) {
    var parts = pathParts(path);
    for (var i = 0; i < parts.length - 1; i++) obj = obj[parts[i]];
    obj[parts[parts.length - 1]] = value;
  }

  document.addEventListener("alpine:init", function () {
    window.Alpine.data("editor", function () {
      var cfg = JSON.parse(document.getElementById("editor-config").textContent);
      return {
        schema: cfg.schema,
        docType: cfg.schema.doc_type,
        doc: null,
        template: cfg.template,
        pageSize: cfg.pageSize,
        documentId: cfg.documentId,
        title: cfg.title,
        storageKey: cfg.storageKey,
        showFooter: cfg.showFooter,
        isSample: false,
        tooNew: false,
        step: 0,
        tab: "edit",
        side: "check",               // the right-hand panel: check | tailor
        allChecks: false,            // the check shows three things at a time until asked for more
        glance: false,               // "first glance": fade everything recruiters don't look at first
        touched: {},                 // boxes the person has left; only those show a problem
        preview: "idle",             // idle | busy | failed
        incoming: { text: "", busy: false, error: "", leftover: [] },
        rev: 0,
        saveState: "idle",          // idle | saving | saved | error
        saveMessage: "",
        undoStack: [],
        redoStack: [],
        lastSnapshotAt: 0,
        toast: null,
        drag: null,
        downloadOpen: false,
        isVersion: !!cfg.isVersion,
        canVersion: !!cfg.canVersion,
        signedIn: !!cfg.signedIn,
        tailor: { jd: cfg.jobDescription || "", jobId: cfg.jobId || null, busy: false, error: "", result: null,
                  prevScore: null, status: {}, edits: {}, accepted: [], pending: false, baseline: null,
                  versionTitle: "", versionBusy: false, versionError: "" },
        maxJd: cfg.maxJd || 20000,
        canImport: !!cfg.canImport,
        canProgram: !!cfg.canProgram,
        urls: cfg.urls || {},
        program: { text: "", busy: false, error: "", result: null },
        imports: { bibtex: "", orcid: "", busy: false, error: "", message: "", warnings: [] },
        claimState: "idle",          // idle | busy | done | error
        _saveTimer: null,
        _accountTimer: null,
        _toastTimer: null,
        _reTimer: null,
        _previewTimer: null,

        init: function () {
          var doc = null;
          if (cfg.initial) {
            doc = cfg.initial;
          } else {
            try {
              var raw = localStorage.getItem(this.storageKey);
              if (raw) {
                var parsed = upgradeDoc(JSON.parse(raw));
                if (parsed && parsed.tooNew) { this.tooNew = true; } else { doc = parsed; }
              }
              var t = localStorage.getItem(this.storageKey + ".template");
              if (t && this.schema.templates.some(function (x) { return x[0] === t; })) this.template = t;
              var p = localStorage.getItem(this.storageKey + ".page");
              if (p === "A4" || p === "Letter") this.pageSize = p;
            } catch (e) { /* storage blocked: work in memory */ }
          }
          // Opened from an example page: start from that example. A draft already here is one Undo away.
          var replaced = null;
          if (cfg.example && !cfg.initial && !this.tooNew) {
            if (doc) replaced = JSON.stringify({ doc: doc, template: this.template });
            doc = clone(cfg.example);
            if (cfg.exampleTemplate) this.template = cfg.exampleTemplate;
          }
          if (!doc) { doc = clone(cfg.sample); this.isSample = !this.tooNew; }
          this._autoClaim = !!cfg.claim && !this.isSample && !this.tooNew;
          this.doc = this.normalise(doc);
          if (!this.isSample && !this.tooNew) this.saveState = "saved";
          var self = this;
          if (replaced) {
            this.undoStack.push(replaced);
            this.say("Started from the example. Your own draft is one Undo away.", true, 15000);
          }
          // Say when the preview is behind, and catch up by itself.
          var onPreview = function (name, state) {
            document.body.addEventListener(name, function (e) {
              if (e.target.id !== "preview-form") return;
              self.preview = state;
              clearTimeout(self._previewTimer);
              if (state === "failed") self._previewTimer = setTimeout(function () { self.refreshPreview(); }, 6000);
            });
          };
          onPreview("htmx:beforeRequest", "busy");
          onPreview("htmx:afterOnLoad", "idle");
          onPreview("htmx:sendError", "failed");
          onPreview("htmx:timeout", "failed");
          window.addEventListener("online", function () { self.refreshPreview(); });
          // htmx starts listening on DOMContentLoaded; ask for the first preview after that.
          var first = function () { setTimeout(function () { self.refreshPreview(); }, 0); };
          if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", first); else first();
          if (cfg.jobDescription) this.side = "tailor";
          if (/[?&]import=1/.test(location.search) && this.docType !== "academic") this.$nextTick(function () { self.openImport(); });
          // Just signed up or signed in: move this browser's work into the account.
          if (this._autoClaim) this.claim();
          // Came from the landing page's "Try it on my resume": bring the job post along and check it.
          if (this.docType !== "academic" && !this.tailor.jd) {
            try {
              var carried = sessionStorage.getItem("seamline.jd");
              if (carried) {
                sessionStorage.removeItem("seamline.jd");
                this.tailor.jd = carried.slice(0, this.maxJd);
                this.tab = "tailor";
                this.side = "tailor";
                setTimeout(function () { self.analyze(); }, 300);
              }
            } catch (e) { /* storage blocked */ }
          }
          window.addEventListener("keydown", function (e) { self.onKey(e); });
          window.addEventListener("seamline:apply", function (e) { self.applyFromTailor(e.detail); });
          window.addEventListener("beforeunload", function (e) {
            if (self.tailor.pending || self.saveState === "saving") { e.preventDefault(); e.returnValue = ""; }
          });
        },

        /* Make sure every section and field the form shows exists. */
        normalise: function (doc) {
          var self = this;
          doc.schema_version = SCHEMA_VERSION;
          doc.doc_type = this.docType;
          doc.lang = doc.lang || "en";
          doc.basics = doc.basics || {};
          if (this.docType === "academic") doc.cite_style = doc.cite_style === "ieee" ? "ieee" : "apa";
          this.schema.sections.forEach(function (s) {
            if (s.kind === "object") {
              s.fields.forEach(function (f) { if (doc.basics[f.key] == null) doc.basics[f.key] = emptyFor(f); });
            } else if (s.kind === "text") {
              if (doc.basics[s.field.key] == null) doc.basics[s.field.key] = "";
            } else if (s.kind === "list") {
              if (!Array.isArray(doc[s.key])) doc[s.key] = [];
              doc[s.key].forEach(function (item) { self.fillItem(s, item); });
            } else if (!Array.isArray(doc[s.key])) {
              doc[s.key] = [];
            }
          });
          return doc;
        },
        fillItem: function (s, item) {
          s.fields.forEach(function (f) { if (item[f.key] == null) item[f.key] = emptyFor(f); });
          return item;
        },

        /* ---------- sections and progress ---------- */
        get sections() {
          var t = this.template;
          return this.schema.sections.filter(function (s) { return !s.templates || s.templates.indexOf(t) >= 0; });
        },
        get check() {
          return this.doc && this.docType !== "academic" ? window.seamlineReview(this.doc, this.isSample ? null : cfg.sample) : { score: 0, items: [], good: [] };
        },
        get shownChecks() { return this.allChecks ? this.check.items : this.check.items.slice(0, 3); },
        /* What would embarrass someone in a sent resume. Shown at the download button; it never blocks. */
        get beforeSending() {
          if (this.docType === "academic") return [];
          if (this.isSample) return [{ text: "This is still our sample", why: "Ayesha's name and jobs will be on the PDF." }];
          return this.check.items.filter(function (i) { return i.cost >= 12 || i.fixes; }).slice(0, 3);
        },
        /* The problem to show under a box, once the person has left it. */
        problem: function (id, key, value, item) {
          return this.touched[id] ? window.seamlineFieldProblem(key, value, item) : null;
        },
        useFix: function (obj, key, value) { this.before(); obj[key] = value; this.changed(); },
        fixSpelling: function (item) {
          var self = this, paths = {};
          this.before();
          item.fixes.forEach(function (f) { paths[f.path] = paths[f.path] || []; paths[f.path].push(f); });
          Object.keys(paths).forEach(function (path) {
            var now = getPath(self.doc, path);
            if (typeof now !== "string") return;
            setPath(self.doc, path, paths[path].length === 1 && paths[path][0].bad === now ? paths[path][0].good : window.seamlineSpelling.correct(now));
          });
          this.rev++;
          this.changed();
          this.say("Fixed " + item.fixes.length + (item.fixes.length === 1 ? " slip" : " slips"), true);
        },
        /* From a finding to the exact line it's about. */
        showMe: function (item) {
          var self = this, m = /^(\w+)(?:\[(\d+)\])?(?:\.(\w+))?(?:\[(\d+)\])?$/.exec(item.path || "");
          this.goToSection(item.section);
          this.downloadOpen = false;
          if (!m) return;
          var parts = [m[1], m[2], m[3]].concat(m[3] === "items" ? [] : [m[4]]).filter(function (x) { return x !== undefined; });
          setTimeout(function () {
            var el = document.getElementById(self.fid.apply(self, parts));
            if (!el) return;
            el.focus({ preventScroll: true });
            el.scrollIntoView({ block: "center" });
            el.classList.add("found");
            setTimeout(function () { el.classList.remove("found"); }, 2200);
          }, 60);
        },
        /* One line on when to use the chosen template, so nobody has to compare all of them. */
        get templateAdvice() {
          return { modern: "Modern suits most jobs. Not sure? Stay with this one.", classic: "Classic suits banks, law firms and government offices.",
            minimal: "Minimal suits senior roles with a lot to say.", bd: "Bangladesh format has personal details and a declaration, for local employers.",
            bold: "Bold suits marketing, sales and start-ups.", sidebar: "Sidebar suits a resume a person opens first. For online application forms, pick a one-column template." }[this.template] || "";
        },
        /* A template that needs Premium to download, chosen by someone on Free. */
        get lockedTemplate() { return (cfg.locked || []).indexOf(this.template) >= 0; },
        get current() { return this.sections[Math.min(this.step, this.sections.length - 1)]; },
        visibleFields: function (fields) {
          var t = this.template;
          return fields.filter(function (f) { return !f.templates || f.templates.indexOf(t) >= 0; });
        },
        filled: function (s) {
          if (!this.doc) return false;
          if (s.kind === "object") return hasContent(this.doc.basics.name) && hasContent(this.doc.basics.email);
          if (s.kind === "text") return hasContent(this.doc.basics[s.field.key]);
          return hasContent(this.doc[s.key]);
        },
        /* Progress counts what a resume needs. Optional sections never hold it below 100%. */
        optional: function (s) { return this.docType === "academic" ? ["basics", "education"].indexOf(s.key) < 0 : ["languages", "projects", "personal", "interests"].indexOf(s.key) >= 0; },
        get progress() {
          var self = this;
          var list = this.sections.filter(function (s) { return !self.optional(s); });
          var done = list.filter(function (s) { return self.filled(s) || (s.key === "experience" && hasContent(self.doc && self.doc.projects)); }).length;
          return { done: done, total: list.length, pct: Math.round((done / Math.max(1, list.length)) * 100) };
        },
        go: function (i) {
          this.step = Math.max(0, Math.min(i, this.sections.length - 1));
          this.tab = "edit";
          var self = this;
          this.$nextTick(function () {
            var h = document.getElementById("section-heading");
            if (h) h.focus({ preventScroll: false });
          });
        },

        /* ---------- ids and values ---------- */
        fid: function () { return "f-" + Array.prototype.join.call(arguments, "-").replace(/[^a-zA-Z0-9-]/g, "_"); },
        csvText: function (arr) { return (arr || []).join(", "); },
        setCsv: function (obj, key, text) {
          obj[key] = text.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
          this.changed();
        },
        linesText: function (arr) { return (arr || []).join("\n"); },
        setLines: function (obj, key, text) {
          obj[key] = text.split("\n").map(function (s) { return s.replace(/\s+$/, ""); }).filter(function (s, i, a) { return s.trim() || i < a.length - 1; });
          this.changed();
        },

        /* ---------- changes, undo, saving ---------- */
        snapshot: function (force) {
          var now = Date.now();
          if (!force && now - this.lastSnapshotAt < SNAPSHOT_GAP_MS) { this.lastSnapshotAt = now; return; }
          this.lastSnapshotAt = now;
          this.undoStack.push(JSON.stringify({ doc: this.doc, template: this.template }));
          if (this.undoStack.length > UNDO_LIMIT) this.undoStack.shift();
          this.redoStack = [];
        },
        /* Call BEFORE a structural change (add, remove, move) with force=true;
           text inputs call changed() after the change. */
        before: function () { this.snapshot(true); },
        changed: function () {
          this.snapshot(false);
          if (this.isSample) this.isSample = false;
          this.scheduleSave();
          this.refreshPreview();
        },
        undo: function () {
          if (!this.undoStack.length) return;
          this.redoStack.push(JSON.stringify({ doc: this.doc, template: this.template }));
          this.restore(this.undoStack.pop());
          this.say("Undone");
        },
        redo: function () {
          if (!this.redoStack.length) return;
          this.undoStack.push(JSON.stringify({ doc: this.doc, template: this.template }));
          this.restore(this.redoStack.pop());
          this.say("Redone");
        },
        restore: function (json) {
          var state = JSON.parse(json);
          this.doc = this.normalise(state.doc);
          this.template = state.template;
          this.rev++;               // re-create inputs so they show restored text
          this.lastSnapshotAt = 0;
          this.scheduleSave();
          this.refreshPreview();
        },
        onKey: function (e) {
          var mod = e.ctrlKey || e.metaKey;
          if (!mod || e.altKey) return;
          var tag = (e.target && e.target.tagName) || "";
          var typing = tag === "INPUT" || tag === "TEXTAREA" || (e.target && e.target.isContentEditable);
          if (typing) return;   // let the browser undo inside a field
          var k = e.key.toLowerCase();
          if (k === "z" && !e.shiftKey) { e.preventDefault(); this.undo(); }
          else if ((k === "z" && e.shiftKey) || k === "y") { e.preventDefault(); this.redo(); }
        },
        scheduleSave: function () {
          var self = this;
          this.saveState = "saving";
          clearTimeout(this._saveTimer);
          this._saveTimer = setTimeout(function () { self.saveLocal(); }, SAVE_DELAY_MS);
          if (this.documentId) {
            clearTimeout(this._accountTimer);
            this._accountTimer = setTimeout(function () { self.saveAccount(); }, ACCOUNT_SAVE_DELAY_MS);
          }
        },
        saveLocal: function () {
          if (this.documentId) return;   // account documents save to the server
          try {
            localStorage.setItem(this.storageKey, JSON.stringify(this.doc));
            localStorage.setItem(this.storageKey + ".template", this.template);
            localStorage.setItem(this.storageKey + ".page", this.pageSize);
            this.saveState = "saved";
            this.saveMessage = "";
          } catch (e) {
            this.saveState = "error";
            this.saveMessage = "This browser won't let us save. Download a PDF before you close the page.";
          }
        },
        saveAccount: function () {
          if (this.tailor.pending) { this.saveState = "pending"; return; }
          var self = this, form = document.getElementById("preview-form");
          var body = new FormData();
          body.append("csrfmiddlewaretoken", form.querySelector("[name=csrfmiddlewaretoken]").value);
          body.append("doc", JSON.stringify(this.doc));
          body.append("template", this.template);
          body.append("page_size", this.pageSize);
          fetch(form.dataset.saveUrl, { method: "POST", body: body, credentials: "same-origin" })
            .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
            .then(function (res) {
              if (res.ok && res.j.ok) { self.saveState = "saved"; self.saveMessage = ""; }
              else { self.saveState = "error"; self.saveMessage = (res.j && res.j.error) || "Couldn't save. We'll try again."; self.retrySave(); }
            })
            .catch(function () { self.saveState = "error"; self.saveMessage = "You're offline. We'll save when you're back."; self.retrySave(); });
        },
        retrySave: function () {
          var self = this;
          clearTimeout(this._accountTimer);
          this._accountTimer = setTimeout(function () { self.saveAccount(); }, 8000);
        },
        get saveLabel() {
          if (this.saveState === "saving") return "Saving…";
          if (this.saveState === "error") return "Not saved";
          if (this.saveState === "pending") return "Tailored changes not saved yet";
          if (this.saveState === "saved") return this.documentId ? "Saved to your account" : "Saved in this browser";
          return this.isSample ? "Sample, not saved yet" : "";
        },

        /* ---------- preview ---------- */
        refreshPreview: function () {
          var form = document.getElementById("preview-form");
          if (!form || !this.doc) return;
          form.elements.doc.value = JSON.stringify(this.doc);
          form.elements.template.value = this.template;
          form.elements.page_size.value = this.pageSize;
          document.body.dispatchEvent(new CustomEvent("docchange"));
        },
        setTemplate: function (key) {
          if (key === this.template) return;
          this.before();
          this.template = key;
          if (this.step >= this.sections.length) this.step = this.sections.length - 1;
          this.scheduleSave();
          this.refreshPreview();
          this.say("Template changed. Your text stays the same.", true);
        },
        setAccent: function (colour) {
          this.before();
          this.doc.accent = colour;
          this.changed();
        },
        setPageSize: function (size) {
          this.pageSize = size;
          this.scheduleSave();
          this.refreshPreview();
        },

        /* ---------- list entries ---------- */
        addItem: function (s) {
          this.before();
          this.doc[s.key].push(this.fillItem(s, {}));
          this.rev++;
          this.changed();
          var self = this, i = this.doc[s.key].length - 1;
          this.$nextTick(function () {
            var el = document.getElementById(self.fid(s.key, i, s.fields[0].key));
            if (el) el.focus();
          });
        },
        removeItem: function (s, i) {
          this.before();
          var removed = this.doc[s.key].splice(i, 1)[0];
          this.rev++;
          this.changed();
          var label = s.item || "entry";
          var name = removed && (removed.role || removed.name || removed.degree || removed.title || removed.group || removed.course);
          this.say("Removed " + (name ? "“" + name + "”" : "the " + label), true);
        },
        moveItem: function (list, from, to) {
          if (to < 0 || to >= list.length || from === to) return;
          this.before();
          list.splice(to, 0, list.splice(from, 1)[0]);
          this.rev++;
          this.changed();
        },
        addLine: function (obj, key, text) {
          this.before();
          obj[key].push(text || "");
          this.rev++;
          this.changed();
        },
        removeLine: function (obj, key, j) {
          this.before();
          obj[key].splice(j, 1);
          this.rev++;
          this.changed();
          this.say("Removed a line", true);
        },
        addExample: function (s, text) {
          var list = this.doc[s.key];
          if (!list.length) { this.before(); list.push(this.fillItem(s, {})); }
          var target = list[list.length - 1];
          var key = s.fields.filter(function (f) { return f.type === "lines"; })[0].key;
          this.addLine(target, key, text);
          this.say("Example added to the last " + (s.item || "entry") + ". Change it to match what you did.", true);
        },
        addPair: function (key) { this.before(); this.doc[key].push(["", ""]); this.rev++; this.changed(); },
        addLink: function () { this.before(); this.doc.basics.links.push({ label: "", url: "" }); this.rev++; this.changed(); },

        /* Drag and drop (mouse). Keyboard users have the up and down buttons. */
        dragStart: function (e, list, i) {
          this.drag = { list: list, from: i };
          e.dataTransfer.effectAllowed = "move";
          try { e.dataTransfer.setData("text/plain", String(i)); } catch (err) { /* old browsers */ }
        },
        dragOver: function (e, list) { if (this.drag && this.drag.list === list) e.preventDefault(); },
        dropOn: function (e, list, i) {
          if (!this.drag || this.drag.list !== list) return;
          e.preventDefault();
          this.moveItem(list, this.drag.from, i);
          this.drag = null;
        },

        /* ---------- whole document ---------- */
        startBlank: function () {
          this.before();
          this.doc = this.normalise(clone(cfg.blank));
          this.isSample = false;
          this.step = 0;
          this.rev++;
          this.changed();
          this.say("Started a blank document", true);
        },
        useSample: function () {
          this.before();
          this.doc = this.normalise(clone(cfg.sample));
          this.rev++;
          this.changed();
          this.say("Sample restored", true);
        },

        openImport: function () { var d = document.getElementById("import-dialog"); if (d && !d.open) d.showModal(); },
        closeImport: function () { document.getElementById("import-dialog").close(); },
        importResume: function (file) {
          var self = this, inc = this.incoming, body = new FormData();
          if (inc.busy) return;
          if (file) {
            if (file.size > 4000000) { inc.error = "That file is over 4 MB. Copy the text out of it and paste it instead."; return; }
            body.append("file", file);
          } else if (inc.text.trim()) { body.append("text", inc.text); } else return;
          inc.busy = true; inc.error = "";
          this.post(this.urls.importResume, body).then(function (res) {
            inc.busy = false;
            if (!res.ok) { inc.error = res.j.error || "We couldn't read that. Try pasting the text."; return; }
            self.before();
            self.doc = self.normalise(res.j.doc);
            self.isSample = false;
            self.step = 0; self.tab = "edit"; self.side = "check";
            inc.text = ""; inc.leftover = res.j.leftover || [];
            self.rev++;
            self.changed();
            self.closeImport();
            self.say("Your resume is in. Check each section.", true);
          }).catch(function () { inc.busy = false; inc.error = "You seem to be offline. Try again when you're connected."; });
        },

        /* Accepted tailoring suggestions arrive here (Step 6). */
        applyFromTailor: function (detail) {
          if (!detail || !detail.doc) return;
          this.before();
          this.doc = this.normalise(detail.doc);
          this.rev++;
          this.changed();
        },

        /* ---------- tailoring ---------- */
        analyze: function () {
          var self = this, t = this.tailor;
          if (!t.jd.trim()) { t.error = "Paste a job description first."; return; }
          if (t.jd.length > this.maxJd) { t.error = "That's longer than " + this.maxJd.toLocaleString() + " characters. Paste the duties and requirements only."; return; }
          var form = document.getElementById("preview-form");
          var body = new FormData();
          body.append("csrfmiddlewaretoken", form.querySelector("[name=csrfmiddlewaretoken]").value);
          body.append("jd", t.jd);
          body.append("doc", JSON.stringify(this.doc));
          t.busy = true; t.error = "";
          return fetch(form.dataset.analyzeUrl, { method: "POST", body: body, credentials: "same-origin" })
            .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
            .then(function (res) {
              t.busy = false;
              if (!res.ok) { t.error = res.j.error || "Something went wrong. Try again."; return; }
              if (t.result) t.prevScore = t.result.score;
              t.result = res.j;
              t.status = {};
              if (!t.versionTitle) t.versionTitle = [res.j.company, res.j.title].filter(Boolean).join(", ");
            })
            .catch(function () { t.busy = false; t.error = "You seem to be offline. Try again when you're connected."; });
        },
        post: function (url, fields) {
          var form = document.getElementById("preview-form");
          var body = fields instanceof FormData ? fields : new FormData();
          if (!(fields instanceof FormData)) Object.keys(fields || {}).forEach(function (k) { body.append(k, fields[k]); });
          body.append("csrfmiddlewaretoken", form.querySelector("[name=csrfmiddlewaretoken]").value);
          return fetch(url, { method: "POST", body: body, credentials: "same-origin" })
            .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }, function () { return { ok: false, j: {} }; }); });
        },
        setCiteStyle: function (style) {
          if (style === this.doc.cite_style) return;
          this.before();
          this.doc.cite_style = style;
          this.changed();
        },
        // ---- Program or professor tailoring (academic) ----
        analyzeProgram: function () {
          var self = this, p = this.program;
          if (p.text.trim().length < 80) { p.error = "Paste the program page or the professor's research description (a paragraph or more)."; return; }
          p.busy = true; p.error = "";
          this.post(this.urls.program, { text: p.text, doc: JSON.stringify(this.doc) }).then(function (res) {
            p.busy = false;
            if (!res.ok) { p.error = res.j.error || "Something went wrong. Try again."; return; }
            p.result = res.j;
          }).catch(function () { p.busy = false; p.error = "You seem to be offline. Try again when you're connected."; });
        },
        topicsBy: function (status) {
          var r = this.program.result;
          return r ? r.topics.filter(function (t) { return t.status === status; }) : [];
        },
        pubToTop: function (index) {
          var pubs = this.doc.publications, pub = pubs[index];
          if (!pub) return;
          this.before();
          var kind = pub.kind, first = pubs.findIndex(function (p) { return p.kind === kind; });
          pubs.splice(index, 1);
          pubs.splice(first, 0, pub);
          this.rev++;
          this.changed();
          this.say("Moved to the top of its group.", true);
          if (this.program.result) this.analyzeProgram();
        },
        // ---- Publication import (Premium) ----
        addPublications: function (list, warnings) {
          var self = this, im = this.imports;
          var key = function (p) { return (p.doi || "").toLowerCase() || (p.title || "").toLowerCase().replace(/\W+/g, ""); };
          var seen = {};
          this.doc.publications.forEach(function (p) { seen[key(p)] = true; });
          var fresh = [], skipped = 0;
          list.forEach(function (p) { var k = key(p); if (seen[k]) { skipped++; } else { seen[k] = true; fresh.push(p); } });
          im.warnings = warnings || [];
          if (!fresh.length) { im.message = skipped ? "Those publications are already on your CV." : "Nothing to import."; return; }
          this.before();
          fresh.forEach(function (p) { var s = self.schema.sections.find(function (x) { return x.key === "publications"; }); self.fillItem(s, p); });
          Array.prototype.push.apply(this.doc.publications, fresh);
          this.rev++;
          this.changed();
          im.message = "Added " + fresh.length + " publication" + (fresh.length === 1 ? "" : "s") + (skipped ? " (" + skipped + " already there)" : "") + ". Check them below.";
          im.bibtex = "";
        },
        importBibtex: function (file) {
          var self = this, im = this.imports, data = new FormData();
          if (file) { data.append("file", file); } else if (im.bibtex.trim()) { data.append("bibtex", im.bibtex); }
          else { im.error = "Paste BibTeX or choose a .bib file."; return; }
          im.busy = true; im.error = ""; im.message = "";
          this.post(this.urls.importBibtex, data).then(function (res) {
            im.busy = false;
            if (!res.ok) { im.error = res.j.error || "Something went wrong. Try again."; return; }
            if (!res.j.publications.length) { im.error = (res.j.warnings || [])[0] || "We didn't find any entries."; return; }
            self.addPublications(res.j.publications, res.j.warnings);
          }).catch(function () { im.busy = false; im.error = "You seem to be offline. Try again when you're connected."; });
        },
        importOrcid: function () {
          var self = this, im = this.imports;
          if (!im.orcid.trim()) { im.error = "Type your ORCID iD, like 0000-0002-1825-0097."; return; }
          im.busy = true; im.error = ""; im.message = "";
          this.post(this.urls.importOrcid, { orcid: im.orcid }).then(function (res) {
            im.busy = false;
            if (!res.ok) { im.error = res.j.error || "Something went wrong. Try again."; return; }
            self.addPublications(res.j.publications, res.j.warnings);
          }).catch(function () { im.busy = false; im.error = "You seem to be offline. Try again when you're connected."; });
        },
        // ---- Keep this browser's work in the account ----
        claim: function () {
          var self = this;
          if (!this.signedIn || this.documentId || this.claimState === "busy") return;
          this.claimState = "busy";
          this.post(this.urls.claim, { doc: JSON.stringify(this.doc), template: this.template, page_size: this.pageSize, title: this.title || "" })
            .then(function (res) {
              if (!res.ok) { self.claimState = "error"; self.say(res.j.error || "We couldn't save it to your account. Try again."); if (res.j.url) window.location.href = res.j.url; return; }
              self.claimState = "done";
              try {
                [self.storageKey, self.storageKey + ".template", self.storageKey + ".page"].forEach(function (k) { localStorage.removeItem(k); });
              } catch (e) { /* ignore */ }
              window.location.href = res.j.url;
            }).catch(function () { self.claimState = "error"; self.say("You seem to be offline. Try again when you're connected."); });
        },
        keywordsBy: function (status) {
          var r = this.tailor.result;
          return r ? r.keywords.filter(function (k) { return k.status === status; }) : [];
        },
        get openSuggestions() {
          var t = this.tailor;
          if (!t.result) return [];
          return t.result.suggestions.filter(function (s) { return t.status[s.id] !== "rejected" && t.status[s.id] !== "accepted"; });
        },
        /* "suggested" split into plain and added parts, for highlighting. */
        pieces: function (s) {
          var text = s.suggested || "", out = [], at = 0;
          (s.spans || []).slice().sort(function (a, b) { return a[0] - b[0]; }).forEach(function (sp) {
            if (sp[0] > at) out.push({ t: text.slice(at, sp[0]), add: false });
            out.push({ t: text.slice(sp[0], sp[1]), add: true });
            at = sp[1];
          });
          if (at < text.length) out.push({ t: text.slice(at), add: false });
          return out;
        },
        startTailorChange: function () {
          // On a saved base resume with Premium, tailored edits wait to become a version.
          if (this.documentId && !this.isVersion && this.canVersion && !this.tailor.pending) {
            this.tailor.pending = true;
            this.tailor.baseline = JSON.stringify(this.doc);
          }
        },
        accept: function (s, text) {
          var t = this.tailor, current = getPath(this.doc, s.path);
          if (typeof current !== "string" || normalise(current) !== s.original) {
            t.status[s.id] = "stale";
            return;
          }
          this.startTailorChange();
          this.before();
          setPath(this.doc, s.path, text != null ? text : s.suggested);
          t.status[s.id] = "accepted";
          t.accepted.unshift({ where: s.where, keyword: s.keyword.label });
          this.rev++;
          this.changed();
          this.say("Accepted. The preview has updated.", true);
          var self = this;
          clearTimeout(this._reTimer);
          this._reTimer = setTimeout(function () { self.analyze(); }, 1200);
        },
        reject: function (s) { this.tailor.status[s.id] = "rejected"; },
        edit: function (s) { this.tailor.status[s.id] = "editing"; this.tailor.edits[s.id] = s.suggested; },
        goToSection: function (key) {
          var i = this.sections.findIndex(function (x) { return x.key === key; });
          if (i >= 0) this.go(i);
        },
        discardTailoring: function () {
          var t = this.tailor;
          if (!t.baseline) return;
          this.before();
          this.doc = this.normalise(JSON.parse(t.baseline));
          t.pending = false; t.baseline = null; t.accepted = [];
          this.rev++;
          this.refreshPreview();
          this.say("Tailored changes removed from this resume", true);
        },
        keepInBase: function () {
          this.tailor.pending = false; this.tailor.baseline = null;
          this.scheduleSave();
        },
        saveVersion: function () {
          var self = this, t = this.tailor, form = document.getElementById("preview-form");
          if (!t.versionTitle.trim()) { t.versionError = "Give this version a name, like the company and role."; return; }
          var body = new FormData();
          body.append("csrfmiddlewaretoken", form.querySelector("[name=csrfmiddlewaretoken]").value);
          body.append("doc", JSON.stringify(this.doc));
          body.append("template", this.template);
          body.append("page_size", this.pageSize);
          body.append("title", t.versionTitle);
          body.append("jd", t.jd);
          body.append("role", (t.result && t.result.title) || "");
          body.append("company", (t.result && t.result.company) || "");
          if (t.jobId) body.append("job", t.jobId);
          t.versionBusy = true; t.versionError = "";
          fetch(form.dataset.versionUrl, { method: "POST", body: body, credentials: "same-origin" })
            .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
            .then(function (res) {
              t.versionBusy = false;
              if (!res.ok || !res.j.ok) { t.versionError = res.j.error || "Couldn't save the version."; return; }
              // The base resume on the server never got the tailored edits (saving was paused).
              t.pending = false;
              window.location.href = res.j.url;
            })
            .catch(function () { t.versionBusy = false; t.versionError = "You seem to be offline. Try again."; });
        },

        /* ---------- download ---------- */
        download: function () {
          var form = document.getElementById("export-form");
          form.elements.doc.value = JSON.stringify(this.doc);
          form.elements.template.value = this.template;
          form.elements.page_size.value = this.pageSize;
          window.htmx.trigger(form, "export");
        },
        downloadWord: function () {
          var form = document.getElementById("word-form");
          if (!form) return;
          form.elements.doc.value = JSON.stringify(this.doc);
          form.elements.template.value = this.template;
          form.elements.page_size.value = this.pageSize;
          // Inside the Android app the file is fetched and handed to the app (static/js/app-bridge.js).
          if (window.seamlineAppDownloadForm) { window.seamlineAppDownloadForm(form); return; }
          form.submit();
        },

        /* ---------- messages ---------- */
        say: function (text, withUndo, ms) {
          var self = this;
          this.toast = { text: text, undo: !!withUndo };
          clearTimeout(this._toastTimer);
          this._toastTimer = setTimeout(function () { self.toast = null; }, ms || (withUndo ? 9000 : 4000));
        },
      };
    });
  });

  /* Fit the paper-sized preview into its column. */
  function fitPreview() {
    var box = document.getElementById("preview-box");
    var scaler = document.getElementById("preview-scale");
    if (!box || !scaler) return;
    var sheet = scaler.querySelector(".preview-sheet");
    if (!sheet) return;
    var avail = box.clientWidth;
    var w = sheet.offsetWidth;
    if (!w) return;
    var scale = Math.min(1, avail / w);
    scaler.style.transform = "scale(" + scale + ")";
    scaler.style.width = w + "px";
    scaler.parentElement.style.height = Math.ceil(sheet.offsetHeight * scale) + "px";
    scaler.parentElement.style.width = Math.ceil(w * scale) + "px";
  }
  window.addEventListener("resize", fitPreview);
  document.addEventListener("htmx:afterSwap", function (e) {
    if (e.target && e.target.id === "preview-scale") requestAnimationFrame(fitPreview);
  });
  document.addEventListener("seamline:tab", function () { requestAnimationFrame(fitPreview); });
  if (window.ResizeObserver) {
    document.addEventListener("DOMContentLoaded", function () {
      var box = document.getElementById("preview-box");
      if (box) new ResizeObserver(fitPreview).observe(box);
    });
  }
})();
