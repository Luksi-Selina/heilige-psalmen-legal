# Telegram Ideen-Bot

Ein einfacher Telegram-Bot, der jede Nachricht, die du ihm schickst, als "Idee"
mit Zeitstempel in einer lokalen SQLite-Datenbank (`ideas.db`) speichert. Kein
externer Dienst (kein Google Sheet, kein Notion) nötig.

## Befehle

- Beliebige Textnachricht → wird gespeichert
- `/list [n]` – letzte n Ideen anzeigen (Standard 10)
- `/search <text>` – Ideen durchsuchen
- `/export` – alle Ideen als `.txt`-Datei erhalten
- `/delete <id>` – eine Idee löschen
- `/myid` – eigene Telegram User-ID anzeigen (zum Absichern nützlich)

## Einrichtung

1. **Bot bei Telegram anlegen**
   - Chat mit [@BotFather](https://t.me/BotFather) starten
   - `/newbot` senden und den Anweisungen folgen
   - Den erhaltenen Token kopieren

2. **Projekt vorbereiten**
   ```bash
   cd telegram-ideas-bot
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env
   # Token in .env eintragen: TELEGRAM_BOT_TOKEN=...
   ```

3. **Starten**
   ```bash
   export $(grep -v '^#' .env | xargs)
   python bot.py
   ```
   Der Bot läuft per Long-Polling – kein öffentlicher Server/Webhook nötig.
   Solange der Prozess läuft, reagiert der Bot auf Nachrichten.

4. **Bot absichern (empfohlen)**
   - Schreib dem Bot `/myid`, um deine Telegram User-ID zu bekommen
   - Trag sie in `.env` als `TELEGRAM_ALLOWED_USER_IDS=123456789` ein
   - Bot neu starten – ab jetzt reagiert er nur noch auf dich

## Dauerhaft laufen lassen

Für Dauerbetrieb (24/7) brauchst du eine Umgebung, die den Prozess am Laufen
hält:

- **Eigener Server/VPS/Raspberry Pi**: mit `systemd` oder `screen`/`tmux` im
  Hintergrund laufen lassen
- **Kostenloser Cloud-Host** (z. B. Railway, Fly.io, Render): Repo verbinden,
  `TELEGRAM_BOT_TOKEN` als Umgebungsvariable setzen, Start-Command
  `python bot.py`. Achtung: `ideas.db` muss auf einem persistenten Volume
  liegen, sonst gehen die Ideen bei jedem Neustart verloren – bei den meisten
  kostenlosen Free-Tiers ist das Dateisystem flüchtig, ein persistentes Volume
  kostet dort meist extra.

## Backup

`ideas.db` ist eine normale SQLite-Datei – einfach regelmäßig kopieren/sichern,
oder `/export` benutzen, um dir den kompletten Inhalt als Textdatei schicken
zu lassen.
