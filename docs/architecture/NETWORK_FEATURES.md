# Netzwerkfunktionen und Feature-Module

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0003](../adr/ADR-0003-linux-kernel-data-plane.md),
> [ADR-0004](../adr/ADR-0004-frrouting-routing-engine.md), [ADR-0005](../adr/ADR-0005-nftables-firewall-engine.md),
> [ADR-0006](../adr/ADR-0006-netlink-network-management.md), [ADR-0011](../adr/ADR-0011-declarative-configuration-model.md),
> [ADR-0015](../adr/ADR-0015-keepalived-conntrackd.md) (alle Proposed).
> Anforderungen: REQ-RT-*, REQ-L2-*, REQ-TUN-*, REQ-FW-*, REQ-NAT-*, REQ-QOS-*, REQ-HA-*, REQ-EXT-*, REQ-ARCH-009
> ([REQUIREMENTS.md](../REQUIREMENTS.md)).
>
> Phasen beziehen sich auf [ROADMAP.md](../../ROADMAP.md). Kein Feature ist implementiert oder getestet.

## 1. Prinzip

Jede Netzwerkfunktion ist ein **Feature-Modul** unter `internal/features/<modul>/`
([REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.md)). Ein Modul besitzt einen Abschnitt des Konfigurationsmodells und
alles, was zwischen diesem Abschnitt und dem Kernel bzw. einem Dienst liegt. Die Configuration Engine
([CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md)) orchestriert die Module; Capabilities kommen aus der PAL
([PLATFORM_ABSTRACTION.md](PLATFORM_ABSTRACTION.md)).

Umsetzungsmechanismen (Kurzbezeichner in den Tabellen):

| Kürzel | Mechanismus | Ausführung |
|---|---|---|
| NL | Netlink (rtnetlink, genetlink) über Go-Bibliotheken | `rp-helper`, typisierte Operation |
| NFT | nftables-Ruleset in eigenen Tabellen `rp_*`, atomar ersetzt | `rp-helper` ([OQ-008](../memory/OPEN_QUESTIONS.md#oq-008)) |
| FRR | Gerenderter `frr.conf`-Abschnitt, Anwendung per `frr-reload.py` inkrementell | `rp-helper` ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)) |
| TC | Qdiscs/Klassen/Filter über Netlink (tc-Subsystem) | `rp-helper` |
| KA | `keepalived.conf` gerendert, Reload über Signal/D-Bus-Unit-Reload | `rp-helper` |
| CTD | `conntrackd.conf` gerendert, Dienststeuerung | `rp-helper` |
| SYS | sysctl, Modulladen | `rp-helper` |

## 2. Funktionskatalog

### 2.1 Interfaces und Layer 2

| Funktion | Modul | Mechanismus | Capability | Phase / Meilenstein | REQ |
|---|---|---|---|---|---|
| Ethernet (Status, MTU, Beschreibung/Alias) | `interfaces` | NL | – (Interface vorhanden, `managed`) | 3 / M-3.1 | REQ-L2-001 |
| Statische IPv4/IPv6-Adressen | `addressing` | NL | – | 3 / M-3.1 | REQ-L2-002, REQ-RT-001 |
| DHCP-Client am Interface | `addressing` | Vorschlag: externer Client aus Allowlist bzw. networkd-Koexistenz (offen) | `pkg.dhcp_client` | 3 / M-3.1 (Soll) | REQ-L2-002 |
| Loopback, Dummy | `interfaces` | NL | `kernel.dummy` | 3 / M-3.1 | REQ-L2-006 |
| MTU-Konsistenz | `interfaces` (Validator) | – | – | 3 / M-3.1 | REQ-L2-007 |
| VLAN 802.1Q, QinQ 802.1ad | `vlan` | NL | `kernel.vlan` | 3 / M-3.2 | REQ-L2-003 |
| Bond, LACP 802.3ad | `bond` | NL | `kernel.bonding` | 3 / M-3.2 | REQ-L2-004 |
| Bridge, VLAN-aware Bridge | `bridge` | NL | `kernel.bridge`, `kernel.bridge.vlan_filtering` | 3 / M-3.2 | REQ-L2-005 |

### 2.2 Routing

| Funktion | Modul | Mechanismus | Capability | Phase / Meilenstein | REQ |
|---|---|---|---|---|---|
| Statische Routen (Blackhole, Next-Hop-Interface, Distanz) | `routing_static` | NL (ohne FRR) bzw. FRR `staticd` (wenn FRR aktiv; Entscheidung in M-3.2) | – / `frr.staticd` | 3 / M-3.2 | REQ-RT-002 |
| Mehrere Routing-Tabellen, ip rules (PBR) | `pbr` | NL | `kernel.policy_routing` | 4 / M-4.3 | REQ-RT-003 |
| VRF | `vrf` | NL (+ FRR VRF-Kontext) | `kernel.vrf` | 4 / M-4.3 | REQ-RT-004 |
| ECMP | `routing_static`, `bgp`, `ospf` | NL / FRR (`maximum-paths`) | – | 4 / M-4.3 | REQ-RT-005 |
| BGP (eBGP, iBGP, MP-BGP v4/v6, Peer-Gruppen, Route Reflector) | `bgp` | FRR | `frr.bgpd` | 4 / M-4.1 | REQ-RT-006 |
| BGP-Policies (Prefix Lists, Route Maps, AS-Path, Communities, Large Communities, LocalPref, MED, Prepending) | `routing_policy` | FRR | `frr.bgpd` | 4 / M-4.1 | REQ-RT-007 |
| Maximum Prefix | `bgp` | FRR | `frr.bgpd` | 4 / M-4.1 | REQ-RT-008 |
| RPKI (RTR zu externen Validatoren), Origin Validation | `rpki` | FRR (`bgpd -M rpki`) | `frr.rpki` | 4 / M-4.2 | REQ-RT-009 |
| OSPFv2, OSPFv3 | `ospf` | FRR | `frr.ospfd`, `frr.ospf6d` | 4 / M-4.2 | REQ-RT-010 |
| BFD | `bfd` | FRR (`bfdd`) | `frr.bfdd` | 4 / M-4.2 | REQ-RT-011 |
| Redistribution mit Policy | `routing_policy` | FRR | `frr.bgpd` / `frr.ospfd` | 4 / M-4.2 | REQ-RT-012 |
| Router Advertisements (IPv6) | `ipv6_ra` | Vorschlag FRR (`zebra` RA) | `frr.present` | 4 / M-4.3 | REQ-RT-013 |
| eBGP-Export-Default-Deny | `bgp` (Validator + Renderer) | FRR (`bgp ebgp-requires-policy`) | `frr.bgpd` | 4 / M-4.1 | REQ-RT-014 |

### 2.3 Tunnel

| Funktion | Modul | Mechanismus | Capability | Phase / Meilenstein | REQ |
|---|---|---|---|---|---|
| WireGuard inkl. Peers | `wireguard` | NL (genetlink über wgctrl) | `kernel.wireguard` | 4 / M-4.4 | REQ-TUN-001 |
| GRE, GREtap, IPIP (v4/v6 Underlay) | `tunnels` | NL | `kernel.tunnel.gre`, `kernel.tunnel.gretap`, `kernel.tunnel.ipip` | 4 / M-4.4 | REQ-TUN-002 |
| VXLAN statisch | `tunnels` | NL | `kernel.vxlan` | 4 / M-4.4 | REQ-TUN-003 |
| Tunnel-MTU | `tunnels` (Validator) | – | – | 4 / M-4.4 | REQ-TUN-004 |
| Tunnel-Monitoring | `tunnels`, `wireguard` (Observe/Metrics) | NL lesend | – | 4 / M-4.4 | REQ-TUN-005 |

### 2.4 Firewall und NAT

| Funktion | Modul | Mechanismus | Capability | Phase / Meilenstein | REQ |
|---|---|---|---|---|---|
| Stateful/stateless Regeln, Zonen, Input/Output/Forward | `firewall` | NFT (`inet rp_filter`) | `kernel.nftables`, `kernel.conntrack` | 3 / M-3.3 | REQ-FW-001 … REQ-FW-003, REQ-FW-006 |
| Gruppen (Netz, IP, Port) | `firewall` | NFT (Sets, Intervall-Sets) | `kernel.nftables` | 3 / M-3.3 | REQ-FW-004 |
| Connection Tracking, Helper nur explizit | `firewall` | NFT (`ct state`, `ct helper`-Objekte) | `kernel.conntrack` | 3 / M-3.3 | REQ-FW-005 |
| Logging (rate-limitiert), Zähler | `firewall` | NFT (`log`, `limit`, benannte `counter`) | `kernel.nftables` | 3 / M-3.3 | REQ-FW-007 |
| Rate Limits | `firewall` | NFT (`limit`, `meter`/dynamische Sets) | `kernel.nftables` | 3 / M-3.3 | REQ-FW-008 |
| Koexistenz | `firewall` | nur `rp_*`-Tabellen, Fremdtabellen lesend | `firewall.forward_path` | 3 / M-3.3 | REQ-FW-009 |
| Management-Zugangsschutz | `firewall` (Validator) | – | – | 3 / M-3.3 | REQ-FW-010 |
| SNAT, DNAT, Masquerade | `nat` | NFT (`ip rp_nat`, `ip6 rp_nat`) | `kernel.nat` | 3 / M-3.4 | REQ-NAT-001 |
| Portweiterleitung, Hairpin NAT | `nat` | NFT | `kernel.nat` | 3 / M-3.4 | REQ-NAT-002 |
| NAT-Pools, Portbereiche | `nat` | NFT (Maps, `snat to … : ports`) | `kernel.nat` | 5 / M-5.3 | REQ-NAT-003 |
| CGNAT (Port-Blöcke, Zuordnungsprotokoll) | `cgnat` | NFT (deterministische Port-Block-Maps; Vorschlag) + Protokollierung im Agent | `kernel.nat`, `kernel.conntrack.netlink` | 5 / M-5.3 | REQ-NAT-004 |
| Conntrack-Ansicht | `conntrack_view` | Netlink (ctnetlink) lesend, paginiert | `kernel.conntrack.netlink` | 5 / M-5.3 | REQ-NAT-005 |

### 2.5 QoS und Multi-WAN

| Funktion | Modul | Mechanismus | Capability | Phase / Meilenstein | REQ |
|---|---|---|---|---|---|
| HTB, CAKE, FQ-CoDel | `qos` | TC | `kernel.qdisc.htb`, `kernel.qdisc.cake`, `kernel.qdisc.fq_codel` | 5 / M-5.4 | REQ-QOS-001 |
| Ingress-Shaping | `qos` | TC + IFB (`mirred` Redirect) | `kernel.ifb` | 5 / M-5.4 | REQ-QOS-002 |
| DSCP-Markierung/-Klassifizierung | `qos` | NFT (`ip dscp set`) + TC-Filter | `kernel.nftables` | 5 / M-5.4 | REQ-QOS-003 |
| Bandbreitenlimits pro Kunde/Service | `qos` | TC (Klassen je Service) bzw. NFT-`limit` (Policing) | wie oben | 5 / M-5.4 | REQ-QOS-004 |
| Statistiken, PPS, Zähler | `qos`, `interfaces`, `firewall` (Metrics) | NL/NFT lesend | – | 5 / M-5.4 | REQ-QOS-005 |
| Multi-WAN (Gewichtung, Failover) | `multiwan` | NL (ECMP-Gewichte, ip rules) + Health Checks im Agent | `kernel.policy_routing` | 5 / M-5.5 | REQ-QOS-006 |

### 2.6 Hochverfügbarkeit

| Funktion | Modul | Mechanismus | Capability | Phase / Meilenstein | REQ |
|---|---|---|---|---|---|
| VRRP, virtuelle Gateways, HA-Gruppen | `vrrp` | KA | `ha.keepalived` | 5 / M-5.1 | REQ-HA-001 |
| Interface Tracking, Upstream Health Checks | `vrrp` | KA (`track_interface`, `track_file`) + Agent-Health-Checks | `ha.keepalived` | 5 / M-5.1 | REQ-HA-002 |
| Konfigurationssynchronisierung | Controller (HA-Gruppe) | – | – | 5 / M-5.1 | REQ-HA-003 |
| Conntrack-/NAT-State-Sync | `conntrack_sync` | CTD | `ha.conntrackd`, `kernel.conntrack.netlink` | 5 / M-5.2 | REQ-HA-004 |
| Geplanter Failover, Wartungsmodus | `vrrp` | KA (Priorität über `track_file`) | `ha.keepalived` | 5 / M-5.1 | REQ-HA-005 |
| Split-Brain-Erkennung/-Gegenmaßnahmen | `vrrp`, `bgp` | KA + FRR (Withdraw/Prepend) | `ha.keepalived`, `frr.bgpd` | 5 / M-5.2 | REQ-HA-006 |

Details: [HIGH_AVAILABILITY.md](HIGH_AVAILABILITY.md).

## 3. Feature-Modul-Schnittstelle

Skizze (nicht bindend; endgültig in M-2.1, Schema-Quelle [OQ-004](../memory/OPEN_QUESTIONS.md#oq-004)):

```go
package features

// Module ist die Schnittstelle, die jedes Feature-Modul implementiert.
// Alle Methoden sind deterministisch und frei von Seiteneffekten – außer dass
// Observe den Systemzustand liest. Ausgeführt wird ausschließlich über Plan-Schritte.
type Module interface {
    // Name ist stabil und Teil des Konfigurationspfads (z. B. "bgp").
    Name() string

    // Schema liefert den Modellabschnitt inkl. Schema-Version (für Migrationen).
    Schema() SchemaSection

    // Validate prüft Syntax/Semantik/Referenzen des eigenen Abschnitts im Kontext
    // der Gesamtkonfiguration. Fehler haben Pfad + Code (C-011).
    Validate(cfg *model.Config) []Diagnostic

    // Capabilities liefert die für die aktuelle Konfiguration benötigten Capabilities
    // (objektgenau, damit die Fehlermeldung auf das betroffene Objekt zeigt).
    Capabilities(cfg *model.Config) []CapabilityRequirement

    // Render erzeugt Zielartefakte (nftables-Ruleset, frr.conf-Fragment, Netlink-Sollzustand …).
    // Secrets werden nur als Referenz gerendert und erst im Helper aufgelöst.
    Render(cfg *model.Config, caps CapabilitySet) ([]RenderedArtifact, error)

    // Plan berechnet aus Soll (Artefakte) und Ist (Observed) geordnete Schritte.
    // Jeder Schritt hat eine Kompensation und eine Ordnungsstufe (Ressourcen-Ordnung).
    Plan(desired []RenderedArtifact, observed ObservedState) (Plan, error)

    // Observe liest den Ist-Zustand des eigenen Bereichs (Netlink, nft, vtysh – lesend).
    // Dynamische Daten (RIB, LSDB, conntrack) sind NICHT Teil des Observed State.
    Observe(ctx context.Context, r Reader) (ObservedState, error)

    // Metrics registriert Metriken mit Präfix rp_<modul>_ (Prometheus-Format).
    Metrics(reg MetricsRegistry)

    // Diagnostics bietet vordefinierte, lesende Diagnosen (z. B. "bgp.neighbor_summary"),
    // ausgeführt über Helper-Allowlist; keine freien Befehle.
    Diagnostics() []DiagnosticDefinition
}
```

Verbindliche Eigenschaften:

| Eigenschaft | Regel |
|---|---|
| Idempotenz | `Plan` auf einen bereits erreichten Sollzustand ergibt einen leeren Plan. |
| Determinismus | Gleiche Eingabe ⇒ byte-identische Artefakte (Diff-Stabilität, Hash). |
| Ordnung | Schritte tragen eine Stufe aus der Ressourcen-Ordnung ([CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md)); Abbau in umgekehrter Reihenfolge. |
| Kompensation | Jeder ausführende Schritt hat eine Kompensation oder ist ausdrücklich als nicht kompensierbar markiert (dann Commit Confirmed erzwungen). |
| Trennung | Observe liefert nur Konfigurationszustand; dynamische Daten über eigene, paginierte Abfragen (REQ-CFG-020). |
| Helper-Operationen | Ein Modul darf nur Helper-Operationen verwenden, die im Operationskatalog definiert sind ([PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md)). |

## 4. Regeln für neue Module

1. Anforderung mit REQ-ID existiert; Phase und Meilenstein sind in [ROADMAP.md](../../ROADMAP.md) eingeplant.
2. Ein neuer externer Dienst (Daemon) oder ein neues privilegiertes Programm erfordert einen ADR und eine
   Ergänzung des Threat Models ([THREAT_MODEL.md](../security/THREAT_MODEL.md)).
3. Neue Helper-Operationen: typisiert (Protobuf), mit erneuter Validierung im Helper, feste argv-Vorlagen,
   Tests inklusive Negativfälle und Fuzzing der Eingaben.
4. Capability-Einträge in der PAL ergänzen; Modul verlangt Capabilities, statt Versionen hart zu prüfen.
5. Modellabschnitt mit Schema-Version und Migrationspfad; kein Breaking Change innerhalb einer Major-Version
   ([ADR-0017](../adr/ADR-0017-api-versioning.md)).
6. Tests: Unit (Validate/Render/Plan), Golden Files für Artefakte, netns-Integrationstest, Drift-Test
   (externe Änderung wird erkannt), Reboot-Persistenz, Rollback-Test.
7. Metriken mit Präfix `rp_`, keine Kardinalitätsexplosion (keine Labels pro Präfix, Peer-IP nur bei begrenzter Anzahl).
8. Dokumentation: Eintrag in diesem Katalog, Benutzerdoku, Sicherheitshinweise.
9. Kein Laufzeit-Plugin-Mechanismus ([SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), Abschnitt 8).

## 5. Netzspezifische Schutzregeln

Diese Regeln sind **Defaults**, die bewusst überschrieben werden können, wo angegeben; jede Abweichung erzeugt
eine Warnung im Diff und einen Audit-Eintrag.

| Regel | Umsetzung | Überschreibbar | REQ |
|---|---|---|---|
| **eBGP-Export Default-Deny (RFC 8212)** | Ohne explizite Export- und Import-Policy werden keine Routen über eBGP ausgetauscht. Renderer setzt `bgp ebgp-requires-policy` (FRR-Default bei neueren Versionen, wird trotzdem explizit gerendert). Validator: eBGP-Peer ohne Export-Policy ⇒ Fehler `config.validation.bgp_export_policy_missing`. | Nein | REQ-RT-014 |
| **Max-Prefix** | Jeder eBGP-Peer benötigt ein `maximum-prefix` pro Adressfamilie (Validator-Fehler ohne Wert). Vorschlag: Warnschwelle 80 %, Aktion bei Überschreitung `restart <min>` statt dauerhaftem Shutdown konfigurierbar. | Wert ja, Pflicht nein | REQ-RT-008 |
| **Bogon-Filter-Vorlage** | Mitgelieferte, versionierte Prefix-Listen (RFC 6890 Sonderadressen, Default-Route, zu spezifische Präfixe: IPv4 > /24, IPv6 > /48 als Vorschlag). Import auf eBGP standardmäßig angehängt. | Ja (pro Peer) | REQ-RT-007 |
| **RPKI-Vorlage** | Route-Map-Baustein: `invalid` verwerfen, `notfound` akzeptieren (Vorschlag), `valid` optional bevorzugen. Fällt die RTR-Verbindung aus, gilt FRR-Verhalten (alle Routen `notfound`); das wird als Alarm gemeldet. | Ja | REQ-RT-009 |
| **Eigene Präfixe** | Export nur von Präfixen, die als eigene/kundenzugeordnete Ressource im Modell existieren (Ressourcenbesitz, [ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md)). | Nein für Kundenprodukte | REQ-RT-014, REQ-INT-003 |
| **MTU-Prüfung** | Kind ≤ Parent; Tunnel-MTU ≤ Underlay-MTU − Overhead (WireGuard 60 Byte bei IPv4- bzw. 80 Byte bei IPv6-Underlay; bei IPv4-Underlay GRE 24, GREtap 38, IPIP 20, VXLAN 50 Byte, bei IPv6-Underlay jeweils +20 Byte; GRE-Key/Sequenznummer je +4 Byte). Bond-Mitglieder gleiche MTU. OSPF: MTU-Mismatch-Warnung gegen konfigurierte Nachbarschaften. | Warnung bewusst quittierbar | REQ-L2-007, REQ-TUN-004 |
| **Management-Interface-Schutz** | Änderungen, die Adresse, Link, VRF, Firewall-Input oder Route zum aktuellen Management-Zugang (SSH-Sitzung, Controller-Verbindung) betreffen könnten, werden erkannt; Commit Confirmed wird erzwungen, UI zeigt Gefahrenhinweis. Basis: Agent kennt die aktuelle Controller-Verbindung (Quelladresse, Interface) und aktive SSH-Sitzungen (lesend aus `/proc/net/tcp*`). | Nein | REQ-FW-010, REQ-INS-012, REQ-UI-011 |
| **Firewall-Selbstschutz** | `inet rp_filter` enthält immer eine Regel, die etablierte Management-Verbindungen und die Controller-Verbindung erlaubt, solange `pending-confirm` aktiv ist (Vorschlag, in M-3.3 zu prüfen). | Nein | REQ-FW-010 |
| **Conntrack-Helper** | Keine automatische Helper-Zuordnung (die automatische Zuordnung ist in aktuellen Kerneln laut Recherchestand 2026-12 ohnehin entfernt), nur explizite `ct helper`-Objekte. | – | REQ-FW-005 |
| **Reverse-Path-Filter** | Strict uRPF auf Kunden-Interfaces als Vorschlag-Default, loose auf Upstreams; Prüfung gegen asymmetrisches Routing in HA ([HIGH_AVAILABILITY.md](HIGH_AVAILABILITY.md)). | Ja | REQ-SEC-001 |

## 6. Spätere Erweiterungen

Einordnung „K" (Kann, Phase 8+) laut [REQUIREMENTS.md](../REQUIREMENTS.md). Keine dieser Funktionen ist geplant
implementiert, bevor ein ADR (wo angegeben) freigegeben ist.

| Erweiterung | Vorgeschlagener Mechanismus | Voraussetzungen / Abhängigkeiten | ADR nötig | REQ |
|---|---|---|---|---|
| DHCP-Server, DHCP-Relay | Kea (DHCPv4/v6) als externer Dienst oder FRR/isc-Relay-Alternativen; Lease-Daten sind dynamische Daten | Paket-Capability, IPAM-Bezug (M-7.1), Mandantenzuordnung | Ja (Dienstwahl) | REQ-EXT-001 |
| DNS-Forwarding | Unbound oder dnsmasq als Dienst | Koexistenz mit `systemd-resolved` (Port 53) | Ja | REQ-EXT-001 |
| IPsec | strongSwan (swanctl/VICI) | Secrets-Handling (ADR-0018), XFRM-Capabilities, NAT-T | Ja | REQ-EXT-002 |
| OpenVPN | OpenVPN-Dienst (Userspace, geringerer Durchsatz) | PKI-Abgrenzung zur Controller-CA | Ja | REQ-EXT-002 |
| PPPoE (Client/Server) | `pppd`/`accel-ppp` | Dynamische Interfaces, Interaktion mit Interface Ownership | Ja | REQ-EXT-002 |
| EVPN | FRR BGP EVPN + VXLAN | `frr.bgpd` (EVPN-fähige Version), `kernel.vxlan`, VLAN-aware Bridge | Ja | REQ-EXT-003 |
| MPLS (LDP, L3VPN) | FRR `ldpd`, Kernel-MPLS | `kernel.mpls` (`mpls_router`, `mpls_iptunnel`), sysctl `net.mpls.*` | Ja | REQ-EXT-003 |
| BGP FlowSpec | FRR (Empfang) + Übersetzung in nftables-Regeln | FRR-FlowSpec-Unterstützung prüfen; strenge Validierung (DoS-Risiko durch fremde Regeln) | Ja | REQ-EXT-003 |
| LLDP | `lldpd` | Paket-Capability; nur lesende Integration zunächst | Nein (Modul-Regeln) | REQ-EXT-004 |
| SNMP | `snmpd` mit SNMPv3 only (AgentX optional) | Secrets (USM), Zugriffsbeschränkung | Ja | REQ-EXT-004 |
| NetFlow/IPFIX | `pmacct` oder Kernel-nahe Exporter (z. B. eBPF-basiert) | Performance-Benchmarks, Datenschutz (OQ-024) | Ja | REQ-EXT-004 |
| XDP/eBPF | Ergänzende Fast-Path-Filter (z. B. DDoS-Vorfilter) neben dem Kernel-Pfad | Treiber-XDP-Support, BTF, Kernel-Version, Zusammenspiel mit nftables; Verifier-Grenzen | Ja (ADR-0003-Revision) | REQ-EXT-005 |
| VPP/DPDK | Alternative Data Plane (Userspace) | Exklusive NIC-Bindung, Hugepages, eigener Steuerpfad; bricht Netlink-Modell | Ja (ADR-0003-Revision) | REQ-EXT-005 |
| RSS/RPS/XPS, Multiqueue | ethtool-Netlink (`ETHTOOL_MSG_*`) bzw. sysfs (`rps_cpus`, `xps_cpus`) | NIC-Capabilities, Benchmarks (REQ-MON-012) | Nein | REQ-EXT-006 |
| IRQ-Affinität, NUMA | `/proc/irq/*/smp_affinity`, Koordination mit `irqbalance` | Erkennung NUMA-Topologie, Konflikt mit irqbalance | Nein | REQ-EXT-006 |
| Flowtables | nftables `flowtable` (Software-Fastpath, optional HW-Offload) | `kernel.flowtable`; Zusammenspiel mit conntrackd und QoS (umgeht Teile des Pfads) | Ja | REQ-EXT-006 |
| Hardware-Offloading | ethtool-Features, tc-flower-Offload | Treiberabhängig, Diagnose-Aufwand | Ja | REQ-EXT-006 |

Für alle Performance-Funktionen gilt: Durchsatz- oder Latenzangaben nur nach reproduzierbaren Benchmarks
(REQ-MON-012, C-006).

## 7. Referenzen

- FRRouting: https://docs.frrouting.org/
- nftables: https://wiki.nftables.org/
- RFC 8212 (Default External BGP Route Propagation Behavior without Policies), RFC 6811 (RPKI Origin Validation),
  RFC 6890 (Special-Purpose Address Registries), RFC 5798 (VRRPv3), RFC 5880 (BFD)
- Linux-Kernel-Netzwerkdokumentation: https://docs.kernel.org/networking/
