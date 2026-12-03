const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("amsDesktop", {
  getConfig: () => ipcRenderer.invoke("ams:config"),
});
