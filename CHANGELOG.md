# Änderungen

## 0.5.0 – 8. Dezember 2026

Erste Version mit Dashboard.

- Neuer Name: **Sonnenfenster – EDA Energiegemeinschaft**, neues Logo
- Eigenverbrauchsquote und Deckungsgrad für Vormonat, laufendes Jahr, Vorjahr und die letzten 12 Monate
- Monatsauswahl mit Tasten „Vorheriger Monat“ und „Nächster Monat“ und Sensoren „… gewählter Monat“
- Energiefluss als Sankey-Grafik (`image.sonnenfenster_sankey`), Gesamtfluss mit Netzbezug (`image.sonnenfenster_sankey_total`) und Jahresübersicht (`image.sonnenfenster_sankey_year`), jeweils mit Prozentwerten für Verbrauch aus der Gemeinschaft und aus dem Netz
- Datensensor `sensor.sonnenfenster_dashboard` mit festen Entitäts-IDs, unabhängig von der Spracheinstellung
- Fertige Dashboard-Vorlage in `dashboards/sonnenfenster.yaml`
- Icon-Ordner heißt jetzt `brand/` (Logo ab Home Assistant 2026.3)
- Ausführlichere README

## 0.1.0 – 5. Dezember 2026

Erste Veröffentlichung: Sensoren für die Gemeinschaft und alle Zählpunkte, Langzeitstatistiken für das Energie-Dashboard.
