# router-platform

> **Arbeitsname.** Der endgültige Produktname und das Branding stehen noch aus.
> **Status: Phase 0 – Architektur und Projektfundament.** Es gibt noch keinen lauffähigen Code, keine Pakete und keine
> getesteten Funktionen.

Eine Linux-basierte Router-Management-Plattform als Alternative zu VyOS. Sie wird auf bestehenden Distributionen
installiert und richtet sich an Hostinganbieter, Internet-Service-Provider, Rechenzentren, Unternehmensnetze und
professionelle Homelabs.

## Was die Plattform werden soll

- **Drei Installationsrollen:** Standalone Router, Router Agent (zentral verwaltet), Management Controller.
- **Autonome Router:** Ein Ausfall von Controller oder Datenbank unterbricht kein Routing. Jeder Router läuft mit seiner letzten bestätigten Konfiguration weiter.
- **Sichere Konfigurationsänderungen:** Candidate-Konfiguration, Diff, Commit, lokal durchgesetztes Commit Confirmed und Rollback, Revisionshistorie, Drift-Erkennung.
- **Linux-native Data Plane:** Kernel-Forwarding, FRRouting (BGP, OSPF, BFD, RPKI), nftables (Firewall, NAT), tc (QoS), WireGuard, GRE, VXLAN, keepalived und conntrackd (HA).
- **Security by Design:** Privilege Separation (nur ein minimaler, privilegierter Helper), mTLS zwischen Agent und Controller, RBAC mit Mandantentrennung, manipulationserkennbares Audit-Log, signierte Updates.
- **API-first:** Versionierte REST-API (OpenAPI 3.1), WebSocket-Live-Daten, Webhooks. Spätere Integration in das TransFibre-Hosting-Panel und in NetBox.

Geplante Erstplattformen sind Debian 13, Debian 12 und Ubuntu 24.04 LTS auf amd64 und arm64. Die Kompatibilität ist
**noch nicht verifiziert** ([OS_COMPATIBILITY.md](docs/deployment/OS_COMPATIBILITY.md)).

## Dokumentation

| Einstieg | |
|---|---|
| Dokumentationsindex | [docs/README.md](docs/README.md) |
| Projektstatus | [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) |
| Roadmap | [ROADMAP.md](ROADMAP.md) |
| Architektur | [docs/architecture/SYSTEM_ARCHITECTURE.md](docs/architecture/SYSTEM_ARCHITECTURE.md) |
| Entscheidungen (ADRs) | [docs/adr/README.md](docs/adr/README.md) |
| Anforderungen | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| Sicherheit | [SECURITY.md](SECURITY.md), [docs/security/](docs/security/THREAT_MODEL.md) |
| Mitarbeit | [CONTRIBUTING.md](CONTRIBUTING.md), [AGENTS.md](AGENTS.md), [CLAUDE.md](CLAUDE.md) |

## Lizenz

Es ist **noch keine Lizenz festgelegt**. Bis zur Entscheidung des Projektinhabers gilt: alle Rechte vorbehalten.
Die Optionen stehen in [ADR-0024](docs/adr/ADR-0024-licensing-and-third-party-compliance.md) und
[LICENSING.md](docs/development/LICENSING.md).
