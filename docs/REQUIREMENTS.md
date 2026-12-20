# Anforderungskatalog

> **Status:** Bestätigt durch den Projektauftrag (Phase 0) vom 2026-12-20. Die Anforderungen geben den Auftrag
> wieder. Die **Umsetzungsvorschläge** in den verlinkten Dokumenten bleiben `Proposed`, bis der Projektinhaber
> sie freigibt.
>
> **ID-Schema:** `REQ-<BEREICH>-<NNN>`. IDs werden nie wiederverwendet. Gestrichene Anforderungen erhalten
> den Status `Gestrichen` und bleiben in der Tabelle stehen.

## Legende

| Feld | Werte |
|---|---|
| **Prio** | **M** = Muss, **S** = Soll, **K** = Kann/später |
| **Phase** | Phase der Roadmap, in der die Anforderung erstmals erfüllt sein muss ([ROADMAP.md](../ROADMAP.md)). `X` bedeutet: phasenübergreifend, gilt in jeder Phase. |
| **§** | Abschnitt im ursprünglichen Projektauftrag |

Die Rückverfolgbarkeit „Anforderung → Arbeitspaket" steht in [ROADMAP.md, Abschnitt Traceability](../ROADMAP.md#traceability).

---

## GEN – Allgemein und Produkt

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-GEN-001 | Die Plattform wird auf bestehenden Linux-Distributionen installiert und setzt kein eigenes Betriebssystem voraus. | M | 1 | 1 |
| REQ-GEN-002 | Zielgruppen: Hostinganbieter, ISPs, Rechenzentren, Unternehmensnetze, professionelle Homelabs. | M | X | 1 |
| REQ-GEN-003 | Die Plattform funktioniert vollständig unabhängig vom TransFibre-Panel. Die Integration ist optional. | M | X | 1 |
| REQ-GEN-004 | Name und Branding sind austauschbar. Der Arbeitsname `router-platform` ist provisorisch. | M | 1 | 1 |
| REQ-GEN-005 | Es wird noch keine öffentliche Lizenz festgelegt. Optionen und Drittlizenzprüfung werden dokumentiert. | M | 0 | 22 |

## ARCH – Architektur

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-ARCH-001 | Modulares Monorepository ohne unnötige Microservices. | M | 1 | 3 |
| REQ-ARCH-002 | Komponenten: Controller, Agent, Privileged Helper, Configuration Engine, Web-UI, REST-API, CLI, Installer, Updater, Monitoring, Backup, Audit. | M | 1–6 | 3 |
| REQ-ARCH-003 | Konsequente Trennung von Management, Control und Data Plane. | M | X | 3 |
| REQ-ARCH-004 | Die Paketverarbeitung erfolgt initial im Linux-Kernel. | M | 3 | 3 |
| REQ-ARCH-005 | Controller und Web-UI sind niemals am Pakettransport beteiligt. | M | X | 3 |
| REQ-ARCH-006 | Ein Ausfall von Controller, Datenbank oder Controller-Verbindung unterbricht das Routing konfigurierter Router nicht. | M | 2 | 3 |
| REQ-ARCH-007 | Jeder Router arbeitet autonom mit der letzten bestätigten Konfiguration, auch nach einem Neustart. | M | 2 | 3 |
| REQ-ARCH-008 | Installationsrollen: Standalone Router, Router Agent, Management Controller. | M | 1 | 3 |
| REQ-ARCH-009 | Erweiterungsschnittstellen für spätere Netzwerkfunktionen. | M | 2 | 6 |
| REQ-ARCH-010 | Technologien werden nach Stabilität, Sicherheit, Lizenz, Wartbarkeit und Distributionskompatibilität bewertet. Unsicherheiten und Alternativen werden in ADRs festgehalten. | M | 0 | 4 |

## OS – Betriebssysteme und Plattformabstraktion

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-OS-001 | Erste Zielplattformen: Debian 13, Debian 12, Ubuntu 24.04 LTS. | M | 1 | 5 |
| REQ-OS-002 | Spätere Zielplattformen: weitere Ubuntu-LTS-Versionen, Rocky Linux, AlmaLinux, Fedora, weitere. | K | 8+ | 5 |
| REQ-OS-003 | Zielarchitekturen AMD64 und ARM64. | M | 1 | 5 |
| REQ-OS-004 | Platform Abstraction Layer mit distributionsspezifischen Adaptern. | M | 1 | 5 |
| REQ-OS-005 | Erkennung über `os-release`, Paketmanager und Paketnamen, Kernel-Version, Kernel-Features und -Module, systemd, FRR-Version. | M | 1 | 5 |
| REQ-OS-006 | Erkennung von SELinux, AppArmor, systemd-networkd, NetworkManager, netplan, ifupdown, cloud-init und vorhandenen Firewalls. | M | 1 | 5 |
| REQ-OS-007 | Capability Detection. Nicht unterstützte Funktionen werden in Controller und UI eindeutig als nicht verfügbar angezeigt. | M | 1 | 5 |
| REQ-OS-008 | Bestehende produktive Netzwerkkonfigurationen werden niemals unkontrolliert überschrieben. | M | X | 5 |

## CFG – Configuration Engine

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-CFG-001 | Typisiertes, versioniertes, distributionsunabhängiges Konfigurationsmodell als maßgebliche Quelle. | M | 2 | 7 |
| REQ-CFG-002 | Zustände: Candidate, Running, Confirmed, Archived. | M | 2 | 7 |
| REQ-CFG-003 | Änderungen werden gesammelt (Changesets). | M | 2 | 7 |
| REQ-CFG-004 | Syntaxvalidierung. | M | 2 | 7 |
| REQ-CFG-005 | Semantische Validierung. | M | 2 | 7 |
| REQ-CFG-006 | Referenz- und Abhängigkeitsprüfung. | M | 2 | 7 |
| REQ-CFG-007 | Capability Validation gegen den Zielrouter. | M | 2 | 7 |
| REQ-CFG-008 | Dry Run. | M | 2 | 7 |
| REQ-CFG-009 | Configuration Diff (Modell-Diff und Diff der gerenderten Artefakte). | M | 2 | 7 |
| REQ-CFG-010 | Commit. | M | 2 | 7 |
| REQ-CFG-011 | Commit Confirmed, vollständig lokal auf dem Router, mit automatischem Rollback bei fehlender Bestätigung. | M | 2 | 7 |
| REQ-CFG-012 | Rollback auf frühere Revisionen. | M | 2 | 7 |
| REQ-CFG-013 | Historische Konfigurationen und Änderungsrevisionen (Autor, Zeit, Kommentar, Ticket-Referenz). | M | 2 | 7 |
| REQ-CFG-014 | Optimistic Locking. | M | 2 | 7 |
| REQ-CFG-015 | Persistentes Transaktionsjournal. | M | 2 | 7 |
| REQ-CFG-016 | Erkennung extern vorgenommener Änderungen (Drift). | M | 2 | 7 |
| REQ-CFG-017 | Wiederherstellung nach Prozessabstürzen und Neustarts. | M | 2 | 7 |
| REQ-CFG-018 | Geordnete Operationen, persistente Wiederherstellungspunkte, kompensierende Transaktionen, explizite Fehlerzustände. Keine behauptete Atomarität über mehrere Dienste. | M | 2 | 7 |
| REQ-CFG-019 | Unnötige Neustarts von Routing-Diensten werden vermieden (inkrementelle Anwendung). | M | 4 | 7 |
| REQ-CFG-020 | Trennung von Konfigurationszustand, beobachtetem Zustand und dynamisch erlernten Routing-Daten. | M | 2 | 7 |
| REQ-CFG-021 | Eigene Orchestrierungsstrategie für Multi-Router-Änderungen, ohne Behauptung globaler Atomarität. | M | 6 | 7 |

## NET – Netzwerkfunktionen

### Routing (RT)

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-RT-001 | IPv4 und IPv6 durchgängig in allen Funktionen. | M | 3 | 6 |
| REQ-RT-002 | Statische Routen (inkl. Blackhole, Next-Hop-Interface, Distanz). | M | 3 | 6 |
| REQ-RT-003 | Multiple Routing Tables und Policy-Based Routing (ip rules). | M | 4 | 6 |
| REQ-RT-004 | VRF. | M | 4 | 6 |
| REQ-RT-005 | ECMP. | M | 4 | 6 |
| REQ-RT-006 | BGP: eBGP, iBGP, MP-BGP (IPv4/IPv6 Unicast), Peer-Gruppen, Route Reflectors. | M | 4 | 6 |
| REQ-RT-007 | BGP-Policies: Prefix Lists, Route Maps, AS-Path-Filter, Communities, Large Communities, Local Preference, MED, AS-Path-Prepending, Import- und Export-Policies. | M | 4 | 6 |
| REQ-RT-008 | Maximum Prefix Limits. | M | 4 | 6 |
| REQ-RT-009 | RPKI und RPKI Origin Validation (RTR zu externen Validatoren). | M | 4 | 6 |
| REQ-RT-010 | OSPFv2 und OSPFv3. | M | 4 | 6 |
| REQ-RT-011 | BFD. | M | 4 | 6 |
| REQ-RT-012 | Route Redistribution (mit Policy). | M | 4 | 6 |
| REQ-RT-013 | Router Advertisements (IPv6). | M | 4 | 6 |
| REQ-RT-014 | Schutz vor Route Leaks: Ohne explizite Export-Policy wird bei eBGP nichts exportiert (RFC 8212-Verhalten). | M | 4 | 6, 21 |

### Interfaces und Layer 2 (L2)

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-L2-001 | Ethernet-Interfaces (Status, MTU, Aliase/Beschreibungen). | M | 3 | 6 |
| REQ-L2-002 | IPv4- und IPv6-Adresszuweisung (statisch). DHCP-Client am Interface als S. | M | 3 | 6 |
| REQ-L2-003 | VLAN/802.1Q und QinQ (802.1ad). | M | 3 | 6 |
| REQ-L2-004 | Bonding inkl. LACP/802.3ad. | M | 3 | 6 |
| REQ-L2-005 | Bridges (inkl. VLAN-aware Bridge). | M | 3 | 6 |
| REQ-L2-006 | Loopback- und Dummy-Interfaces. | M | 3 | 6 |
| REQ-L2-007 | MTU-Verwaltung mit Konsistenzprüfung (Parent/Child, Tunnel-Overhead). | M | 3 | 6 |

### Tunnel (TUN)

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-TUN-001 | WireGuard (Kernel) inkl. Peer-Verwaltung. | M | 4 | 6 |
| REQ-TUN-002 | GRE, GREtap, IPIP (IPv4 und IPv6 Underlay soweit vom Kernel unterstützt). | M | 4 | 6 |
| REQ-TUN-003 | VXLAN (statisch, ohne EVPN). | S | 4 | 6 |
| REQ-TUN-004 | Tunnel-MTU-Berechnung und -Verwaltung. | M | 4 | 6 |
| REQ-TUN-005 | Tunnel-Monitoring (Erreichbarkeit, Handshakes, Zähler). | M | 4 | 6 |

### Firewall (FW)

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-FW-001 | Stateful und stateless Regeln. | M | 3 | 6 |
| REQ-FW-002 | Zonenbasierte Firewall. | M | 3 | 6 |
| REQ-FW-003 | Input-, Output- und Forward-Policies. | M | 3 | 6 |
| REQ-FW-004 | Netzwerk-, IP- und Portgruppen (nftables-Sets). | M | 3 | 6 |
| REQ-FW-005 | Connection Tracking (Zustände, Helper nur explizit). | M | 3 | 6 |
| REQ-FW-006 | IPv4- und IPv6-Firewall (Familie `inet`). | M | 3 | 6 |
| REQ-FW-007 | Logging (rate-limitiert) und Regelzähler. | M | 3 | 6 |
| REQ-FW-008 | Rate Limits (limit/meter). | M | 3 | 6 |
| REQ-FW-009 | Koexistenz mit fremden nftables-Tabellen. Die Plattform verwaltet nur eigene Tabellen. | M | 3 | 5, 8 |
| REQ-FW-010 | Schutz des Management-Zugangs: Eine Änderung, die den aktuellen Management-Zugang blockieren würde, erzeugt eine Warnung und erzwingt Commit Confirmed. | M | 3 | 8, 11 |

### NAT (NAT)

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-NAT-001 | SNAT, DNAT, Masquerading. | M | 3 | 6 |
| REQ-NAT-002 | Portweiterleitungen und Hairpin NAT. | M | 3 | 6 |
| REQ-NAT-003 | NAT-Pools und Portbereiche. | M | 5 | 6 |
| REQ-NAT-004 | CGNAT (inkl. Port-Block-Zuweisung und Protokollierung der Zuordnungen). | M | 5 | 6 |
| REQ-NAT-005 | Sicht auf Connection-Tracking-Einträge (paginiert, gefiltert). | M | 5 | 6 |

### Traffic Management (QOS)

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-QOS-001 | QoS und Traffic Shaping mit HTB, CAKE, FQ-CoDel. | M | 5 | 6 |
| REQ-QOS-002 | Ingress-Shaping über IFB. | M | 5 | 6 |
| REQ-QOS-003 | DSCP-Markierung und -Klassifizierung. | M | 5 | 6 |
| REQ-QOS-004 | Ingress- und Egress-Bandbreitenlimits (auch pro Kunde/Service). | M | 5 | 6 |
| REQ-QOS-005 | Traffic-Statistiken, Packets per Second, Interface- und Firewall-Zähler. | M | 5 | 6 |
| REQ-QOS-006 | Multi-WAN (Gewichtung, Failover über Health Checks). | M | 5 | 20 |

### Hochverfügbarkeit (HA)

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-HA-001 | VRRP über keepalived, Active/Backup, HA-Gruppen, virtuelle Gateways. | M | 5 | 6 |
| REQ-HA-002 | Interface Tracking und Upstream Health Checks. | M | 5 | 6 |
| REQ-HA-003 | Konfigurationssynchronisierung innerhalb einer HA-Gruppe. | M | 5 | 6 |
| REQ-HA-004 | Conntrack- und NAT-State-Synchronisierung (conntrackd). | M | 5 | 6 |
| REQ-HA-005 | Geplante Failover und Wartungsmodus. | M | 5 | 6 |
| REQ-HA-006 | Split-Brain-Erkennung und Gegenmaßnahmen. | M | 5 | 6 |
| REQ-HA-007 | Zeitversetzte Updates innerhalb einer HA-Gruppe. | M | 6 | 6 |
| REQ-HA-008 | HA-Design berücksichtigt Routing-Konvergenz, Tunnel, asymmetrisches Routing und die Zuständigkeit für öffentliche Präfixe. VRRP allein gilt nicht als HA. | M | 5 | 6 |

### Spätere Erweiterungen (EXT)

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-EXT-001 | DHCP-Server, DHCP-Relay, DNS-Forwarding. | K | 8+ | 6 |
| REQ-EXT-002 | IPsec, OpenVPN, PPPoE. | K | 8+ | 6 |
| REQ-EXT-003 | EVPN, MPLS, BGP FlowSpec. | K | 8+ | 6 |
| REQ-EXT-004 | LLDP, SNMP, NetFlow/IPFIX. | K | 8+ | 6 |
| REQ-EXT-005 | XDP/eBPF, VPP/DPDK als alternative Data Planes. | K | 8+ | 6, 14 |
| REQ-EXT-006 | Performance-Tuning: RSS, RPS, XPS, Multiqueue, IRQ-Affinität, NUMA, Flowtables, Hardware-Offloading. | K | 8+ | 14 |
| REQ-EXT-007 | Offline/Air-Gapped-Installation. | K | 8+ | 8 |
| REQ-EXT-008 | RPM-Pakete. | K | 8+ | 15 |
| REQ-EXT-009 | Go- und TypeScript-SDK. | K | 7+ | 12 |

## INS – Installer und Ersteinrichtung

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-INS-001 | Automatischer Installer und grafischer Ersteinrichtungsassistent. | M | 1 (Installer), 6 (Assistent vollständig) | 8 |
| REQ-INS-002 | Prüfung von OS, Architektur, Kernel, Hardware und Interfaces. | M | 1 | 8 |
| REQ-INS-003 | Erkennung vorhandener Netzwerkmanager und Firewall-Regeln. | M | 1 | 8 |
| REQ-INS-004 | Installation von Paketen und Abhängigkeiten, Prüfung von Paketquellen und Signaturen. | M | 1 | 8 |
| REQ-INS-005 | Sicherung vorhandener Konfigurationen vor jeder Änderung. | M | 1 | 8 |
| REQ-INS-006 | Konfliktprüfung (Ports, Dienste, Firewall, Netzwerkmanager). | M | 1 | 8 |
| REQ-INS-007 | Installation der systemd-Dienste, unprivilegierten Systembenutzer und des privilegierten Helpers. | M | 1 | 8 |
| REQ-INS-008 | TLS-Zertifikate, Administratorkonto ohne Standardpasswort, Agent-Registrierung, Management-Netzwerk. | M | 1 | 8 |
| REQ-INS-009 | Installationsprotokoll und Post-Installation Health Check. | M | 1 | 8 |
| REQ-INS-010 | Uninstall- und Recovery-Konzept. | M | 1 | 8 |
| REQ-INS-011 | Der Installer ist wiederholbar und idempotent. | M | 1 | 8 |
| REQ-INS-012 | Bestehende Management-Interfaces und SSH-Verbindungen werden besonders geschützt. | M | 1 | 8 |

## SEC – Sicherheit

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-SEC-001 | Security by Design. Least Privilege und Privilege Separation. | M | X | 9 |
| REQ-SEC-002 | TLS für alle Management-Verbindungen, mTLS zwischen Controller und Agent. | M | 1 | 9 |
| REQ-SEC-003 | Zertifikatsrotation, Agent Enrollment und Agent Revocation. | M | 1 | 9 |
| REQ-SEC-004 | Passwortspeicherung mit Argon2id. | M | 1 | 9 |
| REQ-SEC-005 | TOTP/2FA. | M | 1 | 9 |
| REQ-SEC-006 | Passkeys (WebAuthn). | M | 6 | 9 |
| REQ-SEC-007 | OIDC. | M | 6 | 9 |
| REQ-SEC-008 | Session Management (serverseitig, Ablauf, Widerruf). | M | 1 | 9 |
| REQ-SEC-009 | API-Tokens mit Scopes, Ablauf und Rotation. | M | 1 | 9 |
| REQ-SEC-010 | Management-IP-Allowlists. | M | 1 | 9 |
| REQ-SEC-011 | Brute-Force-Schutz und Rate Limiting. | M | 1 | 9 |
| REQ-SEC-012 | Schutz vor CSRF, XSS, Command Injection, SQL Injection und SSRF. | M | X | 9 |
| REQ-SEC-013 | Secret Management. Keine Secrets im Repository, in Logs oder in Diffs. | M | X | 9 |
| REQ-SEC-014 | Verschlüsselte Backups. | M | 6 | 9 |
| REQ-SEC-015 | Manipulationserkennbares Audit Logging. | M | 1 | 9 |
| REQ-SEC-016 | Signierte Releases und Updates. | M | 1 | 9 |
| REQ-SEC-017 | Dependency Scanning, SBOM, reproduzierbare Builds soweit praktikabel. | M | 1 | 9 |
| REQ-SEC-018 | Die Webanwendung läuft niemals als root. | M | 1 | 9 |
| REQ-SEC-019 | Benutzereingaben werden niemals als Shell-Befehle ausgeführt. | M | X | 9 |
| REQ-SEC-020 | Der privilegierte Helper bietet ausschließlich definierte, validierte, autorisierte Operationen an. Es gibt keine generische Remote Command Execution. | M | 1 | 9 |
| REQ-SEC-021 | Sicherer lokaler Notfallzugang über die CLI, unabhängig vom Controller. | M | 1 | 9 |
| REQ-SEC-022 | Vollständiges Threat Model, das mit jeder Phase gepflegt wird. | M | 0, X | 9 |
| REQ-SEC-023 | Keine Standardpasswörter, keine Backdoors, keine deaktivierten Sicherheitsprüfungen als Workaround. | M | X | 22 |

## IAM – Rollen, Rechte, Mandanten

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-IAM-001 | Rollen: Super Admin, Network Admin, Network Engineer, Approver, Support, Monitoring, API Service, Customer. | M | 1 | 10 |
| REQ-IAM-002 | Ressourcenbezogene Berechtigungen auf Router, Standorte, HA-Gruppen, Kundennetzwerke und einzelne Funktionen. | M | 1 (Modell), 6 (vollständig) | 10 |
| REQ-IAM-003 | Mandantentrennung. Ein Kunde erhält niemals Zugriff auf Ressourcen anderer Kunden oder auf die Management-Infrastruktur. | M | 1 | 9, 10 |
| REQ-IAM-004 | Optionales Vier-Augen-Prinzip für kritische Änderungen. | S | 6 | 10 |

## UI – Webinterface

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-UI-001 | Eigenständiges, hochwertiges Designsystem (Karten, abgerundete Ecken, Sidebar, klare Typografie, dezente Statusfarben). Kein Nachbau proprietärer UIs. | M | 1 | 11 |
| REQ-UI-002 | Dark und Light Mode. | M | 1 | 4, 11 |
| REQ-UI-003 | Mehrsprachigkeit, zunächst Deutsch und Englisch. | M | 1 | 4 |
| REQ-UI-004 | Navigationsbereiche gemäß [UX_SPECIFICATION.md](frontend/UX_SPECIFICATION.md). | M | 1–7 | 11 |
| REQ-UI-005 | Globale Suche. | M | 6 | 11 |
| REQ-UI-006 | Konfigurations-Diffs, Änderungswarteschlange, Commit und Rollback. | M | 2 | 11 |
| REQ-UI-007 | Live-Status und Live-Metriken (WebSocket). | M | 6 | 11 |
| REQ-UI-008 | Fehlerdialoge mit kopierbaren Details (Fehlercode, Request-ID). | M | 1 | 11 |
| REQ-UI-009 | Große Tabellen mit serverseitiger Pagination. | M | 4 | 11 |
| REQ-UI-010 | Netzwerk-Topologieansicht. | S | 6 | 11 |
| REQ-UI-011 | Gefahrenhinweise bei kritischen Änderungen. | M | 2 | 11 |
| REQ-UI-012 | Barrierearmut (Tastaturbedienung, Kontraste nach WCAG 2.2 AA). | S | 1 | 11 |
| REQ-UI-013 | Phase 0 liefert eine UX-Spezifikation und keine funktionsfähige Anwendung. | M | 0 | 11 |

## API – REST-API

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-API-001 | Versionierte REST-API nach OpenAPI 3.1. | M | 1 | 12 |
| REQ-API-002 | Alle wesentlichen UI-Funktionen sind auch über die API verfügbar (API-first). | M | X | 12 |
| REQ-API-003 | API-Scopes. | M | 1 | 12 |
| REQ-API-004 | Idempotency Keys. | M | 1 | 12 |
| REQ-API-005 | Asynchrone Jobs mit Job-Status. | M | 2 | 12 |
| REQ-API-006 | Webhooks (signiert). | M | 6 | 12 |
| REQ-API-007 | WebSocket für Live-Daten. | M | 6 | 4, 12 |
| REQ-API-008 | Pagination, Filter, Sortierung. | M | 1 | 12 |
| REQ-API-009 | Einheitliche Fehlercodes. | M | 1 | 12 |
| REQ-API-010 | Konfigurationsrevisionen über die API. | M | 2 | 12 |
| REQ-API-011 | Audit Logging aller schreibenden API-Aufrufe. | M | 1 | 12 |

## INT – Integrationen

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-INT-001 | Unabhängige Integration in das TransFibre-Hosting-Panel. | M | 7 | 12 |
| REQ-INT-002 | Automatisierbare Produkte: KVM VPS, IP-Transit, BGP-Transit, GRE-Transit, GREtap, WireGuard-VPN, Private Networks, dedizierte Server, Kunden-Firewall, Bandbreitenlimits. | M | 7 | 12 |
| REQ-INT-003 | Eindeutige Zuordnung jeder automatisch bereitgestellten Ressource zu Kunde, Produkt, Service und Router. | M | 7 | 12 |
| REQ-INT-004 | Das Hosting-Panel erhält keinen uneingeschränkten globalen Administratorzugriff. | M | 7 | 12 |
| REQ-INT-005 | NetBox-Integration mit eindeutig definierter IPAM-Autorität. | M | 7 | 12 |
| REQ-INT-006 | Eigene IPAM-Funktion. | M | 7 | 11, 20 |

## MR – Multi-Router-Management

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-MR-001 | Zentrale Router-Registrierung mit sicheren Agent-Identitäten. | M | 1 | 13 |
| REQ-MR-002 | Standorte, Router-Gruppen, HA-Gruppen. | M | 6 | 13 |
| REQ-MR-003 | Konfigurationsvorlagen und gemeinsame Policies. | M | 6 | 13 |
| REQ-MR-004 | Unterschiedliche Betriebssysteme und routerspezifische Capabilities innerhalb eines Controllers. | M | 1 | 13 |
| REQ-MR-005 | Geplante Änderungen und Wartungsfenster. | M | 6 | 13 |
| REQ-MR-006 | Rollierende Updates. | M | 6 | 13 |
| REQ-MR-007 | Umgang mit Offline-Routern. Nicht zugestellte oder unbestätigte Änderungen werden nie als erfolgreich gemeldet. | M | 2 | 13 |
| REQ-MR-008 | Drift Detection und Zustandsüberwachung. | M | 2 (lokal), 6 (zentral) | 13 |
| REQ-MR-009 | Zentrale Backup-Verwaltung und zentrale Audit-Protokolle. | M | 6 | 13 |
| REQ-MR-010 | Sichere Wiederanmeldung nach Verbindungsverlust. | M | 1 | 13 |

## MON – Monitoring

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-MON-001 | Systemmetriken: CPU, RAM, Temperaturen, Uptime, Systemdienste. | M | 1 | 14 |
| REQ-MON-002 | Interface-Metriken: Traffic, PPS, Errors, Drops. | M | 3 | 14 |
| REQ-MON-003 | Routing-Metriken: BGP-Sessions, Prefix Counts, OSPF-Nachbarn, RPKI-Status. | M | 4 | 14 |
| REQ-MON-004 | Tunnel-Metriken: WireGuard-Handshakes, Tunnel-Verfügbarkeit. | M | 4 | 14 |
| REQ-MON-005 | NAT-States, Conntrack-Auslastung, VRRP-Status. | M | 5 | 14 |
| REQ-MON-006 | Prometheus-kompatible Metriken und Langzeitspeicherung (VictoriaMetrics). | M | 6 | 14 |
| REQ-MON-007 | Alarmierung über Discord-Webhooks und E-Mail. | M | 6 | 14 |
| REQ-MON-008 | Kundenspezifische Traffic-Statistiken. | M | 7 | 14 |
| REQ-MON-009 | Korrekte Behandlung von Counter-Resets. | M | 3 | 14 |
| REQ-MON-010 | Hochauflösende Live-Messungen, Aufbewahrung und Aggregation. | M | 6 | 14 |
| REQ-MON-011 | Strukturierte Logs. | M | 1 | 4 |
| REQ-MON-012 | Durchsatzangaben nur nach reproduzierbaren Benchmarks. | M | X | 14 |

## BKP – Backup und Recovery

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-BKP-001 | Automatische und manuelle Konfigurationsbackups. | M | 2 (lokal), 6 (zentral) | 15 |
| REQ-BKP-002 | Datenbankbackups. | M | 6 | 15 |
| REQ-BKP-003 | Verschlüsselte Backup-Dateien. | M | 6 | 15 |
| REQ-BKP-004 | S3-kompatible externe Speicherziele. | M | 6 | 15 |
| REQ-BKP-005 | Wiederherstellung auf Ersatzroutern (Interface-Mapping). | M | 6 | 15 |
| REQ-BKP-006 | Regelmäßige, automatisierte Restore-Tests. | M | 6 | 15 |
| REQ-BKP-007 | Disaster-Recovery-Konzept und -Übungen. | M | 8 | 15 |

## UPD – Updates und Releases

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-UPD-001 | Signierte Release-Artefakte und eigene Paket-Repositories (DEB). | M | 1 | 15 |
| REQ-UPD-002 | Kanäle stable, beta, nightly. | M | 6 | 15 |
| REQ-UPD-003 | Semantische Versionierung. | M | 1 | 15 |
| REQ-UPD-004 | Datenbankmigrationen und Schema-Versionierung (DB und Konfigurationsmodell). | M | 1 | 15 |
| REQ-UPD-005 | Agent-Controller-Kompatibilitätsmatrix. | M | 6 | 15 |
| REQ-UPD-006 | Software-Rollback. | M | 6 | 15 |
| REQ-UPD-007 | Rollierende HA-Updates. | M | 6 | 15 |
| REQ-UPD-008 | Ein Update des Web-UI oder Controllers löst keinen Router- oder Routing-Protokoll-Neustart aus. | M | 1 | 15 |

## TST – Tests

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-TST-001 | Teststrategie gemäß [TEST_STRATEGY.md](development/TEST_STRATEGY.md) mit allen geforderten Testarten. | M | X | 21 |
| REQ-TST-002 | Netzwerk-Namespace-Tests und virtuelle Router-Topologien in CI. | M | 2 | 21 |
| REQ-TST-003 | Proxmox-Labor: Test-Controller, Debian-Router, Ubuntu-Router, simulierter Upstream, simuliertes Kundensystem. | M | 3 | 21 |
| REQ-TST-004 | Nur isolierte Testnetze, Dokumentationspräfixe und private Labor-ASNs. | M | X | 21 |
| REQ-TST-005 | Keine erfundenen Testresultate. Ergebnisse werden nur nach Durchführung als getestet markiert. | M | X | 18, 22 |

## DOC – Dokumentation und Prozess

| ID | Anforderung | Prio | Phase | § |
|---|---|---|---|---|
| REQ-DOC-001 | Phase-0-Dokumentationsstruktur gemäß Auftrag, ohne leere Platzhalter. | M | 0 | 16 |
| REQ-DOC-002 | CLAUDE.md und AGENTS.md ohne widersprüchliche Regeln. | M | 0 | 17 |
| REQ-DOC-003 | Repositorybasiertes, anbieterunabhängiges Projektgedächtnis. | M | 0 | 18 |
| REQ-DOC-004 | ADRs 0001–0024 mit vorgegebener Gliederung. | M | 0 | 19 |
| REQ-DOC-005 | Roadmap mit Phasen 0–8 und IDs. | M | 0 | 20 |
| REQ-DOC-006 | Projektstatus und Gedächtnis werden nach jeder abgeschlossenen Aufgabe aktualisiert. | M | X | 18, 22 |
| REQ-DOC-007 | Produktionsfreigabekriterien. | M | 0 | 2 |
| REQ-DOC-008 | Keine Produktivänderungen ohne ausdrückliche Freigabe. | M | X | 21, 22 |
