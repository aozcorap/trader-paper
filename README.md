# Paper-Depot

Ein Spielgeld-Depot (Paper Trading) mit 10.000 $ Startkapital. Die Zielgewichte kommen aus dem 13F-Filing von Berkshire Hathaway. Ein Bot setzt die daraus berechneten Regelvorschläge automatisch um, aber nur mit Spielgeld und nur während der Börsenzeiten. Es gibt keine Verbindung zu einem Broker und keine echten Orders.

Dies ist keine Anlageempfehlung und kein Ersatz für einen zugelassenen Berater.

## Inhalt

1. [Idee](#1-idee)
2. [Herkunft: trader-skill](#2-herkunft-trader-skill)
3. [Aufbau](#3-aufbau)
4. [Wo was läuft](#4-wo-was-läuft)
5. [Regeln und Ablauf](#5-regeln-und-ablauf)
6. [Benachrichtigungen aufs Handy](#6-benachrichtigungen-aufs-handy)
7. [Installation](#7-installation)
8. [Benutzung](#8-benutzung)
9. [Dateien](#9-dateien)
10. [Einschränkungen](#10-einschränkungen)

## 1. Idee

Ausgangspunkt war die Frage, ob sich die Skills aus trader-skill sinnvoll einsetzen lassen. Dabei ging es nicht um echtes Geld, sondern um eine Testumgebung.

Die Umsetzung folgt einer einfachen, überprüfbaren Regel: Das Depot soll dieselben Gewichte haben wie Berkshires letztes 13F-Filing. Die Regel rechnet aus, wie viele Stück jeder Titel bei aktuellem Kurs haben müsste. Daraus entstehen Kauf- und Verkaufsvorschläge. Der Bot setzt diese Vorschläge um, sobald er aktiv ist. So lässt sich beobachten, wie sich eine mechanische Nachbildung entwickelt, ohne dass jemand persönlich entscheidet.

Bewusst nicht Teil des Projekts:
- echte Orders oder ein Brokerkonto
- persönliche Kauf- oder Verkaufsempfehlungen
- Stop-Loss, Haltedauer oder Gewichtung nach Risiko

## 2. Herkunft: trader-skill

Die Idee und der Ursprung der Zielgewichte stammen aus dem Projekt **[trader-skill](https://github.com/Jakeschincariol/trader-skill)** von Jake Schincariol (MIT-Lizenz). Es ist eine Sammlung von Claude-Skills, die börsenrelevante Daten aus öffentlichen Quellen auswerten. Die wichtigsten für dieses Projekt:

| Skill | Rolle hier |
| --- | --- |
| `trader-copycat` | liest das 13F-HR eines Investors bei der SEC (EDGAR) und rechnet dessen Positionen in Gewichte um. Quelle der Zielgewichte. |
| `trader-rebalance` | Rechenregel für Zielgewichte und Stückzahlen. Diese Regel ist hier übernommen. |
| `trader-budget` | Budget-Logik mit Cash-Puffer und Obergrenze pro Titel. Hier nicht umgesetzt. |
| `trader-news` | Schlagzeilen und 8-K-Meldungen zu gehaltenen Aktien. Hier nicht umgesetzt. |
| `trader-risk` | Prüfung von Orders gegen Limits. Hier nicht umgesetzt. |
| `trader-broker` | erzeugt ein Order-Ticket und verlangt eine Bestätigung. **Bewusst nicht verwendet**, weil es hier keine echten Orders gibt. |

Die übrigen Skills des Projekts (Pelosi-Tracker, Earnings-Analyst, Screener, Steuern, Preisalarme) sind für dieses Projekt nicht genutzt.

Der Zielgewicht-Stand ist ein Schnappschuss aus dem Berkshire-Filing zum 30.09.2026 (eingereicht am 16.11.2026, Accession 0001193125-26-463399, CIK 1067983). Er wurde einmal mit dem copycat-Ansatz gelesen und in `targets.csv` übernommen. Es gibt keinen automatischen Abgleich mit neuen Filings.

## 3. Aufbau

Das System besteht aus drei Teilen, die über ein Git-Repository zusammenarbeiten:

```
 ┌──────────────────────────┐      git (push/pull)       ┌──────────────────────────┐
 │  Mac (lokal)             │ ◄────────────────────────► │  GitHub (privates Repo)  │
 │  server.py  + ui.html    │                            │  GitHub Actions          │
 │  Dock-App startet beides │                            │  bot.yml  ca. 10 Min.    │
 │  Dashboard im Fenster    │                            │  führt bot_run.py aus    │
 └────────────┬─────────────┘                            └────────────┬─────────────┘
              │ HTTP                                                  │ HTTP
              ▼                                                       ▼
        Yahoo Finance (Kurse, Nachrichten)                  Yahoo Finance (Kurse)
```

- **Dashboard (lokal):** ein kleiner Python-Webserver (`server.py`, nur Standardbibliothek) auf `127.0.0.1:8765`. Er liefert die Oberfläche `ui.html` aus und stellt eine API bereit. Er liest Kurse, Nachrichten und den Verlauf, führt manuelle Orders aus und committet sie ins Repo.
- **Bot (GitHub):** `bot_run.py`, einmal pro Lauf. Er prüft `bot.json` und das Handelsfenster, setzt bei Bedarf die Regeln um, schreibt den Stand und committet ihn.
- **Repo:** speichert den gesamten Zustand (Bestand, Protokoll, Verlauf, Schalter). Es gibt keine Datenbank. Lokal und in GitHub arbeiten dieselben Dateien.
- **Dashboard-App (lokal):** `~/Claude/Paper Trading/Paper-Depot-Dashboard.app`. Sie startet den lokalen Server, falls er nicht läuft, und öffnet das Dashboard in einem eigenen Fenster ohne Tabs.

Die Oberfläche (`ui.html`) ist eine einzige Datei ohne Build-Schritt. Diagramme sind selbst gezeichnete SVGs. Die Kurse und Nachrichten holt der Server, nicht der Browser, damit keine CORS-Probleme auftreten.

## 4. Wo was läuft

| Komponente | Läuft wo | Wann | Wie gestartet |
| --- | --- | --- | --- |
| Dashboard-Server (`server.py`) | Mac | nur solange das Dashboard-Fenster offen ist; beim Schließen endet er sofort | Dock-App oder `python3 server.py` |
| Dashboard-Fenster | Mac, Chrome im App-Modus, eigenes Profil `Paper-Depot-Chrome` | bei Bedarf | Dock-App |
| Bot (`bot_run.py`) | GitHub Actions | Kette aus Läufen, etwa alle 10 Min.; im Handelsfenster handelt der Bot, außerhalb schläft die Kette bis zum nächsten Start (max. 5 Std. am Stück) | automatisch: jeder Lauf startet den nächsten, ein Wächter (alle 30 Min.) startet die Kette neu, falls sie abreißt |
| Handy-Benachrichtigung | ntfy.sh (extern), App ntfy auf dem iPhone | bei jeder Bot-Order sowie beim Öffnen und Schließen des Handelsfensters | automatisch aus `bot_run.py` und `window_notify.py` |
| Speicher des Stands | GitHub, privates Repo `aozcorap/trader-paper` | immer | automatisch über Commits |
| Kurse und Nachrichten | Yahoo Finance (extern) | bei jeder Anfrage | - |

Der lokale Server holt sich alle 60 Sekunden den Stand aus dem Repo (`git pull --rebase`). So sieht das Dashboard Änderungen des Bots, ohne dass du etwas tust.

## 5. Regeln und Ablauf

**Zielgewichte.** Die 30 Titel aus Berkshires 13F stehen mit ihrem Anteil am Portfolio in `targets.csv`. Die Gewichte werden auf 100 % normiert.

**Regelvorschlag je Titel:**

```
Ziel-Stück = floor( Gesamtwert × (Gewicht / Summe der Gewichte) / Kurs )
Differenz  = Ziel-Stück − gehaltene Stück
Differenz < 0  →  Verkauf
Differenz > 0  →  Kauf
```

**Ausführung.** Erst alle Verkäufe, dann alle Käufe. Käufe sind durch das verfügbare Bargeld begrenzt, die Stückzahl wird abgerundet.

**Bot.** Er handelt nur, wenn alle drei Bedingungen erfüllt sind:
1. `bot.json` steht auf `{"enabled": true}`.
2. Es ist ein Handelstag an der NYSE.
3. Die Uhrzeit liegt im Fenster von 15 Minuten vor Öffnung bis 15 Minuten nach Schluss. Der Schluss ist eine Vorgabe von 16:59 New York (regulär 16:00). Das Fenster ist also 9:15 bis 17:14 New York, das sind 15:15 bis 23:14 Uhr deutsch. Die deutschen Zeiten verschieben sich in den Wochen zwischen den Zeitumstellungen in den USA und in Europa um eine Stunde, das Fenster selbst bleibt in New Yorker Zeit.

Außerhalb des Fensters läuft die Kette weiter, der Bot handelt aber nicht. Jeder Lauf schläft bis zum nächsten Fensterbeginn, höchstens 5 Stunden am Stück. Danach startet ein neuer Lauf und schläft wieder.

Feiertage und frühe Schlüsse (13:00) sind in `market.py` für 2026 und 2027 eingetragen. Sie müssen jedes Jahr ergänzt werden.

**Schalter.** Bot ein- und ausschalten über den Knopf im Dashboard. Das Dashboard ändert `bot.json` und committet die Änderung. Der Bot liest den Schalter bei seinem nächsten Lauf.

**Manuelle Orders.** Kauf und Verkauf im Dashboard werden sofort ausgeführt und committet. Die Preise sind die letzten verfügbaren Kurse. Außerhalb der Börsenzeit sind das die Schlusskurse.

**Protokoll und Verlauf.** Jeder Trade landet in `trades.csv` mit Zeit, Kurs und Bargeld danach. Der Gesamtwert wird vom Bot in `equity.csv` festgehalten. Ohne laufenden Bot entsteht kein neuer Verlaufspunkt.

**Einstand und Gewinn/Verlust.** Der Einstand ist der gleitende Durchschnitt aller Käufe je Titel. Verkäufe realisieren den Gewinn oder Verlust gegenüber diesem Einstand.

## 6. Benachrichtigungen aufs Handy

Jede Order des Bots schickt eine Push-Nachricht an das iPhone, z. B. „3x AAPL zu 345.67 $ (Spielgeld)“. Dafür:

- **Dienst:** [ntfy.sh](https://ntfy.sh), kostenlos, ohne Konto. Auf dem iPhone die App **ntfy** installieren.
- **Kanal:** ein zufälliger Name, der als GitHub-Secret `NTFY_TOPIC` im Repo steht. Er ist praktisch ein Passwort. Den Namen nicht ins Repo schreiben und nicht weitergeben. In der ntfy-App muss derselbe Kanal abonniert sein.
- **Ablauf:** `bot_run.py` ruft nach jeder ausgeführten Order `notify()` auf. Fehlt das Secret, wird nichts gesendet. Schlägt der Versand fehl, läuft der Bot trotzdem weiter.
- **Nur Bot-Orders:** Manuelle Orders im Dashboard lösen keine Nachricht aus.
- **Start und Stopp des Handelsfensters:** Beim Öffnen kommt „Paper-Depot: Bot gestartet“, beim Schließen „Paper-Depot: Bot gestoppt“ mit dem nächsten Start in deutscher und New Yorker Zeit. `window_notify.py` merkt sich den Zustand in `window_state.txt` und schickt nur beim Wechsel. Der Stopp kommt beim ersten Lauf nach Fensterende, also etwa 10 Minuten später. Konnte eine Meldung nicht zugestellt werden, versucht der nächste Lauf es erneut.
- **iPhone-Einstellungen:** Unter Einstellungen → Mitteilungen → ntfy müssen Mitteilungen, Sperrbildschirm und Banner erlaubt sein. Fokus-Modus und Energiesparmodus können Pushes blockieren.
- **Kanal wechseln:** Neuen Namen als Secret setzen, z. B. mit `gh secret set NTFY_TOPIC -R aozcorap/trader-paper`, dann in der App den neuen Kanal abonnieren.

## 7. Installation

Voraussetzungen:

- macOS
- Python 3 (ohne zusätzliche Pakete). Auf dem Mac ist das über die Xcode-Kommandozeilentools vorhanden.
- Git
- Google Chrome (optional, für das eigene Fenster; ohne Chrome öffnet sich der Standardbrowser)
- Schreibzugriff auf das GitHub-Repo, wenn der Bot und das Speichern von Änderungen funktionieren sollen

**Schritt 1: Repo holen.**

```bash
git clone https://github.com/aozcorap/trader-paper.git
cd trader-paper
```

Der Ordner darf danach nicht mehr verschoben werden. Wird er verschoben, muss die App neu installiert werden (Schritt 3).

Empfohlener Ort: `~/Claude/Paper Trading/paper-repo`. Die App liegt dann direkt daneben, in `~/Claude/Paper Trading/Paper-Depot-Dashboard.app`.

**Schritt 2: Git-Identität setzen**, damit manuelle Orders committet werden können.

```bash
git config user.name "Dein Name"
git config user.email "deine@adresse.de"
```

**Schritt 3: Dock-App bauen.**

```bash
./app/install_app.sh
```

Das erstellt `Paper-Depot-Dashboard.app` im Ordner über dem Repo, also `~/Claude/Paper Trading/Paper-Depot-Dashboard.app`. Das Skript baut das Icon aus `app/icon.png`, schreibt die Startdatei mit dem Pfad dieses Ordners und den gefundenen Python-Pfad hinein, und kompiliert einen winzigen Wrapper (`app/launcher.c`), damit macOS die App startet.

**Schritt 4: In die Dock legen.** Im Finder `~/Claude/Paper Trading` öffnen und **Paper-Depot-Dashboard** in die Dock ziehen.

**Schritt 5: GitHub-Bot prüfen.** Im Repo unter **Actions** muss der Workflow „paper-bot“ aktiv sein. Die Schreibrechte für den Bot setzt die Datei `bot.yml` selbst (`permissions: contents: write`). Ein Testlauf über **Run workflow** zeigt, ob alles läuft.

## 8. Benutzung

**Dashboard öffnen:** Klick auf das Dock-Symbol. Der Server startet, das Fenster öffnet sich. Jeder Start ersetzt einen eventuell noch laufenden alten Server.

**Dashboard beenden:** Fenster schließen. Server und Chrome-Fenster der App werden dann sofort beendet. Ohne offenes Fenster läuft nichts mehr. Ob etwas läuft, siehst du mit `lsof -nP -iTCP:8765 -sTCP:LISTEN` und `pgrep -fl "server.py|Paper-Depot-Chrome"`; beide Ausgaben sollen leer sein.

**Nach Änderungen am Startskript** (`app/launch.sh`) einmal neu bauen: `bash app/install_app.sh` im Repo-Ordner. Die App hat eine eigene Kopie des Skripts.

**Ohne Dock-App:**

```bash
python3 server.py
```

Dann http://127.0.0.1:8765 im Browser öffnen. Das Terminalfenster muss offen bleiben.

**Bot ein- oder ausschalten:** Knopf „Bot einschalten“ bzw. „Bot ausschalten“ im Dashboard (grün bzw. rot).

**Alle Vorschläge übernehmen:** Knopf unten in der Karte „Regelvorschläge“. Vor der Ausführung erscheint eine Rückfrage mit der Zahl der Verkäufe und Käufe.

**Positionen:** Die Tabelle zeigt 10 Zeilen und scrollt darüber hinaus. Oben steht die Anzahl der Positionen.

**Order-Historie:** Zeigt alle Orders aus `trades.csv`, neueste zuerst, 10 pro Seite (Zurück/Vor). Zeiten werden deutsch angezeigt (Europe/Berlin, MEZ/MESZ). Die Dateien im Repo bleiben in UTC, ebenso „Letzter Lauf“ in `bot_status.json`.
- **Filter:** Assets (Checkboxen, mehrere möglich), Aktion (Kauf/Verkauf), Ergebnis (Gewinn, Verlust, nicht realisiert; beliebig kombinierbar) und Datum von/bis über einen Kalender. Heute ist im Kalender markiert. „Zurücksetzen“ löscht alle Filter.
- **Sortierung:** Klick auf eine Spaltenüberschrift sortiert auf- oder absteigend. Standard ist die neueste Order oben.
- **Zusammenfassung:** Über der Tabelle stehen realisierter Gewinn, realisierter Verlust, Netto und der aktuelle G/V offener Positionen. Sie folgen Asset-, Aktions- und Datumsfilter, nicht den Ergebnis-Checkboxen.
- **Verkäufe** zeigen Einstand und realisierten G/V. **Käufe** haben keinen eigenen realisierten G/V, „nicht realisiert“ zeigt deshalb die Käufe.

**Stand ohne Oberfläche prüfen:**

```bash
python3 paper.py status
python3 bot_run.py     # zeigt, ob der Bot an ist und ob das Fenster offen ist
```

## 9. Dateien

| Datei | Zweck |
| --- | --- |
| `paper.py` | Kern: Kurse (Yahoo), Bestand, Trades, Einstand, Rebalance-Regel, CLI (`init`, `rebalance`, `status`) |
| `dashboard.py` | Zustand des Depots, Einzelorders, „Alle übernehmen“ |
| `server.py` | lokaler Webserver (127.0.0.1:8765): API, Nachrichten, Verlauf, Git-Synchronisation |
| `ui.html` | Oberfläche (eine Datei) |
| `market.py` | NYSE-Zeiten, Feiertage, frühe Schlüsse, Handelsfenster |
| `bot_run.py` | ein Bot-Lauf: prüft Schalter und Fenster, setzt Regeln um, schreibt Status und Verlauf, schickt Benachrichtigungen |
| `.github/workflows/bot.yml` | Kette aus Läufen (jeder Lauf startet den nächsten nach ca. 9 Min. bzw. schläft bis zum Fensterbeginn), Wächter `*/30 * * * *`, committet den Stand nach jedem Lauf |
| `window_notify.py` | Start- und Stopp-Meldung per ntfy, nur beim Wechsel des Handelsfensters |
| `window_state.txt` | letzter bekannter Fensterzustand („open“ oder „closed“) |
| `app/install_app.sh` | baut die Dock-App |
| `app/launch.sh` | Startlogik: Server starten, falls nötig, Fenster öffnen |
| `app/launcher.c` | winziger Wrapper, damit macOS die App startet |
| `app/icon.png` | Icon der App |
| `targets.csv` | Zielgewichte (Berkshire 13F, Q3 2026) |
| `portfolio.csv` | aktueller Bestand; `CASH` ist das Bargeld |
| `trades.csv` | Protokoll aller Orders |
| `equity.csv` | Verlauf des Gesamtwerts (nur mit laufendem Bot) |
| `bot.json` | Bot an/aus |
| `bot_status.json` | letzter Bot-Lauf und Anzahl Orders |
| `server.log`, `*.log` | Logs (nicht im Repo) |

## 10. Einschränkungen

- **Zielgewichte veralten.** Sie kommen aus einem Quartalsbericht. Neue Berkshire-Filings werden nicht automatisch eingelesen.
- **Keine Kosten.** Gebühren, Spreads und Slippage fehlen. Jede Order wird zum angezeigten Kurs ausgeführt.
- **Keine Haltedauer, keine Risikoregeln.** Die Regel rebalanciert nur auf die Zielgewichte.
- **Verzögerte Kurse.** Yahoo liefert verzögerte und inoffizielle Daten. Die Endpunkte können sich ohne Ankündigung ändern.
- **Kette kann abreißen.** GitHub Actions kann Läufe verzögern oder verwerfen. Der Wächter startet die Kette spätestens nach 30 Minuten neu. Bricht die Kette ab, fehlen bis dahin Start- und Stopp-Meldungen, und der Bot meldet den Abriss selbst nicht.
- **Benachrichtigungen mit Grenzen.** ntfy.sh kann bei gemeinsamen GitHub-IP-Adressen mit HTTP 429 antworten. Der Versand wird wiederholt, zugestellt ist eine Meldung aber nicht garantiert.
- **Feiertage müssen gepflegt werden.** `market.py` kennt nur 2026 und 2027.
- **Verlauf nur mit Bot.** Der Gesamtwert wird nur festgehalten, wenn der Bot läuft.
- **Der Mac muss für das Dashboard eingeschaltet sein.** Der Bot läuft auch dann weiter. Das Dashboard gibt es nur lokal auf dem Mac, es gibt keine GitHub-Seite und keine Bestellung über GitHub.
- **Repo-Pfad fest verdrahtet.** Die Dock-App zeigt auf den Ordner, aus dem sie gebaut wurde (`~/Claude/Paper Trading/paper-repo`).
- **Benachrichtigungen über Dritte.** Die Nachrichten laufen über ntfy.sh. Der Inhalt sind nur Order-Daten aus dem Spielgeld-Depot.
- **Alte Artefakte.** Das claude.ai-Artefakt „Paper-Depot (Spielgeld)“ ist ein statischer Schnappschuss vom 26.12.2026 ohne Verbindung zu diesem Repo.

## Haftungshinweis

Dies ist eine Übungsumgebung mit Spielgeld. Es werden keine echten Wertpapiere gekauft oder verkauft. Für echte Anlageentscheidungen wende dich an einen zugelassenen Berater.
