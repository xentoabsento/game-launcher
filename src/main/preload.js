'use strict';

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('launcher', {
  // Sterowanie oknem
  minimize: () => ipcRenderer.send('win:minimize'),
  maximize: () => ipcRenderer.send('win:maximize'),
  close: () => ipcRenderer.send('win:close'),
  onWindowState: (cb) => ipcRenderer.on('win:state', (_e, maximized) => cb(maximized)),

  // Konfiguracja
  getConfig: () => ipcRenderer.invoke('config:get'),
  addPath: () => ipcRenderer.invoke('config:addPath'),
  removePath: (p) => ipcRenderer.invoke('config:removePath', p),
  toggleFavorite: (id) => ipcRenderer.invoke('config:toggleFavorite', id),
  toggleHidden: (id) => ipcRenderer.invoke('config:toggleHidden', id),

  // Skanowanie i gry
  scanGames: () => ipcRenderer.invoke('games:scan'),
  defaultLocations: () => ipcRenderer.invoke('games:defaultLocations'),
  getIcon: (exePath) => ipcRenderer.invoke('game:icon', exePath),
  launch: (exePath) => ipcRenderer.invoke('game:launch', exePath),
  openFolder: (dir) => ipcRenderer.invoke('game:openFolder', dir),
});
