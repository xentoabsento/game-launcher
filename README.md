# Nebula Launcher

Elegancki **game launcher** w stylistyce fioletowo-czarnej. Automatycznie wykrywa
zainstalowane gry w popularnych lokalizacjach, pozwala dodawać własne ścieżki
i uruchamiać gry jednym kliknięciem.

![styl](https://img.shields.io/badge/style-violet%20%2F%20black-8b5cf6)

## Funkcje

- **Automatyczne wykrywanie gier** w popularnych ścieżkach:
  - Steam (wraz z dodatkowymi bibliotekami z `libraryfolders.vdf`)
  - Epic Games, GOG, Ubisoft, EA / Origin, Riot, Battle.net, Xbox
  - Skanowanie wszystkich dysków (C: – Z:)
- **Własne ścieżki** – dodaj dowolny folder z grami (zapamiętywane między sesjami)
- **Uruchamianie gier** – kliknij „Graj" (lub dwuklik na kafelku)
- **Ikony gier** wyciągane bezpośrednio z plików `.exe`
- **Ulubione / Ukryte**, wyszukiwarka i filtry
- Nowoczesny, ciemny interfejs z efektami szkła i poświaty

## Dwie wersje do wyboru

Projekt zawiera dwie niezależne implementacje tego samego launchera:

| Wersja | Plik(i) | Wymaga | Wygląd |
|--------|---------|--------|--------|
| **Python / Tkinter** (zalecana, bez instalacji pakietów) | `launcher.py` | Python 3 | ciemny motyw, kolorowe kafelki |
| **Electron** (najbogatszy wizualnie) | `src/`, `package.json` | Node.js + npm | pełny HTML/CSS, ikony z `.exe` |

---

## Wersja Python (zalecana – zero dodatkowych zależności)

Wymaga tylko **Pythona 3** (Tkinter jest częścią standardowej instalacji).

```bash
python launcher.py
```

Albo dwuklik na pliku **`Uruchom.bat`** (sam wykryje Pythona).

Jeśli nie masz Pythona, pobierz go z [python.org](https://www.python.org/downloads/)
i podczas instalacji zaznacz „Add python.exe to PATH".

Sterowanie kafelkami: **klik „Graj"** lub **dwuklik** uruchamia grę,
**prawy klik** otwiera folder gry, gwiazdka = ulubione, przekreślone kółko = ukryj.

---

## Wersja Electron

Wymaga [Node.js](https://nodejs.org/) 18+ (zawiera `npm`).

```bash
# w katalogu projektu
npm install
npm start
```

Przy pierwszym uruchomieniu aplikacja automatycznie przeskanuje dyski.
Aby dodać własny folder z grami, kliknij **+** obok „Własne ścieżki".

## Jak to działa

- `src/main/main.js` – proces główny Electrona: okno, IPC, zapisywanie konfiguracji,
  uruchamianie gier (`child_process.spawn`), wyciąganie ikon (`app.getFileIcon`).
- `src/main/scanner.js` – logika wykrywania gier: przeszukuje znane lokalizacje,
  parsuje biblioteki Steam, wybiera właściwy plik `.exe` (z pominięciem
  instalatorów, redistrybucji, narzędzi pomocniczych itp.).
- `src/main/preload.js` – bezpieczny most IPC (contextIsolation).
- `src/renderer/` – interfejs (HTML/CSS/JS), motyw fioletowo-czarny.

Konfiguracja (własne ścieżki, ulubione, ukryte) jest zapisywana w katalogu
danych użytkownika aplikacji (`%APPDATA%/nebula-launcher/config.json`).

## Uwagi

- Heurystyka wyboru `.exe` stara się pomijać instalatory i narzędzia, ale w razie
  potrzeby możesz otworzyć folder gry (ikona folderu na kafelku) i sprawdzić zawartość.
- Gry ze sklepu Microsoft Store / Xbox bywają zabezpieczone i mogą wymagać
  uruchomienia przez system – wtedy najlepiej dodać skrót ręcznie.
