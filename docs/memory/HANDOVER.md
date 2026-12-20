# Übergabe (Handover)

> Übergabeprotokoll zwischen Sitzungen und Agenten. Der **neueste Eintrag steht oben**. Ältere Einträge bleiben
> als Historie erhalten. Jede Übergabe enthält: Erledigtes, Nicht-Erledigtes, Annahmen, Prüfergebnisse (nur tatsächlich
> ausgeführte), offene Entscheidungen und nächste Schritte.

---

## 2026-12-20 – Abschluss Phase 0 (Claude Code)

**Branch:** `claude/sleepy-planck-qkj03a`, nach Freigabe des Projektinhabers am 2026-12-20 in das private Repository gepusht. Kein Pull Request.
**Ergebnis:** Alle Phase-0-Dokumente sind erstellt und geprüft. Phase 0 wartet auf die Freigabe **G-0**.
**Wichtig für die nächste Sitzung:** **Nicht mit Phase 1 beginnen**, solange der Projektinhaber G-0 nicht ausdrücklich erteilt hat.

### Ausgangslage

Der Arbeitsordner war ein leeres Git-Repository (keine Commits, keine Dateien). Es wurde nichts überschrieben.
Der Repository-Root entspricht dem im Auftrag genannten `router-platform/` (C-002).

### Erledigt

- Alle Dateien aus Abschnitt 16 des Auftrags, erweitert um fachlich notwendige Dokumente (siehe Dateiübersicht).
- ADR-0001 bis ADR-0024, alle `Proposed`.
- Anforderungskatalog (227 Anforderungen mit IDs) und Roadmap (Phasen 0–8 mit Arbeitspaketen, Meilensteinen, Freigaben, Traceability).
- Abschlussprüfung (siehe Prüfergebnisse). Dabei wurden Widersprüche zwischen Fachdokumenten bereinigt und 20 neue offene Fragen sowie 10 neue Risiken übernommen.

### Nicht erledigt / bewusst nicht getan

- Kein Code, keine Builds, keine Pakete, keine Software-Tests (Phase 0).
- Keine Systempakete installiert, keine Netzwerkkonfiguration verändert.
- Kein Pull Request, kein öffentliches Repository. Der Push des Branches erfolgte erst nach ausdrücklicher Freigabe.
- Versionsangaben (Kernel, FRR, Distributionen) wurden nur recherchiert und **nicht** auf Zielsystemen verifiziert.

### Dateiübersicht

| Bereich | Dateien |
|---|---|
| Root | `CLAUDE.md`, `AGENTS.md`, `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md`, `.gitignore`, `.editorconfig` |
| `.github/` | `pull_request_template.md`, `ISSUE_TEMPLATE/` (`bug_report.md`, `feature_request.md`, `adr_proposal.md`, `config.yml`) |
| `tools/docs/` | `check_links.py` (Prüfung relativer Links und Anker) |
| `docs/` | `README.md` (Index), `PROJECT_STATUS.md`, `REQUIREMENTS.md`, `GLOSSARY.md` |
| `docs/memory/` | `INDEX.md`, `PROJECT_CONTEXT.md`, `CURRENT_STATE.md`, `DECISIONS.md`, `OPEN_QUESTIONS.md`, `RISKS.md`, `HANDOVER.md` |
| `docs/architecture/` | `SYSTEM_ARCHITECTURE.md`, `COMPONENTS.md`, `REPOSITORY_LAYOUT.md`, `CONFIGURATION_ENGINE.md`, `DATA_MODEL.md`, `PLATFORM_ABSTRACTION.md`, `NETWORK_FEATURES.md`, `HIGH_AVAILABILITY.md`, `MULTI_ROUTER.md`, `CLI.md`, `TECHNOLOGY_EVALUATION.md` |
| `docs/adr/` | `README.md`, `ADR_TEMPLATE.md`, `ADR-0001` … `ADR-0024` |
| `docs/api/` | `API_DESIGN.md`, `AGENT_PROTOCOL.md`, `TRANSFIBRE_INTEGRATION.md`, `NETBOX_INTEGRATION.md` |
| `docs/security/` | `THREAT_MODEL.md`, `AUTHENTICATION.md`, `AUTHORIZATION.md`, `AGENT_SECURITY.md`, `PRIVILEGE_SEPARATION.md`, `SECRETS_MANAGEMENT.md`, `AUDIT_LOGGING.md`, `SECURITY_CHECKLIST.md` |
| `docs/deployment/` | `INSTALLER_DESIGN.md`, `OS_COMPATIBILITY.md`, `CONTROLLER_DEPLOYMENT.md`, `BACKUP_RECOVERY.md`, `UPDATE_STRATEGY.md` |
| `docs/development/` | `CODING_STANDARDS.md`, `GIT_WORKFLOW.md`, `TEST_STRATEGY.md`, `LAB_ENVIRONMENT.md`, `RELEASE_PROCESS.md`, `DEFINITION_OF_DONE.md`, `LICENSING.md` |
| `docs/frontend/` | `DESIGN_SYSTEM.md`, `UX_SPECIFICATION.md` |
| `docs/operations/` | `MONITORING.md`, `DISASTER_RECOVERY.md`, `PRODUCTION_READINESS.md` |

Gegenüber der Vorgabe ergänzt: `REPOSITORY_LAYOUT.md`, `NETWORK_FEATURES.md`, `CLI.md`, `TECHNOLOGY_EVALUATION.md`,
`AGENT_PROTOCOL.md`, `NETBOX_INTEGRATION.md`, `PRIVILEGE_SEPARATION.md`, `AUDIT_LOGGING.md`, `CONTROLLER_DEPLOYMENT.md`,
`LAB_ENVIRONMENT.md`, `LICENSING.md`, `memory/RISKS.md`, `docs/README.md`, `tools/docs/check_links.py`.
Insgesamt 91 Dateien, rund 15.000 Zeilen.

### Prüfergebnisse

Alle Prüfungen wurden am 2026-12-20 tatsächlich ausgeführt.

| Prüfung | Methode | Ergebnis |
|---|---|---|
| Vollständigkeit der Struktur | Abgleich mit Abschnitt 16 des Auftrags | alle geforderten Dateien vorhanden, keine leeren Platzhalter |
| Relative Links und Anker | `python3 tools/docs/check_links.py` | 0 Fehler (nach Korrekturen) |
| ADR-Gliederung | Skript: alle 11 Pflichtabschnitte, Status | alle 24 ADRs vollständig, alle `Proposed` |
| Roadmap-Abdeckung | Skript: jede REQ-ID in einem Arbeitspaket der Phasen 1–8, sonst Phase 0 oder Querschnitt | lückenlos (7 Lücken gefunden und geschlossen) |
| Beispieldaten | Skript: IPv4-Adressen und ASNs gegen Dokumentations- und private Bereiche | keine Abweichung |
| Secrets | Muster-Suche (Passwörter, private Schlüssel) | keine Funde |
| Widersprüche | gezielte Abgleiche (Sockets, Helper-Operationen, Zustände, Timeouts, Zertifikatslaufzeiten, Ports, TLS, Sessions, ID-Schemata, CLI-Kommandos) | bereinigt, siehe unten |

**Bei der Prüfung bereinigte Widersprüche:**

1. **Local-Mode-Socket:** Ein Dokument ließ den Controller über `agent.sock` zu, ein anderes schlug ein getrenntes Socket vor. Vereinheitlicht auf ein getrenntes `agent-ctrl.sock` (C-013).
2. **Helper-Operation:** `ConfirmGuardArm` vs. `ConfirmDeadlineArm`. Vereinheitlicht auf `ConfirmDeadlineArm`/`ConfirmDeadlineDisarm`.
3. **Reboot während `pending-confirm`:** Die Systemarchitektur sprach nur von abgelaufenen Deadlines. Angeglichen an ADR-0012: Eine `pending-confirm`-Revision überlebt keinen Neustart (C-010).
4. **Agent-Privilegien:** „Netlink nur lesend" war zu ungenau. Privilegierte Lesezugriffe laufen über Helper-Leseoperationen ([OQ-026](OPEN_QUESTIONS.md#oq-026)).
5. **Vertrauensgrenzen:** TB5 (HA-Sync-Link) ergänzt, Verweis auf TB-INT, TB-SC und TB-PHY aus dem Threat Model.
6. **CLI-Kommandos:** In Fachdokumenten referenzierte Kommandos fehlten in [CLI.md](../architecture/CLI.md) bzw. waren anders benannt. Ergänzt und vereinheitlicht.
7. **ID-Kollisionen:** `R-n` (Definition of Ready) kollidierte mit dem Risikoregister, `G-n` (Coding Standards) mit den Phasenfreigaben. Umbenannt in `DoR-n` bzw. `CS-n`.
8. **Fehlender Pfad:** C-007 um das Installer-Verzeichnis ergänzt.

**Bekannte verbleibende Unschärfen** (keine Widersprüche, aber vor der Umsetzung festzulegen): die Aufbewahrungsgrenzen
im Agent ([OQ-041](OPEN_QUESTIONS.md#oq-041)) und die Lizenzangabe für das Icon-Set lucide (ISC laut Recherche, Auftrag nennt MIT;
in [DESIGN_SYSTEM.md](../frontend/DESIGN_SYSTEM.md) als „vor Übernahme prüfen" markiert).

### Zur Freigabe vorgelegte Kernentscheidungen

Diese Entscheidungen prägen alle Folgephasen. Empfehlung: zusammen mit G-0 auf `Accepted` setzen oder gezielt ändern.

| # | Entscheidung | ADR |
|---|---|---|
| 1 | Modulares Monorepo, Go für alle Backend-Komponenten, React/TypeScript für das UI | 0001, 0002, 0014 |
| 2 | Linux-Kernel als Data Plane, FRRouting, nftables mit eigenen `rp_*`-Tabellen, Netlink statt Shell | 0003–0006 |
| 3 | Controller-Agent-Architektur mit **ausgehender** gRPC/mTLS-Verbindung des Agents. Router sind autonom, Standalone nutzt dieselbe Agent-API. | 0008, 0009 |
| 4 | PostgreSQL zentral, SQLite lokal. Standalone-Datenbank wird per Spike geklärt ([OQ-003](OPEN_QUESTIONS.md#oq-003)). | 0010 |
| 5 | Deklaratives Modell als einzige Quelle. Commit Confirmed **lokal** mit unabhängiger Rückfallsicherung. Journal mit Kompensationen, keine behauptete Atomarität. | 0011, 0012, 0022 |
| 6 | Privilege Separation: nur `rp-helper` privilegiert, mit festem Operationskatalog und ohne generische Befehlsausführung | 0013 |
| 7 | keepalived und conntrackd für HA (VRRP allein gilt nicht als HA). Router-Dienste nativ unter systemd, Controller optional per Docker Compose. | 0015, 0016 |
| 8 | Mandantentrennung mit eindeutigem Ressourcenbesitz. Das TransFibre-Panel ist nur ein eingeschränkter API-Client. IPAM-Autorität pro Präfix-Pool. | 0021, 0023 |
| 9 | Signierte DEB-Pakete und eigenes APT-Repository, SemVer im Lockstep, Kanäle stable/beta/nightly | 0020 |
| 10 | Lizenz: **keine Festlegung**. Der Projektinhaber entscheidet. GPL-Komponenten nur als separate Prozesse. | 0024 |

### Offene Entscheidungen mit Priorität

Vollständige Liste: [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) (OQ-001 bis OQ-044).

| Wann | Fragen |
|---|---|
| **Mit G-0** (blockiert Phase 1) | [OQ-002](OPEN_QUESTIONS.md#oq-002) Lizenz-Grundrichtung, [OQ-013](OPEN_QUESTIONS.md#oq-013) CI und Signierschlüssel, [OQ-014](OPEN_QUESTIONS.md#oq-014) Mandantenmodell |
| Bis G-1 | [OQ-001](OPEN_QUESTIONS.md#oq-001) Name und Branding, [OQ-039](OPEN_QUESTIONS.md#oq-039) Beitragsmodell |
| In Phase 1 (Spikes) | [OQ-003](OPEN_QUESTIONS.md#oq-003) Standalone-DB, [OQ-007](OPEN_QUESTIONS.md#oq-007) SQLite-Treiber, [OQ-015](OPEN_QUESTIONS.md#oq-015) Zielskalierung, [OQ-025](OPEN_QUESTIONS.md#oq-025)/[OQ-026](OPEN_QUESTIONS.md#oq-026) Helper-Rechte, [OQ-034](OPEN_QUESTIONS.md#oq-034)/[OQ-035](OPEN_QUESTIONS.md#oq-035) Bundle-Verschlüsselung und Schlüsselrotation, [OQ-038](OPEN_QUESTIONS.md#oq-038) privilegierte CI-Runner |

### Wichtigste Risiken

Vollständiges Register: [RISKS.md](RISKS.md) (R-001 bis R-030).

| Risiko | Gegenmaßnahme |
|---|---|
| R-001 Teilanwendung über mehrere Dienste | Journal, Kompensationen, explizite Fehlerzustände, Kill-Tests an jedem Schritt |
| R-002 Lockout des Managements | Lokales Commit Confirmed mit Rückfallsicherung, Lockout-Erkennung, Management-Interface `external` |
| R-004/R-022 Netzwerkmanager, cloud-init und fremde Firewall-Ketten übersteuern die Plattform | PAL-Erkennung, Interface Ownership, Übernahme nur nach Bestätigung, Reboot-Tests |
| R-007 BGP-Route-Leaks | RFC-8212-Verhalten, Max-Prefix, RPKI, Vier-Augen-Prinzip für Export-Policies, Leak-Tests |
| R-020 Umfang (Scope Creep) | Strikte Phasen, Reifegrade, Priorisierung |
| R-021 Kompromittierter Controller | Rate-Limits und Vier-Augen-Prinzip für Flotten-Deployments, KMS/HSM, lokaler Management-Freeze |

### Nächste Schritte

1. **Projektinhaber:** Kernentscheidungen prüfen. ADRs gezielt auf `Accepted` setzen oder Änderungen anfordern. OQ-002, OQ-013 und OQ-014 beantworten. G-0 erteilen oder verweigern.
2. **Projektinhaber:** Branch `claude/sleepy-planck-qkj03a` prüfen und bei Bedarf selbst nach `main` übernehmen. Das ist bewusst nicht durch den Agenten erfolgt.
3. **Nach G-0 (nächster Agent):** Phase 1 mit M-1.1 (T-1.01, T-1.02) beginnen: Go-Modul, Struktur, CI-Gerüst. Vorher [ROADMAP.md, Phase 1](../../ROADMAP.md#phase-1--core-platform) und die freigegebenen ADRs lesen.
4. **Laufend:** Jede Statusänderung eines ADR im selben Commit in [DECISIONS.md](DECISIONS.md) nachziehen. Diese Übergabe nach jeder Sitzung fortschreiben.
