# ADR-0003: Linux-Kernel als initiale Data Plane

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | Data Plane (Kernel), `rp-agent`, `rp-helper`, Feature-Module, Monitoring |
| Verwandte ADRs | [ADR-0004](ADR-0004-frrouting-routing-engine.md), [ADR-0005](ADR-0005-nftables-firewall-engine.md), [ADR-0006](ADR-0006-netlink-network-management.md), [ADR-0007](ADR-0007-platform-abstraction.md) |
| Anforderungen | REQ-ARCH-003, REQ-ARCH-004, REQ-ARCH-005, REQ-ARCH-009, REQ-EXT-005, REQ-EXT-006, REQ-MON-012 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Der Auftrag legt fest, dass die Paketverarbeitung zunächst durch den Linux-Kernel erfolgt (REQ-ARCH-004) und dass
Controller und Web-UI nie am Pakettransport beteiligt sind (REQ-ARCH-005). Die Plattform läuft auf
Standarddistributionen (REQ-GEN-001), deren Kernel FIB, VRF, nftables/conntrack, tc, Bonding, Bridges, VLAN,
WireGuard und diverse Tunnel bereitstellen. Alternative Data Planes (XDP/eBPF, VPP/DPDK) sind als spätere
Erweiterung gefordert (REQ-EXT-005), ebenso Performance-Tuning (REQ-EXT-006). Durchsatzangaben sind nur nach
reproduzierbaren Benchmarks zulässig (REQ-MON-012).

## Problemstellung

Welche Data Plane verwendet die Plattform in den Phasen 1–8, und wie bleibt der Weg zu schnelleren Data Planes offen,
ohne die Architektur heute zu verkomplizieren?

## Betrachtete Alternativen

| Alternative | Funktionsumfang | Betriebskomplexität | Distributionskompatibilität | Hardware-Anforderungen | Bewertung |
|---|---|---|---|---|---|
| **Linux-Kernel-Stack (Vorschlag)** | ++ (alle geforderten Funktionen nativ) | ++ (Standardwerkzeuge, Standard-Debugging) | ++ | ++ (beliebige NICs) | **empfohlen** |
| VPP/DPDK (Userspace-Data-Plane) | + (umfangreich, aber eigene Feature-Matrix, eigene Firewall/NAT) | −− (Hugepages, NIC-Binding, CPU-Pinning, eigene CLI, Interfaces verschwinden aus dem Kernel) | − (Pakete und Treiber je Distribution) | − (unterstützte NICs, dedizierte Kerne) | späterer Erweiterungspfad |
| XDP/eBPF als primärer Datenpfad | o (eigene Programme für Forwarding, Filter, NAT nötig) | − (Verifier-Grenzen, Kernel-Versionen, eigene Programme pflegen) | o (Feature-Umfang hängt stark von Kernel-Version ab) | o (Native XDP nur mit Treiberunterstützung) | ergänzend später (z. B. DDoS-Vorfilter) |
| Hardware-Offload (switchdev, TC-Flower-Offload, nftables-Flowtable-Offload) | o (Teilmengen, herstellerabhängig) | − | − | −− (spezielle NICs/ASICs) | späterer Erweiterungspfad |

## Vorgeschlagene Entscheidung

Vorschlag:

1. Der **Linux-Kernel** ist die einzige Data Plane der Phasen 1–8: FIB/VRF und ip rules für Routing, nftables und
   conntrack für Firewall/NAT ([ADR-0005](ADR-0005-nftables-firewall-engine.md)), tc (HTB, CAKE, FQ-CoDel, IFB) für
   QoS, Kernel-Treiber für Bond, Bridge, VLAN, WireGuard, GRE/GREtap, IPIP, VXLAN.
2. Unsere Prozesse programmieren den Kernel ausschließlich über Control-Plane-Schnittstellen (Netlink, nftables,
   FRR/zebra) und sind nie im Paketpfad. Ein Absturz von `rp-agent`, `rp-helper` oder `rp-controller` ändert keine
   bereits programmierten Kernel-Zustände.
3. **Erweiterungspfad:** Das Feature-Modul-Konzept ([NETWORK_FEATURES.md](../architecture/NETWORK_FEATURES.md)) und das
   Capability-Modell ([ADR-0007](ADR-0007-platform-abstraction.md)) sehen eine abstrakte „Data-Plane-Backend“-Capability
   vor. Spätere Stufen in dieser Reihenfolge (Vorschlag):
   - Stufe 1: Kernel-Tuning (RSS/RPS/XPS, IRQ-Affinität, NUMA) und nftables-**Flowtables** (Software-Fastpath, weiterhin Kernel).
   - Stufe 2: XDP/eBPF für eng umrissene Vorfilter (z. B. Drop-Listen), neben dem Kernel-Stack.
   - Stufe 3: Hardware-Offload, wo NIC und Treiber es unterstützen (Capability-gesteuert).
   - Stufe 4: VPP/DPDK als alternatives Backend für dedizierte Systeme – nur über einen eigenen ADR.
4. **Keine Leistungsversprechen:** Weder Dokumentation noch UI noch Marketing nennen Durchsatz-, PPS- oder Latenzwerte,
   die nicht durch reproduzierbare Benchmarks im Labor belegt sind ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md),
   [LAB_ENVIRONMENT.md](../development/LAB_ENVIRONMENT.md)).

## Begründung

- Erfüllt REQ-ARCH-004 direkt und ist die Voraussetzung für Autonomie (P1/P2 in
  [SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md)): Der Kernel leitet weiter, egal was mit unseren
  Diensten passiert.
- Der Kernel-Stack ist auf allen Zieldistributionen ohne Zusatzpakete vorhanden und mit Standardwerkzeugen
  (`ip`, `nft`, `tc`, `ss`, `conntrack`) für Betreiber nachvollziehbar – ein wichtiger Faktor für Fehlersuche.
- FRR und keepalived integrieren sich nativ mit dem Kernel ([ADR-0004](ADR-0004-frrouting-routing-engine.md),
  [ADR-0015](ADR-0015-keepalived-conntrackd.md)); VPP würde eigene Integrationspfade erfordern.
- VPP/DPDK entzieht Interfaces dem Kernel, was das Interface-Ownership-Modell und den Schutz des Management-Zugangs
  (REQ-INS-012) grundlegend verkompliziert.

## Vorteile

- Maximale Distributionskompatibilität, keine speziellen NICs oder CPU-Reservierungen.
- Ein einziges, gut dokumentiertes Datenpfadmodell für Firewall, NAT, QoS und Routing.
- Ausfall der Management- und Control-Plane-Prozesse unterbricht den Verkehr nicht.

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Der Kernel-Stack erreicht auf Commodity-Hardware bei hohen PPS-Raten Grenzen (z. B. kleine Pakete, DDoS). | Benchmarks im Labor (M-8.2); Flowtables und Tuning als Stufe 1; klare Kommunikation, dass keine Leistungswerte zugesichert werden. |
| Unterschiedliche Kernel-Versionen (Debian 12 vs. 13 vs. Ubuntu 24.04) bieten unterschiedliche Features. | Capability Detection; Validierung lehnt nicht unterstützte Features ab (REQ-CFG-007). |
| Spätere Einführung von VPP könnte das Modell sprengen. | Modell beschreibt Intent, nicht Kernel-Objekte; Renderer sind austauschbar ([ADR-0011](ADR-0011-declarative-configuration-model.md)). |

## Sicherheitsauswirkungen

- Paketfilterung im Kernel (nftables) profitiert von der Sicherheitspflege der Distribution.
- Kein eigener Code im Paketpfad: Fehler in unseren Diensten können keinen Remote-Code-Execution-Vektor über Pakete
  eröffnen. Angriffsfläche bleibt auf Management-Schnittstellen (TB1–TB4) begrenzt.
- XDP/eBPF (spätere Stufe) erfordert `CAP_BPF`/`CAP_SYS_ADMIN` für das Laden und wird daher einen eigenen
  Sicherheits-Review und eine Erweiterung des Helper-Operationskatalogs benötigen ([ADR-0013](ADR-0013-privilege-separation.md)).

## Auswirkungen auf Betrieb und Wartung

- Kernel-Updates kommen über die Distribution; ein Neustart ist ein normaler Wartungsvorgang
  (Boot-Wiederherstellung siehe [ADR-0012](ADR-0012-commit-confirmed-and-rollback.md)).
- Betreiber können Standardwerkzeuge zur Analyse nutzen; Änderungen damit werden als Drift erkannt.

## Revisionsbedingungen

- Belegte Benchmarks zeigen, dass Zielkunden-Anforderungen (z. B. Line Rate bei 10/25/100 GbE mit kleinen Paketen)
  mit Kernel-Stack und Flowtables nicht erreichbar sind.
- Ein Kunde benötigt Funktionen, die nur VPP oder Hardware-Offload bietet.
- Grundlegende Änderungen der Kernel-Netzwerkschnittstellen (z. B. Abkündigung von Teilen des tc-Subsystems).

## Referenzen

- Linux Kernel Networking Documentation: https://docs.kernel.org/networking/
- nftables Flowtables: https://wiki.nftables.org/wiki-nftables/index.php/Flowtables
- XDP/eBPF: https://docs.kernel.org/bpf/ · https://ebpf.io/
- FD.io VPP: https://fd.io/ · DPDK: https://www.dpdk.org/
- Interne Dokumente: [NETWORK_FEATURES.md](../architecture/NETWORK_FEATURES.md), [TECHNOLOGY_EVALUATION.md](../architecture/TECHNOLOGY_EVALUATION.md)
