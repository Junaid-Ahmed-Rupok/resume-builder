// Seamline for Windows: the offline resume builder (../offline/builder) in its own window.
// Nothing is sent anywhere: resumes are kept in the app's own storage on this computer,
// and "Save PDF" writes the PDF straight to a file you choose.
"use strict";

const { app, BrowserWindow, Menu, dialog, ipcMain, protocol, shell, net } = require("electron");
const path = require("node:path");
const fs = require("node:fs/promises");
const { pathToFileURL } = require("node:url");

const SCHEME = "seamline";
const HOME = `${SCHEME}://app/index.html`;
const BUILDER_DIR = app.isPackaged
  ? path.join(process.resourcesPath, "builder")
  : path.join(__dirname, "..", "offline", "builder");

// A private, secure address for the builder, so its storage and security rules work like a website's.
protocol.registerSchemesAsPrivileged([
  { scheme: SCHEME, privileges: { standard: true, secure: true, supportFetchAPI: true } },
]);

if (!app.requestSingleInstanceLock()) {
  app.quit();
}

let win = null;

function createWindow() {
  win = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 420,
    minHeight: 560,
    title: "Seamline",
    icon: path.join(__dirname, "build", "icon.png"),
    backgroundColor: "#FFF8EC",
    autoHideMenuBar: true,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      sandbox: true,
      nodeIntegration: false,
      spellcheck: true,
    },
  });
  win.once("ready-to-show", () => win.show());

  // Links in a resume open in the normal web browser, never inside the app.
  win.webContents.setWindowOpenHandler(({ url }) => {
    openOutside(url);
    return { action: "deny" };
  });
  win.webContents.on("will-navigate", (event, url) => {
    if (!url.startsWith(`${SCHEME}://app/`)) {
      event.preventDefault();
      openOutside(url);
    }
  });
  win.loadURL(HOME);
  if (process.env.SEAMLINE_SMOKE_DIR) smokeTest(process.env.SEAMLINE_SMOKE_DIR);
}

// Used only by the GitHub build: open the sample, save a picture and a PDF of it, then quit.
async function smokeTest(dir) {
  const page = win.webContents;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const errors = [];
  page.on("console-message", (event) => {
    if (event.level === "error") errors.push(event.message);
  });
  try {
    await new Promise((r) => page.once("did-finish-load", r));
    await wait(1500);
    await fs.mkdir(dir, { recursive: true });
    await fs.writeFile(path.join(dir, "1-home.png"), (await page.capturePage()).toPNG());
    await page.executeJavaScript(`[...document.querySelectorAll("button")].find(b => b.getAttribute("aria-label") === "Try the sample" || b.textContent.trim() === "Try the sample").click()`);
    await wait(1500);
    await fs.writeFile(path.join(dir, "2-editor.png"), (await page.capturePage()).toPNG());
    await page.executeJavaScript(`document.getElementById("print-root").innerHTML = document.getElementById("paper").innerHTML`);
    await wait(500);
    const pdf = await page.printToPDF({ pageSize: "A4", printBackground: true, preferCSSPageSize: true });
    await fs.writeFile(path.join(dir, "3-sample.pdf"), pdf);
    await fs.writeFile(path.join(dir, "errors.txt"), errors.join("\n"));
    app.exit(errors.length ? 2 : 0);
  } catch (e) {
    await fs.writeFile(path.join(dir, "errors.txt"), String(e && e.stack || e)).catch(() => {});
    app.exit(3);
  }
}

function openOutside(url) {
  if (/^(https?:|mailto:)/i.test(url)) shell.openExternal(url);
}

function safeName(name, fallback) {
  const cleaned = String(name || "").replace(/[\\/:*?"<>|\u0000-\u001f]+/g, " ").trim().slice(0, 150);
  return cleaned || fallback;
}

ipcMain.handle("seamline:save-pdf", async (event, fileName) => {
  const owner = BrowserWindow.fromWebContents(event.sender);
  const { canceled, filePath } = await dialog.showSaveDialog(owner, {
    title: "Save PDF",
    defaultPath: path.join(app.getPath("documents"), safeName(fileName, "Resume.pdf")),
    filters: [{ name: "PDF", extensions: ["pdf"] }],
  });
  if (canceled || !filePath) return false;
  const pdf = await event.sender.printToPDF({
    pageSize: "A4",
    printBackground: true,
    preferCSSPageSize: true,
  });
  await fs.writeFile(filePath, pdf);
  shell.openPath(filePath);
  return true;
});

ipcMain.handle("seamline:save-file", async (event, fileName, text) => {
  const owner = BrowserWindow.fromWebContents(event.sender);
  const { canceled, filePath } = await dialog.showSaveDialog(owner, {
    title: "Back up",
    defaultPath: path.join(app.getPath("documents"), safeName(fileName, "Seamline backup.json")),
    filters: [{ name: "Seamline backup", extensions: ["json"] }],
  });
  if (canceled || !filePath) return false;
  await fs.writeFile(filePath, String(text), "utf8");
  return true;
});

app.on("second-instance", () => {
  if (win) {
    if (win.isMinimized()) win.restore();
    win.focus();
  }
});

app.whenReady().then(() => {
  Menu.setApplicationMenu(null);
  // Serve only files inside the builder folder.
  protocol.handle(SCHEME, (request) => {
    const { pathname } = new URL(request.url);
    const file = path.normalize(path.join(BUILDER_DIR, decodeURIComponent(pathname)));
    if (!file.startsWith(BUILDER_DIR + path.sep)) return new Response("Not found", { status: 404 });
    return net.fetch(pathToFileURL(file).toString());
  });
  createWindow();
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
