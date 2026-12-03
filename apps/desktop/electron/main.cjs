const { app, BrowserWindow, ipcMain } = require("electron");
const path = require("path");
const { spawn } = require("child_process");
const crypto = require("crypto");

let mainWindow = null;
let backendProc = null;
const apiPort = process.env.AMS_API_PORT || "18765";
const apiToken = process.env.AMS_API_TOKEN || crypto.randomBytes(24).toString("hex");
const apiUrl = `http://127.0.0.1:${apiPort}`;

function startBackend() {
  const repoRoot = path.resolve(__dirname, "..", "..", "..");
  const venvPy = path.join(repoRoot, ".venv", "Scripts", "python.exe");
  backendProc = spawn(venvPy, ["-m", "backend.api.app"], {
    cwd: repoRoot,
    env: { ...process.env, AMS_API_PORT: apiPort, AMS_API_TOKEN: apiToken },
    stdio: ["ignore", "pipe", "pipe"],
  });
  backendProc.stdout.on("data", (d) => process.stdout.write(`[backend] ${d}`));
  backendProc.stderr.on("data", (d) => process.stderr.write(`[backend] ${d}`));
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1100,
    minHeight: 700,
    backgroundColor: "#0e1116",
    title: "AI Music Studio V2 — Music Intelligence Workstation",
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  if (process.env.AMS_DEV_URL) {
    mainWindow.loadURL(process.env.AMS_DEV_URL);
  } else {
    mainWindow.loadFile(path.join(__dirname, "..", "dist", "index.html"));
  }
}

ipcMain.handle("ams:config", () => ({ apiUrl, apiToken }));

app.whenReady().then(() => {
  if (!process.env.AMS_NO_SPAWN_BACKEND) {
    startBackend();
  }
  createWindow();
});

app.on("window-all-closed", () => {
  if (backendProc && !backendProc.killed) {
    backendProc.kill();
  }
  app.quit();
});
