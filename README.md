<p align="center"><img src="logo.png" alt="Sonnenfenster" width="160"></p>

<h1 align="center">Sonnenfenster</h1>
<p align="center"><b>EDA-Energiegemeinschaft in Home Assistant: sehen, wann der Strom geteilt wird, und den Eigenverbrauch steigern.</b></p>

<p align="center">
  <a href="https://hacs.xyz/"><img alt="HACS Custom" src="https://img.shields.io/badge/HACS-Custom-orange.svg"></a>
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-2025.6%2B-blue.svg">
  <img alt="Lizenz MIT" src="https://img.shields.io/badge/Lizenz-MIT-green.svg">
</p>

Inoffizielle Home-Assistant-Integration für österreichische Energiegemeinschaften (EEG, BEG, GEA), die im [EDA-Portal](https://prod.eda-portal.at/) verwaltet werden. Sie holt die Daten der Gemeinschaft und jedes einzelnen Zählpunkts ins eigene Home Assistant, rechnet daraus Quoten aus und zeichnet den Energiefluss.

**Sie liest nur** und ändert nichts im Portal.

<p align="center"><img src="docs/sankey-beispiel.png" alt="Beispiel: Energiefluss einer Gemeinschaft im Monat" width="720"></p>
<p align="center"><sub>Beispiel mit anonymisierten Zählpunkten: Zwei Erzeuger liefern, ein Teil bleibt in der Gemeinschaft, der Rest geht ins Netz.</sub></p>

<p align="center"><img src="docs/sankey-gesamt-beispiel.png" alt="Beispiel: Gesamtfluss inklusive Netzbezug" width="720"></p>
<p align="center"><sub>Derselbe Monat als Gesamtfluss: Mit dem Netzbezug sieht man, wie viel vom Verbrauch noch aus dem Netz kommt.</sub></p>

> **Hinweis:** Das EDA-Portal hat keine offizielle Schnittstelle. Die Integration nutzt dieselben Abfragen wie die Weboberfläche des Portals. Wenn das Portal geändert wird, kann sie ohne Vorwarnung aufhören zu funktionieren. Nicht von der EDA GmbH unterstützt, keine Gewähr.

## Wofür das Ganze?

In einer Energiegemeinschaft zählt, **wie viel vom selbst erzeugten Strom wirklich in der Gemeinschaft bleibt**. Das Portal zeigt das, aber nur dort und nur nachträglich. Mit Sonnenfenster hast du die Zahlen in Home Assistant, neben Wärmepumpe, Wallbox und Waschmaschine. So siehst du, in welchen Monaten und bei welchen Zählpunkten noch Luft nach oben ist, und kannst den Verbrauch gezielt in die sonnigen Stunden legen.

Zwei Kennzahlen stehen im Mittelpunkt:

| Kennzahl | Bedeutung | Beispiel |
|---|---|---|
| **Eigenverbrauchsquote** | Welcher Anteil der Erzeugung bleibt in der Gemeinschaft? | 141,8 kWh erzeugt, 77,4 kWh geteilt: **54,6 %** |
| **Deckungsgrad** | Welcher Anteil des Verbrauchs kommt aus der Gemeinschaft? | 1.203,2 kWh verbraucht, 77,4 kWh aus der EEG: **6,4 %** |

Die Eigenverbrauchsquote steigt, wenn mehr Verbrauch in die Erzeugungszeiten fällt. Der Deckungsgrad steigt vor allem, wenn die Gemeinschaft mehr Erzeugung bekommt.

## Was du bekommst

### Gerät „EEG …“ (ganze Gemeinschaft)

- Geteilte Energie, Erzeugung, Einspeisung, Verbrauch und Netzbezug für den **letzten vollständigen Tag** und den **laufenden Monat**
- **Eigenverbrauchsquote** und **Deckungsgrad** für Tag, Monat, Vormonat, laufendes Jahr, Vorjahr und die letzten 12 Monate
- **Tag, Monat oder Jahr zum Blättern:** Die Auswahl „Ansicht“ (`day`, `month`, `year`), die Auswahl „Zeitraum“ (z. B. `2026-12-07`, `2026-11` oder `2026`) und die Tasten „Zurück“ / „Weiter“ stellen ein, was alle Sensoren „… gewählter Zeitraum“ und die Grafiken zeigen. Verfügbar ist alles ab Jänner des Vorjahres bis gestern.
- **Dashboard-Daten:** eine Entität `sensor.sonnenfenster_dashboard`, die alle Werte des gewählten Zeitraums als Attribute bündelt
- **Energiefluss als Bild:** `image.sonnenfenster_sankey`, eine Sankey-Grafik von Erzeugern über Gemeinschaft und Netz zu den Verbrauchern
- **Jahresübersicht:** `image.sonnenfenster_sankey_year`, derselbe Energiefluss für das laufende Jahr bis gestern
- **Gesamtfluss mit Netzbezug:** `image.sonnenfenster_sankey_total`, maßstabsgetreu mit Netzbezug und Einspeisung. Sie zeigt, wie klein der Gemeinschaftsanteil im Vergleich zum gesamten Verbrauch ist.
- Letzter vollständiger Datentag

### Ein Gerät pro Zählpunkt

- **Verbrauchszählpunkte:** Bezug gesamt, aus dem Netz und aus der Gemeinschaft, dazu der Gemeinschaftsanteil in %
- **Einspeisezählpunkte:** Erzeugung, Einspeisung ins Netz und Abgabe an die Gemeinschaft, dazu der Gemeinschaftsanteil in %
- Die Anteile gibt es für Monat, Vormonat, Jahr, Vorjahr, 12 Monate und den gewählten Zeitraum

### Langzeitstatistiken fürs Energie-Dashboard

Stundenwerte aus den Viertelstundendaten, beim ersten Start rückwirkend befüllt (Standard: 60 Tage). Du findest sie im Energie-Dashboard unter Statistiken mit dem Präfix `eda_portal:`, zum Beispiel:

- `eda_portal:at00900…_bezug_netz`
- `eda_portal:at00900…_bezug_eeg`
- `eda_portal:at00900…_einspeisung_netz`
- `eda_portal:at00900…rc…_geteilt`

## Dashboard

Eine fertige Vorlage liegt in [`dashboards/sonnenfenster.yaml`](dashboards/sonnenfenster.yaml). Sie braucht nur Standardkarten von Home Assistant, keine zusätzlichen Karten aus HACS.

1. Einstellungen → Dashboards → **Dashboard hinzufügen** → neues Dashboard öffnen
2. ⋮ → **Dashboard bearbeiten** → ⋮ → **Raw-Konfigurationseditor**
3. Inhalt der Datei einfügen und speichern

Das Dashboard zeigt:

- oben die Umschalter „Tag“ / „Monat“ / „Jahr“ sowie „Zurück“, Zeitraumauswahl und „Weiter“ zum Blättern
- Eigenverbrauch und Deckungsgrad als Anzeigen (grün, gelb, rot)
- die Energiebilanz des gewählten Zeitraums
- den **Energiefluss als Sankey-Grafik** und den **Gesamtfluss inklusive Netzbezug**
- den Anteil je Zählpunkt als Tabelle mit Balken
- den Vergleich der Zeiträume (laufender Monat, Vormonat, Jahr, Vorjahr, 12 Monate)
- ganz unten die **Jahresübersicht bis jetzt** als Energiefluss-Grafik für das laufende Jahr

Die Entitäts-IDs `sensor.sonnenfenster_dashboard`, `image.sonnenfenster_sankey`, `select.sonnenfenster_month`, `button.sonnenfenster_previous_month` und `button.sonnenfenster_next_month` sind fest und hängen nicht von der Spracheinstellung ab. Eigene Karten kannst du darauf aufbauen.

## Installation

### Über HACS (empfohlen)

1. HACS → ⋮ → **Benutzerdefinierte Repositories**
2. `https://github.com/joergzambo/ha-eda-portal` eintragen, Typ **Integration**
3. „Sonnenfenster – EDA Energiegemeinschaft“ herunterladen und Home Assistant neu starten
4. Einstellungen → Geräte & Dienste → **Integration hinzufügen** → „Sonnenfenster“
5. E-Mail und Passwort des Portals eingeben. Bei mehreren Gemeinschaften wählst du eine aus.

### Manuell

Den Ordner `custom_components/eda_portal` nach `config/custom_components/` kopieren und Home Assistant neu starten.

### Aktualisieren

In HACS die Integration öffnen, ⋮ → **Neu herunterladen**, danach Home Assistant neu starten. Ein Neustart ist nötig, weil dabei auch neue Entitätstypen dazukommen können.

### Voraussetzungen

- Home Assistant 2025.6 oder neuer
- Ein Zugang zum EDA-Portal für die Gemeinschaft (E-Mail und Passwort)
- Das Logo erscheint in Home Assistant ab Version 2026.3, davor zeigt Home Assistant einen Platzhalter

## Einstellungen

Unter Geräte & Dienste → Sonnenfenster → **Konfigurieren**:

| Option | Standard | Wirkung |
|---|---|---|
| Abrufintervall | 3 Stunden | Wie oft das Portal abgefragt wird. Häufiger bringt nichts, weil die Daten nur einmal am Tag kommen. |
| Statistik beim ersten Start nachladen (Tage) | 60 | Wie weit die Langzeitstatistik beim ersten Start in die Vergangenheit befüllt wird. |
| Portal-Zeitstempel sind UTC (statt österreichischer Zeit) | aus | Nur einschalten, wenn die Stundenwerte im Energie-Dashboard um eine Stunde verschoben wirken. |

## So funktioniert es

1. Die Integration meldet sich mit deinen Zugangsdaten im Portal an und holt die Liste der Zählpunkte deiner Gemeinschaft.
2. Pro Zählpunkt fragt sie zwei Reihen ab: die **Gesamtmenge** und den **Anteil aus dem Netz**. Der Anteil der Gemeinschaft ist die Differenz.
3. Daraus entstehen Tageswerte ab Jänner des Vorjahres. Alle Kennzahlen und Zeiträume werden lokal daraus gerechnet.
4. Im Hintergrund werden Viertelstundenwerte zu Stundenwerten zusammengefasst und als Langzeitstatistik gespeichert, damit sie im Energie-Dashboard auswertbar sind.
5. Die Summen der Gemeinschaft stimmen mit dem Portal überein: Was die Erzeuger abgeben, ist genau das, was die Verbraucher aus der Gemeinschaft bekommen.

## Wichtig zu wissen

- **Die Daten kommen ca. einen Tag zu spät.** Die Netzbetreiber liefern die Messwerte erst am Folgetag. „Heute“ gibt es deshalb nicht, die Sensoren zeigen den letzten vollständigen Tag. Die Integration zeigt daher, **wann** Strom typischerweise geteilt wird, aber nicht, ob gerade jetzt geteilt wird.
- **Fehlende Werte werden nachgeholt.** Liefert der Netzbetreiber einen Tag verspätet, wartet die Integration und schreibt die Werte später.
- **Monate ohne Daten** zeigen 0 kWh und leere Quoten. Das betrifft Monate vor dem Start deiner Gemeinschaft.
- **Zeitzone:** Die Integration nimmt an, dass die Zeitstempel des Portals österreichische Ortszeit sind.
- **Eigener Benutzer:** Leg für Home Assistant am besten einen eigenen Portal-Benutzer an, statt deinen persönlichen Zugang zu verwenden.
- **Nutzungsbedingungen:** Bitte beachte die Nutzungsbedingungen des EDA-Portals. Im Zweifel frag beim EDA-Support nach, ob automatisierte, lesende Abfragen in Ordnung sind.
- **Datenschutz:** Zugangsdaten bleiben in deinem Home Assistant. Die Integration spricht nur mit dem EDA-Portal und mit keinem anderen Dienst.

## Fehlersuche

| Problem | Was hilft |
|---|---|
| Anmeldung schlägt fehl | E-Mail und Passwort im Portal prüfen. Bei geändertem Passwort fragt Home Assistant nach neuen Zugangsdaten. |
| Keine Daten für heute | Normal. Die Netzbetreiber liefern erst am Folgetag. |
| Stundenwerte um eine Stunde verschoben | Option „Portal-Zeitstempel sind UTC“ umschalten. |
| Logo fehlt | Braucht Home Assistant 2026.3. Danach Browser neu laden (Strg+F5). |
| Dashboard zeigt „Entität nicht verfügbar“ | Home Assistant neu starten und prüfen, ob `sensor.sonnenfenster_dashboard` existiert. |

Für genauere Hinweise das Protokoll einschalten:

```yaml
logger:
  logs:
    custom_components.eda_portal: debug
```

Fehler gern als [Issue](https://github.com/joergzambo/ha-eda-portal/issues) melden, am besten mit dem Protokollauszug. Bitte keine Zugangsdaten und keine Zählpunktnummern posten.

## Geplant

- Heatmap „Sonnenfenster“: Wochentag mal Uhrzeit, wann am meisten geteilt wird
- Empfehlungen für die besten Zeiten für Wärmepumpe, Waschmaschine und Wallbox
- Verknüpfung mit der eigenen PV-Anlage für Live-Werte, damit auch der Moment sichtbar wird und nicht nur der Vortag

## Entwicklung

Tests laufen mit `pytest` gegen ein echtes Home Assistant mit anonymisierten Beispieldaten. Die Prüfungen von hassfest und HACS laufen bei jedem Push über GitHub Actions.

## Lizenz

[MIT](LICENSE)
