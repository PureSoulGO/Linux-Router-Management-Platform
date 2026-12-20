# ADR-0015: keepalived für VRRP und conntrackd für Zustandssynchronisierung

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | Feature-Module `vrrp`, `conntrack_sync`, `rp-agent`, `rp-helper`, Controller (HA-Gruppen) |
| Verwandte ADRs | [ADR-0004](ADR-0004-frrouting-routing-engine.md), [ADR-0005](ADR-0005-nftables-firewall-engine.md), [ADR-0011](ADR-0011-declarative-configuration-model.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0016](ADR-0016-native-router-services.md), [ADR-0024](ADR-0024-licensing-and-third-party-compliance.md) |
| Anforderungen | REQ-HA-001 bis REQ-HA-008, REQ-MON-005, REQ-UPD-007 |

## Kontext

Hostinganbieter und ISPs brauchen redundante Gateways für Kundennetze und NAT. Das Gesamtkonzept steht in
[HIGH_AVAILABILITY.md](../architecture/HIGH_AVAILABILITY.md). Dieser ADR entscheidet nur über die Bausteine für
First-Hop-Redundanz und Zustandssynchronisierung. **VRRP allein ist keine HA-Lösung:** Ohne Tracking von
Upstream und Interfaces, ohne Kopplung an Routing-Announcements, ohne Conntrack-/NAT-Sync und ohne Split-Brain-
Schutz entstehen bei Failover Blackholes, asymmetrisches Routing oder abgebrochene Verbindungen (REQ-HA-008).

## Problemstellung

Welche Implementierung von VRRP und Verbindungszustands-Synchronisierung wird verwendet, und wie wird sie
sicher in die Plattform integriert, ohne generische Skriptausführung einzuführen?

## Betrachtete Alternativen

| Alternative | Bewertung |
|---|---|
| **keepalived (VRRPv3) + conntrackd** | **Vorgeschlagen.** Weit verbreitet, in Debian/Ubuntu paketiert, VRRPv3 für IPv4 und IPv6, Tracking von Interfaces und Skripten, Unicast-Peers. conntrackd ist der Standardweg für Conntrack-Sync unter Linux (netfilter-Projekt). |
| Eigene VRRP-Implementierung in Go | **Abgelehnt.** Protokoll- und Timing-Fehler sind kritisch; hoher Test- und Wartungsaufwand ohne Mehrwert. |
| ucarp (CARP-ähnlich) | **Abgelehnt.** Kein Standard-VRRP, geringere Verbreitung und Pflege, kein natives IPv6-Konzept gleichwertig zu VRRPv3. |
| BGP-only-HA (Anycast/Gateway über Routing) | **Ergänzend, nicht ersetzend.** Gut für Upstream-Seite und Router-zu-Router; Kunden-Gateways ohne Routing-Protokoll brauchen weiterhin First-Hop-Redundanz. |
| Pacemaker/Corosync | **Abgelehnt als Standard.** Mächtig, aber komplex (Quorum, Fencing-Agenten, Ressourcenmodell); übersteigt den Bedarf typischer Router-Paare (P7). |

## Vorgeschlagene Entscheidung

1. **keepalived** als VRRP-Implementierung, **VRRPv3** (RFC 5798, fortgeschrieben durch RFC 9568 –
   Recherchestand 2026-12, nicht verifiziert) für IPv4 und IPv6.
   - Bevorzugt **Unicast-Peers** (`unicast_src_ip`/`unicast_peer`), Multicast nur auf Wunsch.
   - **Tracking:** `track_interface` für relevante Interfaces, Tracking über vom Agent bereitgestellte Zustände
     (z. B. Upstream-Health, BGP-Session-Status) und Prioritätsanpassung (Gewichte).
   - `nopreempt` bzw. `preempt_delay` gemäß HA-Gruppen-Policy, um Flapping zu vermeiden.
   - VRRP-Instanzen werden zu Sync-Groups zusammengefasst, damit Up- und Downstream gemeinsam wechseln.
2. **notify-Skripte nur als feste Helper-Hooks.** `keepalived.conf` referenziert ausschließlich ein vom Paket
   installiertes, nicht konfigurierbares Programm (absoluter Pfad, root-eigen), das Zustandswechsel als
   strukturiertes Ereignis an den Agent meldet. `track_script`-Prüfungen sind ebenfalls nur feste Programme der
   Plattform mit typisierten Parametern. Benutzer können **keine** eigenen Skripte oder Befehle in
   keepalived-Konfigurationen eintragen ([ADR-0013](ADR-0013-privilege-separation.md)).
3. **conntrackd** im **FTFW-Modus** (zuverlässige Übertragung mit Sequenznummern und Wiederholung) über einen
   **dedizierten Sync-Link** bzw. ein dediziertes VLAN; Synchronisation von Conntrack- und NAT-Zuständen
   (REQ-HA-004). Der Wechsel des Commit-Modus (Übernahme externer Einträge in den Kernel) wird an keepalived-
   Zustandswechsel gekoppelt (über die festen Helper-Hooks).
4. **Kopplung VRRP-Rolle ↔ Routing:** Der Agent steuert abhängig von der VRRP-Rolle BGP-Announcements
   (Withdraw oder AS-Path-Prepend auf dem Backup) über FRR ([ADR-0004](ADR-0004-frrouting-routing-engine.md)).
   Damit wird Split-Brain begrenzt (Fencing durch Routing) (REQ-HA-006).
5. **Betriebsfunktionen:** Geplanter Failover und Wartungsmodus (Priorität absenken, Announcements
   zurückziehen, warten auf Konvergenz) sowie zeitversetzte Updates innerhalb der HA-Gruppe (REQ-HA-005,
   REQ-HA-007).
6. **Konfigurationssynchronisierung** innerhalb einer HA-Gruppe erfolgt über das Konfigurationsmodell (gemeinsame
   Gruppenkonfiguration mit routerspezifischen Parametern), nicht über Dateikopien zwischen Routern (REQ-HA-003).
7. **Lizenz und Prozessgrenze:** keepalived (GPLv2+) und conntrack-tools (GPLv2) werden als **separate Prozesse**
   aus Distributionspaketen genutzt, nicht gelinkt und nicht in eigene Binaries eingebettet
   ([ADR-0024](ADR-0024-licensing-and-third-party-compliance.md)).

## Begründung

keepalived und conntrackd sind die etablierten Linux-Bausteine für genau diese Aufgabe, aus den Zieldistributionen
verfügbar und unabhängig von der Plattform lauffähig: Fällt der Agent aus, arbeitet VRRP weiter (P1, P2).
Eigenentwicklungen oder Cluster-Manager würden Risiko und Komplexität erhöhen.

## Vorteile

- Bewährte Implementierungen, unabhängig vom Agent-Prozess.
- Unicast-VRRP funktioniert auch in Umgebungen ohne Multicast.
- Klare Integrationspunkte (generierte Konfiguration, Reload, feste Hooks).

## Nachteile und Risiken

- VRRP-Split-Brain bei Verlust der Peer-Verbindung bleibt möglich; Gegenmaßnahmen sind Mehrfach-Tracking,
  dedizierte Links und Routing-Fencing, nicht vollständige Vermeidung.
- conntrackd erhöht Last auf dem Sync-Link; bei hohen Verbindungsraten sind Grenzen nur durch Benchmarks
  bestimmbar (REQ-MON-012).
- keepalived-Reload kann je nach Version Zustandswechsel auslösen; Verhalten der Zielversionen ist im Labor zu
  prüfen (M-5.1).
- Asymmetrisches Routing durch Stateful Firewall und NAT erfordert konsistente Konfiguration auf beiden Knoten.

## Sicherheitsauswirkungen

- VRRPv3 hat keine Authentifizierung; VRRP-Verkehr wird auf die HA-Interfaces begrenzt und per nftables auf
  Peer-Adressen eingeschränkt (Protokoll 112 nur von bekannten Peers).
- conntrackd-Sync über dedizierten, nicht routbaren Link; der Sync-Verkehr ist unverschlüsselt.
- Keine benutzerdefinierten Skripte; feste Hooks verhindern Codeausführung über HA-Konfiguration.

## Auswirkungen auf Betrieb und Wartung

- keepalived und conntrackd laufen als systemd-Dienste ([ADR-0016](ADR-0016-native-router-services.md)); die
  Plattform rendert Konfiguration und löst Reloads über den Helper aus.
- Metriken: VRRP-Zustand, Übergänge, conntrack-Auslastung und Sync-Statistik (REQ-MON-005).
- HA-Failover-Tests sind Teil der Teststrategie ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).

## Revisionsbedingungen

- keepalived oder conntrack-tools werden nicht mehr gepflegt oder fehlen in Zieldistributionen.
- Anforderungen nach Active/Active-Betrieb mit Lastverteilung, die VRRP nicht abbildet.
- Labortests zeigen nicht beherrschbare Failover-Zeiten oder Zustandsverluste.

## Referenzen

- keepalived: https://www.keepalived.org/ · Handbuch: https://keepalived.readthedocs.io/
- conntrack-tools/conntrackd: https://conntrack-tools.netfilter.org/manual.html
- RFC 5798 (VRRPv3): https://www.rfc-editor.org/rfc/rfc5798 · RFC 9568: https://www.rfc-editor.org/rfc/rfc9568
