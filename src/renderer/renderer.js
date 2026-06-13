'use strict';

const api = window.launcher;

const state = {
  games: [],
  config: { customPaths: [], favorites: [], hidden: [], lastPlayed: {} },
  filter: 'all',
  search: '',
  iconCache: {},
};

// ---------- Elementy DOM ----------
const el = {
  grid: document.getElementById('grid'),
  loading: document.getElementById('loading'),
  empty: document.getElementById('empty'),
  search: document.getElementById('search-input'),
  pathsList: document.getElementById('paths-list'),
  defaultLocations: document.getElementById('default-locations'),
  libraryTitle: document.getElementById('library-title'),
  libraryStats: document.getElementById('library-stats'),
  countAll: document.getElementById('count-all'),
  countFav: document.getElementById('count-fav'),
  countHidden: document.getElementById('count-hidden'),
  toast: document.getElementById('toast'),
};

// ---------- Sterowanie oknem ----------
document.getElementById('min-btn').addEventListener('click', () => api.minimize());
document.getElementById('max-btn').addEventListener('click', () => api.maximize());
document.getElementById('close-btn').addEventListener('click', () => api.close());

// ---------- Toast ----------
let toastTimer = null;
function toast(message, isError = false) {
  el.toast.textContent = message;
  el.toast.classList.toggle('error', isError);
  el.toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.toast.classList.remove('show'), 3200);
}

// ---------- Filtry (nawigacja) ----------
document.querySelectorAll('.nav__item').forEach((item) => {
  item.addEventListener('click', () => {
    document.querySelectorAll('.nav__item').forEach((i) => i.classList.remove('is-active'));
    item.classList.add('is-active');
    state.filter = item.dataset.filter;
    render();
  });
});

// ---------- Wyszukiwarka ----------
el.search.addEventListener('input', (e) => {
  state.search = e.target.value.trim().toLowerCase();
  render();
});

// ---------- Skanowanie ----------
document.getElementById('scan-btn').addEventListener('click', scan);
document.getElementById('empty-scan-btn').addEventListener('click', scan);
document.getElementById('add-path-btn').addEventListener('click', addPath);

async function scan() {
  el.empty.classList.add('hidden');
  el.grid.classList.add('hidden');
  el.loading.classList.remove('hidden');
  try {
    const { games, config } = await api.scanGames();
    state.games = games;
    state.config = config;
    renderPaths();
    render();
    toast(`Znaleziono ${games.length} ${plural(games.length)}.`);
  } catch (err) {
    toast('Błąd skanowania: ' + err.message, true);
  } finally {
    el.loading.classList.add('hidden');
  }
}

function plural(n) {
  if (n === 1) return 'grę';
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 10 || mod100 >= 20)) return 'gry';
  return 'gier';
}

async function addPath() {
  const cfg = await api.addPath();
  state.config = cfg;
  renderPaths();
  toast('Dodano ścieżkę. Skanuję ponownie...');
  scan();
}

async function removePath(p) {
  const cfg = await api.removePath(p);
  state.config = cfg;
  renderPaths();
  scan();
}

// ---------- Renderowanie listy ścieżek ----------
function renderPaths() {
  el.pathsList.innerHTML = '';
  if (!state.config.customPaths || state.config.customPaths.length === 0) {
    el.pathsList.innerHTML = '<li class="paths-empty">Brak własnych ścieżek</li>';
    return;
  }
  for (const p of state.config.customPaths) {
    const li = document.createElement('li');
    li.className = 'path-item';
    const text = document.createElement('span');
    text.className = 'path-item__text';
    text.textContent = p;
    text.title = p;
    const remove = document.createElement('button');
    remove.className = 'path-item__remove';
    remove.textContent = '\u2715';
    remove.title = 'Usuń ścieżkę';
    remove.addEventListener('click', () => removePath(p));
    li.appendChild(text);
    li.appendChild(remove);
    el.pathsList.appendChild(li);
  }
}

// ---------- Renderowanie domyślnych lokalizacji ----------
async function renderDefaultLocations() {
  try {
    const locs = await api.defaultLocations();
    if (!locs.length) {
      el.defaultLocations.innerHTML = '<b>Skanowane lokalizacje</b>Nie wykryto popularnych launcherów na dyskach.';
      return;
    }
    const items = locs.map((l) => `${l.source}: ${l.dir}`).join('<br/>');
    el.defaultLocations.innerHTML = `<b>Wykryte lokalizacje (${locs.length})</b>${items}`;
  } catch (_) { /* ignore */ }
}

// ---------- Filtrowanie gier ----------
function visibleGames() {
  const { favorites, hidden } = state.config;
  return state.games.filter((g) => {
    if (state.filter === 'favorites' && !favorites.includes(g.id)) return false;
    if (state.filter === 'hidden' && !hidden.includes(g.id)) return false;
    if (state.filter !== 'hidden' && hidden.includes(g.id)) return false;
    if (state.search && !g.name.toLowerCase().includes(state.search)) return false;
    return true;
  });
}

// ---------- Główne renderowanie siatki ----------
function render() {
  const { favorites, hidden } = state.config;
  el.countAll.textContent = state.games.filter((g) => !hidden.includes(g.id)).length;
  el.countFav.textContent = favorites.length;
  el.countHidden.textContent = hidden.length;

  const games = visibleGames();
  el.grid.innerHTML = '';

  const titles = { all: 'Wszystkie gry', favorites: 'Ulubione', hidden: 'Ukryte gry' };
  el.libraryTitle.textContent = titles[state.filter] || 'Biblioteka';
  el.libraryStats.textContent = `${games.length} ${plural(games.length)}`;

  if (state.games.length === 0) {
    el.grid.classList.add('hidden');
    el.empty.classList.remove('hidden');
    return;
  }
  el.empty.classList.add('hidden');
  el.grid.classList.remove('hidden');

  if (games.length === 0) {
    el.grid.innerHTML = '<div class="state" style="grid-column:1/-1;"><p>Brak gier spełniających kryteria.</p></div>';
    return;
  }

  for (const game of games) {
    el.grid.appendChild(buildCard(game));
  }
  loadIcons(games);
}

function buildCard(game) {
  const isFav = state.config.favorites.includes(game.id);
  const isHidden = state.config.hidden.includes(game.id);

  const card = document.createElement('div');
  card.className = 'card' + (isFav ? ' is-fav' : '');
  card.dataset.id = game.id;

  const letter = (game.name.trim()[0] || '?').toUpperCase();

  card.innerHTML = `
    <div class="card__actions">
      <button class="mini-btn btn-fav ${isFav ? 'is-fav' : ''}" title="Ulubione">${isFav ? '\u2605' : '\u2606'}</button>
      <button class="mini-btn btn-folder" title="Otwórz folder">\u{1F4C1}</button>
      <button class="mini-btn btn-hide" title="${isHidden ? 'Pokaż' : 'Ukryj'}">${isHidden ? '\u{1F441}' : '\u2298'}</button>
    </div>
    <div class="card__art">
      <span class="card__letter">${letter}</span>
    </div>
    <div class="card__overlay">
      <button class="play-btn">\u25B6 Graj</button>
    </div>
    <div class="card__body">
      <div class="card__name" title="${escapeHtml(game.name)}">${escapeHtml(game.name)}</div>
      <div class="card__source"><span class="source-tag">${escapeHtml(game.source)}</span></div>
    </div>
  `;

  card.querySelector('.play-btn').addEventListener('click', (e) => { e.stopPropagation(); launch(game); });
  card.addEventListener('dblclick', () => launch(game));
  card.querySelector('.btn-fav').addEventListener('click', (e) => { e.stopPropagation(); toggleFav(game.id); });
  card.querySelector('.btn-hide').addEventListener('click', (e) => { e.stopPropagation(); toggleHide(game.id); });
  card.querySelector('.btn-folder').addEventListener('click', (e) => { e.stopPropagation(); api.openFolder(game.installDir); });

  return card;
}

// ---------- Ikony (ładowane asynchronicznie z plików .exe) ----------
async function loadIcons(games) {
  for (const game of games) {
    if (state.iconCache[game.id] === undefined) {
      try {
        state.iconCache[game.id] = await api.getIcon(game.exePath);
      } catch (_) {
        state.iconCache[game.id] = null;
      }
    }
    applyIcon(game);
  }
}

function applyIcon(game) {
  const dataUrl = state.iconCache[game.id];
  if (!dataUrl) return;
  const card = el.grid.querySelector(`.card[data-id="${game.id}"] .card__art`);
  if (!card) return;
  if (card.querySelector('.card__icon')) return;
  const letter = card.querySelector('.card__letter');
  if (letter) letter.remove();
  const img = document.createElement('img');
  img.className = 'card__icon';
  img.src = dataUrl;
  img.alt = game.name;
  card.appendChild(img);
}

// ---------- Akcje ----------
async function launch(game) {
  toast(`Uruchamiam: ${game.name}...`);
  const res = await api.launch(game.exePath);
  if (!res.ok) toast(res.error || 'Nie udało się uruchomić gry.', true);
}

async function toggleFav(id) {
  state.config = await api.toggleFavorite(id);
  render();
}

async function toggleHide(id) {
  state.config = await api.toggleHidden(id);
  render();
}

// ---------- Pomocnicze ----------
function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// ---------- Inicjalizacja ----------
async function init() {
  try {
    state.config = await api.getConfig();
  } catch (_) { /* ignore */ }
  renderPaths();
  renderDefaultLocations();
  render();
  // Automatyczne skanowanie przy starcie
  scan();
}

init();
