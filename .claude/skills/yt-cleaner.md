# YouTube Playlist Manager - Skill Context

## Projekt-Übersicht

CLI-Tool zur Verwaltung von YouTube-Playlisten. Hauptziel: Automatisches Aufräumen alter Videos.

**Sprache:** Python 3.10+
**CLI Framework:** Click
**Models:** Pydantic
**Config:** pydantic-settings (mit .env Support)
**Package Management:** pyproject.toml + uv

## Architektur-Prinzipien

### CLI Commands (thin)
- Click-Commands delegieren an Klassen im selben File
- Commands nur für Argument-Parsing und Output-Formatting
- Klassen separat testbar (ohne Click durchzutesten)

### Models (Pydantic)
- Video, Playlist als Pydantic BaseModel
- Validierung und Serialisierung inklusive

### Config (pydantic-settings)
- Settings-Klasse mit .env Support
- Env-Prefix: `YT_` (z.B. `YT_DEFAULT_DAYS=30`)
- Defaults in config.py, überschreibbar via .env

### Struktur

```
yt/
  __init__.py
  cli.py              # Main entry point, command groups
  config.py           # Settings mit pydantic-settings
  models.py           # Video, Playlist (Pydantic)
  youtube.py          # YouTube Klasse + Click-Commands
  browser.py          # Playwright Klasse + Click-Commands
tests/
  test_config.py
  test_models.py
  test_youtube.py
  test_browser.py
```

## Development

### Installation

```bash
uv sync                          # Projekt und Dependencies installieren
uv sync --extra dev              # Mit Dev-Dependencies
uv run yt browser install        # Playwright Chromium installieren
```

### Testing (TDD)

```bash
uv run pytest                   # Tests ausführen
uv run pytest --cov             # Mit Coverage
uv run mypy yt/                 # Type-Checking
```

### Workflow

1. Test schreiben (rot)
2. Implementieren (grün)
3. Refactoren (sauber)

## Befehle

```bash
yt youtube playlists                      # Alle Playlisten anzeigen
yt youtube stats -p <ID>                  # Statistiken einer Playlist
yt youtube cleanup -p <ID> --days 14      # Alte Videos entfernen
yt browser codegen                        # Playwright Codegen für WL
yt browser install                        # Chromium installieren
```

## Konfiguration (.env)

```bash
YT_CREDENTIALS_FILE=credentials.json
YT_TOKEN_FILE=token.pickle
YT_DEFAULT_DAYS=14
YT_DEFAULT_PLAYLIST=PLxxx
YT_HEADLESS=false
YT_BROWSER=chromium
```

## Authentifizierung

**Methode:** OAuth2 Desktop App (nicht Service Account, nicht gcloud)

**Setup:**
1. Google Cloud Console → OAuth2 Desktop App Credentials erstellen
2. JSON als `credentials.json` speichern
3. Beim ersten Start: Browser öffnet sich für Autorisierung
4. Token wird in `token.pickle` gecacht

**Wichtig:**
- User muss als Test-User im OAuth Consent Screen hinzugefügt werden
- Keine App-Verifizierung nötig für persönliche Nutzung

## Bekannte Einschränkungen

### Watch Later (WL) ist über API gesperrt ⚠️

Google hat den API-Zugriff auf Watch Later (`WL`) und History (`HL`) deaktiviert.

**Symptom:** API gibt 0 Videos zurück, obwohl Playlist voll ist.

**Workaround:** Playwright-basierte Browser-Automatisierung

### Andere Playlisten funktionieren ✅

Alle selbst erstellten Playlisten sind voll zugänglich.

## Dateien

| Datei              | Beschreibung                            |
| ------------------ | --------------------------------------- |
| `pyproject.toml`   | Package-Config + Dependencies           |
| `yt/`              | Source-Code                             |
| `tests/`           | pytest Tests                            |
| `credentials.json` | OAuth2 Credentials (nicht committen!)   |
| `token.pickle`     | Gecachter Auth-Token (nicht committen!) |

## Geplante Features

- [x] `yt codegen` - Playwright Codegen für WL-Interaktionen
- [ ] `yt wl-cleanup` - Browser-basiertes WL-Aufräumen via Playwright
