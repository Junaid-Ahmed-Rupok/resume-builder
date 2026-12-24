/* Threads.
 *
 *  <section class="loom" data-loom>   a full field of threads. If it holds a .loom-sheet, the
 *                                     threads are woven into its rows, held, unravelled, and woven
 *                                     again with the next job's wording (data-jobs, JSON).
 *  <canvas class="weave" data-score>  a score from 0 to 100 as cloth: tangled to straight.
 *
 * Drawing stops when it's off screen or the tab is hidden. People who ask their device for less
 * motion get one still picture, and [data-loom-pause] stops it for everyone else.
 */
(function () {
  "use strict";

  var still = window.matchMedia("(prefers-reduced-motion: reduce)");
  var clamp = function (v) { return v < 0 ? 0 : v > 1 ? 1 : v; };
  var smooth = function (v) { v = clamp(v); return v * v * (3 - 2 * v); };

  function fit(canvas) {
    var ratio = Math.min(window.devicePixelRatio || 1, 1.75);
    var w = canvas.clientWidth, h = canvas.clientHeight;
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(h * ratio);
    var ctx = canvas.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    return { ctx: ctx, w: w, h: h };
  }

  /* Calls draw(seconds) every frame while `el` can be seen and isn't paused. */
  function whileVisible(el, draw, paused) {
    var seen = false, frame = 0, clock = 0, last = 0;
    function tick(now) {
      frame = 0;
      if (!seen || document.hidden || paused()) return;
      clock += Math.min(0.05, last ? (now - last) / 1000 : 0);
      last = now;
      draw(clock);
      frame = requestAnimationFrame(tick);
    }
    function wake() { last = 0; if (!frame && seen && !document.hidden && !paused()) frame = requestAnimationFrame(tick); }
    new IntersectionObserver(function (e) { seen = e[e.length - 1].isIntersecting; wake(); }).observe(el);
    document.addEventListener("visibilitychange", wake);
    return { wake: wake, now: function () { return clock; } };
  }

  /* ---------- the loom ---------- */
  var ROW_GAP = 0.17, ROW_TIME = 0.75, HOLD = 5.2, UNDO = 1.5;

  function loom(root) {
    var canvas = document.createElement("canvas");
    canvas.setAttribute("aria-hidden", "true");
    root.prepend(canvas);
    var sheet = root.querySelector(".loom-sheet");
    var rows = sheet ? Array.prototype.slice.call(sheet.querySelectorAll(".loom-row")) : [];
    var jobs = sheet && sheet.dataset.jobs ? JSON.parse(sheet.dataset.jobs) : [];
    var label = root.querySelector("[data-loom-job]");
    var pauseButton = root.querySelector("[data-loom-pause]");
    var off = false, view, box = null, centres = [], job = 0;
    var mouse = { x: -999, y: -999, pull: 0, want: 0 };
    var weaveTime = rows.length * ROW_GAP + ROW_TIME, cycle = weaveTime + HOLD + UNDO;

    function measure() {
      view = fit(canvas);
      if (!sheet) return;
      var a = root.getBoundingClientRect(), b = sheet.getBoundingClientRect();
      box = { left: b.left - a.left, right: b.right - a.left, top: b.top - a.top, bottom: b.bottom - a.top };
      centres = rows.map(function (r) { var c = r.getBoundingClientRect(); return (c.top + c.bottom) / 2 - a.top; });
    }

    /* The same facts, in the next job's words. Only our own text from the page goes in here. */
    function dress(n) {
      var words = jobs[n];
      if (!words) return;
      rows.forEach(function (row) {
        var text = words.rows[row.dataset.row];
        if (text == null) return;
        row.textContent = "";
        text.split("*").forEach(function (part, i) {
          if (!part) return;
          row.appendChild(i % 2 ? Object.assign(document.createElement("mark"), { textContent: part }) : document.createTextNode(part));
        });
      });
      if (label) label.textContent = words.job;
    }

    function woven(t, i) {   // how far row i is woven, 0 to 1
      if (t < weaveTime + HOLD) return smooth((t - i * ROW_GAP) / ROW_TIME);
      return 1 - smooth((t - weaveTime - HOLD - (rows.length - 1 - i) * 0.05) / (UNDO * 0.5));
    }

    function draw(clock) {
      var ctx = view.ctx, w = view.w, h = view.h, i, x;
      ctx.clearRect(0, 0, w, h);
      var t = clock, p = [];
      if (rows.length && jobs.length) {
        t = still.matches ? weaveTime + 1 : clock % cycle;
        var n = still.matches ? 0 : Math.floor(clock / cycle) % jobs.length;
        if (n !== job) { job = n; dress(n); measure(); }
        for (i = 0; i < rows.length; i++) {
          p[i] = woven(t, i);
          rows[i].style.clipPath = p[i] >= 1 ? "none" : "inset(0 " + (100 - p[i] * 100).toFixed(1) + "% 0 0)";
        }
      }
      mouse.pull += (mouse.want - mouse.pull) * 0.06;

      var narrow = w < 1024, count = narrow ? 46 : 84, step = narrow ? 9 : 13;
      var top = narrow && box ? box.top - 70 : -0.08 * h, tall = narrow && box ? box.bottom - box.top + 140 : 1.16 * h;
      var swing = Math.min(tall * 0.2, 120), reach = box ? Math.max(70, box.left * 0.62) : 1;
      var fade = ctx.createLinearGradient(0, 0, w, 0);
      if (box) {
        // Quiet behind the headline, brighter as the threads come together.
        fade.addColorStop(0, "rgba(169,165,240," + (narrow ? 0.5 : 0.26) + ")");
        fade.addColorStop(clamp(box.left / w * 0.62), "rgba(169,165,240," + (narrow ? 0.6 : 0.3) + ")");
        fade.addColorStop(clamp(box.left / w), "rgba(214,212,255,.95)");
        fade.addColorStop(1, "rgba(169,165,240,.45)");
      } else {
        fade.addColorStop(0, "rgba(169,165,240,.6)"); fade.addColorStop(0.5, "rgba(169,165,240,.22)"); fade.addColorStop(1, "rgba(169,165,240,.6)");
      }
      var gold = Math.round(count * 0.42);
      for (i = 0; i < count; i++) {
        var u = i / (count - 1), bright = i === gold;
        var r = rows.length ? Math.min(rows.length - 1, Math.floor(u * rows.length)) : -1;
        var hold = r >= 0 ? (p[r] == null ? 1 : p[r]) : 0;
        var home = r >= 0 ? centres[r] + (u * rows.length - r - 0.5) * 5 : 0;
        var loose = true;   // the next point starts a new stretch of thread
        ctx.beginPath();
        for (x = -step; x <= w + step; x += step) {
          if (box && x > box.left + step && x < box.right - step) { x = box.right - step; loose = true; continue; }
          var y = top + tall * u + swing * (0.55 * Math.sin(x * 0.0042 + clock * 0.34 + u * 4.4)
            + 0.36 * Math.sin(x * 0.0091 - clock * 0.23 + u * 8.6) + 0.3 * Math.sin(clock * 0.17 + u * 2.7 - x * 0.0018));
          if (box) {
            var near = x <= box.left + step ? 1 - (box.left - x) / reach : 1 - (x - box.right) / reach;
            // Loose threads still tuck in at the sheet's edge, just not on their row yet.
            var tuck = home + (1 - hold) * 26 * Math.sin(u * 23 + clock * 1.1);
            tuck = Math.max(box.top + 6, Math.min(box.bottom - 6, tuck));
            y += (tuck - y) * smooth(near);
          }
          if (mouse.pull > 0.01) {   // the cloth gives way under the pointer
            var dx = x - mouse.x, dy = y - mouse.y, d = Math.exp(-(dx * dx + dy * dy) / 16000);
            y += (dy >= 0 ? 1 : -1) * d * 46 * mouse.pull;
          }
          if (loose) { ctx.moveTo(x, y); loose = false; } else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = bright ? "#FFB627" : fade;
        ctx.lineWidth = bright ? 2 : i % 3 ? 0.8 : 1.25;
        ctx.stroke();
      }
    }

    measure();
    var run = whileVisible(root, draw, function () { return off || still.matches; });
    var redraw = function () { measure(); draw(run.now()); };
    redraw();
    new ResizeObserver(redraw).observe(root);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(redraw);
    still.addEventListener("change", function () { redraw(); run.wake(); });
    if (window.matchMedia("(hover: hover)").matches) {
      root.addEventListener("pointermove", function (e) {
        var a = root.getBoundingClientRect();
        mouse.x = e.clientX - a.left; mouse.y = e.clientY - a.top; mouse.want = 1;
      });
      root.addEventListener("pointerleave", function () { mouse.want = 0; });
    }
    if (pauseButton) {
      pauseButton.hidden = still.matches;
      pauseButton.addEventListener("click", function () {
        off = !off;
        pauseButton.textContent = off ? pauseButton.dataset.play : pauseButton.dataset.pause;
        run.wake();
      });
    }
  }

  /* ---------- a score as cloth ---------- */
  function weave(canvas) {
    var shown = null, view = null;
    var want = function () { return clamp((parseFloat(canvas.dataset.score) || 0) / 100); };
    function draw(clock) {
      if (!view || !view.w) { view = fit(canvas); if (!view.w) return; }
      var goal = want();
      shown = shown == null || still.matches ? goal : shown + (goal - shown) * 0.05;
      var ctx = view.ctx, w = view.w, h = view.h, count = 13, loose = Math.pow(1 - shown, 0.8);
      ctx.clearRect(0, 0, w, h);
      for (var i = 0; i < count; i++) {
        var u = i / (count - 1), base = 5 + (h - 10) * u, bright = i === 6;
        ctx.beginPath();
        for (var x = 0; x <= w; x += 5) {
          var wild = Math.sin(x * 0.021 + clock * 0.7 + i * 2.1) * 0.6 + Math.sin(x * 0.047 - clock * 0.5 + i * 4.7) * 0.4;
          var y = base + (h / 2 - base) * loose * 0.35 + wild * h * 0.4 * loose + Math.sin(x * 0.03 + clock + u * 3) * 0.7;
          if (x) ctx.lineTo(x, y); else ctx.moveTo(x, y);
        }
        ctx.strokeStyle = bright ? "#FFB627" : "rgba(67,56,201," + (i % 2 ? 0.45 : 0.8) + ")";
        ctx.lineWidth = bright ? 2.5 : 1.1;
        ctx.stroke();
      }
    }
    var run = whileVisible(canvas, draw, function () { return still.matches; });
    new ResizeObserver(function () { view = fit(canvas); draw(run.now()); }).observe(canvas);
    new MutationObserver(function () { if (still.matches) draw(0); }).observe(canvas, { attributes: true, attributeFilter: ["data-score"] });
  }

  function start(scope) {
    [].concat(Array.prototype.slice.call(scope.querySelectorAll("[data-loom]")), Array.prototype.slice.call(scope.querySelectorAll("canvas.weave")))
      .forEach(function (el) {
        if (el._threads) return;
        el._threads = true;
        if (el.matches("canvas")) weave(el); else loom(el);
      });
  }
  document.addEventListener("DOMContentLoaded", function () {
    start(document);
    // Alpine and htmx add score cloths later.
    new MutationObserver(function (list) {
      if (list.some(function (m) { return m.addedNodes.length; })) start(document);
    }).observe(document.body, { childList: true, subtree: true });
  });
})();
