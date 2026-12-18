// The only two things the builder page can ask of Windows: save a PDF, save a backup file.
"use strict";
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("seamlineDesktop", {
  savePdf: (fileName) => ipcRenderer.invoke("seamline:save-pdf", String(fileName || "")),
  saveFile: (fileName, text) => ipcRenderer.invoke("seamline:save-file", String(fileName || ""), String(text || "")),
});
