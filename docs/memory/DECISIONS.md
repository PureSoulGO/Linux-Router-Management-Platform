# Entscheidungsregister (Projektgedächtnis)

> **Zweck:** Das kanonische, kompakte Verzeichnis aller Architektur- und Projektentscheidungen.
> Jede Zeile verweist auf den maßgeblichen ADR. Bei Widerspruch zwischen einem Fachdokument und
> diesem Register gilt der **ADR**. Dann wird das abweichende Dokument korrigiert.
>
> **Stand:** 2026-12-20 · **Phase:** 0 (Architecture & Project Foundation)

## Statuslegende

| Status | Bedeutung |
|---|---|
| Proposed | Vorgeschlagen, vom Projektinhaber **nicht** freigegeben. Darf als Planungsgrundlage dienen, aber nicht als unumstößlich behandelt werden. |
| Accepted | Vom Projektinhaber ausdrücklich freigegeben. |
| Rejected | Verworfen (mit Begründung im ADR). |
| Deprecated | Gilt nicht mehr, ohne direkten Nachfolger. |
| Superseded | Ersetzt durch einen neueren ADR (Verweis im ADR). |

**Aktuell sind alle ADRs `Proposed`.** Es gibt noch keine vom Projektinhaber freigegebene Architekturentscheidung.

## Architekturentscheidungen (ADR-Index)

| ID | Entscheidung (Kurzfassung) | Status |
|---|---|---|
| [ADR-0001](../adr/ADR-0001-modular-monorepo.md) | Ein modulares Monorepository für Go-Backend, Agent, Helper, CLI, Web-UI, Protokolle, Paketierung und Doku. Keine Microservices. | Proposed |
| [ADR-0002](../adr/ADR-0002-go-backend-and-agent.md) | Go für Controller, Agent, Helper, CLI, Installer und Updater. Statisch gelinkte Binaries, nach Möglichkeit ohne cgo. | Proposed |
| [ADR-0003](../adr/ADR-0003-linux-kernel-data-plane.md) | Der Linux-Kernel ist die initiale Data Plane. XDP/eBPF und VPP/DPDK sind spätere, optionale Erweiterungen. | Proposed |
| [ADR-0004](../adr/ADR-0004-frrouting-routing-engine.md) | FRRouting als Routing Engine (BGP, OSPFv2/v3, BFD, RPKI, statische Routen über FRR oder Netlink). Anwendung über generierte Konfiguration mit inkrementellem Reload. Der FRR-Northbound bzw. mgmtd wird evaluiert. | Proposed |
| [ADR-0005](../adr/ADR-0005-nftables-firewall-engine.md) | nftables als Firewall- und NAT-Engine. Die Plattform besitzt nur **eigene Tabellen** (Präfix `rp_`) und führt niemals `flush ruleset` aus. Rulesets werden atomar ersetzt. | Proposed |
| [ADR-0006](../adr/ADR-0006-netlink-network-management.md) | Netzwerkänderungen erfolgen über Netlink (Go-Bibliotheken) statt über `ip`-/`tc`-Shell-Aufrufe. | Proposed |
| [ADR-0007](../adr/ADR-0007-platform-abstraction.md) | Platform Abstraction Layer (PAL) mit distributionsspezifischen Adaptern und Capability Detection. | Proposed |
| [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md) | Controller-Agent-Architektur. Der Agent baut die Verbindung **ausgehend** zum Controller auf. Router arbeiten ohne Controller autonom mit der letzten bestätigten Konfiguration. | Proposed |
| [ADR-0009](../adr/ADR-0009-grpc-mtls.md) | gRPC über mTLS zwischen Agent und Controller (bidirektionaler Stream). Lokale IPC Agent↔Helper über ein Unix-Socket mit Peer-Credential-Prüfung. | Proposed |
| [ADR-0010](../adr/ADR-0010-postgresql-and-sqlite.md) | PostgreSQL für den zentralen Controller, SQLite (WAL) für den lokalen Agent-Speicher und das Journal. Standalone: Controller im Local Mode auf SQLite. Diese Wahl ist als offene Frage markiert ([OQ-003](OPEN_QUESTIONS.md#oq-003)). | Proposed |
| [ADR-0011](../adr/ADR-0011-declarative-configuration-model.md) | Deklaratives, typisiertes, versioniertes Konfigurationsmodell als maßgebliche Quelle. Linux-, FRR-, nftables- und keepalived-Konfigurationen werden daraus gerendert. | Proposed |
| [ADR-0012](../adr/ADR-0012-commit-confirmed-and-rollback.md) | Commit Confirmed vollständig lokal im Agent, mit persistenter Deadline im Journal, automatischem Rollback auf die letzte bestätigte Revision und einer unabhängigen Rückfallsicherung. | Proposed |
| [ADR-0013](../adr/ADR-0013-privilege-separation.md) | Privilege Separation: Controller und Agent laufen unprivilegiert. Nur `rp-helper` hat Netzwerk-Privilegien und bietet ausschließlich typisierte, validierte Operationen an. Es gibt keine generische Befehlsausführung. | Proposed |
| [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md) | React + TypeScript + Vite, Tailwind CSS, shadcn/ui (Radix), TanStack Query/Table/Router, i18next (de, en). | Proposed |
| [ADR-0015](../adr/ADR-0015-keepalived-conntrackd.md) | Keepalived für VRRP, conntrackd für die Zustandssynchronisierung. VRRP allein gilt **nicht** als HA-Lösung. | Proposed |
| [ADR-0016](../adr/ADR-0016-native-router-services.md) | Router-Komponenten (Agent, Helper, FRR, keepalived, conntrackd) laufen als native systemd-Dienste und nicht in privilegierten Containern. Der Controller darf optional per Docker Compose laufen. | Proposed |
| [ADR-0017](../adr/ADR-0017-api-versioning.md) | REST-API mit URL-Major-Version (`/api/v1`), OpenAPI 3.1, additive Änderungen innerhalb einer Major-Version und eine Deprecation-Policy. | Proposed |
| [ADR-0018](../adr/ADR-0018-secrets-management.md) | Secrets werden feldweise verschlüsselt gespeichert und in API, Diffs, Logs und Backups maskiert. Lokal kommen systemd-credentials (optional TPM2) zum Einsatz, zentral ein Envelope-Verfahren mit externem KMS als späterer Option. | Proposed |
| [ADR-0019](../adr/ADR-0019-monitoring-and-metrics-storage.md) | Prometheus-kompatible Metriken, VictoriaMetrics als zentraler Langzeitspeicher, strukturierte JSON-Logs (journald) und Live-Daten über WebSocket. | Proposed |
| [ADR-0020](../adr/ADR-0020-packages-and-signed-updates.md) | DEB-Pakete (RPM später), eigenes signiertes APT-Repository, signierte Artefakte, SBOM und Provenance, Kanäle stable/beta/nightly, SemVer im Lockstep. | Proposed |
| [ADR-0021](../adr/ADR-0021-transfibre-and-netbox-integration.md) | TransFibre-Anbindung über die öffentliche REST-API mit eingeschränktem Service-Account. NetBox-Anbindung mit **pro Präfix-Pool eindeutiger IPAM-Autorität**. | Proposed |
| [ADR-0022](../adr/ADR-0022-agent-based-configuration-persistence.md) | Der Agent persistiert Revisionen, die bestätigte Konfiguration und das Transaktionsjournal lokal in SQLite und stellt beim Boot ohne Controller wieder her. | Proposed |
| [ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md) | Jede Ressource hat einen eindeutigen Besitz (Tenant, Kunde, Produkt, Service, Router). Mandantentrennung wird serverseitig in jeder Abfrage durchgesetzt (Default-Deny). | Proposed |
| [ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md) | Es ist noch keine Projektlizenz festgelegt. Die Optionen sind dokumentiert. Drittkomponenten mit GPL werden nur als separate Prozesse genutzt, nicht gelinkt. | Proposed |

## Verbindliche Projektkonventionen (Phase 0)

Diese Konventionen gelten projektweit. Sie sind keine Architekturentscheidungen, sondern Arbeitsregeln.
Abweichungen erfordern eine Aktualisierung dieses Abschnitts.

| ID | Konvention |
|---|---|
| C-001 | Dokumentationssprache Deutsch. Fachbegriffe, Bezeichner, Code, Code-Kommentare, Commit-Messages und API-Felder Englisch. |
| C-002 | Der Repository-Root **ist** das im Auftrag genannte `router-platform/`. Der GitHub-Repository-Name weicht ab, das ist ohne Bedeutung. |
| C-003 | Arbeitsname `router-platform`, Kürzel `rp`. Binaries: `rp-controller`, `rp-agent`, `rp-helper`, `rpctl`, `rp-installer`, `rp-updater`. Die Namen sind **provisorisch** bis zum Branding ([OQ-001](OPEN_QUESTIONS.md#oq-001)). |
| C-004 | ID-Schemata: Anforderungen `REQ-<BEREICH>-<NNN>`, Aufgaben/Arbeitspakete `T-<Phase>.<NN>`, Meilensteine `M-<Phase>.<N>`, Phasenfreigaben `G-<Phase>`, offene Fragen `OQ-<NNN>`, Risiken `R-<NNN>`, technische Schulden `TD-<NNN>`, bekannte Probleme `KI-<NNN>`, Sicherheitserkenntnisse `SF-<NNN>`, ADRs `ADR-<NNNN>`. IDs werden nie wiederverwendet. |
| C-005 | In Doku, Tests und Beispielen kommen ausschließlich Dokumentationsressourcen vor: IPv4 `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` (RFC 5737), IPv6 `2001:db8::/32` (RFC 3849), ASNs `64496–64511` und `65536–65551` (RFC 5398) sowie private ASNs `64512–65534` und `4200000000–4294967294` (RFC 6996). Im Labor sind zusätzlich RFC-1918-Netze, `100.64.0.0/10` (RFC 6598, CGNAT-Tests) und ULA `fd00::/8` erlaubt. Produktive Adressen oder ASNs werden nie hartcodiert. |
| C-006 | Testergebnisse, Kompatibilität und Leistungswerte werden **nur** nach tatsächlicher Durchführung als belegt gekennzeichnet. Recherchierte Versionsangaben werden als „Recherchestand, nicht verifiziert" markiert. |
| C-007 | Dateisystempfade (provisorisch): `/etc/router-platform/` (Bootstrap-Konfiguration), `/var/lib/router-platform/` (Zustand, SQLite, gerenderte Artefakte), `/run/router-platform/` (Sockets), `/var/backups/router-platform/` (lokale Backups), `/var/lib/router-platform/installer/` (Installer-Zustand und -Protokoll). Logs gehen an journald. |
| C-008 | Netzwerkports (provisorisch, [OQ-010](OPEN_QUESTIONS.md#oq-010)): Controller HTTPS (Web, REST, WebSocket) `8443/tcp`, Controller-Agent-Endpunkt gRPC/mTLS `9443/tcp`. Router öffnen für das Controller-Management **keinen** eingehenden Port, weil der Agent sich ausgehend verbindet. |
| C-009 | nftables-Objekte der Plattform tragen das Präfix `rp_`, zum Beispiel Tabelle `inet rp_filter` oder `ip rp_nat`. Fremde Tabellen werden nur gelesen. |
| C-010 | Konfigurationszustände: `candidate`, `running`, `confirmed`, `archived`. Dazu kommt der Übergangszustand `pending-confirm` (angewendet, noch nicht bestätigt; Maschinenwert in API, DB und Protobuf: `pending_confirm`). Der Standard-Confirm-Timeout ist 5 Minuten (konfigurierbar 1–60 Minuten). Eine `pending-confirm`-Revision überlebt keinen Neustart. Während `pending-confirm` wird kein weiterer Commit angenommen. Revisionsnummern vergibt der Agent. Der Controller spiegelt sie. |
| C-011 | Fehlercodes der API sind maschinenlesbare, punktgetrennte Zeichenketten in Kleinbuchstaben, zum Beispiel `config.validation.reference_missing`. Das Fehlerformat folgt RFC 9457 (`application/problem+json`). |
| C-012 | Rollen-Bezeichner: `super_admin`, `network_admin`, `network_engineer`, `approver`, `support`, `monitoring`, `api_service`, `customer`. |
| C-013 | Lokale Sockets (provisorisch): `/run/router-platform/helper.sock` (nur UID `rp-agent`), `/run/router-platform/agent.sock` (`rpctl`, Gruppe `rp-admin`, lesend `rp-viewer`), `/run/router-platform/agent-ctrl.sock` (nur Standalone, nur UID `rp-controller`). |

## Wie dieses Register gepflegt wird

1. Jede neue grundlegende Entscheidung erhält **zuerst** einen ADR ([Vorlage](../adr/ADR_TEMPLATE.md)) und danach eine Zeile hier.
2. Bei einer Statusänderung (zum Beispiel `Proposed → Accepted`) werden der ADR und diese Tabelle **im selben Commit** aktualisiert.
3. Ersetzte Entscheidungen bleiben mit dem Status `Superseded` in der Tabelle stehen und werden nicht gelöscht.
