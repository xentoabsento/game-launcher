'use strict';

const { app, BrowserWindow, ipcMain, dialog, shell } = require('electron');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { scanGames, getDefaultLocations } = require('./scanner');

let mainWindow = null;

// ---------- Konfiguracja (zapisywana w katalogu danych użytkownika) ----------
function configPath() {
  return path.join(app.getPath('userData'), 'config.json');
}

const DEFAULT_CONFIG = {
  customPaths: [],
  favorites: [],
  hidden: [],
  lastPlayed: {},
};

function loadConfig() {
  try {
    const raw = fs.readFileSync(configPath(), 'utf8');
    return { ...DEFAULT_CONFIG, ...JSON.parse(raw) };
  } catch (_) {
    return { ...DEFAULT_CONFIG };
  }
}

function saveConfig(cfg) {
  try {
    fs.mkdirSync(path.dirname(configPath()), { recursive: true });
    fs.writeFileSync(configPath(), JSON.stringify(cfg, null, 2), 'utf8');
  } catch (err) {
    console.error('Nie udało się zapisać konfiguracji:', err);
  }
}

// ---------- Okno ----------
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1180,
    height: 760,
    minWidth: 880,
    minHeight: 560,
    frame: false,
    backgroundColor: '#0d0a14',
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.loadFile(path.join(__dirname, '..', 'renderer', 'index.html'));

  mainWindow.once('ready-to-show', () => mainWindow.show());

  mainWindow.on('maximize', () => mainWindow.webContents.send('win:state', true));
  mainWindow.on('unmaximize', () => mainWindow.webContents.send('win:state', false));
  mainWindow.on('closed', () => { mainWindow = null; });
}

app.whenReady().then(() => {
  createWindow();
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

// ---------- IPC: sterowanie oknem ----------
ipcMain.on('win:minimize', () => mainWindow && mainWindow.minimize());
ipcMain.on('win:maximize', () => {
  if (!mainWindow) return;
  if (mainWindow.isMaximized()) mainWindow.unmaximize();
  else mainWindow.maximize();
});
ipcMain.on('win:close', () => mainWindow && mainWindow.close());

// ---------- IPC: konfiguracja ----------
ipcMain.handle('config:get', () => loadConfig());

ipcMain.handle('config:addPath', async () => {
  const cfg = loadConfig();
  const res = await dialog.showOpenDialog(mainWindow, {
    title: 'Wybierz folder z grami',
    properties: ['openDirectory'],
  });
  if (res.canceled || res.filePaths.length === 0) return cfg;
  const chosen = res.filePaths[0];
  if (!cfg.customPaths.some((p) => p.toLowerCase() === chosen.toLowerCase())) {
    cfg.customPaths.push(chosen);
    saveConfig(cfg);
  }
  return cfg;
});

ipcMain.handle('config:removePath', (_e, p) => {
  const cfg = loadConfig();
  cfg.customPaths = cfg.customPaths.filter((x) => x.toLowerCase() !== String(p).toLowerCase());
  saveConfig(cfg);
  return cfg;
});

ipcMain.handle('config:toggleFavorite', (_e, id) => {
  const cfg = loadConfig();
  if (cfg.favorites.includes(id)) cfg.favorites = cfg.favorites.filter((x) => x !== id);
  else cfg.favorites.push(id);
  saveConfig(cfg);
  return cfg;
});

ipcMain.handle('config:toggleHidden', (_e, id) => {
  const cfg = loadConfig();
  if (cfg.hidden.includes(id)) cfg.hidden = cfg.hidden.filter((x) => x !== id);
  else cfg.hidden.push(id);
  saveConfig(cfg);
  return cfg;
});

// ---------- IPC: skanowanie ----------
ipcMain.handle('games:scan', () => {
  const cfg = loadConfig();
  const games = scanGames(cfg.customPaths);
  return { games, config: cfg };
});

ipcMain.handle('games:defaultLocations', () => {
  return getDefaultLocations().map((l) => ({ dir: l.dir, source: l.source }));
});

// ---------- IPC: ikona gry (wyciągnięta z pliku .exe) ----------
ipcMain.handle('game:icon', async (_e, exePath) => {
  try {
    const img = await app.getFileIcon(exePath, { size: 'large' });
    if (img && !img.isEmpty()) return img.toDataURL();
  } catch (_) { /* ignore */ }
  return null;
});

// ---------- IPC: uruchamianie gry ----------
ipcMain.handle('game:launch', (_e, exePath) => {
  try {
    if (!fs.existsSync(exePath)) {
      return { ok: false, error: 'Plik gry nie istnieje (mógł zostać przeniesiony lub odinstalowany).' };
    }
    const child = spawn(exePath, [], {
      cwd: path.dirname(exePath),
      detached: true,
      stdio: 'ignore',
    });
    child.on('error', (err) => console.error('Błąd uruchamiania:', err));
    child.unref();

    const cfg = loadConfig();
    const id = require('crypto').createHash('md5').update(exePath.toLowerCase()).digest('hex').slice(0, 16);
    cfg.lastPlayed[id] = Date.now();
    saveConfig(cfg);

    return { ok: true };
  } catch (err) {
    return { ok: false, error: err.message };
  }
});

ipcMain.handle('game:openFolder', (_e, dir) => {
  shell.openPath(dir);
  return true;
});
