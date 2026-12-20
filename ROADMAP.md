# Roadmap

> **Status:** Entwurf (Phase 0). Die Roadmap bildet den Projektauftrag ab. Reihenfolge und Umfang späterer Phasen
> können sich nach den Phasenfreigaben ändern. Jede Änderung wird hier und in
> [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) nachgezogen.
>
> **Grundsatz:** Sicherheit, Tests und Dokumentation gehören zu **jeder** Phase. Keine Phase ist fertig, solange
> ihre Sicherheits-, Test- und Dokumentationsanforderungen nicht erfüllt sind.

## ID-Schema

| Präfix | Bedeutung | Beispiel |
|---|---|---|
| `REQ-<BEREICH>-<NNN>` | Anforderung ([REQUIREMENTS.md](docs/REQUIREMENTS.md)) | REQ-CFG-011 |
| `T-<Phase>.<NN>` | Arbeitspaket | T-2.05 |
| `M-<Phase>.<N>` | Meilenstein | M-2.3 |
| `G-<Phase>` | Phasenfreigabe durch den Projektinhaber | G-2 |

## Phasenübersicht

| Phase | Name | Kernergebnis | Freigabe |
|---|---|---|---|
| 0 | Architecture & Project Foundation | Dokumentation, ADRs, Gedächtnis, Sicherheitsarchitektur | G-0 |
| 1 | Core Platform | Lauffähiges Gerüst: Controller, Agent, Helper, Auth, RBAC, minimale API, Installer-Grundlage | G-1 |
| 2 | Configuration Engine | Candidate, Diff, Commit, Commit Confirmed, Rollback, Journal, Crash Recovery | G-2 |
| 3 | Linux Router Fundamentals | Interfaces, IPv4/IPv6, VLAN, Bond, Bridge, statische Routen, Firewall, NAT | G-3 |
| 4 | Advanced Routing & Tunnels | FRR, BGP, OSPF, RPKI, BFD, VRF, PBR, WireGuard, GRE, GREtap | G-4 |
| 5 | High Availability & Traffic Management | VRRP, Conntrack-Sync, HA, CGNAT, QoS, Shaping, Multi-WAN | G-5 |
| 6 | Multi-Router Management | Standorte, Gruppen, Vorlagen, Monitoring, Alarme, Backups, Diagnostics, Updates | G-6 |
| 7 | Hosting Integration | TransFibre-API, IPAM, NetBox, Kundenressourcen, Bandbreitenlimits | G-7 |
| 8 | Production Readiness | Audits, Last- und Ausfalltests, Recovery, Migration, Produktionsfreigabe | G-8 |

```mermaid
flowchart LR
  P0[Phase 0] --> P1[Phase 1] --> P2[Phase 2] --> P3[Phase 3] --> P4[Phase 4] --> P5[Phase 5]
  P2 --> P6[Phase 6]
  P4 --> P6
  P5 --> P6 --> P7[Phase 7] --> P8[Phase 8]
```

Teile von Phase 6 (zum Beispiel das Monitoring-Gerüst) dürfen nach G-2 parallel zu Phase 3–5 beginnen, wenn der
Projektinhaber das freigibt. Die Abhängigkeiten sind je Phase angegeben.

## Für alle Phasen geltende Querschnittsanforderungen

Jede Phase erfüllt zusätzlich zu ihren eigenen Kriterien:

- **Security:** Das Threat Model ist für neue Komponenten und Schnittstellen aktualisiert ([THREAT_MODEL.md](docs/security/THREAT_MODEL.md)). Die [SECURITY_CHECKLIST.md](docs/security/SECURITY_CHECKLIST.md) ist abgearbeitet. Es gibt keine offenen kritischen oder hohen Findings. Dependency- und Secret-Scanning sind grün.
- **Tests:** Die Testarten aus [TEST_STRATEGY.md](docs/development/TEST_STRATEGY.md) sind für die Phase umgesetzt. Ergebnisse werden **nur** nach tatsächlicher Durchführung als bestanden protokolliert (REQ-TST-005).
- **Dokumentation:** Neue Entscheidungen haben einen ADR. Betroffene Architektur- und Betriebsdokumente sind aktuell. [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) und [docs/memory/](docs/memory/INDEX.md) sind gepflegt.
- **Definition of Done:** gemäß [DEFINITION_OF_DONE.md](docs/development/DEFINITION_OF_DONE.md).
- **Freigabe:** Der Projektinhaber gibt jede Phase ausdrücklich frei (G-x). Ohne Freigabe beginnt keine Folgephase.

---

## Phase 0 – Architecture & Project Foundation

**Ziel:** Ein vollständiges, gepflegtes Projektfundament, auf dem Phase 1 ohne Architekturlücken beginnen kann.

**Abhängigkeiten:** keine

| ID | Arbeitspaket | Anforderungen |
|---|---|---|
| T-0.01 | Arbeitsordner untersuchen und Dokumentationsstruktur anlegen | REQ-DOC-001 |
| T-0.02 | Systemarchitektur, Komponenten, Repository-Layout | REQ-ARCH-001…010 |
| T-0.03 | Anforderungskatalog mit IDs und Glossar | REQ-DOC-001 |
| T-0.04 | Configuration Engine, Datenmodell, Plattformabstraktion, Netzwerkfunktionen, HA, Multi-Router | REQ-CFG-*, REQ-OS-*, REQ-HA-*, REQ-MR-* |
| T-0.05 | ADR-0001 bis ADR-0024 (Proposed) | REQ-DOC-004, REQ-ARCH-010 |
| T-0.06 | Security-Konzept, Threat Model, AuthN/AuthZ, Agent-Sicherheit, Secrets, Audit | REQ-SEC-022, REQ-SEC-* |
| T-0.07 | API-Konzept, Agent-Protokoll, TransFibre- und NetBox-Integration | REQ-API-*, REQ-INT-* |
| T-0.08 | Installer-, OS-, Controller-Deployment-, Backup- und Update-Konzept | REQ-INS-*, REQ-OS-*, REQ-BKP-*, REQ-UPD-* |
| T-0.09 | Coding Standards, Git-Workflow, Teststrategie, Labor, Release-Prozess, DoD, Lizenzierung | REQ-TST-*, REQ-GEN-005 |
| T-0.10 | Designsystem und UX-Spezifikation | REQ-UI-001…013 |
| T-0.11 | Monitoring-, DR- und Produktionsfreigabekonzept | REQ-MON-*, REQ-BKP-007, REQ-DOC-007 |
| T-0.12 | CLAUDE.md, AGENTS.md, Projektgedächtnis, Projektstatus, Übergabe | REQ-DOC-002, REQ-DOC-003, REQ-DOC-006 |
| T-0.13 | Abschlussprüfung: Vollständigkeit, Links, Widersprüche, Roadmap-Abdeckung, Risiken | REQ-DOC-001…005 |

**Meilensteine:** M-0.1 Kerndokumente (Architektur, Anforderungen, Entscheidungsregister) · M-0.2 Fachdokumente und ADRs · M-0.3 Abschlussprüfung und Übergabe

**Akzeptanzkriterien:**
- Alle Dateien aus Abschnitt 16 des Auftrags existieren und haben konkreten Inhalt.
- Alle relativen Links sind gültig (automatisch geprüft).
- Jede Anforderung aus [REQUIREMENTS.md](docs/REQUIREMENTS.md) ist mindestens einem Arbeitspaket zugeordnet (siehe [Traceability](#traceability)).
- Keine widersprüchlichen Architekturentscheidungen zwischen Dokumenten und ADRs.
- Offene Entscheidungen stehen in [OPEN_QUESTIONS.md](docs/memory/OPEN_QUESTIONS.md).

**Definition of Done:** Akzeptanzkriterien erfüllt, Projektstatus und Gedächtnis aktuell, Übergabe in [HANDOVER.md](docs/memory/HANDOVER.md) geschrieben.
**Sicherheitsanforderungen:** Threat Model und Security-Konzept liegen vor. Keine Secrets im Repository.
**Testanforderungen:** Automatischer Link-Check der Dokumentation. Es gibt noch keine Softwaretests, weil kein Code existiert.
**Dokumentationsanforderungen:** siehe Arbeitspakete.
**Bekannte Risiken:** Entscheidungen bleiben `Proposed`, bis der Projektinhaber sie freigibt. Versionsangaben stammen aus Recherche und sind nicht verifiziert.
**Abschlussfreigabe (G-0):** Der Projektinhaber prüft die Kernentscheidungen (siehe [HANDOVER.md](docs/memory/HANDOVER.md)) und gibt Phase 1 ausdrücklich frei. Mindestens zu klären: OQ-002 (Lizenz-Grundrichtung), OQ-013 (CI und Signierung) und OQ-014 (Mandantenmodell). Spätestens bis G-1 außerdem OQ-001.

---

## Phase 1 – Core Platform

**Ziel:** Ein lauffähiges, sicheres Gerüst aller Kernprozesse auf den drei Ziel-Distributionen. Es wird noch keine
Netzwerkkonfiguration angewendet.

**Abhängigkeiten:** G-0. Entscheidungen zu OQ-002, OQ-013 und OQ-014. Spikes zu OQ-003 und OQ-007 erfolgen innerhalb von M-1.2.

| ID | Arbeitspaket | Anforderungen |
|---|---|---|
| T-1.01 | Go-Modul, Verzeichnisstruktur nach [REPOSITORY_LAYOUT.md](docs/architecture/REPOSITORY_LAYOUT.md), Build für amd64 und arm64; Gerüst aller Komponenten; austauschbarer Produktname | REQ-ARCH-001, REQ-ARCH-002, REQ-OS-003, REQ-GEN-001, REQ-GEN-004 |
| T-1.02 | CI: Lint, Tests, govulncheck, Secret- und Lizenzscan, SBOM, Signatur-Gerüst | REQ-SEC-016, REQ-SEC-017 |
| T-1.03 | Persistenzschicht: PostgreSQL und SQLite, Migrationsframework, Schema-Versionierung | REQ-UPD-004 |
| T-1.04 | Spike und Entscheidung: Datenbank im Standalone-Modus (OQ-003) und SQLite-Treiber (OQ-007) | REQ-ARCH-008 |
| T-1.05 | PAL: Erkennung (os-release, Kernel, Module, systemd, Paketmanager, FRR, MAC-Systeme, Netzwerkmanager, cloud-init, Firewalls) auf Debian 13, Debian 12, Ubuntu 24.04 | REQ-OS-001, REQ-OS-004…006 |
| T-1.06 | Capability-Modell, Capability-API und -Anzeige | REQ-OS-007, REQ-MR-004 |
| T-1.07 | PKI: Controller-CA, Agent-Zertifikate, Rotation, Revocation | REQ-SEC-002, REQ-SEC-003 |
| T-1.08 | Agent-Controller-Session (gRPC/mTLS, ausgehend), Enrollment, Heartbeat, Wiederanmeldung | REQ-MR-001, REQ-MR-010 |
| T-1.09 | `rp-helper`-Gerüst: Socket, Peer-Credentials, Operationskatalog (lesende Operationen), Hardening | REQ-SEC-020, REQ-SEC-001 |
| T-1.10 | Benutzer, Argon2id, TOTP, Sessions, API-Tokens mit Scopes, Brute-Force-Schutz, IP-Allowlists | REQ-SEC-004, -005, -008…011 |
| T-1.11 | RBAC mit allen Rollen, Ressourcen-Scopes (Modell), Mandantentrennung | REQ-IAM-001…003 |
| T-1.12 | Audit Engine (Hash-Kette) im Controller und lokal im Agent | REQ-SEC-015, REQ-API-011 |
| T-1.13 | Minimale REST-API (OpenAPI 3.1): Auth, Benutzer, Router, Capabilities, Audit, Fehlerformat, Pagination, Idempotency | REQ-API-001, -003, -004, -008, -009 |
| T-1.14 | `rpctl` mit lokalem Notfallzugang | REQ-SEC-021 |
| T-1.15 | Web-UI-Gerüst: Login, Layout, Dark/Light, i18n de/en, Fehlerdialog, Geräte- und Capability-Ansicht | REQ-UI-001…003, REQ-UI-008, REQ-UI-012 |
| T-1.16 | Installer-Grundlage: Preflight, Backup, Pakete, Benutzer, Units, TLS, Erst-Admin, Registrierung, Health Check, Uninstall | REQ-INS-001…012 |
| T-1.17 | DEB-Pakete, signiertes APT-Repository (Testkanal), SemVer | REQ-UPD-001, REQ-UPD-003 |
| T-1.18 | Basis-Systemmetriken und strukturierte Logs | REQ-MON-001, REQ-MON-011 |
| T-1.19 | Labor-Bootstrap (Proxmox, nach Freigabe OQ-019) | REQ-TST-003, REQ-TST-004 |
| T-1.20 | Nachweis: Controller- oder UI-Neustart beeinflusst keine Router-Dienste; Plane-Trennung | REQ-UPD-008, REQ-SEC-018, REQ-ARCH-003, REQ-ARCH-005 |

**Meilensteine:**

| ID | Meilenstein | Arbeitspakete |
|---|---|---|
| M-1.1 | Repository- und Build-Fundament | T-1.01, T-1.02 |
| M-1.2 | Persistenz und Systemerkennung | T-1.03…T-1.06 |
| M-1.3 | Agent-Controller-Kommunikation | T-1.07…T-1.09 |
| M-1.4 | Identität und Zugriff | T-1.10…T-1.12, T-1.14 |
| M-1.5 | Minimale API, CLI, UI-Gerüst, Installer, Pakete, Labor | T-1.13, T-1.15…T-1.20 |

**Akzeptanzkriterien:**
- Agent registriert sich per Bootstrap-Token, erhält ein Zertifikat, rotiert es und kann gesperrt werden. Ein gesperrter Agent wird abgewiesen.
- Ein Controller-Ausfall wird vom Agent erkannt. Nach der Rückkehr meldet er sich ohne manuellen Eingriff wieder an.
- Capabilities der drei Ziel-Distributionen werden korrekt erkannt und in API und UI angezeigt. Nachweis im Labor bzw. in VMs. Ohne Nachweis gilt eine Distribution als nicht verifiziert.
- Der Installer läuft zweimal hintereinander ohne Fehler und ohne doppelte Änderungen. Er verändert keine Netzwerkkonfiguration.
- Die Autorisierungsmatrix ist durch Tests abgedeckt. Cross-Tenant-Zugriffe werden abgewiesen.
- Keine Komponente außer `rp-helper` läuft mit erhöhten Rechten.

**Definition of Done:** siehe Querschnitt. Zusätzlich gilt: OpenAPI-Spezifikation und Implementierung sind konsistent (Contract-Tests).
**Sicherheitsanforderungen:** mTLS durchgängig, Argon2id, keine Standardpasswörter, Hardening der systemd-Units, Fuzzing der Helper-Eingaben begonnen, Threat Model für TB1–TB4 verifiziert.
**Testanforderungen:** Unit- und Integrationstests (DB, gRPC), API-Tests, AuthZ-Matrix-Tests, Installer-Tests auf frischen VMs (Debian 12, Debian 13, Ubuntu 24.04), erste Fuzz-Ziele.
**Dokumentationsanforderungen:** ADR-0010 (Standalone-DB, SQLite-Treiber) und ADR-0013 (endgültige Capability-Liste des Helpers) aktualisiert. Installations- und Betriebshinweise für Entwickler.
**Bekannte Risiken:** R-003 (Standalone-DB-Komplexität), R-006 (Distributionsunterschiede), R-010 (Verzögerung durch offene Entscheidungen).
**Abschlussfreigabe (G-1):** Demonstration im Labor und Freigabe durch den Projektinhaber.

---

## Phase 2 – Configuration Engine

**Ziel:** Die Configuration Engine ist vollständig und robust nutzbar. Zunächst kommen eine minimale Modellmenge
(System, Hostname, Interfaces-Beschreibung, Loopback-Adressen) und ein Testmodul zum Einsatz, an denen alle
Mechanismen nachgewiesen werden.

**Abhängigkeiten:** G-1. Entscheidung zu OQ-004 (M-2.1) und OQ-006 (M-2.3).

| ID | Arbeitspaket | Anforderungen |
|---|---|---|
| T-2.01 | Typisiertes, versioniertes Konfigurationsmodell, kanonisches JSON, Schema-Generierung | REQ-CFG-001, REQ-CFG-020 |
| T-2.02 | Feature-Modul-Schnittstelle und Referenzmodul | REQ-ARCH-009 |
| T-2.03 | Validierung: Syntax, Semantik, Referenzen und Abhängigkeitsgraph, Capabilities | REQ-CFG-004…007 |
| T-2.04 | Candidate-Sessions, Changesets, Optimistic Locking | REQ-CFG-002, -003, -014 |
| T-2.05 | Diff (Modell und Artefakte, Secrets maskiert), Dry Run | REQ-CFG-008, -009 |
| T-2.06 | Revisionen, Historie, Archiv, Commit | REQ-CFG-010, -013 |
| T-2.07 | Apply-Pipeline mit Journal, geordneten Schritten und Kompensationen | REQ-CFG-015, -018 |
| T-2.08 | Commit Confirmed lokal plus unabhängige Rückfallsicherung | REQ-CFG-011 |
| T-2.09 | Rollback | REQ-CFG-012 |
| T-2.10 | Crash- und Reboot-Recovery, Boot ohne Controller | REQ-CFG-017, REQ-ARCH-006, REQ-ARCH-007 |
| T-2.11 | Drift Detection (lokal) | REQ-CFG-016, REQ-MR-008 |
| T-2.12 | Jobs, Deployments pro Router, Offline-Semantik | REQ-API-005, REQ-MR-007 |
| T-2.13 | API und UI: Candidate, Diff, Änderungswarteschlange, Commit, Confirm, Rollback, Gefahrenhinweise | REQ-API-010, REQ-UI-006, REQ-UI-011 |
| T-2.14 | Lokale automatische Konfigurationsbackups | REQ-BKP-001 |
| T-2.15 | Netzwerk-Namespace-Testharness in der CI | REQ-TST-002 |

**Meilensteine:**

| ID | Meilenstein | Arbeitspakete |
|---|---|---|
| M-2.1 | Konfigurationsmodell und Validierung | T-2.01…T-2.03 |
| M-2.2 | Candidate, Diff, Commit, Revisionen | T-2.04…T-2.06 |
| M-2.3 | Commit Confirmed, Rollback, Journal, Crash Recovery | T-2.07…T-2.10, T-2.14 |
| M-2.4 | Drift Detection, Jobs, Offline-Semantik, UI | T-2.11…T-2.13, T-2.15 |

**Akzeptanzkriterien:**
- Ein Commit Confirmed ohne Bestätigung führt nach Ablauf **lokal** zum Rollback, auch wenn der Controller nicht erreichbar ist.
- Kill-Tests an jedem Pipeline-Schritt enden in einem definierten Zustand: vollständig angewendet, vollständig kompensiert oder ein expliziter Fehlerzustand. Nie in einem undefinierten Zustand.
- Nach einem Reboot ohne Controller ist die letzte bestätigte Revision aktiv.
- Ein offline Router erhält ein Deployment nie mit dem Status „confirmed", bevor der Agent die Bestätigung gemeldet hat.
- Gleichzeitige Commits auf derselben `base_revision` führen zu genau einem Erfolg und einem Konflikt.

**Definition of Done:** siehe Querschnitt.
**Sicherheitsanforderungen:** Signierte Konfigurations-Bundles. Secrets erscheinen in Diffs und Logs maskiert. Autorisierung pro Commit, Confirm und Rollback. Audit jedes Zustandsübergangs.
**Testanforderungen:** Commit- und Rollback-Tests, Crash-Recovery-Tests mit Fault Injection, Reboot-Persistence-Tests (VM), Fuzzing von Parser und Validator, Netzwerk-Namespace-Tests.
**Dokumentationsanforderungen:** [CONFIGURATION_ENGINE.md](docs/architecture/CONFIGURATION_ENGINE.md) und [DATA_MODEL.md](docs/architecture/DATA_MODEL.md) aktualisiert. ADR-0011 und ADR-0012 zur Freigabe vorgelegt.
**Bekannte Risiken:** R-001 (Teilanwendung über Dienste hinweg), R-002 (Lockout).
**Abschlussfreigabe (G-2):** Vorführung der Recovery-Szenarien im Labor und Freigabe durch den Projektinhaber.

---

## Phase 3 – Linux Router Fundamentals

**Ziel:** Der Router leitet IPv4- und IPv6-Verkehr mit Interfaces, Layer 2, statischen Routen, Firewall und NAT
produktionsnah weiter. Alles läuft über die Configuration Engine.

**Abhängigkeiten:** G-2. Entscheidung zu OQ-017 (M-3.1) und OQ-008 (M-3.3).

| ID | Arbeitspaket | Anforderungen |
|---|---|---|
| T-3.01 | Interface Ownership und Koexistenz mit Netzwerkmanagern | REQ-OS-008, REQ-FW-009 |
| T-3.02 | Ethernet, Loopback/Dummy, MTU, Aliase | REQ-L2-001, REQ-L2-006, REQ-L2-007 |
| T-3.03 | IPv4- und IPv6-Adressierung, Kernel-Forwarding als Data Plane | REQ-L2-002, REQ-RT-001, REQ-ARCH-004 |
| T-3.04 | VLAN und QinQ | REQ-L2-003 |
| T-3.05 | Bonding und LACP | REQ-L2-004 |
| T-3.06 | Bridges (VLAN-aware) | REQ-L2-005 |
| T-3.07 | Statische Routen | REQ-RT-002 |
| T-3.08 | Firewall: Zonen, Policies, Regeln, Gruppen, Conntrack, Logging, Zähler, Rate Limits | REQ-FW-001…008 |
| T-3.09 | Management-Zugangsschutz (Lockout-Erkennung, erzwungenes Commit Confirmed) | REQ-FW-010 |
| T-3.10 | NAT-Grundlagen: SNAT, DNAT, Masquerading, Portweiterleitungen, Hairpin | REQ-NAT-001, REQ-NAT-002 |
| T-3.11 | Interface-Metriken mit Counter-Reset-Behandlung | REQ-MON-002, REQ-MON-009 |
| T-3.12 | UI-Bereiche Interfaces, Routing (statisch), Firewall, NAT | REQ-UI-004 |
| T-3.13 | Proxmox-Labortests (Debian 13, Debian 12, Ubuntu 24.04) | REQ-TST-003 |

**Meilensteine:**

| ID | Meilenstein | Arbeitspakete |
|---|---|---|
| M-3.1 | Interfaces und Adressierung | T-3.01…T-3.03 |
| M-3.2 | Layer 2 und statische Routen | T-3.04…T-3.07 |
| M-3.3 | Firewall | T-3.08, T-3.09 |
| M-3.4 | NAT-Grundlagen | T-3.10 |
| M-3.5 | Labortests auf Proxmox | T-3.11…T-3.13 |

**Akzeptanzkriterien:**
- Auf allen drei Ziel-Distributionen sind Interfaces, VLANs, Bonds, Bridges, statische Routen, Firewall und NAT im Labor nachgewiesen. Die Ergebnisse sind protokolliert.
- Fremde nftables-Tabellen (z. B. von Docker) bleiben nach Commits unverändert.
- Ein Commit, der den aktuellen Management-Zugang blockieren würde, wird gewarnt und läuft nur als Commit Confirmed. Ohne Bestätigung stellt der Router den Zugang selbstständig wieder her.
- Paketbasierte Firewall-Tests (erlaubt/verweigert, IPv4/IPv6, Zustände) laufen in Netzwerk-Namespaces grün.

**Definition of Done:** siehe Querschnitt.
**Sicherheitsanforderungen:** Validierung von Interface-Namen und aller Felder vor dem Helper. Keine Shell. Default-Policies dokumentiert.
**Testanforderungen:** Netzwerk-Namespace-Tests, Firewall-Tests, Reboot-Persistence, Labortests auf allen Ziel-Distributionen.
**Dokumentationsanforderungen:** [NETWORK_FEATURES.md](docs/architecture/NETWORK_FEATURES.md) und [OS_COMPATIBILITY.md](docs/deployment/OS_COMPATIBILITY.md) mit tatsächlichen Testergebnissen aktualisiert. Benutzerdokumentation der Funktionen.
**Bekannte Risiken:** R-004 (Konflikte mit Netzwerkmanagern), R-002 (Lockout).
**Abschlussfreigabe (G-3):** Laborprotokoll und Freigabe durch den Projektinhaber.

---

## Phase 4 – Advanced Routing & Tunnels

**Ziel:** Dynamisches Routing mit FRRouting und Tunnel für Provider-Szenarien.

**Abhängigkeiten:** G-3. Entscheidung zu OQ-005 (M-4.1).

| ID | Arbeitspaket | Anforderungen |
|---|---|---|
| T-4.01 | FRR-Integration: Ownership, Rendering, inkrementeller Reload ohne unnötige Neustarts | REQ-CFG-019 |
| T-4.02 | BGP: eBGP, iBGP, MP-BGP, Peer-Gruppen, Route Reflectors, Max-Prefix | REQ-RT-006, REQ-RT-008 |
| T-4.03 | BGP-Policies und Route-Leak-Schutz (RFC 8212) | REQ-RT-007, REQ-RT-014 |
| T-4.04 | RPKI (RTR) und Origin Validation | REQ-RT-009 |
| T-4.05 | OSPFv2 und OSPFv3 | REQ-RT-010 |
| T-4.06 | BFD | REQ-RT-011 |
| T-4.07 | Route Redistribution | REQ-RT-012 |
| T-4.08 | VRF, Multiple Routing Tables, PBR | REQ-RT-003, REQ-RT-004 |
| T-4.09 | ECMP | REQ-RT-005 |
| T-4.10 | Router Advertisements | REQ-RT-013 |
| T-4.11 | WireGuard mit Peer-Verwaltung | REQ-TUN-001 |
| T-4.12 | GRE, GREtap, IPIP, VXLAN, Tunnel-MTU | REQ-TUN-002…004 |
| T-4.13 | Routing- und Tunnel-Metriken, Tunnel-Monitoring | REQ-MON-003, REQ-MON-004, REQ-TUN-005 |
| T-4.14 | Große Tabellen: serverseitige Pagination für RIB und Nachbarn | REQ-UI-009 |
| T-4.15 | UI-Bereiche BGP, OSPF, RPKI, Tunnels | REQ-UI-004 |

**Meilensteine:**

| ID | Meilenstein | Arbeitspakete |
|---|---|---|
| M-4.1 | FRR-Integration und BGP | T-4.01…T-4.03 |
| M-4.2 | OSPF, BFD, RPKI | T-4.04…T-4.07 |
| M-4.3 | VRF, PBR, ECMP, Router Advertisements | T-4.08…T-4.10 |
| M-4.4 | Tunnel | T-4.11…T-4.15 |

**Akzeptanzkriterien:**
- BGP-Sessions zu `lab-upstream` (AS64496) und `lab-customer` (AS65020) im Labor. Ohne explizite Export-Policy wird nichts exportiert.
- Route-Leak-Tests: Kundenrouten erreichen den Upstream nur gemäß Policy. Upstream-Routen erreichen keine anderen Upstreams.
- Policy-Änderungen lösen keinen Neustart von `bgpd` aus. Sessions bleiben bestehen, solange die Änderung es zulässt.
- RPKI-invalid-Präfixe werden gemäß Policy behandelt.
- WireGuard-, GRE- und GREtap-Tunnel sind zwischen Laborroutern funktionsfähig, und die MTU wird korrekt berechnet.

**Definition of Done:** siehe Querschnitt.
**Sicherheitsanforderungen:** BGP-Secrets (MD5/TCP-AO) sind verschlüsselt und maskiert. WireGuard-Private-Keys verlassen den Router nicht, außer in verschlüsselten Backups. Bogon-, Max-Prefix- und RPKI-Vorlagen sind vorhanden.
**Testanforderungen:** FRRouting-Integrationstests, BGP-Route-Leak-Prevention-Tests, Topologietests, Tunneltests.
**Dokumentationsanforderungen:** ADR-0004 nach dem OQ-005-Spike aktualisiert. FRR-Versionsmatrix mit tatsächlich getesteten Versionen.
**Bekannte Risiken:** R-005 (FRR-Versionsunterschiede), R-007 (Route Leaks).
**Abschlussfreigabe (G-4):** Laborprotokoll und Freigabe durch den Projektinhaber.

---

## Phase 5 – High Availability & Traffic Management

**Ziel:** Ausfallsichere Gateway-Paare und Traffic Management für Provider-Betrieb.

**Abhängigkeiten:** G-4.

| ID | Arbeitspaket | Anforderungen |
|---|---|---|
| T-5.01 | keepalived-Integration: VRRP, HA-Gruppen, virtuelle Gateways, Tracking, Health Checks | REQ-HA-001, REQ-HA-002 |
| T-5.02 | Konfigurationssynchronisierung in HA-Gruppen | REQ-HA-003 |
| T-5.03 | conntrackd: Conntrack- und NAT-State-Synchronisierung | REQ-HA-004 |
| T-5.04 | Geplanter Failover, Wartungsmodus | REQ-HA-005 |
| T-5.05 | Split-Brain-Erkennung und Gegenmaßnahmen | REQ-HA-006 |
| T-5.06 | Kopplung von VRRP-Rolle, Routing und Präfix-Zuständigkeit, asymmetrisches Routing, Tunnel | REQ-HA-008 |
| T-5.07 | NAT-Pools, Portbereiche, CGNAT inkl. Zuordnungsprotokoll | REQ-NAT-003, REQ-NAT-004 |
| T-5.08 | Conntrack-Ansicht | REQ-NAT-005 |
| T-5.09 | QoS: HTB, CAKE, FQ-CoDel, IFB, DSCP, Bandbreitenlimits | REQ-QOS-001…004 |
| T-5.10 | Traffic-Statistiken und PPS | REQ-QOS-005 |
| T-5.11 | Multi-WAN | REQ-QOS-006 |
| T-5.12 | HA-, NAT- und Conntrack-Metriken | REQ-MON-005 |
| T-5.13 | UI-Bereiche HA, NAT (erweitert), Traffic Management | REQ-UI-004 |

**Meilensteine:**

| ID | Meilenstein | Arbeitspakete |
|---|---|---|
| M-5.1 | VRRP und HA-Gruppen | T-5.01, T-5.02, T-5.04 |
| M-5.2 | Conntrack-Sync und Split-Brain-Schutz | T-5.03, T-5.05, T-5.06 |
| M-5.3 | CGNAT und NAT-Pools | T-5.07, T-5.08 |
| M-5.4 | QoS und Traffic Shaping | T-5.09, T-5.10 |
| M-5.5 | Multi-WAN | T-5.11…T-5.13 |

**Akzeptanzkriterien:**
- Bei einem Failover (Link, Knoten, Upstream) bleiben bestehende NAT-Verbindungen im Labor erhalten, soweit conntrackd das leistet. Grenzen sind dokumentiert.
- Ein simulierter Split-Brain wird erkannt, und die Gegenmaßnahmen greifen.
- Ein geplanter Failover und der Wartungsmodus laufen ohne Paketverlust über der gemessenen und protokollierten Schwelle.
- Shaping-Limits werden in reproduzierbaren Messungen eingehalten (Messmethode dokumentiert).

**Definition of Done:** siehe Querschnitt.
**Sicherheitsanforderungen:** VRRP-Authentifizierung bzw. Unicast-Peers, isolierter Sync-Link, CGNAT-Zuordnungsprotokoll mit Aufbewahrungsregeln (OQ-024).
**Testanforderungen:** HA-Failover-Tests, Split-Brain-Simulation, QoS-Messungen, Conntrack-Sync-Tests.
**Dokumentationsanforderungen:** [HIGH_AVAILABILITY.md](docs/architecture/HIGH_AVAILABILITY.md) mit Testergebnissen, Betriebsrunbooks für Failover.
**Bekannte Risiken:** R-008 (Split-Brain), R-009 (Grenzen der Zustandssynchronisierung).
**Abschlussfreigabe (G-5):** Failover-Protokolle und Freigabe durch den Projektinhaber.

---

## Phase 6 – Multi-Router Management

**Ziel:** Zentrale Verwaltung vieler Router mit Change Management, Monitoring, Backups und Updates.

**Abhängigkeiten:** G-2 (Grundlagen), G-4 und G-5 (für die vollständige Feature-Abdeckung). Entscheidungen zu OQ-011, OQ-012, OQ-016, OQ-021 und OQ-023.

| ID | Arbeitspaket | Anforderungen |
|---|---|---|
| T-6.01 | Standorte, Router-Gruppen, HA-Gruppen zentral | REQ-MR-002 |
| T-6.02 | Konfigurationsvorlagen und gemeinsame Policies | REQ-MR-003 |
| T-6.03 | Change Requests, Vier-Augen-Prinzip, geplante Änderungen, Wartungsfenster | REQ-IAM-004, REQ-MR-005 |
| T-6.04 | Multi-Router-Orchestrierung (Wellen, Canary, Stop-on-Failure) | REQ-CFG-021 |
| T-6.05 | Ressourcenbezogene Berechtigungen vollständig | REQ-IAM-002 |
| T-6.06 | Passkeys und OIDC | REQ-SEC-006, REQ-SEC-007 |
| T-6.07 | Monitoring: VictoriaMetrics, Live-Metriken (WebSocket), Aufbewahrung | REQ-MON-006, REQ-MON-010, REQ-API-007, REQ-UI-007 |
| T-6.08 | Alarmierung (Discord, E-Mail, Webhooks) | REQ-MON-007, REQ-API-006 |
| T-6.09 | Zentrale Backups: verschlüsselt, S3, Datenbank, Ersatzrouter-Restore, Restore-Tests | REQ-BKP-001…006, REQ-SEC-014, REQ-MR-009 |
| T-6.10 | Updates: Kanäle, Kompatibilitätsmatrix, rollierend, HA-gestaffelt, Rollback | REQ-UPD-002, REQ-UPD-005…007, REQ-MR-006, REQ-HA-007 |
| T-6.11 | Zentrale Drift Detection und Zustandsüberwachung | REQ-MR-008 |
| T-6.12 | Diagnostics (Ping, Traceroute, Paketmitschnitt mit festen, validierten Parametern) | REQ-UI-004 |
| T-6.13 | Globale Suche und Topologieansicht | REQ-UI-005, REQ-UI-010 |
| T-6.14 | Grafischer Ersteinrichtungsassistent vollständig | REQ-INS-001 |
| T-6.15 | Controller-HA (gemäß Entscheidung zu OQ-016) | REQ-ARCH-006 |

**Meilensteine:**

| ID | Meilenstein | Arbeitspakete |
|---|---|---|
| M-6.1 | Standorte, Gruppen, Vorlagen, Change Management, Passkeys, OIDC | T-6.01…T-6.06, T-6.13, T-6.14 |
| M-6.2 | Monitoring, Alarmierung, VictoriaMetrics | T-6.07, T-6.08 |
| M-6.3 | Zentrale Backups | T-6.09 |
| M-6.4 | Updates | T-6.10, T-6.15 |
| M-6.5 | Diagnostics und zentrale Drift Detection | T-6.11, T-6.12 |

**Akzeptanzkriterien:**
- Ein Deployment auf eine Gruppe mit einem absichtlich offline geschalteten Router meldet diesen als `offline_waiting` und nie als erfolgreich.
- Ein rollierendes Update eines HA-Paars erfolgt ohne Unterbrechung über der protokollierten Schwelle.
- Ein Restore auf einem Ersatzrouter (andere Interface-Namen) funktioniert mit Interface-Mapping.
- Diagnosewerkzeuge bieten keine freie Befehlseingabe.

**Definition of Done:** siehe Querschnitt.
**Sicherheitsanforderungen:** Vier-Augen-Regeln, Webhook-SSRF-Schutz, verschlüsselte Backups, signierte Updates mit Prüfung vor der Installation.
**Testanforderungen:** Update-Tests (N-1 → N), Backup-Restore-Tests, E2E-Tests des UI, Last-Vorabtests.
**Dokumentationsanforderungen:** Betriebshandbuch, [MULTI_ROUTER.md](docs/architecture/MULTI_ROUTER.md), [UPDATE_STRATEGY.md](docs/deployment/UPDATE_STRATEGY.md) und [MONITORING.md](docs/operations/MONITORING.md) aktualisiert.
**Bekannte Risiken:** R-011 (Skalierung), R-012 (Komplexität des Change Managements).
**Abschlussfreigabe (G-6):** Demonstration mit mindestens drei Laborroutern unterschiedlicher Distributionen und Freigabe durch den Projektinhaber.

---

## Phase 7 – Hosting Integration

**Ziel:** Automatisierte Bereitstellung von Netzwerkprodukten aus dem TransFibre-Panel mit sauberer Mandantentrennung.

**Abhängigkeiten:** G-6. Antworten auf OQ-009, OQ-014 und OQ-018.

| ID | Arbeitspaket | Anforderungen |
|---|---|---|
| T-7.01 | Interne IPAM | REQ-INT-006 |
| T-7.02 | NetBox-Integration mit IPAM-Autorität pro Pool | REQ-INT-005 |
| T-7.03 | Ressourcenbesitz (Tenant, Kunde, Produkt, Service, Router) | REQ-INT-003 |
| T-7.04 | Service-Account und Scopes für das Panel, Quotas | REQ-INT-004 |
| T-7.05 | TransFibre-Integration (Lebenszyklus, Idempotenz, Webhooks, Abgleich), optional und entkoppelt | REQ-INT-001, REQ-GEN-003 |
| T-7.06 | Produktautomatisierung: VPS, IP-/BGP-/GRE-Transit, GREtap, WireGuard, Private Networks, Dedicated, Kunden-Firewall, Bandbreitenlimits | REQ-INT-002 |
| T-7.07 | Kundenspezifische Traffic-Statistiken und Kundensicht | REQ-MON-008 |
| T-7.08 | SDKs (Go, TypeScript), sofern freigegeben | REQ-EXT-009 |
| T-7.09 | UI-Bereich IPAM | REQ-UI-004 |

**Meilensteine:**

| ID | Meilenstein | Arbeitspakete |
|---|---|---|
| M-7.1 | IPAM und NetBox | T-7.01, T-7.02, T-7.09 |
| M-7.2 | TransFibre-Integration und Ressourcenbesitz | T-7.03…T-7.05 |
| M-7.3 | Produktautomatisierung | T-7.06, T-7.08 |
| M-7.4 | Kundenstatistiken und Bandbreitenlimits | T-7.07 |

**Akzeptanzkriterien:**
- Jede automatisch erstellte Ressource ist eindeutig einem Kunden, Produkt, Service und Router zugeordnet.
- Der Service-Account des Panels kann keine Management-Infrastruktur und keine Ressourcen anderer Tenants sehen oder ändern (Negativtests).
- Wiederholte Provisionierungsaufrufe mit demselben Idempotency-Key erzeugen keine Duplikate.
- Fällt NetBox aus, sind Router nicht betroffen.

**Definition of Done:** siehe Querschnitt.
**Sicherheitsanforderungen:** Tenant-Isolation-Tests, Quotas, Prefix-Filter für Kunden-BGP aus geprüften Quellen.
**Testanforderungen:** API- und E2E-Tests der Produktlebenszyklen, Negativtests zur Mandantentrennung.
**Dokumentationsanforderungen:** [TRANSFIBRE_INTEGRATION.md](docs/api/TRANSFIBRE_INTEGRATION.md) und [NETBOX_INTEGRATION.md](docs/api/NETBOX_INTEGRATION.md) mit der finalen Schnittstelle.
**Bekannte Risiken:** R-013 (unbekannte Panel-Schnittstelle), R-014 (IPAM-Doppelautorität).
**Abschlussfreigabe (G-7):** Ende-zu-Ende-Vorführung mit dem Panel (Testinstanz) und Freigabe durch den Projektinhaber.

---

## Phase 8 – Production Readiness

**Ziel:** Nachweisbare Produktionsreife gemäß [PRODUCTION_READINESS.md](docs/operations/PRODUCTION_READINESS.md).

**Abhängigkeiten:** G-7 (bzw. G-6 für Installationen ohne Hosting-Integration, wenn der Projektinhaber das freigibt).

| ID | Arbeitspaket | Anforderungen |
|---|---|---|
| T-8.01 | Externes Security-Audit und Penetrationstest | REQ-SEC-001, REQ-SEC-022 |
| T-8.02 | Belastungstests (Controller-Skalierung, große Tabellen) | REQ-MON-012 |
| T-8.03 | Reproduzierbare Leistungsbenchmarks der Data Plane | REQ-MON-012 |
| T-8.04 | Ausfallsimulationen (Controller, DB, Netz, Knoten, Standort) | REQ-ARCH-006 |
| T-8.05 | Recovery-, DR- und Restore-Übungen | REQ-BKP-007 |
| T-8.06 | Migrations- und Upgrade-Pfad-Tests | REQ-UPD-004 |
| T-8.07 | Lizenzentscheidung umgesetzt, Drittlizenzen geprüft | REQ-GEN-005 |
| T-8.08 | Produktionsfreigabe-Checkliste abgearbeitet | REQ-DOC-007 |
| T-8.09 | Planung späterer Erweiterungen und Plattformen | REQ-OS-002, REQ-EXT-001…008 |

**Meilensteine:**

| ID | Meilenstein | Arbeitspakete |
|---|---|---|
| M-8.1 | Security-Audit und Penetrationstest | T-8.01 |
| M-8.2 | Last-, Ausfall- und Recovery-Tests | T-8.02…T-8.04 |
| M-8.3 | Migration und DR-Übungen | T-8.05, T-8.06 |
| M-8.4 | Produktionsfreigabe | T-8.07…T-8.09 |

**Akzeptanzkriterien:** Alle Kriterien in [PRODUCTION_READINESS.md](docs/operations/PRODUCTION_READINESS.md) sind mit Nachweis erfüllt.
**Definition of Done:** siehe Querschnitt.
**Sicherheitsanforderungen:** Keine offenen kritischen oder hohen Findings. Threat Model final geprüft.
**Testanforderungen:** alle Testarten aus der Teststrategie mit protokollierten Ergebnissen.
**Dokumentationsanforderungen:** Betriebs-, Installations- und Benutzerdokumentation vollständig. Release Notes.
**Bekannte Risiken:** R-015 (Zeitdruck führt zu verkürzten Tests).
**Abschlussfreigabe (G-8):** Produktionsfreigabe durch den Projektinhaber.

---

## Traceability

Zuordnung der Anforderungsbereiche zu den Arbeitspaketen. Jede einzelne REQ-ID kommt in mindestens einem
Arbeitspaket dieser Roadmap vor oder ist ausdrücklich als Querschnittsanforderung markiert (geprüft bei der Abschlussprüfung von Phase 0). Ein automatischer Prüfschritt wird in Phase 1 in der CI eingeführt (T-1.02).

| Bereich | Arbeitspakete |
|---|---|
| REQ-GEN | T-1.01 (GEN-001, -004), T-7.05 (GEN-003), T-0.09 und T-8.07 (GEN-005); GEN-002 (Zielgruppen) ist Querschnitt |
| REQ-ARCH | T-0.02 (ARCH-010), T-1.01, T-1.20, T-2.02, T-2.10, T-3.03, T-6.15, T-8.04 |
| REQ-OS | T-1.05, T-1.06, T-1.16, T-3.01, T-3.13, T-8.09 |
| REQ-CFG | T-2.01…T-2.13, T-4.01, T-6.04 |
| REQ-RT | T-3.03, T-3.07, T-4.02…T-4.10 |
| REQ-L2 | T-3.02…T-3.06 |
| REQ-TUN | T-4.11…T-4.13 |
| REQ-FW | T-3.01, T-3.08, T-3.09 |
| REQ-NAT | T-3.10, T-5.07, T-5.08 |
| REQ-QOS | T-5.09…T-5.11 |
| REQ-HA | T-5.01…T-5.06, T-6.10 |
| REQ-EXT | T-7.08, T-8.09 |
| REQ-INS | T-1.16, T-6.14 |
| REQ-SEC | T-1.02, T-1.07, T-1.09, T-1.10, T-1.12, T-1.14, T-1.20, T-6.06, T-6.09, T-8.01; SEC-012, -013, -019, -023 sind Querschnitt und durch die DoD abgedeckt |
| REQ-IAM | T-1.11, T-6.03, T-6.05 |
| REQ-UI | T-1.15, T-2.13, T-3.12, T-4.14, T-4.15, T-5.13, T-6.07, T-6.12, T-6.13, T-7.09 |
| REQ-API | T-1.12, T-1.13, T-2.12, T-2.13, T-6.07, T-6.08; API-002 ist Querschnitt (DoD: API-Parität) |
| REQ-INT | T-7.01…T-7.06 |
| REQ-MR | T-1.06, T-1.08, T-2.11, T-2.12, T-6.01…T-6.03, T-6.09…T-6.11 |
| REQ-MON | T-1.18, T-3.11, T-4.13, T-5.12, T-6.07, T-6.08, T-7.07, T-8.02, T-8.03 |
| REQ-BKP | T-2.14, T-6.09, T-8.05 |
| REQ-UPD | T-1.03, T-1.17, T-1.20, T-6.10, T-8.06 |
| REQ-TST | T-1.19, T-2.15, T-3.13; TST-001, -004, -005 sind Querschnitt |
| REQ-DOC | T-0.01…T-0.13, T-8.08; DOC-006 und DOC-008 sind Querschnitt |
| REQ-UI-013 | T-0.10 (nur Phase 0) |
