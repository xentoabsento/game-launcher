'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

// Słowa kluczowe, które oznaczają, że plik .exe NIE jest właściwą grą
// (instalatory, redistrybucje, narzędzia pomocnicze itp.)
const EXE_BLACKLIST = [
  'unins', 'setup', 'install', 'vcredist', 'vc_redist', 'dxsetup', 'dxwebsetup',
  'directx', 'dotnet', 'redist', 'crashpad', 'crashhandler', 'crashreport',
  'unitycrashhandler', 'ueprereqsetup', 'prereq', 'touchup', 'notification_helper',
  'cefprocess', 'subprocess', 'helper', 'handler', 'report', 'diagnostic',
  'updater', 'update', 'cleanup', 'uninstall', 'config', 'settings', 'editor',
  'benchmark', 'server', 'dedicated', 'eac', 'easyanticheat', 'battleye',
  'oalinst', 'python', 'node', 'activation', 'register'
];

// Foldery, które na pewno nie są grami
const DIR_BLACKLIST = [
  '_commonredist', 'directx', 'redist', 'redistributable', 'vcredist',
  '__installer', 'dotnet', 'support', 'soundtrack', 'dlc'
];

// Domyślne, popularne lokalizacje gier na Windows.
function getDefaultLocations() {
  const drives = detectDrives();
  const locations = [];

  const pushIfExists = (dir, source, scanType) => {
    locations.push({ dir, source, scanType: scanType || 'subdirs' });
  };

  for (const drive of drives) {
    // Steam
    pushIfExists(path.join(drive, 'Program Files (x86)', 'Steam', 'steamapps', 'common'), 'Steam');
    pushIfExists(path.join(drive, 'Program Files', 'Steam', 'steamapps', 'common'), 'Steam');
    pushIfExists(path.join(drive, 'SteamLibrary', 'steamapps', 'common'), 'Steam');
    pushIfExists(path.join(drive, 'Steam', 'steamapps', 'common'), 'Steam');
    // Epic Games
    pushIfExists(path.join(drive, 'Program Files', 'Epic Games'), 'Epic Games');
    pushIfExists(path.join(drive, 'Program Files (x86)', 'Epic Games'), 'Epic Games');
    pushIfExists(path.join(drive, 'Epic Games'), 'Epic Games');
    // GOG
    pushIfExists(path.join(drive, 'Program Files (x86)', 'GOG Galaxy', 'Games'), 'GOG');
    pushIfExists(path.join(drive, 'GOG Games'), 'GOG');
    // Ubisoft
    pushIfExists(path.join(drive, 'Program Files (x86)', 'Ubisoft', 'Ubisoft Game Launcher', 'games'), 'Ubisoft');
    pushIfExists(path.join(drive, 'Program Files', 'Ubisoft', 'Ubisoft Game Launcher', 'games'), 'Ubisoft');
    // EA / Origin
    pushIfExists(path.join(drive, 'Program Files', 'EA Games'), 'EA');
    pushIfExists(path.join(drive, 'Program Files (x86)', 'EA Games'), 'EA');
    pushIfExists(path.join(drive, 'Program Files', 'Origin Games'), 'Origin');
    pushIfExists(path.join(drive, 'Program Files (x86)', 'Origin Games'), 'Origin');
    // Riot
    pushIfExists(path.join(drive, 'Riot Games'), 'Riot');
    // Battle.net
    pushIfExists(path.join(drive, 'Program Files (x86)', 'Battle.net'), 'Battle.net');
    // Xbox / Microsoft Store
    pushIfExists(path.join(drive, 'XboxGames'), 'Xbox');
  }

  // Dodatkowe biblioteki Steam z libraryfolders.vdf
  for (const lib of getSteamLibraries(drives)) {
    locations.push({ dir: lib, source: 'Steam', scanType: 'subdirs' });
  }

  // Usuń duplikaty i nieistniejące katalogi
  const seen = new Set();
  return locations.filter((loc) => {
    const key = loc.dir.toLowerCase();
    if (seen.has(key)) return false;
    seen.add(key);
    return dirExists(loc.dir);
  });
}

function detectDrives() {
  const drives = [];
  for (let c = 67; c <= 90; c++) { // C..Z
    const letter = String.fromCharCode(c) + ':\\';
    try {
      if (fs.existsSync(letter)) drives.push(letter);
    } catch (_) { /* ignore */ }
  }
  if (drives.length === 0) drives.push('C:\\');
  return drives;
}

function getSteamLibraries(drives) {
  const result = [];
  const candidates = [];
  for (const drive of drives) {
    candidates.push(path.join(drive, 'Program Files (x86)', 'Steam', 'steamapps', 'libraryfolders.vdf'));
    candidates.push(path.join(drive, 'Program Files', 'Steam', 'steamapps', 'libraryfolders.vdf'));
  }
  for (const vdf of candidates) {
    try {
      if (!fs.existsSync(vdf)) continue;
      const content = fs.readFileSync(vdf, 'utf8');
      const regex = /"path"\s*"([^"]+)"/g;
      let m;
      while ((m = regex.exec(content)) !== null) {
        const libPath = m[1].replace(/\\\\/g, '\\');
        const common = path.join(libPath, 'steamapps', 'common');
        result.push(common);
      }
    } catch (_) { /* ignore */ }
  }
  return result;
}

function dirExists(p) {
  try {
    return fs.statSync(p).isDirectory();
  } catch (_) {
    return false;
  }
}

function normalizeName(name) {
  return name.toLowerCase().replace(/[^a-z0-9]/g, '');
}

function isBlacklistedExe(fileName) {
  const lower = fileName.toLowerCase();
  return EXE_BLACKLIST.some((kw) => lower.includes(kw));
}

// Rekurencyjnie zbiera pliki .exe w katalogu gry (z ograniczeniem głębokości).
function collectExecutables(rootDir, maxDepth = 3) {
  const found = [];
  const walk = (dir, depth) => {
    if (depth > maxDepth) return;
    let entries;
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch (_) {
      return;
    }
    for (const entry of entries) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        const lower = entry.name.toLowerCase();
        if (DIR_BLACKLIST.some((b) => lower === b || lower.includes(b))) continue;
        walk(full, depth + 1);
      } else if (entry.isFile() && entry.name.toLowerCase().endsWith('.exe')) {
        if (isBlacklistedExe(entry.name)) continue;
        let size = 0;
        try { size = fs.statSync(full).size; } catch (_) { /* ignore */ }
        found.push({ full, name: entry.name, depth, size });
      }
    }
  };
  walk(rootDir, 0);
  return found;
}

// Wybiera najlepszego kandydata na główny plik wykonywalny gry.
function pickBestExecutable(gameDir, gameName) {
  const exes = collectExecutables(gameDir);
  if (exes.length === 0) return null;

  const normGame = normalizeName(gameName);
  let best = null;
  let bestScore = -Infinity;

  for (const exe of exes) {
    const base = exe.name.replace(/\.exe$/i, '');
    const normExe = normalizeName(base);
    let score = 0;

    // Dopasowanie nazwy do folderu gry
    if (normExe === normGame) score += 120;
    else if (normGame && normExe.includes(normGame)) score += 90;
    else if (normExe && normGame.includes(normExe)) score += 70;

    // Preferuj pliki bliżej katalogu głównego
    score -= exe.depth * 15;

    // Większe pliki zwykle są właściwą grą (limit bonusu)
    score += Math.min(exe.size / (1024 * 1024), 60);

    if (score > bestScore) {
      bestScore = score;
      best = exe;
    }
  }
  return best ? best.full : null;
}

function makeId(exePath) {
  return crypto.createHash('md5').update(exePath.toLowerCase()).digest('hex').slice(0, 16);
}

// Skanuje pojedynczą lokalizację. scanType:
//  - 'subdirs': każdy podkatalog to osobna gra (np. steamapps/common)
//  - 'direct':  sam katalog jest grą (np. własna ścieżka wskazująca na grę)
function scanLocation(location, results, seenExe) {
  const { dir, source, scanType } = location;
  if (!dirExists(dir)) return;

  const handleGameDir = (gameDir, gameName) => {
    const exe = pickBestExecutable(gameDir, gameName);
    if (!exe) return;
    const id = makeId(exe);
    if (seenExe.has(exe.toLowerCase())) return;
    seenExe.add(exe.toLowerCase());
    results.push({
      id,
      name: gameName,
      exePath: exe,
      installDir: gameDir,
      source: source || 'Inne',
    });
  };

  if (scanType === 'direct') {
    handleGameDir(dir, path.basename(dir));
    return;
  }

  let entries;
  try {
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch (_) {
    return;
  }
  for (const entry of entries) {
    if (!entry.isDirectory()) continue;
    const lower = entry.name.toLowerCase();
    if (DIR_BLACKLIST.some((b) => lower === b)) continue;
    handleGameDir(path.join(dir, entry.name), entry.name);
  }
}

// Główna funkcja skanowania: domyślne lokalizacje + własne ścieżki użytkownika.
function scanGames(customPaths = []) {
  const results = [];
  const seenExe = new Set();

  const locations = getDefaultLocations();

  for (const cp of customPaths) {
    if (!dirExists(cp)) continue;
    // Jeśli w katalogu są bezpośrednio pliki .exe – traktuj jako grę.
    // W przeciwnym razie skanuj podkatalogi.
    const directExes = collectExecutables(cp, 1).filter((e) => e.depth === 0);
    const scanType = directExes.length > 0 ? 'direct' : 'subdirs';
    locations.push({ dir: cp, source: 'Własne', scanType });
  }

  for (const loc of locations) {
    scanLocation(loc, results, seenExe);
  }

  results.sort((a, b) => a.name.localeCompare(b.name));
  return results;
}

module.exports = { scanGames, getDefaultLocations };
