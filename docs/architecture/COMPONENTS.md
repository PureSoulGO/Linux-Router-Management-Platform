# Komponenten

> **Status:** Entwurf (Phase 0). Basiert auf ADR-0001, ADR-0008, ADR-0009, ADR-0013 und ADR-0016 (alle `Proposed`).
> **Maßgeblich bei Widersprüchen:** die ADRs und [DECISIONS.md](../memory/DECISIONS.md).
> **Überblick:** [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) (Planes, Rollen, Vertrauensgrenzen TB1–TB4).

Dieses Dokument beschreibt die zwölf Komponenten aus [REQ-ARCH-002](../REQUIREMENTS.md) im Einzelnen. Die
Komponenten werden auf **wenige Prozesse** abgebildet (Prinzip P7). Die meisten „Engines“ sind Go-Module in
`rp-controller` oder `rp-agent`, keine eigenen Dienste. Pfade, Ports und Binary-Namen sind provisorisch
(C-003, C-007, C-008, [OQ-001](../memory/OPEN_QUESTIONS.md#oq-001), [OQ-010](../memory/OPEN_QUESTIONS.md#oq-010)).

## 1. Prozess- und Socket-Übersicht

| Prozess | Benutzer | Lauscht auf | Verbindet sich zu |
|---|---|---|---|
| `rp-controller` | `rp-controller` | `8443/tcp` (HTTPS: Web-UI, REST, WebSocket), `9443/tcp` (gRPC/mTLS für Agents) | PostgreSQL bzw. SQLite (Local Mode), VictoriaMetrics/vmagent, Webhook-Ziele, Integrationen, im Local Mode `agent-ctrl.sock` |
| `rp-agent` | `rp-agent` | `/run/router-platform/agent.sock` (rpctl, Gruppe `rp-admin`), `/run/router-platform/agent-ctrl.sock` (nur Standalone, Vorschlag) | Controller `9443/tcp` (ausgehend), `helper.sock`, Netlink (lesend), journald |
| `rp-helper` | `root` (eingeschränkte Capabilities) | `/run/router-platform/helper.sock` (0660 `root:rp-agent`) | Netlink, nftables, FRR (`frr-reload.py`, `vtysh` nur feste Kommandos), systemd (D-Bus), feste Konfigurationsdateien |
| `rpctl` | aufrufender Benutzer | – | `agent.sock` (lokal) oder REST-API `8443/tcp` (remote) |
| `rp-installer` | `root` | – | Paketquellen, lokales System |
| `rp-updater` | `root` (nur während des Laufs) | – | APT-Repository, systemd |

`agent-ctrl.sock` ist ein **Vorschlag** dieses Dokuments: ein separates Socket (0660 `rp-agent:rp-controller`,
`SO_PEERCRED` = UID `rp-controller`), über das der Controller im Local Mode dieselbe Agent-API spricht wie über
gRPC/mTLS. Die Trennung von `agent.sock` verhindert, dass Mitglieder von `rp-admin` sich als Controller ausgeben.
Das Protokoll beschreibt [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md).

## 2. Komponenten im Einzelnen

### 2.1 Management Controller

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Benutzer, Mandanten, Rechte; Router-Inventar und Agent-Identitäten (PKI, Enrollment, Revocation); Candidate-Sessions und Changesets auf Controller-Seite; Change Requests, Freigaben, Deployments und Jobs; Vorlagen; Aggregation von Status, Drift und Alarmen; Integrationen (TransFibre, NetBox, Webhooks). Der Controller ist **nie** am Pakettransport beteiligt (REQ-ARCH-005). |
| Prozess / Modul | Prozess `rp-controller`; Pakete `internal/controller`, `internal/api`, `internal/auth`, `internal/authz`, `internal/pki`, `internal/store/postgres` bzw. `internal/store/sqlite` |
| Laufzeitbenutzer | `rp-controller` (unprivilegiert, REQ-SEC-018). Im Container non-root. |
| Eingehend | HTTPS `8443/tcp` (Browser, API-Clients, Integrationen; TB1); gRPC/mTLS `9443/tcp` (Agent-Streams, Metrik-Ingest; TB2) |
| Ausgehend | PostgreSQL (TLS, falls nicht lokal); VictoriaMetrics; Webhook-Ziele (SSRF-Schutz, Allowlist); NetBox/TransFibre; SMTP/Discord für Alarme ([OQ-011](../memory/OPEN_QUESTIONS.md#oq-011)); im Local Mode `agent-ctrl.sock` |
| Datenhaltung | PostgreSQL (Management Controller) bzw. SQLite (Local Mode, [OQ-003](../memory/OPEN_QUESTIONS.md#oq-003)); Schema in [DATA_MODEL.md](DATA_MODEL.md) |
| Abhängigkeiten | Datenbank, Controller-CA (Intermediate online), Signaturschlüssel für Konfigurations-Bundles (Ed25519), KEK für Secrets ([SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md)) |
| Ausfallverhalten | Router arbeiten autonom weiter (REQ-ARCH-006). Laufende Deployments bleiben im zuletzt bestätigten Zustand stehen; Agents mit `pending-confirm` rollen nach Ablauf der Deadline lokal zurück. Nach dem Neustart rekonstruiert der Controller den Zustand aus der Datenbank und den Statusmeldungen der Agents. Ein Neustart des Controllers startet weder FRR noch keepalived neu (REQ-UPD-008). |
| Installationsrollen | Management Controller (PostgreSQL), Standalone Router (Local Mode) |
| Phase | Gerüst M-1.3/M-1.4/M-1.5; Konfigurationsfunktionen Phase 2; Multi-Router, Change Management Phase 6 (M-6.1) |
| Verweise | [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md), [ADR-0010](../adr/ADR-0010-postgresql-and-sqlite.md), [CONTROLLER_DEPLOYMENT.md](../deployment/CONTROLLER_DEPLOYMENT.md), [MULTI_ROUTER.md](MULTI_ROUTER.md) |

### 2.2 Router Agent

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Lokale Ausführung der Configuration Engine (Validierung, Plan, Journal, Apply, Verify, Commit Confirmed, Rollback); lokale Revisionshistorie; Boot- und Crash-Recovery; Drift Detection; Capability Detection (über PAL); Telemetrie-Erfassung; lokale Audit-Einträge; Outbox; Verbindung zum Controller. |
| Prozess / Modul | Prozess `rp-agent`; Pakete `internal/agent`, `internal/config`, `internal/features`, `internal/pal`, `internal/monitoring`, `internal/store/sqlite` |
| Laufzeitbenutzer | `rp-agent` (unprivilegiert). Netlink nur lesend (Dumps, Multicast-Gruppen). Lesezugriffe, die `CAP_NET_ADMIN` erfordern (z. B. nftables-Listing, conntrack-Dumps, WireGuard-Status), laufen über typisierte Lese-Operationen des Helpers. |
| Eingehend | `agent.sock` (rpctl, TB4, Gruppe `rp-admin`); `agent-ctrl.sock` (nur Standalone); Kommandos über den vom Agent aufgebauten gRPC-Stream |
| Ausgehend | Controller `9443/tcp` (gRPC-Stream, Heartbeat 15 s, Backoff mit Jitter); Prometheus remote_write an den Metrik-Ingest; `helper.sock` (TB3); journald |
| Datenhaltung | SQLite (WAL) unter `/var/lib/router-platform/` (Revisionen, Journal, Artefakte, Outbox, lokales Audit; siehe [DATA_MODEL.md](DATA_MODEL.md)); Agent-Schlüssel und -Zertifikat (ECDSA P-256) |
| Abhängigkeiten | `rp-helper` für jede Änderung; PAL; Controller nur für zentrale Funktionen, **nicht** für Betrieb und Boot |
| Ausfallverhalten | Absturz oder Stopp des Agents unterbricht weder Paketweiterleitung noch FRR/keepalived. systemd startet ihn neu (`Restart=always`); beim Start erfolgt Crash Recovery über das Journal ([CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md)). Bei hängendem Agent während `pending-confirm` greift die Rückfallsicherung im Helper ([OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)). |
| Installationsrollen | Standalone Router, Router Agent |
| Phase | Gerüst und Enrollment M-1.3; Configuration Engine Phase 2; Feature-Module Phase 3–5 |
| Verweise | [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md), [ADR-0022](../adr/ADR-0022-agent-based-configuration-persistence.md), [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md), [AGENT_SECURITY.md](../security/AGENT_SECURITY.md) |

### 2.3 Privileged Network Helper

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Ausführung eines **geschlossenen Katalogs** typisierter, validierter Operationen (z. B. `EnsureLink`, `EnsureAddress`, `ReplaceNftTables`, `CheckNftRuleset`, `ApplyFrrConfig`, `WriteManagedFile`, `ReloadUnit`, `ArmConfirmDeadline`). Jede Operation wird im Helper erneut validiert (Ownership, Namensräume `rp_*`, erlaubte Pfade). Keine generische Befehlsausführung (REQ-SEC-020). |
| Prozess / Modul | Prozess `rp-helper`; Pakete `internal/helper`, `internal/helper/ops`. Importiert weder `controller`, `api`, `auth` noch `store/postgres` ([REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.md)). |
| Laufzeitbenutzer | `root` mit stark eingeschränktem `CapabilityBoundingSet` (Kern: `CAP_NET_ADMIN`, `CAP_NET_RAW`) und systemd-Hardening (`NoNewPrivileges`, `ProtectSystem=strict`, minimale `ReadWritePaths`, `SystemCallFilter`, `RestrictAddressFamilies=AF_UNIX AF_NETLINK AF_INET AF_INET6`). Zu prüfen in Phase 1: Schreibzugriff auf `/etc/frr/frr.conf` (gehört `frr:frr`) erfordert ggf. `CAP_DAC_OVERRIDE`/`CAP_CHOWN` oder einen Schreibweg mit passender Gruppe; Kernel-Module bevorzugt über `modules-load.d` statt `CAP_SYS_MODULE`. Endgültige Liste: [PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md). |
| Eingehend | Nur `helper.sock` (0660 `root:rp-agent`); `SO_PEERCRED` muss UID `rp-agent` liefern; Protobuf-Nachrichten |
| Ausgehend | Netlink (rtnetlink, nftables, genetlink für WireGuard); externe Programme nur aus fester Allowlist mit absoluten Pfaden und festen argv-Vorlagen, **nie** über eine Shell (z. B. `frr-reload.py`, `vtysh -c <feste Show-Kommandos>`, optional `nft -j -f -` gemäß [OQ-008](../memory/OPEN_QUESTIONS.md#oq-008)); systemd über D-Bus (Vorschlag) für `reload`/`start` einer festen Unit-Liste |
| Datenhaltung | Zustandslos bis auf die Rückfallsicherung: Confirm-Deadline in einer root-eigenen Datei unter `/var/lib/router-platform/helper/` (Vorschlag, [OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)) |
| Abhängigkeiten | Kernel, nftables-Subsystem, FRR- und keepalived-Installationen der Distribution (Pfade über PAL) |
| Ausfallverhalten | Absturz unterbricht keine Paketweiterleitung. Laufende Operationen des Agents enden mit unbekanntem Ergebnis; der Agent behandelt den Schritt als „gestartet, Ergebnis unbekannt“ und löst ihn über Beobachtung und idempotente Wiederholung auf. systemd startet den Helper neu; die Socket-Unit hält das Socket offen (Vorschlag). |
| Installationsrollen | Standalone Router, Router Agent |
| Phase | Gerüst und Peer-Prüfung M-1.3; Operationen jeweils mit dem Feature (Phase 3–5) |
| Verweise | [ADR-0013](../adr/ADR-0013-privilege-separation.md), [PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md), [THREAT_MODEL.md](../security/THREAT_MODEL.md) |

### 2.4 Configuration Engine

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Typisiertes Konfigurationsmodell, Schema-Versionierung und Migration, Validierungsstufen, Diff, Rendering, Planung, Apply-Pipeline, Journal, Commit Confirmed, Rollback, Drift Detection. Details: [CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md). |
| Prozess / Modul | Go-Bibliothek `internal/config` + `internal/features`. **Geteilt:** Modell, Validierung (ohne lokale Beobachtung), Diff, Rendering (für Artefakt-Diff und Dry Run). **Nur im Agent:** Planung gegen beobachteten Zustand, Journal, Ausführung, Verify, Drift. |
| Laufzeitbenutzer | der des umgebenden Prozesses (`rp-controller` bzw. `rp-agent`) |
| Eingehend | Funktionsaufrufe aus Controller (Candidate, Commit-Anforderung) und Agent (Deploy, lokale Commits über `agent.sock`) |
| Ausgehend | Im Agent: Helper-Operationen, Netlink-Lesezugriffe, SQLite |
| Datenhaltung | Controller: `changesets`, `config_revisions`; Agent: `revisions`, `journal_*`, `rendered_artifacts`, `confirm_state` ([DATA_MODEL.md](DATA_MODEL.md)) |
| Abhängigkeiten | Capability-Modell der PAL ([PLATFORM_ABSTRACTION.md](PLATFORM_ABSTRACTION.md)), Feature-Module ([NETWORK_FEATURES.md](NETWORK_FEATURES.md)), Secret-Verschlüsselung |
| Ausfallverhalten | Siehe Fehlerzustände `apply_failed`, `rollback_failed`, `degraded` und Crash-Recovery-Tabelle in [CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md). |
| Installationsrollen | Standalone und Router Agent vollständig; Management Controller ohne Apply-Teil |
| Phase | Phase 2 (M-2.1–M-2.4); inkrementelle Anwendung je Feature Phase 3–5 (REQ-CFG-019 bis Phase 4) |
| Verweise | [ADR-0011](../adr/ADR-0011-declarative-configuration-model.md), [ADR-0012](../adr/ADR-0012-commit-confirmed-and-rollback.md), [ADR-0022](../adr/ADR-0022-agent-based-configuration-persistence.md) |

### 2.5 Webinterface

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Bedienoberfläche für alle Funktionen der REST-API (API-first, REQ-API-002): Dashboards, Konfigurationseditor, Diff, Änderungswarteschlange, Commit/Confirm/Rollback, Live-Daten, Audit. Keine eigene Fachlogik und keine direkte Verbindung zu Routern. |
| Prozess / Modul | React/TypeScript-SPA (`web/`), als statische Assets von `rp-controller` ausgeliefert |
| Laufzeitbenutzer | Läuft im Browser; Auslieferung durch `rp-controller` (nie root, REQ-SEC-018) |
| Eingehend | – (Browser lädt Assets über `8443/tcp`) |
| Ausgehend | REST-API `/api/v1`, WebSocket `/api/v1/ws` (gleicher Origin) |
| Datenhaltung | Keine persistente Datenhaltung außer UI-Präferenzen (Theme, Sprache) im Browser; keine Tokens im `localStorage` (Session-Cookie `__Host-rp_session`) |
| Abhängigkeiten | REST-API, Designsystem ([DESIGN_SYSTEM.md](../frontend/DESIGN_SYSTEM.md)) |
| Ausfallverhalten | Ausfall oder Update betrifft nur die Bedienung; kein Einfluss auf Routing (REQ-UPD-008). |
| Installationsrollen | Management Controller, Standalone Router. Auf verwalteten Router Agents gibt es **kein** lokales Web-UI (Vorschlag; lokaler Zugang über `rpctl`). |
| Phase | Gerüst (Designsystem, Login, Dark/Light, i18n) Phase 1; Konfigurationsansichten ab Phase 2 und je Feature-Phase |
| Verweise | [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md), [UX_SPECIFICATION.md](../frontend/UX_SPECIFICATION.md) |

### 2.6 REST-API

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Versionierte öffentliche Schnittstelle `/api/v1` (OpenAPI 3.1) für UI, CLI (remote) und Integrationen; Authentifizierung, Autorisierung, Mandantenfilter, Idempotenz, asynchrone Jobs, Webhooks, WebSocket. |
| Prozess / Modul | HTTP-Server in `rp-controller`; Handler in `internal/api`, generiert aus `api/openapi/` |
| Laufzeitbenutzer | `rp-controller` |
| Eingehend | HTTPS `8443/tcp` |
| Ausgehend | Controller-Domänendienste (in-process) |
| Datenhaltung | über den Controller (u. a. `idempotency_keys`, `jobs`) |
| Abhängigkeiten | Controller, Auth, Authz, Audit Engine (jeder schreibende Aufruf wird auditiert, REQ-API-011) |
| Ausfallverhalten | wie Controller |
| Installationsrollen | Management Controller, Standalone Router |
| Phase | Minimal M-1.5; Konfigurations-Endpunkte Phase 2; Webhooks/WebSocket Phase 6 |
| Verweise | [API_DESIGN.md](../api/API_DESIGN.md), [ADR-0017](../adr/ADR-0017-api-versioning.md) |

### 2.7 CLI

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Kommandozeile `rpctl` für Administration, Automatisierung und **Notfallzugang ohne Controller** (REQ-SEC-021). Keine eigene Fachlogik. |
| Prozess / Modul | Binary `rpctl` (`cmd/rpctl`), Client-Bibliotheken für REST und Agent-API |
| Laufzeitbenutzer | aufrufender Benutzer; lokal nur `root` oder Gruppe `rp-admin` |
| Eingehend | – |
| Ausgehend | lokal `agent.sock`; remote REST-API mit API-Token |
| Datenhaltung | Profil-Datei des Benutzers (Controller-URL, Token-Datei-Pfad), keine Secrets in der Shell-Historie |
| Abhängigkeiten | Agent (lokal) oder Controller (remote) |
| Ausfallverhalten | Lokaler Modus funktioniert ohne Controller und ohne Netzwerk. |
| Installationsrollen | alle drei |
| Phase | M-1.5; Konfigurationskommandos Phase 2 |
| Verweise | [CLI.md](CLI.md) |

### 2.8 Installer

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Vorabprüfung (OS, Architektur, Kernel, Interfaces, Netzwerkmanager, Firewalls, Ports), Sicherung vorhandener Konfigurationen, Einrichtung der Paketquelle mit `signed-by`-Keyring, Paketinstallation, Systembenutzer, Units, TLS, erstes Administratorkonto **ohne** Standardpasswort, Agent-Enrollment, Health Check, Installationsprotokoll. Idempotent und wiederholbar (REQ-INS-011). Das Management-Interface bleibt `external` (REQ-INS-012). |
| Prozess / Modul | Binary `rp-installer` plus Maintainer-Skripte der DEB-Pakete (`packaging/deb/`); nutzt PAL-Erkennung |
| Laufzeitbenutzer | `root`, nur während der Installation |
| Eingehend | – (interaktiv oder mit Antwortdatei) |
| Ausgehend | APT-Repository, Controller (Enrollment, falls Rolle Router Agent) |
| Datenhaltung | Installationsprotokoll und Vorher-Sicherung unter `/var/backups/router-platform/` |
| Abhängigkeiten | Paketmanager der Distribution, PAL |
| Ausfallverhalten | Abbruch hinterlässt einen dokumentierten Zwischenzustand; erneuter Lauf setzt fort. Keine Änderung an bestehenden Netzwerkkonfigurationen ohne Sicherung und Bestätigung. |
| Installationsrollen | alle drei |
| Phase | Grundlage M-1.5; grafischer Ersteinrichtungsassistent vollständig Phase 6 |
| Verweise | [INSTALLER_DESIGN.md](../deployment/INSTALLER_DESIGN.md), [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md) |

### 2.9 Updater

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Software-Updates der Plattformpakete über den Paketmanager der Distribution (Kanäle stable/beta/nightly), Vorprüfungen (Kompatibilität Controller ↔ Agent, freier Speicher, keine laufende Transaktion, kein `pending-confirm`), Backup vor Migration, Health Check danach, Software-Rollback (Downgrade auf das vorherige Paket). Rollierende Updates orchestriert der Controller. |
| Prozess / Modul | Binary `rp-updater` als `Type=oneshot`-Unit; Orchestrierung im Controller (`internal/controller`) |
| Laufzeitbenutzer | `root`, nur während des Laufs |
| Eingehend | Start durch Administrator oder durch den Helper (`start rp-updater.service` aus der festen Unit-Liste) nach Auftrag des Agents |
| Ausgehend | APT-Repository (signiertes `InRelease`), systemd |
| Datenhaltung | Update-Protokoll, Paketstand vor dem Update |
| Abhängigkeiten | Paketmanager, Signaturprüfung ([ADR-0020](../adr/ADR-0020-packages-and-signed-updates.md)) |
| Ausfallverhalten | Ein Update der Plattformpakete startet nur `rp-agent`, `rp-helper` bzw. `rp-controller` neu, **nie** FRR, keepalived oder conntrackd (REQ-UPD-008). Updates von FRR selbst sind getrennte, ausdrücklich geplante Wartungsvorgänge. |
| Installationsrollen | alle drei (Controller im Container: Update über neues Image, siehe [CONTROLLER_DEPLOYMENT.md](../deployment/CONTROLLER_DEPLOYMENT.md)) |
| Phase | Paket-Updates per APT ab M-1.5; Kanäle, rollierende Updates, Rollback M-6.4 |
| Verweise | [UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md), [RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md) |

### 2.10 Monitoring Engine

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Agent: Erfassung von System-, Interface-, Routing-, Tunnel-, NAT-, conntrack- und VRRP-Metriken (Präfix `rp_`), Behandlung von Counter-Resets, Live-Daten on demand. Controller: Ingest, Aggregation, Zustandsereignisse, Alarmierung ([OQ-011](../memory/OPEN_QUESTIONS.md#oq-011)). Speicherung in VictoriaMetrics. |
| Prozess / Modul | `internal/monitoring` in `rp-agent` und `rp-controller`; vmagent und VictoriaMetrics als separate Dienste auf dem Management Controller |
| Laufzeitbenutzer | `rp-agent` bzw. `rp-controller`; VictoriaMetrics mit eigenem unprivilegiertem Benutzer |
| Eingehend | Controller: remote_write der Agents (authentifiziert per Agent-Zertifikat; Vorschlag: über den mTLS-Endpunkt `9443/tcp`, weitergereicht an vmagent auf localhost) |
| Ausgehend | Agent: remote_write; Live-Daten über den gRPC-Stream → Controller → WebSocket |
| Datenhaltung | VictoriaMetrics; im Agent eine begrenzte Outbox für Metriken bei Verbindungsverlust |
| Abhängigkeiten | Konfigurations-Stream und Metrik-Pfad sind entkoppelt: ein Ausfall des Metrik-Pfads blockiert keine Deployments. |
| Ausfallverhalten | Lücken in Zeitreihen; Agent verwirft bei vollem Puffer die ältesten Metriken (Ereignisse und Audit haben Vorrang). |
| Installationsrollen | Agent-Teil auf Standalone/Router Agent; Speicherung auf dem Management Controller; Standalone: lokale Live-Sicht, Langzeitspeicher optional |
| Phase | Systemmetriken Phase 1; Interface Phase 3; Routing/Tunnel Phase 4; NAT/VRRP Phase 5; zentral, Alarmierung M-6.2 |
| Verweise | [MONITORING.md](../operations/MONITORING.md), [ADR-0019](../adr/ADR-0019-monitoring-and-metrics-storage.md) |

### 2.11 Backup Engine

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Agent: lokale Konfigurationsbackups (Revisionen sind bereits Backups; zusätzlich Export des Agent-Zustands und Sicherung fremder Konfigurationsdateien vor deren Übernahme). Controller: zentrale Backups aller Router-Revisionen und der Controller-Datenbank, verschlüsselt mit age (X25519), Ziele lokal und S3-kompatibel, automatisierte Restore-Tests, Wiederherstellung auf Ersatzrouter mit Interface-Mapping. |
| Prozess / Modul | `internal/backup` in `rp-agent` und `rp-controller`; Zeitsteuerung durch den internen Job-Scheduler (keine eigene Unit) |
| Laufzeitbenutzer | `rp-agent` bzw. `rp-controller` |
| Eingehend | Jobs aus API/CLI/Zeitplan |
| Ausgehend | Dateisystem `/var/backups/router-platform/`, S3-kompatible Ziele |
| Datenhaltung | Tabelle `backups` (Controller), Backup-Dateien; Secrets bleiben im Backup verschlüsselt bzw. maskiert |
| Abhängigkeiten | Secret-Verwaltung, age-Empfängerschlüssel (privater Schlüssel nicht auf dem Controller, Vorschlag) |
| Ausfallverhalten | Fehlgeschlagene Backups erzeugen einen Alarm; sie beeinflussen weder Routing noch Konfigurationsanwendung. |
| Installationsrollen | alle drei (Router Agent nur lokaler Teil) |
| Phase | lokal Phase 2; zentral, verschlüsselt, S3, Restore-Tests M-6.3 |
| Verweise | [BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md), [DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md) |

### 2.12 Audit Engine

| Aspekt | Beschreibung |
|---|---|
| Verantwortung | Manipulationserkennbare Protokollierung aller sicherheits- und betriebsrelevanten Aktionen: Hash-Kette (SHA-256, `prev_hash`), periodische signierte Checkpoints (Ed25519), Verifikation (`rpctl audit verify`), optionaler Export per Syslog (RFC 5424 über TLS). Auf dem Router eigener Audit-Speicher mit Weiterleitung über die Outbox. |
| Prozess / Modul | `internal/audit` in `rp-controller` und `rp-agent` |
| Laufzeitbenutzer | `rp-controller` bzw. `rp-agent` |
| Eingehend | Ereignisse aller Module (in-process); vom Agent weitergeleitete Router-Ereignisse |
| Ausgehend | Syslog-Ziel (optional) |
| Datenhaltung | Controller: `audit_events`, `audit_checkpoints`; Agent: `local_audit` |
| Abhängigkeiten | Signaturschlüssel für Checkpoints |
| Ausfallverhalten | Kann ein sicherheitsrelevantes Audit-Ereignis nicht persistiert werden, wird die auslösende schreibende Aktion abgelehnt (fail closed, Vorschlag). Lesende Aktionen bleiben möglich. |
| Installationsrollen | alle drei |
| Phase | M-1.4; zentrale Zusammenführung Phase 6 |
| Verweise | [AUDIT_LOGGING.md](../security/AUDIT_LOGGING.md) |

## 3. systemd-Units

Alle Plattform-Units liegen in `packaging/systemd/` und tragen Hardening-Direktiven gemäß
[PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md). Die Units sind ein **Vorschlag** und werden in
Phase 1 festgelegt.

### 3.1 Unit-Übersicht

| Unit | Typ | Benutzer | Rolle(n) | Wesentliche Abhängigkeiten |
|---|---|---|---|---|
| `rp-helper.socket` | socket | – | Standalone, Agent | `ListenStream=/run/router-platform/helper.sock`, `SocketUser=root`, `SocketGroup=rp-agent`, `SocketMode=0660` (Vorschlag: Socket-Aktivierung, damit ein Helper-Neustart das Socket nicht entfernt) |
| `rp-helper.service` | notify | root (eingeschränkt) | Standalone, Agent | `Requires=rp-helper.socket`, `After=rp-helper.socket`; `Restart=always` |
| `rp-boot-firewall.service` | oneshot | root (eingeschränkt) | Standalone, Agent | Vorschlag für M-3.3: `DefaultDependencies=no`, `Before=network-pre.target`, `Wants=network-pre.target`; lädt die persistierten `rp_*`-Tabellen der letzten **confirmed**-Revision, bevor Interfaces hochkommen (gleiches Binary wie `rp-helper`, feste Unterfunktion) |
| `rp-agent.service` | notify | `rp-agent` | Standalone, Agent | `Wants=rp-helper.socket`, `After=rp-helper.socket rp-boot-firewall.service`, `Before=network-online.target`; `Restart=always`. `READY=1` nach der Boot-Recovery oder nach einer Höchstdauer (Vorschlag 90 s), danach weiter im Hintergrund (Zustand `degraded`, falls unvollständig) |
| `rp-controller.service` | notify | `rp-controller` | Management Controller, Standalone | `Wants=network-online.target`, `After=network-online.target postgresql.service`; im Standalone zusätzlich `After=rp-agent.service` (nur Ordnung) |
| `rp-updater.service` | oneshot | root | alle | nur on demand gestartet; kein Timer per Standard |
| `frr.service` | Distribution | `frr` | Standalone, Agent | unverändert aus dem Distributionspaket; vom Agent über den Helper aktiviert, wenn ein FRR-Feature konfiguriert ist |
| `keepalived.service`, `conntrackd.service` | Distribution | root | Standalone, Agent (HA) | unverändert; aktiviert nur mit konfigurierter HA-Gruppe (Phase 5) |
| `postgresql.service` | Distribution | `postgres` | Management Controller (nativ) | alternativ Container ([CONTROLLER_DEPLOYMENT.md](../deployment/CONTROLLER_DEPLOYMENT.md)) |
| VictoriaMetrics, vmagent | Paket oder Container | eigener Benutzer | Management Controller | Unit-Namen hängen von der Bereitstellung ab |

### 3.2 Abhängigkeitsregeln

1. **Keine Neustart-Kopplung zu Routing-Diensten.** Keine Plattform-Unit verwendet `Requires=`, `BindsTo=`,
   `PartOf=` oder `Wants=` auf `frr.service`, `keepalived.service` oder `conntrackd.service`, und umgekehrt.
   Ein Neustart oder Update von `rp-controller`, Web-UI, `rp-agent` oder `rp-helper` startet FRR und keepalived
   **nicht** neu (REQ-UPD-008).
2. **Keine Ordnung zwischen `rp-agent` und `frr.service`.** FRR startet beim Boot unabhängig mit der persistierten
   `frr.conf` der letzten confirmed-Revision. Der FRR-Schritt der Apply-Pipeline wartet mit Timeout auf die
   Erreichbarkeit der FRR-Daemons. Dass FRR Interfaces und VRFs korrekt übernimmt, die der Agent erst nach dem
   FRR-Start anlegt, ist in Phase 4 durch Reboot-Persistence-Tests zu belegen (bis dahin unverifiziert).
3. **`rp-agent` hängt nur schwach vom Helper ab** (`Wants=`, nicht `Requires=`), damit ein Helper-Neustart den
   Agent nicht mitreißt. Der Agent verbindet sich bei Bedarf neu.
4. **Fremde Units werden nicht verändert.** Die Plattform legt per Standard keine Drop-ins für `frr.service` oder
   `keepalived.service` an. Ist ein Drop-in unvermeidbar, braucht es einen ADR.
5. **Maintainer-Skripte** der Plattformpakete starten nur die eigenen Units neu (`rp-agent`, `rp-helper`,
   `rp-controller`). Sie dürfen nicht während einer laufenden Transaktion oder eines `pending-confirm` neu starten;
   `rp-updater` prüft das vorher.

### 3.3 Startreihenfolge beim Boot (Router)

```mermaid
flowchart TD
  LFS[local-fs.target] --> BF[rp-boot-firewall.service<br/>rp_*-Tabellen der confirmed-Revision]
  BF --> NP[network-pre.target]
  NP --> NET[Netzwerk der Distribution<br/>externe Interfaces inkl. Management]
  HS[rp-helper.socket] --> AG[rp-agent.service<br/>Boot-Recovery, Apply confirmed-Revision]
  BF --> AG
  NET --> FRR[frr.service<br/>persistierte frr.conf]
  NET --> KA[keepalived.service]
  AG --> NO[network-online.target]
  NET --> NO
  NO --> CTRL[rp-controller.service<br/>nur Standalone]
  AG -. "keine Ordnung, keine Neustart-Kopplung" .- FRR
```

Die Weiterleitung (`net.ipv4.ip_forward`, `net.ipv6.conf.all.forwarding`) wird nicht über `/etc/sysctl.d/`
persistiert, sondern vom Agent erst **nach** dem nftables-Schritt gesetzt, damit kein Zeitfenster mit Weiterleitung
ohne Firewall entsteht (Vorschlag, siehe [CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md)).

### 3.4 Neustart-Auswirkungen

| Neustart von | Auswirkung auf Routing/Weiterleitung | Auswirkung auf andere Komponenten |
|---|---|---|
| `rp-controller` / Web-UI | keine | Agents verbinden sich neu (Backoff); laufende UI-Sitzungen bleiben serverseitig gültig |
| `rp-agent` | keine | Crash Recovery über das Journal; Drift-Abgleich nach Start |
| `rp-helper` | keine | eine laufende Operation endet mit unbekanntem Ergebnis → Auflösung durch den Agent |
| `frr.service` | dynamische Routen und Sessions werden neu aufgebaut | Agent meldet das Ereignis; liegt eine `pending-confirm`-Revision vor, wendet der Agent deren FRR-Artefakt erneut an, da FRR mit der confirmed-`frr.conf` startet |
| `keepalived.service` | mögliche VRRP-Transition | Agent meldet; Split-Brain-Schutz siehe [HIGH_AVAILABILITY.md](HIGH_AVAILABILITY.md) |

## 4. Matrix Komponente × Installationsrolle

Legende: ● vorhanden · ◐ teilweise · – nicht vorhanden

| Komponente | Standalone Router | Router Agent | Management Controller |
|---|---|---|---|
| Management Controller | ● Local Mode (SQLite) | – | ● (PostgreSQL) |
| Router Agent | ● | ● | – |
| Privileged Network Helper | ● | ● | – |
| Configuration Engine | ● vollständig | ● Agent-Teil (Validierung, Apply, Drift) | ◐ Modell, Validierung, Diff, Rendering; kein Apply |
| Webinterface | ● lokal | – (Vorschlag) | ● |
| REST-API | ● | – | ● |
| CLI (`rpctl`) | ● lokal und remote | ● lokal (Notfall) und remote | ● remote |
| Installer | ● | ● | ● |
| Updater | ● | ● | ● (nativ) bzw. Image-Update (Container) |
| Monitoring Engine | ◐ Erfassung, Live-Sicht; Langzeitspeicher optional | ◐ Erfassung, Übertragung | ● Ingest, Speicherung, Alarmierung |
| Backup Engine | ● | ◐ lokal | ● zentral |
| Audit Engine | ● | ● lokal + Outbox | ● zentral, Checkpoints |
