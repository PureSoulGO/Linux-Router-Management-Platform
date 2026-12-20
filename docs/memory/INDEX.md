# Projektgedächtnis – Index

> Einstiegspunkt für jede neue Sitzung, egal ob Claude Code, Codex, ein anderer Agent oder ein Mensch.
> Das Gedächtnis liegt bewusst im Repository und ist unabhängig vom internen Gedächtnis eines KI-Anbieters.

## Lesereihenfolge zu Sitzungsbeginn

1. [AGENTS.md](../../AGENTS.md) (bzw. [CLAUDE.md](../../CLAUDE.md)): Regeln
2. **Dieser Index**
3. [PROJECT_STATUS.md](../PROJECT_STATUS.md): Phase, Fortschritt, Meilensteine
4. [HANDOVER.md](HANDOVER.md): letzte Übergabe und nächste Schritte
5. [CURRENT_STATE.md](CURRENT_STATE.md): Arbeiten in Arbeit, bekannte Probleme, technische Schulden
6. Bei Bedarf: [DECISIONS.md](DECISIONS.md), [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md), [RISKS.md](RISKS.md), [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md)

## Dateien des Gedächtnisses

| Datei | Inhalt | Art | Pflege |
|---|---|---|---|
| [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) | Projektziel, Zielgruppen, Rahmenbedingungen, bestätigte Kernanforderungen, Stakeholder | Fakten (stabil) | bei Auftragsänderung |
| [CURRENT_STATE.md](CURRENT_STATE.md) | aktuelle Phase, abgeschlossene Arbeiten, Arbeiten in Arbeit, bekannte Probleme (KI), technische Schulden (TD), Sicherheitserkenntnisse (SF), Annahmen | Fakten und Annahmen (getrennt) | nach jeder wesentlichen Änderung |
| [DECISIONS.md](DECISIONS.md) | kanonisches Register aller ADRs und Projektkonventionen | Entscheidungen | mit jedem ADR |
| [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | offene Fragen mit Entscheider und Frist | Fragen | laufend |
| [RISKS.md](RISKS.md) | Risikoregister mit Gegenmaßnahmen | Bewertungen | pro Phase, bei neuen Risiken sofort |
| [HANDOVER.md](HANDOVER.md) | Übergabe an die nächste Sitzung bzw. den nächsten Agenten | Protokoll | am Ende jeder Sitzung |

## Verknüpfte, nicht zum Gedächtnis gehörende Quellen

| Quelle | Zweck |
|---|---|
| [PROJECT_STATUS.md](../PROJECT_STATUS.md) | Fortschritt nach Phasen und Meilensteinen (für den Projektinhaber) |
| [REQUIREMENTS.md](../REQUIREMENTS.md) | bestätigte Anforderungen mit IDs |
| [ROADMAP.md](../../ROADMAP.md) | Phasen, Arbeitspakete, Meilensteine |
| [docs/adr/](../adr/README.md) | ausführliche Entscheidungsbegründungen |
| [docs/README.md](../README.md) | Gesamtindex der Dokumentation |

## Regeln (Kurzfassung von [AGENTS.md §11](../../AGENTS.md#11-projektgedächtnis))

- **Fakten, Annahmen und offene Fragen werden getrennt geführt.** Annahmen stehen ausdrücklich als Annahme in CURRENT_STATE, Fragen in OPEN_QUESTIONS.
- **Nichts als getestet markieren, was nicht getestet wurde.**
- **Keine Secrets**, also keine Zugangsdaten, Schlüssel, Tokens, Hostnamen oder Adressen produktiver Systeme.
- **Nicht duplizieren.** Das Gedächtnis fasst zusammen und verlinkt, es kopiert keine Fachdokumente.
- **Archivieren statt löschen.** Ungültig gewordene Einträge erhalten den Status „archiviert" mit Datum und Grund.
