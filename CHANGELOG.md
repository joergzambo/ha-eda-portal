# Änderungen

## 0.6.0 – 8. Dezember 2026

Umschalter für Tag, Monat und Jahr.

- Neue Auswahl `select.sonnenfenster_view` (Tag / Monat / Jahr), dazu blättert man jetzt auch tageweise und jahresweise
- Die Monatsauswahl heißt jetzt **Zeitraum** (`select.sonnenfenster_period`), die Tasten „Zurück“ / „Weiter“ (`button.sonnenfenster_previous` / `_next`) blättern je nach Ansicht um einen Tag, Monat oder ein Jahr. Bestehende Entitäten werden automatisch umbenannt.
- Sensoren „… gewählter Monat“ heißen „… gewählter Zeitraum“, Attribute `zeitraum` und `ansicht` statt `monat`
- Sankey-Grafiken zeigen den gewählten Zeitraum in der Legende
- Dashboard-Vorlage mit Umschalter oben: bitte neu einfügen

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
