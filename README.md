# Paper-Depot

Ein Spielgeld-Depot (Paper Trading) mit 10.000 $ Start, das sich an den Positionen von Berkshire Hathaway orientiert. Ein Bot setzt die Regelvorschläge automatisch um, aber nur mit Spielgeld und nur während der Börsenzeiten. Es gibt keine Verbindung zu einem Broker. Dies ist keine Anlageempfehlung.

## Herkunft

Die Idee kommt aus dem Projekt **[trader-skill](https://github.com/Jakeschincariol/trader-skill)** von Jake Schincariol (MIT-Lizenz). Dieses Projekt enthält elf Claude-Skills, die börsenrelevante Daten aus öffentlichen Quellen auswerten, unter anderem:

- **trader-copycat**: liest das 13F-HR-Filing eines Investors bei der SEC (EDGAR) und rechnet dessen Portfolio in Gewichte um. Dies ist die Quelle der Zielgewichte hier.
- **trader-news**: beobachtet Schlagzeilen und 8-K-Meldungen zu gehaltenen Aktien.
- **trader-budget**: teilt ein Budget auf Positionen auf, hält einen Cash-Puffer und begrenzt jede Einzelaktie.
- **trader-risk**: prüft Orders gegen Limits.
- **trader-broker**: erzeugt ein Order-Ticket und verlangt eine ausdrückliche Bestätigung. Dieser Skill wird hier **nicht** verwendet, weil es keine echten Orders gibt.

Von den übrigen Skills (Pelosi-Tracker, Analyst, Screener, Steuern, Preisalarme, Rebalancer) wird hier nur die Rechenregel des Rebalancers übernommen.

## Was das Projekt tut

1. **Zielgewichte:** Die Positionen aus Berkshire Hathaways 13F-HR zum 30.09.2026 (eingereicht am 16.11.2026, Accession 0001193125-26-463399), auf 100 % normiert. Insgesamt 30 Titel. Die Datei ist `targets.csv`. LEN.B wird als LEN-B geführt, weil Yahoo diese Schreibweise verwendet.
2. **Regelvorschläge:** Für jede Aktie wird die Zielanzahl berechnet: `floor(Gesamtwert × (Gewicht / Summe der Gewichte) / Kurs)`. Die Differenz zur gehaltenen Stückzahl ergibt Kauf oder Verkauf.
3. **Ausführung:** erst alle Verkäufe, dann alle Käufe, begrenzt durch das Bargeld. Dieselbe Regel gilt im Dashboard (Button „Alle Vorschläge übernehmen“, mit Rückfrage) und im Bot.
4. **Kurse und Nachrichten:** Yahoo Finance, öffentliche Endpunkte ohne Schlüssel. Die Kurse sind verzögert (bis etwa 15 Minuten, je nach Titel) und außerhalb der Börsenzeit die letzten Schlusskurse.
5. **Bot:** läuft in GitHub Actions alle 15 Minuten, aber nur von Montag bis Freitag und nur im Handelsfenster (siehe unten). Er handelt nur, wenn `bot.json` auf `{"enabled": true}` steht.

## Dateien

| Datei | Zweck |
| --- | --- |
| `paper.py` | Kern: Preise (Yahoo), Portfolio, Trades, Einstand, Rebalance-Regel, CLI (`init`, `rebalance`, `status`) |
| `dashboard.py` | Zustand des Depots, einzelne Orders, „Alle übernehmen“ |
| `server.py` | Lokaler Webserver (127.0.0.1:8765): API, Nachrichten, Verlauf, Synchronisation mit Git |
| `ui.html` | Oberfläche (eine Datei, ohne Build-Schritt) |
| `market.py` | Börsenzeiten: NYSE 9:30 bis 16:00 New York, Feiertage, frühe Schlüsse, Handelsfenster |
| `bot_run.py` | Einmaliger Bot-Lauf: prüft `bot.json` und das Fenster, setzt Regeln um, schreibt `bot_status.json` und `equity.csv` |
| `.github/workflows/bot.yml` | Zeitplan in GitHub: `*/15 13-21 * * 1-5` (UTC), committet den Stand nach jedem Lauf |
| `targets.csv` | Zielgewichte (Berkshire 13F, Q3 2026) |
| `portfolio.csv` | Aktueller Bestand (`CASH` ist das Bargeld) |
| `trades.csv` | Protokoll aller Orders |
| `equity.csv` | Verlauf des Gesamtwerts (nur wenn der Bot läuft) |
| `bot.json` | An/aus |
| `bot_status.json` | Letzter Lauf und Anzahl Orders |

## Handelsfenster

Der Bot handelt nur von **30 Minuten vor Börsenöffnung bis 30 Minuten nach Börsenschluss**, an Handelstagen. Außerhalb dieses Fensters startet der Bot, beendet sich aber sofort, ohne etwas zu tun. Feiertage und frühe Schlüsse sind in `market.py` für 2026 und 2027 eingetragen. Die Liste muss jedes Jahr ergänzt werden.

## Benutzung

Dashboard starten (lokal, der Server muss dafür laufen):

```bash
cd paper-repo
python3 server.py
```

Dann http://127.0.0.1:8765 im Browser öffnen. Auf dem Mac gibt es zusätzlich eine App „Paper-Depot“, die den Server startet und die Seite öffnet.

Bot ein- oder ausschalten: über den Knopf im Dashboard. Das Dashboard ändert `bot.json` und committet die Änderung. Manuelle Orders werden ebenfalls automatisch committet und gepusht. Dafür muss Git auf dem Rechner `user.name` und `user.email` kennen.

Der Dashboard-Server holt sich alle 60 Sekunden den Stand aus dem Repo (`git pull --rebase`), damit er die Änderungen des Bots sieht.

Tests ohne Börse oder ohne Bot:

```bash
python3 bot_run.py       # prüft Bot-Schalter und Handelsfenster
python3 paper.py status  # Stand im Terminal
```

## Einschränkungen

- Die Zielgewichte stammen aus einem Quartalsbericht. Sie sind nicht aktuell, sobald Berkshire neu meldet.
- Die Regel hat keine Haltedauer, keine Gebühren, keinen Spread und keinen Slippage. Ein Kauf und Verkauf wird zum Kurs ausgeführt, der beim Lauf gilt.
- Die Kurse sind verzögert und nicht als Echtzeit zu verstehen.
- Yahoo-Endpunkte sind inoffiziell und können sich ändern.
- GitHub Actions kann Läufe verzögern.
- Der Verlauf des Depotwerts (`equity.csv`) wird nur gefüllt, wenn der Bot läuft.
- Die Regel ist mechanisch. Sie trifft keine Anlageentscheidung und gibt keine persönliche Empfehlung.

## Haftungshinweis

Dies ist eine Übungsumgebung mit Spielgeld. Es werden keine echten Wertpapiere gekauft oder verkauft. Für echte Anlageentscheidungen wende dich an einen zugelassenen Berater.
