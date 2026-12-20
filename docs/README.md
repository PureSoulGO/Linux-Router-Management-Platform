# Dokumentationsindex

> Alle Dokumente sind in Phase 0 entstanden und beschreiben **geplante** Lösungen. Entscheidungen sind `Proposed`,
> bis der Projektinhaber sie freigibt ([DECISIONS.md](memory/DECISIONS.md)).

## Konventionen

- Sprache Deutsch, Fachbegriffe englisch ([DECISIONS.md C-001](memory/DECISIONS.md#verbindliche-projektkonventionen-phase-0)).
- Jedes Dokument nennt oben seinen Status und seine maßgeblichen Quellen.
- Bei Widerspruch gilt: **ADR > Fachdokument > Zusammenfassung** (z. B. README oder CLAUDE.md).
- Nur relative Links, geprüft mit `python3 tools/docs/check_links.py`.
- IDs: siehe [DECISIONS.md C-004](memory/DECISIONS.md#verbindliche-projektkonventionen-phase-0).

## Überblick und Steuerung

| Dokument | Inhalt |
|---|---|
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | aktueller Stand, Phasen- und Meilensteinfortschritt |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Anforderungskatalog mit IDs |
| [GLOSSARY.md](GLOSSARY.md) | Begriffe |
| [../ROADMAP.md](../ROADMAP.md) | Phasen 0–8, Arbeitspakete, Meilensteine, Traceability |
| [memory/INDEX.md](memory/INDEX.md) | Projektgedächtnis (Kontext, Zustand, Entscheidungen, Fragen, Risiken, Übergabe) |

## Architektur – [architecture/](architecture/SYSTEM_ARCHITECTURE.md)

| Dokument | Inhalt |
|---|---|
| [SYSTEM_ARCHITECTURE.md](architecture/SYSTEM_ARCHITECTURE.md) | Leitprinzipien, Planes, Rollen, Vertrauensgrenzen, zentrale Abläufe |
| [COMPONENTS.md](architecture/COMPONENTS.md) | die 12 Komponenten im Detail, systemd-Units |
| [REPOSITORY_LAYOUT.md](architecture/REPOSITORY_LAYOUT.md) | Zielstruktur des Monorepos |
| [CONFIGURATION_ENGINE.md](architecture/CONFIGURATION_ENGINE.md) | Zustände, Validierung, Commit Confirmed, Journal, Recovery, Drift |
| [DATA_MODEL.md](architecture/DATA_MODEL.md) | Konfigurationsmodell, Controller- und Agent-Datenbank |
| [PLATFORM_ABSTRACTION.md](architecture/PLATFORM_ABSTRACTION.md) | Distributionsadapter, Capability Detection, Interface Ownership |
| [NETWORK_FEATURES.md](architecture/NETWORK_FEATURES.md) | Feature-Katalog, Modulschnittstelle, Erweiterungen |
| [HIGH_AVAILABILITY.md](architecture/HIGH_AVAILABILITY.md) | VRRP, conntrackd, Präfix-Zuständigkeit, Split-Brain |
| [MULTI_ROUTER.md](architecture/MULTI_ROUTER.md) | Gruppen, Vorlagen, Orchestrierung, Offline-Router |
| [CLI.md](architecture/CLI.md) | `rpctl` |
| [TECHNOLOGY_EVALUATION.md](architecture/TECHNOLOGY_EVALUATION.md) | Bewertung des Technologie-Stacks |

## Entscheidungen – [adr/](adr/README.md)

ADR-0001 bis ADR-0024 mit Prozess und Vorlage. Das Kurzregister steht in [memory/DECISIONS.md](memory/DECISIONS.md).

## API und Integrationen – api/

| Dokument | Inhalt |
|---|---|
| [API_DESIGN.md](api/API_DESIGN.md) | REST-API-Konventionen, Fehler, Jobs, Webhooks, WebSocket |
| [AGENT_PROTOCOL.md](api/AGENT_PROTOCOL.md) | gRPC Agent↔Controller, IPC Agent↔Helper |
| [TRANSFIBRE_INTEGRATION.md](api/TRANSFIBRE_INTEGRATION.md) | Hosting-Panel-Integration und Produktabbildung |
| [NETBOX_INTEGRATION.md](api/NETBOX_INTEGRATION.md) | NetBox und IPAM-Autorität |

## Sicherheit – security/

| Dokument | Inhalt |
|---|---|
| [THREAT_MODEL.md](security/THREAT_MODEL.md) | Bedrohungsmodell |
| [AUTHENTICATION.md](security/AUTHENTICATION.md) | Anmeldung, MFA, Sessions, Tokens, Notfallzugang |
| [AUTHORIZATION.md](security/AUTHORIZATION.md) | RBAC, Scopes, Mandanten, Vier-Augen-Prinzip |
| [AGENT_SECURITY.md](security/AGENT_SECURITY.md) | PKI, Enrollment, Rotation, Revocation |
| [PRIVILEGE_SEPARATION.md](security/PRIVILEGE_SEPARATION.md) | Prozessmodell, Helper-Operationskatalog, Hardening |
| [SECRETS_MANAGEMENT.md](security/SECRETS_MANAGEMENT.md) | Secrets, Verschlüsselung, Maskierung |
| [AUDIT_LOGGING.md](security/AUDIT_LOGGING.md) | Audit Engine |
| [SECURITY_CHECKLIST.md](security/SECURITY_CHECKLIST.md) | Prüflisten |

## Deployment – deployment/

| Dokument | Inhalt |
|---|---|
| [INSTALLER_DESIGN.md](deployment/INSTALLER_DESIGN.md) | Installer, Ersteinrichtung, Uninstall |
| [OS_COMPATIBILITY.md](deployment/OS_COMPATIBILITY.md) | Distributionen und Verifikationsstatus |
| [CONTROLLER_DEPLOYMENT.md](deployment/CONTROLLER_DEPLOYMENT.md) | nativ und per Docker Compose/Portainer |
| [BACKUP_RECOVERY.md](deployment/BACKUP_RECOVERY.md) | Backups und Wiederherstellung |
| [UPDATE_STRATEGY.md](deployment/UPDATE_STRATEGY.md) | Updates, Migrationen, Kompatibilität |

## Entwicklung – development/

| Dokument | Inhalt |
|---|---|
| [CODING_STANDARDS.md](development/CODING_STANDARDS.md) | Code-Regeln |
| [GIT_WORKFLOW.md](development/GIT_WORKFLOW.md) | Branches, Commits, Reviews |
| [TEST_STRATEGY.md](development/TEST_STRATEGY.md) | Testarten und Umgebungen |
| [LAB_ENVIRONMENT.md](development/LAB_ENVIRONMENT.md) | Proxmox-Labor |
| [RELEASE_PROCESS.md](development/RELEASE_PROCESS.md) | Releases, Signaturen, Supply Chain |
| [DEFINITION_OF_DONE.md](development/DEFINITION_OF_DONE.md) | DoD und DoR |
| [LICENSING.md](development/LICENSING.md) | Lizenzoptionen und Drittlizenzen |

## Frontend – frontend/

| Dokument | Inhalt |
|---|---|
| [DESIGN_SYSTEM.md](frontend/DESIGN_SYSTEM.md) | Gestaltungsprinzipien, Tokens, Komponenten |
| [UX_SPECIFICATION.md](frontend/UX_SPECIFICATION.md) | Navigation, Ansichten, Workflows |

## Betrieb – operations/

| Dokument | Inhalt |
|---|---|
| [MONITORING.md](operations/MONITORING.md) | Metriken, Alarmierung, Logs |
| [DISASTER_RECOVERY.md](operations/DISASTER_RECOVERY.md) | DR-Szenarien und Runbooks |
| [PRODUCTION_READINESS.md](operations/PRODUCTION_READINESS.md) | Produktionsfreigabekriterien |
