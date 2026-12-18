/* Downloads inside the Seamline Android app.
 *
 * Android's web view can't save a file that a page links to with a cookie-protected address,
 * or one that comes back from a form POST (the Word export). When the app is present it adds
 * window.SeamlineAndroid (only on Seamline's own address); this script then fetches the file here,
 * with the page's own cookies, and posts it to the app, which saves it to Downloads and offers
 * to open it (android/app/src/main/java/com/seamline/app/MainActivity.kt, onPageMessage).
 * In a normal browser this script does nothing.
 */
(function () {
  "use strict";
  var app = window.SeamlineAndroid;
  if (!app || typeof app.postMessage !== "function") return;

  function tell(message) { app.postMessage(JSON.stringify(message)); }

  function filenameFrom(res, fallback) {
    var cd = res.headers.get("Content-Disposition") || "";
    var star = /filename\*=UTF-8''([^;]+)/i.exec(cd);
    if (star) { try { return decodeURIComponent(star[1]); } catch (e) { /* use the plain name */ } }
    var plain = /filename="?([^";]+)"?/i.exec(cd);
    return plain ? plain[1] : fallback;
  }

  function save(request, fallbackName) {
    tell({ type: "started" });
    return fetch(request, { credentials: "same-origin" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        var name = filenameFrom(res, fallbackName);
        var type = (res.headers.get("Content-Type") || "application/octet-stream").split(";")[0];
        return res.blob().then(function (blob) {
          return new Promise(function (resolve, reject) {
            var reader = new FileReader();
            reader.onload = function () { resolve(String(reader.result).split(",")[1] || ""); };
            reader.onerror = reject;
            reader.readAsDataURL(blob);
          }).then(function (base64) { tell({ type: "save", name: name, mime: type, data: base64 }); });
        });
      })
      .catch(function () {
        tell({ type: "failed" });
      });
  }

  // Links with a download attribute (the PDF's "Download" button, cover letter PDFs).
  document.addEventListener("click", function (event) {
    var link = event.target.closest && event.target.closest("a[download]");
    if (!link || link.origin !== window.location.origin) return;
    event.preventDefault();
    save(link.href, link.getAttribute("download") || "download");
  }, true);

  // Forms that answer with a file (the Word export). Called from editor.js.
  window.seamlineAppDownloadForm = function (form) {
    var body = new FormData(form);
    return save(new Request(form.action, { method: "POST", body: body }), "resume.docx");
  };
})();
