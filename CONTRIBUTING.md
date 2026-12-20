# Mitwirken

Danke für dein Interesse. Das Projekt befindet sich in **Phase 0** (Architektur und Projektfundament). Beiträge
betreffen derzeit ausschließlich die Dokumentation.

## Grundregeln

Die verbindlichen Regeln für Menschen und Coding-Agenten stehen in [AGENTS.md](AGENTS.md). Die wichtigsten:

- Keine Secrets, Standardpasswörter, produktiven Adressen oder ASNs im Repository. Für Beispiele nur Dokumentationsressourcen verwenden ([DECISIONS.md C-005](docs/memory/DECISIONS.md#verbindliche-projektkonventionen-phase-0)).
- Keine erfundenen Testergebnisse und keine ungeprüften Kompatibilitätsaussagen.
- Grundlegende Entscheidungen brauchen einen ADR ([Prozess](docs/adr/README.md)).
- Sicherheitslücken nicht öffentlich melden, sondern nach [SECURITY.md](SECURITY.md).

## Ablauf

1. Issue mit passender Vorlage anlegen (Fehler, Feature, ADR-Vorschlag) oder ein bestehendes Issue aufgreifen.
2. Branch nach [GIT_WORKFLOW.md](docs/development/GIT_WORKFLOW.md) erstellen.
3. Änderungen gemäß [CODING_STANDARDS.md](docs/development/CODING_STANDARDS.md) umsetzen. Ab Phase 1 gehören Tests nach [TEST_STRATEGY.md](docs/development/TEST_STRATEGY.md) dazu.
4. Doku, [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) und Projektgedächtnis aktualisieren.
5. Pull Request mit der [PR-Vorlage](.github/pull_request_template.md) eröffnen. Die [Definition of Done](docs/development/DEFINITION_OF_DONE.md) muss erfüllt sein.

## Sprache

- Dokumentation: Deutsch, Fachbegriffe englisch.
- Code, Bezeichner, Code-Kommentare, Commit-Messages (Conventional Commits), API-Felder: Englisch.

## Dokumentation prüfen

Relative Links in allen Markdown-Dateien prüfen (benötigt nur Python 3, keine Zusatzpakete):

```bash
python3 tools/docs/check_links.py
```

Das Skript meldet fehlende Zieldateien und fehlende Anker und endet bei Fehlern mit einem Exit-Code ungleich 0.
