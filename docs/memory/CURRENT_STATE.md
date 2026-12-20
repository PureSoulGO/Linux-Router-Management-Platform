# Aktueller Zustand (Projektgedächtnis)

> **Stand:** 2026-12-20 · **Aktive Phase:** 0 – Architecture & Project Foundation · **Phasenstatus:** abgeschlossen, wartet auf Freigabe G-0
> Fortschritt nach Meilensteinen: [PROJECT_STATUS.md](../PROJECT_STATUS.md)

## 1. Fakten

### Abgeschlossene Arbeiten

| Datum | Arbeit | Ergebnis |
|---|---|---|
| 2026-12-20 | Arbeitsordner untersucht | Leeres Git-Repository (keine Commits, keine Dateien). Es wurde nichts überschrieben. |
| 2026-12-20 | Phase-0-Dokumentation erstellt (T-0.01 bis T-0.13) | Siehe Dateiübersicht in [HANDOVER.md](HANDOVER.md#dateiübersicht). |
| 2026-12-20 | Link-Prüfwerkzeug `tools/docs/check_links.py` | Prüft relative Links und Anker. Letzter Lauf: siehe [HANDOVER.md](HANDOVER.md#prüfergebnisse). |

### In Arbeit

| Aufgabe | Agent / Branch | Seit |
|---|---|---|
| – | – | – |

### Abgeschlossene, aber nicht verifizierte Inhalte

- Alle Versionsangaben zu Distributionen, Kernels und FRR stammen aus Recherche (Stand 2026-12) und sind **nicht auf Zielsystemen verifiziert**.
- Keine Software, keine Tests. Kein Inhalt dieses Repositorys ist „getestet".

## 2. Annahmen (nicht bestätigt)

| ID | Annahme | Prüfen bis |
|---|---|---|
| A-001 | Der Repository-Root entspricht dem im Auftrag genannten Ordner `router-platform/` ([DECISIONS.md C-002](DECISIONS.md#verbindliche-projektkonventionen-phase-0)). | G-0 |
| A-002 | Dokumentationssprache Deutsch, Code und Bezeichner Englisch (C-001). | G-0 |
| A-003 | Planungsgröße 500 Router pro Controller ([OQ-015](OPEN_QUESTIONS.md#oq-015)). | M-1.1 |
| A-004 | GitHub Actions steht als CI zur Verfügung ([OQ-013](OPEN_QUESTIONS.md#oq-013)). | G-1 |
| A-005 | Für das Labor steht eine Proxmox-Umgebung mit isolierbaren Bridges zur Verfügung ([OQ-019](OPEN_QUESTIONS.md#oq-019)). | M-1.5 |

## 3. Bekannte Probleme (KI)

| ID | Problem | Status |
|---|---|---|
| – | Keine bekannten Probleme. | – |

## 4. Technische Schulden (TD)

| ID | Schuld | Status |
|---|---|---|
| TD-001 | Die Anker-Prüfung in `tools/docs/check_links.py` bildet GitHubs Slug-Algorithmus nur näherungsweise nach. Bei Sonderzeichen in Überschriften sind Abweichungen möglich. | offen, niedrig |
| TD-002 | Die Traceability Anforderung → Arbeitspaket wird noch manuell gepflegt. Ein automatischer Prüfschritt ist für T-1.02 geplant. | offen |

## 5. Sicherheitsrelevante Erkenntnisse (SF)

| ID | Erkenntnis | Konsequenz |
|---|---|---|
| SF-001 | libnftables und andere GPL-Bibliotheken dürfen nicht per cgo gelinkt werden, solange die Projektlizenz offen ist. Sonst drohen Lizenzpflichten für das Gesamtprodukt. | [ADR-0005](../adr/ADR-0005-nftables-firewall-engine.md), [ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md), [OQ-008](OPEN_QUESTIONS.md#oq-008) |
| SF-002 | cloud-init kann die Netzwerkkonfiguration beim Boot neu rendern und damit Zustände der Plattform überschreiben. | Erkennung im Preflight, [PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md), R-004 |
| SF-003 | Die Agent-initiierte Verbindung vermeidet eingehende Management-Ports auf Routern und verkleinert die Angriffsfläche. | [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md) |
| SF-004 | Commit Confirmed hängt von der Verfügbarkeit des Agents ab. Eine unabhängige Rückfallsicherung ist nötig, damit ein abgestürzter Agent keinen Lockout verursacht. | [OQ-006](OPEN_QUESTIONS.md#oq-006), R-002 |

## 6. Archiv

Ungültig gewordene Einträge werden hierher verschoben, mit Datum und Grund. Aktuell gibt es keine.
