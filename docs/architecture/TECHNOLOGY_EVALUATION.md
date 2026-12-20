# Technologiebewertung

> **Status:** Entwurf (Phase 0). Grundlage für die ADRs in [../adr/](../adr/README.md) (alle Proposed).
> Anforderung: REQ-ARCH-010 ([REQUIREMENTS.md](../REQUIREMENTS.md)). Lizenzprüfung: [LICENSING.md](../development/LICENSING.md),
> [ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md).
>
> **Wichtig:** Keine der bewerteten Technologien wurde im Rahmen dieses Projekts auf Zielsystemen installiert,
> getestet oder gemessen. Alle Bewertungen sind Einschätzungen auf Basis öffentlicher Dokumentation,
> Lizenzangaben sind **Recherchestand 2026-12, nicht verifiziert** und vor der ersten Auslieferung rechtlich zu
> prüfen (C-006).

## 1. Bewertungsskala

| Wert | Bedeutung |
|---|---|
| 5 | sehr gut – keine erkennbaren Bedenken für den Einsatzzweck |
| 4 | gut – kleinere, beherrschbare Einschränkungen |
| 3 | ausreichend – relevante Einschränkungen, Gegenmaßnahmen nötig |
| 2 | kritisch – nur mit wesentlichen Zusatzmaßnahmen einsetzbar |
| 1 | ungeeignet |

Kriterien:

| Kriterium | Frage |
|---|---|
| **Stab.** (Stabilität) | Reife, API-Stabilität, Verbreitung im Netzwerk-/Infrastrukturumfeld |
| **Sich.** (Sicherheit) | Angriffsfläche, Sicherheitshistorie, Härtbarkeit, Security-Prozess des Projekts |
| **Liz.** (Lizenz) | Vereinbarkeit mit allen Lizenzoptionen aus ADR-0024 bei vorgesehener Nutzungsart (gelinkt vs. separater Prozess) |
| **Wart.** (Wartbarkeit) | Aktive Pflege, Dokumentation, Verfügbarkeit von Know-how, Upgrade-Aufwand |
| **Distr.** (Distributionskompatibilität) | Verfügbarkeit/Qualität auf Debian 12/13 und Ubuntu 24.04, amd64/arm64 |

Die Werte sind ordinal und nicht addierbar; eine 2 in einem Kriterium wiegt schwerer als mehrere 5en.

## 2. Bewertungsmatrix

| Technologie | Einsatz | Lizenz (Recherchestand) | Stab. | Sich. | Liz. | Wart. | Distr. | ADR |
|---|---|---|---|---|---|---|---|---|
| Go | Controller, Agent, Helper, CLI, Installer, Updater | BSD-3-Clause | 5 | 4 | 5 | 5 | 5 | [ADR-0002](../adr/ADR-0002-go-backend-and-agent.md) |
| Linux Netlink (Go-Bibliotheken, z. B. `vishvananda/netlink`, `mdlayher/netlink`) | Netzwerkkonfiguration | Kernel-UAPI; Bibliotheken Apache-2.0 bzw. MIT | 4 | 4 | 5 | 3 | 5 | [ADR-0006](../adr/ADR-0006-netlink-network-management.md) |
| systemd | Dienste, Hardening, Credentials | LGPL-2.1-or-later (Nutzung als Dienstmanager, nicht gelinkt) | 5 | 4 | 5 | 5 | 5 | [ADR-0016](../adr/ADR-0016-native-router-services.md), [ADR-0013](../adr/ADR-0013-privilege-separation.md) |
| gRPC (grpc-go) + mTLS (Go `crypto/tls`) | Agent ↔ Controller | Apache-2.0 / BSD-3-Clause | 5 | 4 | 5 | 4 | 5 | [ADR-0009](../adr/ADR-0009-grpc-mtls.md) |
| OpenAPI 3.1 | REST-Spezifikation | Spezifikation Apache-2.0; Tooling unterschiedlich | 4 | 5 | 5 | 3 | – | [ADR-0017](../adr/ADR-0017-api-versioning.md) |
| WebSocket (RFC 6455) | Live-Daten zur UI | Protokoll; Go-Bibliothek z. B. `coder/websocket` (ISC) oder `gorilla/websocket` (BSD-2-Clause) | 4 | 3 | 5 | 4 | – | [ADR-0017](../adr/ADR-0017-api-versioning.md), [ADR-0019](../adr/ADR-0019-monitoring-and-metrics-storage.md) |
| React | Web-UI | MIT | 5 | 4 | 5 | 4 | – | [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md) |
| TypeScript | Web-UI | Apache-2.0 | 5 | 5 | 5 | 5 | – | [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md) |
| Tailwind CSS | Styling | MIT | 4 | 5 | 5 | 3 | – | [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md) |
| shadcn/ui (Radix UI) | UI-Komponenten | MIT | 3 | 4 | 5 | 3 | – | [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md) |
| PostgreSQL | Controller-Datenbank | PostgreSQL License | 5 | 5 | 5 | 5 | 5 | [ADR-0010](../adr/ADR-0010-postgresql-and-sqlite.md) |
| SQLite | Agent-Speicher, Journal, Standalone | Public Domain; Go-Treiber `modernc.org/sqlite` BSD-3-Clause ([OQ-007](../memory/OPEN_QUESTIONS.md#oq-007)) | 5 | 4 | 5 | 4 | 5 | [ADR-0010](../adr/ADR-0010-postgresql-and-sqlite.md), [ADR-0022](../adr/ADR-0022-agent-based-configuration-persistence.md) |
| FRRouting | BGP, OSPF, BFD, RPKI | überwiegend GPL-2.0-or-later (separater Prozess) | 4 | 3 | 4 | 4 | 3 | [ADR-0004](../adr/ADR-0004-frrouting-routing-engine.md) |
| nftables | Firewall, NAT | Kernel GPL-2.0; `nft`/libnftables GPL-2.0; Go-Bibliothek `google/nftables` Apache-2.0 | 4 | 4 | 4 | 4 | 5 | [ADR-0005](../adr/ADR-0005-nftables-firewall-engine.md) |
| tc (Kernel-Traffic-Control, HTB/CAKE/FQ-CoDel) | QoS | Kernel GPL-2.0; Zugriff über Netlink | 4 | 4 | 5 | 3 | 4 | [ADR-0003](../adr/ADR-0003-linux-kernel-data-plane.md), [ADR-0006](../adr/ADR-0006-netlink-network-management.md) |
| Bonding (Kernel) | LACP/Bonds | Kernel GPL-2.0 | 5 | 4 | 5 | 4 | 5 | [ADR-0003](../adr/ADR-0003-linux-kernel-data-plane.md) |
| Bridge (Kernel) | L2-Bridges, VLAN-aware | Kernel GPL-2.0 | 5 | 4 | 5 | 4 | 5 | [ADR-0003](../adr/ADR-0003-linux-kernel-data-plane.md) |
| Kernel-WireGuard | VPN-Tunnel | Kernel GPL-2.0; `wgctrl-go` MIT | 5 | 5 | 5 | 4 | 5 | [ADR-0003](../adr/ADR-0003-linux-kernel-data-plane.md) |
| keepalived | VRRP | GPL-2.0-or-later (separater Prozess) | 4 | 3 | 4 | 3 | 4 | [ADR-0015](../adr/ADR-0015-keepalived-conntrackd.md) |
| conntrackd (conntrack-tools) | State-Sync | GPL-2.0 (separater Prozess) | 3 | 3 | 4 | 2 | 4 | [ADR-0015](../adr/ADR-0015-keepalived-conntrackd.md) |
| Prometheus-Exposition-Format / remote_write | Metrikformat | Apache-2.0 (Bibliotheken, Spezifikation) | 5 | 4 | 5 | 5 | – | [ADR-0019](../adr/ADR-0019-monitoring-and-metrics-storage.md) |
| VictoriaMetrics | Metrik-Langzeitspeicher | Apache-2.0 (Community Edition); Enterprise-Funktionen proprietär | 4 | 4 | 4 | 4 | 4 | [ADR-0019](../adr/ADR-0019-monitoring-and-metrics-storage.md) |
| Docker Compose | Optionales Controller-Deployment | Apache-2.0 | 4 | 3 | 5 | 4 | 4 | [ADR-0016](../adr/ADR-0016-native-router-services.md) |
| Portainer | Optionale Verwaltung des Controller-Stacks | CE zlib; Business Edition kommerziell | 3 | 2 | 4 | 3 | 3 | [ADR-0016](../adr/ADR-0016-native-router-services.md) |

„–" bei Distr.: nicht distributionsabhängig (läuft im Browser bzw. ist eine Spezifikation oder wird in Binaries eingebaut).

## 3. Begründungen, Unsicherheiten, Alternativen

| Technologie | Begründung der Bewertung | Unsicherheiten | Alternativen |
|---|---|---|---|
| Go | Statische Binaries ohne Laufzeit-Abhängigkeiten, gute Cross-Compilation (ARM64), starke Netzwerk-Ökosysteme, Speichersicherheit (bis auf `unsafe`/cgo). | Lange Garbage-Collector-Pausen für den Agent unkritisch; Abhängigkeitspflege (govulncheck). | Rust (höhere Sicherheit, längere Entwicklungszeit), Python (Laufzeitabhängigkeiten, Performance). |
| Netlink | Typisierte, Shell-freie Kernel-Schnittstelle; Events für Drift. | Go-Bibliotheken decken nicht alle Kernel-Features gleich gut ab (z. B. neue tc-Qdiscs, Bridge-VLAN-Details); ggf. eigene Erweiterungen nötig (Wart. 3). | `ip`/`tc`-Aufrufe über Helper-Allowlist als Fallback für einzelne Operationen. |
| systemd | Auf allen Zielsystemen Standard; Sandboxing-Direktiven, Credentials, Watchdog. | Verfügbarkeit einzelner Hardening-Direktiven hängt von der systemd-Version ab. | – (keine sinnvolle Alternative auf den Zielsystemen). |
| gRPC/mTLS | Bidirektionale Streams, Protobuf-Schemata, ausgereifte TLS-1.3-Implementierung in Go. | Lastverhalten bei vielen langlebigen Streams ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)); HTTP/2-Proxies auf dem Pfad. | WebSocket + JSON, MQTT, NATS. |
| OpenAPI 3.1 | Quelle der Wahrheit für REST, Codegenerierung, Dokumentation. | Tooling-Unterstützung für 3.1 (JSON Schema 2020-12) bei Generatoren uneinheitlich (Wart. 3). | OpenAPI 3.0, reine Code-First-Ansätze. |
| WebSocket | Browser-nativ, geeignet für Live-Metriken. | Authentifizierung/CSRF (Origin-Prüfung), Backpressure, Verbindungsanzahl (Sich. 3). | Server-Sent Events (einfacher, unidirektional). |
| React / TypeScript | Große Verbreitung, Typsicherheit, Ökosystem. | Hohe Abhängigkeitszahl im npm-Ökosystem (Supply-Chain-Risiko). | Vue, Svelte. |
| Tailwind / shadcn/ui | Schnelles, konsistentes Designsystem ([DESIGN_SYSTEM.md](../frontend/DESIGN_SYSTEM.md)); shadcn/ui-Komponenten werden ins Repo kopiert (volle Kontrolle). | Major-Upgrades von Tailwind mit Migrationsaufwand; shadcn/ui ist kein versioniertes Paket (Stab. 3, Wart. 3). | Eigene Komponenten auf Radix, MUI, Mantine. |
| PostgreSQL | Transaktionen, Row-Level Security, JSONB, ausgereifte Replikation. | Betrieb (Backups, Upgrades) liegt beim Betreiber. | – (für den Controller ohne ernsthafte Alternative). |
| SQLite | Eingebettet, robust, WAL für Journal. | Treiberwahl ohne cgo ([OQ-007](../memory/OPEN_QUESTIONS.md#oq-007)); Performance des pure-Go-Treibers. | bbolt (Key-Value), PostgreSQL lokal ([OQ-003](../memory/OPEN_QUESTIONS.md#oq-003)). |
| FRRouting | Funktionsumfang (BGP, OSPF, BFD, RPKI), aktive Entwicklung, Linux-nativ. | Versionsunterschiede zwischen Distribution (8.4.x) und Upstream (10.x) (Distr. 3, [OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)); Verhalten von `frr-reload.py` bei komplexen Änderungen; Sicherheitslücken in Protokoll-Parsern (Sich. 3). | BIRD 2/3 (kompakt, andere Konfigurationssprache), GoBGP (nur BGP). |
| nftables | Atomare Ruleset-Ersetzung, Sets/Maps, IPv4/IPv6 gemeinsam (`inet`). | Koexistenz mit Fremdtabellen (Drop-Policies, siehe [PLATFORM_ABSTRACTION.md](PLATFORM_ABSTRACTION.md)); Ansteuerungsweg ([OQ-008](../memory/OPEN_QUESTIONS.md#oq-008)); GPL bei Linken von libnftables (Liz. 4 wegen Prozessgrenze). | iptables (veraltet), eBPF-basierte Filter (später). |
| tc | Einzige Kernel-Option für Shaping. | Komplexität, Netlink-Bibliotheksabdeckung für CAKE/IFB (Wart. 3); `sch_cake` evtl. als separates Modulpaket (Distr. 4). | – |
| Bonding / Bridge | Seit Langem stabil, breit eingesetzt. | Feinheiten (LACP-Raten, VLAN-Filtering-Performance). | Team-Treiber (teamd, rückläufig), Open vSwitch (Komplexität). |
| Kernel-WireGuard | Kleiner Code, modernes Kryptodesign, im Mainline-Kernel. | HA: keine Sitzungsübernahme ([HIGH_AVAILABILITY.md](HIGH_AVAILABILITY.md)). | IPsec (strongSwan) als spätere Erweiterung. |
| keepalived | Standard für VRRP unter Linux. | Notify-Skripte sind ein Sicherheitsrisiko (Gegenmaßnahme: festes Programm); Konfigurationsreload-Verhalten (Sich. 3, Wart. 3). | FRR `vrrpd` (weniger verbreitet, aber integriert), ucarp. |
| conntrackd | Einzige etablierte Lösung zur Conntrack-Synchronisierung. | Geringe Entwicklungsaktivität, wenig Dokumentation, Verhalten unter hoher Last (Stab. 3, Wart. 2). Im Labor früh zu prüfen. | Keine State-Sync (Verbindungen brechen bei Failover), eigene Sync-Implementierung über ctnetlink (hoher Aufwand). |
| Prometheus-Format | De-facto-Standard; kompatibel mit vielen Werkzeugen. | – | OpenTelemetry Metrics (OTLP). |
| VictoriaMetrics | Ressourcenschonend, Prometheus-kompatibel, remote_write. | Abgrenzung Community/Enterprise (z. B. Downsampling, Mandantenfunktionen); Lizenzänderungen in Zukunft möglich (Liz. 4). | Prometheus + Thanos/Mimir, TimescaleDB. |
| Docker Compose | Einfaches Controller-Deployment, Portainer-kompatibel. | Container-Härtung (non-root, read-only), Docker-iptables-Interaktion auf Hosts (Sich. 3); niemals auf Routern ([ADR-0016](../adr/ADR-0016-native-router-services.md)). | Native DEB-Installation, Podman/Quadlet, Kubernetes (Overhead). |
| Portainer | Wird vom Auftrag als Betriebsumgebung genannt; nur Kompatibilität des Compose-Stacks. | Portainer hat weitreichende Rechte (Docker-Socket) – Sicherheitsrisiko für den Controller-Host (Sich. 2); keine Abhängigkeit der Plattform davon. | Direkte Compose-Nutzung. |

## 4. Lizenzhinweise

- GPL-Komponenten (FRR, keepalived, conntrackd, `nft`) werden ausschließlich als **separate Prozesse** genutzt und
  nicht gelinkt ([ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md)). Ob die Verteilung in
  gemeinsamen Paketen oder als Abhängigkeit aus Distributionsquellen erfolgt, beeinflusst Pflichten (Quellcode-Angebot)
  und ist Teil der Lizenzprüfung ([LICENSING.md](../development/LICENSING.md)).
- Transitive Go- und npm-Abhängigkeiten werden automatisiert erfasst (SBOM) und gegen eine Lizenz-Allowlist geprüft.
- Alle Lizenzangaben dieser Tabelle sind vor der ersten Auslieferung anhand der jeweiligen Upstream-Dateien
  (`LICENSE`, `COPYING`, Paket-`copyright`-Dateien) zu verifizieren.

## 5. Revisionsbedingungen

Die Bewertung wird erneuert, wenn: eine Lizenz sich ändert, eine Komponente auf einer Zieldistribution fehlt oder
nicht mehr gepflegt wird, eine kritische Sicherheitslücke ohne zeitnahen Fix auftritt, Labortests (M-3.5, M-5.2)
den Annahmen widersprechen, oder neue Zielplattformen ([OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md))
aufgenommen werden.

## 6. Referenzen

- Go: https://go.dev/doc/ · gRPC: https://grpc.io/docs/ · OpenAPI: https://spec.openapis.org/oas/v3.1.0
- FRRouting: https://docs.frrouting.org/ · nftables: https://wiki.nftables.org/
- keepalived: https://keepalived.readthedocs.io/ · conntrack-tools: https://conntrack-tools.netfilter.org/
- PostgreSQL: https://www.postgresql.org/docs/ · SQLite: https://www.sqlite.org/docs.html
- VictoriaMetrics: https://docs.victoriametrics.com/ · Prometheus: https://prometheus.io/docs/
- React: https://react.dev/ · Tailwind CSS: https://tailwindcss.com/docs · shadcn/ui: https://ui.shadcn.com/
