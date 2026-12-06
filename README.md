<p align="center"><img src="logo.png" alt="Sonnenfenster" width="160"></p>

# Sonnenfenster – EDA Energiegemeinschaft für Home Assistant

Inoffizielle Home-Assistant-Integration für österreichische Energiegemeinschaften (EEG, BEG, GEA), die im [EDA-Portal](https://prod.eda-portal.at/) verwaltet werden.

Die Integration meldet sich mit deinem Portal-Zugang an und liest die Daten der Gemeinschaft und aller Zählpunkte. **Sie liest nur** und ändert nichts im Portal.

> Das EDA-Portal hat keine offizielle Schnittstelle. Diese Integration nutzt dieselben Abfragen wie die Weboberfläche des Portals. Wenn das Portal geändert wird, kann sie ohne Vorwarnung aufhören zu funktionieren. Nicht von der EDA GmbH unterstützt.

## Was du bekommst

**Gerät „EEG …“ (ganze Gemeinschaft)**
- Geteilte Energie, Erzeugung, Einspeisung und Verbrauch für den letzten vollständigen Tag und den laufenden Monat
- Eigenverbrauchsquote: welcher Anteil der Erzeugung in der Gemeinschaft bleibt
- Deckungsgrad: welcher Anteil des Verbrauchs aus der Gemeinschaft kommt
- Beide Quoten zusätzlich für **Vormonat, laufendes Jahr, Vorjahr und die letzten 12 Monate** (z. B. „Eigenverbrauchsquote Vorjahr“), dazu die geteilte Energie für Jahr, Vorjahr und 12 Monate
- **Monat zum Blättern:** Die Auswahl „Monat“ (z. B. `2026-11`) und die Tasten „Vorheriger Monat“ / „Nächster Monat“ stellen ein, was alle Sensoren „… gewählter Monat“ zeigen (Quoten, geteilte Energie, Erzeugung, Verbrauch, pro Zählpunkt). Verfügbar sind alle Monate ab Jänner des Vorjahres. Karten im Dashboard lesen einfach diese Sensoren und blättern damit mit.
- Letzter vollständiger Datentag

**Ein Gerät pro Zählpunkt**
- Verbrauchszählpunkte: Bezug gesamt, aus dem Netz und aus der Gemeinschaft, dazu der Gemeinschaftsanteil in % (Monat, Vormonat, Jahr, Vorjahr, 12 Monate)
- Einspeisezählpunkte: Erzeugung, Einspeisung ins Netz und Abgabe an die Gemeinschaft, dazu der Gemeinschaftsanteil in % (gleiche Zeiträume)

**Langzeitstatistiken fürs Energie-Dashboard**

Stundenwerte aus den Viertelstundendaten, beim ersten Start rückwirkend befüllt (Standard: 60 Tage). Du findest sie im Energie-Dashboard unter Statistiken mit dem Präfix `eda_portal:`, zum Beispiel:
- `eda_portal:at00900…_bezug_netz`
- `eda_portal:at00900…_bezug_eeg`
- `eda_portal:at00900…_einspeisung_netz`
- `eda_portal:at00900…rc…_geteilt`

## Wichtig zu wissen

- **Die Daten kommen ca. einen Tag zu spät.** Die Netzbetreiber liefern die Messwerte erst am Folgetag. „Heute“ gibt es deshalb nicht, die Sensoren zeigen den letzten vollständigen Tag.
- **Fehlende Werte werden nachgeholt.** Liefert der Netzbetreiber einen Tag verspätet, wartet die Integration und schreibt die Werte später.
- **Abrufintervall:** standardmäßig alle 3 Stunden. Häufiger bringt nichts.
- **Zeitzone:** Die Integration nimmt an, dass die Zeitstempel des Portals österreichische Ortszeit sind. Wirken die Stundenwerte im Energie-Dashboard um eine Stunde verschoben, schalte in den Optionen „Portal-Zeitstempel sind UTC“ ein.
- **Eigener Benutzer:** Leg für Home Assistant am besten einen eigenen Portal-Benutzer an, statt deinen persönlichen Zugang zu verwenden.
- **Nutzungsbedingungen:** Bitte beachte die Nutzungsbedingungen des EDA-Portals. Im Zweifel frag beim EDA-Support nach, ob automatisierte, lesende Abfragen in Ordnung sind.

## Installation über HACS

1. HACS → ⋮ → **Benutzerdefinierte Repositories**
2. URL dieses Repos eintragen, Typ **Integration**
3. „Sonnenfenster – EDA Energiegemeinschaft“ herunterladen und Home Assistant neu starten
4. Einstellungen → Geräte & Dienste → **Integration hinzufügen** → „Sonnenfenster“
5. E-Mail und Passwort des Portals eingeben. Bei mehreren Gemeinschaften wählst du eine aus.

## Manuelle Installation

Den Ordner `custom_components/eda_portal` nach `config/custom_components/` kopieren und Home Assistant neu starten.

## Fehlersuche

```yaml
logger:
  logs:
    custom_components.eda_portal: debug
```

## Lizenz

MIT
