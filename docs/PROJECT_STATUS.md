# Projektstatus

> **Stand:** 2026-12-20 · **Aktive Phase:** 0 – Architecture & Project Foundation
> **Status Phase 0:** Dokumentation vollständig erstellt und geprüft. **Wartet auf Freigabe G-0 durch den Projektinhaber.**
> **Nächste Phase:** 1 – Core Platform. Sie beginnt **nicht** ohne ausdrückliche Freigabe.

## Phasenübersicht

| Phase | Name | Status | Freigabe |
|---|---|---|---|
| 0 | Architecture & Project Foundation | ✅ erstellt, Review durch Projektinhaber ausstehend | G-0 ausstehend |
| 1 | Core Platform | ⏸ nicht begonnen | – |
| 2 | Configuration Engine | ⏸ nicht begonnen | – |
| 3 | Linux Router Fundamentals | ⏸ nicht begonnen | – |
| 4 | Advanced Routing & Tunnels | ⏸ nicht begonnen | – |
| 5 | High Availability & Traffic Management | ⏸ nicht begonnen | – |
| 6 | Multi-Router Management | ⏸ nicht begonnen | – |
| 7 | Hosting Integration | ⏸ nicht begonnen | – |
| 8 | Production Readiness | ⏸ nicht begonnen | – |

## Phase 0 – Arbeitspakete

| ID | Arbeitspaket | Status |
|---|---|---|
| T-0.01 | Arbeitsordner untersuchen, Struktur anlegen | ✅ erledigt (Repository war leer) |
| T-0.02 | Systemarchitektur, Komponenten, Repository-Layout | ✅ erledigt |
| T-0.03 | Anforderungskatalog, Glossar | ✅ erledigt |
| T-0.04 | Configuration Engine, Datenmodell, PAL, Features, HA, Multi-Router | ✅ erledigt |
| T-0.05 | ADR-0001 bis ADR-0024 | ✅ erledigt (alle `Proposed`) |
| T-0.06 | Security-Konzept und Threat Model | ✅ erledigt |
| T-0.07 | API-Konzept und Integrationen | ✅ erledigt |
| T-0.08 | Installer, OS, Controller-Deployment, Backup, Updates | ✅ erledigt |
| T-0.09 | Entwicklungsprozess, Tests, Labor, Release, DoD, Lizenzierung | ✅ erledigt |
| T-0.10 | Designsystem und UX-Spezifikation | ✅ erledigt |
| T-0.11 | Monitoring, DR, Produktionsfreigabe | ✅ erledigt |
| T-0.12 | CLAUDE.md, AGENTS.md, Gedächtnis, Status, Übergabe | ✅ erledigt |
| T-0.13 | Abschlussprüfung | ✅ erledigt (Ergebnisse in [HANDOVER.md](memory/HANDOVER.md#prüfergebnisse)) |

| Meilenstein | Status |
|---|---|
| M-0.1 Kerndokumente | ✅ |
| M-0.2 Fachdokumente und ADRs | ✅ |
| M-0.3 Abschlussprüfung und Übergabe | ✅ |

## Entscheidungsstand

- 24 ADRs, alle `Proposed` ([DECISIONS.md](memory/DECISIONS.md)). Noch keiner ist `Accepted`.
- 44 offene Fragen ([OPEN_QUESTIONS.md](memory/OPEN_QUESTIONS.md)). Vor bzw. mit G-0 zu klären sind OQ-002, OQ-013 und OQ-014. Bis G-1 zusätzlich OQ-001 und OQ-039.
- 30 Risiken erfasst ([RISKS.md](memory/RISKS.md)).

## Was ausdrücklich NICHT existiert

- Kein Code, keine Builds, keine Pakete, keine Tests.
- Keine verifizierte Distributionskompatibilität.
- Keine Lizenz.
- Kein Push und kein Remote-Branch. Die Arbeit liegt als lokaler Commit vor, bis der Projektinhaber einen Push freigibt.

## Nächste Schritte

Siehe [HANDOVER.md](memory/HANDOVER.md#nächste-schritte).
