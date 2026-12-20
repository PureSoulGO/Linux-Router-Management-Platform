# Hochverfügbarkeit

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0015](../adr/ADR-0015-keepalived-conntrackd.md) (Proposed).
> Verwandt: [ADR-0004](../adr/ADR-0004-frrouting-routing-engine.md), [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md),
> [ADR-0012](../adr/ADR-0012-commit-confirmed-and-rollback.md).
> Anforderungen: REQ-HA-001 … REQ-HA-008, REQ-UPD-007, REQ-ARCH-006, REQ-MON-005 ([REQUIREMENTS.md](../REQUIREMENTS.md)).
> Umsetzung: Phase 5 (M-5.1, M-5.2), zeitversetzte Updates Phase 6 (M-6.4) – siehe [ROADMAP.md](../../ROADMAP.md).
>
> Alle Zeitwerte sind **Vorschläge** und nicht gemessen. Konvergenzzeiten werden erst nach Labortests angegeben (C-006).

## 1. Grundsatz: VRRP allein ist keine HA

VRRP verschiebt eine virtuelle IP-Adresse. Ein Router ist aber erst dann ausfallsicher, wenn nach dem Wechsel
auch **Routing, Zustände, Tunnel und Präfixzuständigkeit** stimmen. Ohne die folgenden Bausteine erzeugt ein
VRRP-Wechsel typischerweise Blackholes oder Verbindungsabbrüche:

| Problem nach reinem VRRP-Wechsel | Ursache | Baustein |
|---|---|---|
| Rückverkehr aus dem Internet landet beim alten Master | Upstream-Routing zeigt weiter auf den alten Knoten | Kopplung VRRP-Rolle ↔ BGP-Präferenz (Abschnitt 4) |
| Bestehende Verbindungen brechen ab | neuer Master kennt Conntrack-/NAT-Einträge nicht | conntrackd (Abschnitt 6) |
| Neuer Master leitet weiter, hat aber selbst keinen Upstream | Upstream-Ausfall ist für VRRP unsichtbar | Interface Tracking + Health Checks (Abschnitt 2.3) |
| Tunnel bleiben tot | Sitzungszustand (WireGuard) bzw. Quelladressen (GRE) hängen am Knoten | Abschnitt 10 |
| Beide Knoten Master | Verlust der VRRP-Kommunikation | Split-Brain-Schutz (Abschnitt 8) |

## 2. VRRP über keepalived

### 2.1 Begriffe

| Begriff | Bedeutung |
|---|---|
| **HA-Gruppe** | Modellobjekt im Controller: zwei (später ggf. mehr) Router, gemeinsame Dienste, Sync-Link, Policies. Ein Router gehört höchstens einer HA-Gruppe an (Vorschlag). |
| **VRRP-Instanz** | Eine VRID auf einem Interface (VRRPv3, RFC 5798, IPv4 und IPv6 je eigene Instanz). |
| **Sync-Group** | keepalived `vrrp_sync_group`: alle Instanzen einer HA-Gruppe wechseln gemeinsam, damit Innen- und Außenseite nicht auf verschiedenen Knoten Master sind. |
| **Virtuelles Gateway** | VIP (bzw. Link-Local-VIP + globale VIP bei IPv6) als Default-Gateway für Kundennetze. |

### 2.2 Vorgeschlagene Grundkonfiguration

- VRRPv3, **Unicast-Peers** (`unicast_src_ip`, `unicast_peer`) statt Multicast, weil Provider-Netze Multicast oft
  filtern und Unicast den Kommunikationspfad explizit macht.
- VRRP-Pakete werden in `inet rp_filter` explizit nur von den Peer-Adressen erlaubt (Protokoll 112).
- Authentifizierung: VRRPv3 kennt keine Authentifizierung; Schutz über Unicast, Firewall und dedizierte Segmente.
- `nopreempt` bzw. `preempt_delay` (Vorschlag: Preemption mit Verzögerung 60 s), damit ein zurückkehrender
  Knoten erst nach Konvergenz von BGP/OSPF und conntrackd die Rolle übernimmt.
- Virtuelle MAC (`use_vmac`) optional; Standard: Gratuitous ARP / Unsolicited NA mit Wiederholung
  (`garp_master_repeat`, `garp_master_refresh`) zur schnellen Cache-Aktualisierung bei Nachbarn.
- Rollenwechsel werden **nicht** über frei konfigurierbare Notify-Skripte umgesetzt. Ein festes, mit dem Paket
  ausgeliefertes Notify-Programm (Allowlist, keine Benutzereingaben) meldet den Rollenwechsel per Unix-Socket an
  `rp-agent`; der Agent leitet Folgeaktionen (BGP-Präferenz, conntrackd-Commit) über Helper-Operationen ein.

### 2.3 Interface Tracking und Upstream Health Checks

| Mechanismus | Umsetzung | Wirkung |
|---|---|---|
| Interface Tracking | keepalived `track_interface` (Link-Status) mit Gewicht | Priorität sinkt bei Ausfall eines Uplinks/Kunden-Interfaces |
| Upstream Health Checks | `rp-agent` prüft periodisch: BGP-Session-Status zu Upstreams (vtysh-Lesediagnose), Erreichbarkeit definierter Ziele (ICMP/TCP aus Dokumentationsnetzen im Labor), Default-Route vorhanden, BFD-Status | Agent schreibt das Ergebnis als Gewicht in eine `track_file` (über Helper); keepalived verrechnet es ohne Skriptausführung |
| Dienst-Tracking | `vrrp_track_process` für `bgpd`/`zebra` | Ausfall von FRR senkt Priorität |
| Wartungsmodus | Agent setzt `track_file`-Gewicht auf „Wartung" (Priorität unter Backup) | kontrollierter Rollenwechsel (Abschnitt 9) |

Health Checks sind hysteresebehaftet (Vorschlag: 3 Fehlversuche zum Abwerten, 5 Erfolge zum Aufwerten), um
Flapping zu vermeiden.

## 3. Routing-Konvergenz

| Protokoll | Vorschlag | Begründung / Hinweise |
|---|---|---|
| BGP | Timer nicht unter FRR-Default verkürzen, stattdessen **BFD** für schnelle Ausfallerkennung. Keepalive/Hold pro Peer konfigurierbar. | Kurze BGP-Timer erzeugen CPU-Last und Fehlalarme; BFD ist dafür vorgesehen (RFC 5880, RFC 5882). FRR-Default-Timer laut Doku profilabhängig (Recherchestand, zu verifizieren). |
| OSPF | Hello/Dead pro Interface konfigurierbar; BFD für OSPF-Nachbarn; `ip ospf network point-to-point` auf Transfernetzen | Schnellere Nachbarschaft ohne DR-Wahl |
| BFD | Vorschlag-Profil „standard": 300 ms × 3; „fast": 100 ms × 3 nur auf direkten, stabilen Links | Zu aggressive Werte führen auf VMs/ausgelasteten Systemen zu Flapping; im Labor zu bestimmen |
| Graceful Restart | BGP GR-Helper aktiv; GR (Restarting Speaker) für geplante FRR-Neustarts optional | Mit BFD-Interaktion abwägen: Bei echtem Ausfall soll BFD schnell abbauen; bei geplantem Neustart soll GR Weiterleitung erhalten (RFC 4724). Kombination ist im Labor zu testen. |
| Inkrementelle Anwendung | `frr-reload.py` statt Neustart (REQ-CFG-019) | Konfigurationsänderungen dürfen keine Sessions zurücksetzen, die nicht betroffen sind |

Ziel ist eine **gemessene** Failover-Zeit pro Szenario (Abschnitt 13); bis dahin werden keine Zielwerte zugesagt.

## 4. Zuständigkeit für öffentliche Präfixe

Beide Knoten einer HA-Gruppe sind typischerweise an Upstreams angebunden. Wer die öffentlichen Präfixe
(Kundennetze, NAT-Pools, eigene Aggregate) announct, entscheidet über den Rückweg.

| Option | Beschreibung | Vorteile | Nachteile |
|---|---|---|---|
| **A: Beide announcen, Präferenz an VRRP-Rolle gekoppelt** (Vorschlag) | Master announct normal; Backup mit AS-Path-Prepend (z. B. 3×) und/oder Communities für niedrigere LocalPref beim Upstream, MED höher. Bei Rollenwechsel tauscht der Agent die Route-Map (inkrementell, Soft-Outbound). | Route beim Upstream bereits vorhanden ⇒ kein Warten auf Propagation; bei vollständigem Master-Ausfall übernimmt der Backup-Pfad sofort durch Withdraw des Masters | Prepend wirkt nicht bei allen Upstreams gleich (Policies der Gegenseite); kurzzeitig asymmetrischer Verkehr möglich; erfordert Upstream-Communities-Dokumentation |
| **B: Nur der Master announct** | Backup announct gar nicht; bei Rollenwechsel beginnt der neue Master zu announcen. | Eindeutiger Rückweg, keine Asymmetrie im Normalbetrieb | Konvergenz abhängig von BGP-Propagation und Upstream-Dämpfung; bei Agent-/FRR-Fehler auf dem neuen Master kein Announcement ⇒ Totalausfall der Präfixe |
| C: Beide announcen gleichwertig (Anycast/ECMP) | Kein Rollenbezug | Einfach | Asymmetrie Normalfall; erfordert vollständig synchronen Zustand; nur für zustandslose Dienste |

Vorschlag: **Option A** als Default, Option B wählbar pro HA-Gruppe. Option C nur ohne Stateful Firewall/NAT.
Für interne Routing-Domänen (iBGP/OSPF) gilt analog: Metrik/LocalPref an die VRRP-Rolle koppeln.

Die Kopplung ist **ereignisgesteuert** (Rollenwechsel → Agent → Route-Map-Wechsel) und zusätzlich **zustandsgesteuert**
(periodischer Abgleich: Rolle laut keepalived vs. aktive Route-Map), damit ein verlorenes Ereignis keinen
dauerhaften Fehlzustand erzeugt.

## 5. Asymmetrisches Routing

Asymmetrie entsteht, wenn Hin- und Rückweg über verschiedene Knoten laufen (Option A/C, ECMP beim Upstream,
Übergangszeiten beim Rollenwechsel).

| Option | Wirkung | Risiko |
|---|---|---|
| conntrackd-Sync (Abschnitt 6) | Beide Knoten kennen den Zustand ⇒ Antwortpakete passen auf vorhandene Einträge | Sync-Latenz: sehr kurze Verbindungen können vor der Synchronisation den anderen Knoten erreichen |
| `net.netfilter.nf_conntrack_tcp_loose=1` (Kernel-Default) | Erlaubt die Übernahme laufender TCP-Verbindungen ohne gesehenen Handshake (Mid-Stream Pickup) | Schwächt Stateful Filtering (Zustand wird aus beliebigen ACK-Paketen erzeugt); bewusst pro HA-Gruppe dokumentieren |
| `nf_conntrack_tcp_be_liberal=1` | Ignoriert TCP-Fensterprüfung | Weitere Schwächung; nur nach Analyse |
| Symmetrie erzwingen | Präferenzkopplung (Abschnitt 4) + gleiche Rolle für alle Instanzen (Sync-Group) | Asymmetrie nur in Übergangszeiten |
| uRPF | Strict uRPF auf Upstreams verwerfen asymmetrische Pakete ⇒ auf Upstream-Interfaces loose | – |

Vorschlag: Symmetrie anstreben, conntrackd verwenden, `tcp_loose` beim Kernel-Default belassen und
dokumentieren, `be_liberal` nur nach Freigabe.

## 6. Conntrack- und NAT-State-Synchronisierung (conntrackd)

| Aspekt | Vorschlag |
|---|---|
| Modus | **FTFW** (reliable, mit Bestätigungen und Neuübertragung) im Primary-Backup-Betrieb |
| Transport | **Dedizierter Sync-Link** (eigenes physisches Interface oder VLAN, nicht über Kundennetze), UDP-Unicast zwischen festen Adressen, in `rp_filter` nur zwischen den Peers erlaubt |
| Caches | Internal Cache (eigene Einträge) und External Cache (Einträge des Peers) |
| Rollenwechsel | Neuer Master: External Cache in den Kernel übernehmen (`commit`), Caches abgleichen (`resync`); alter Master: Kernel-Tabelle leeren bzw. Bulk-Sync anfordern. Ausgelöst durch das feste Notify-Programm über den Agent, nicht durch frei konfigurierbare Skripte. |
| Filter | Nur relevante Einträge synchronisieren (z. B. keine Verbindungen zu lokalen Adressen des Routers, keine Sync-Link-Verbindungen) |
| NAT | Conntrack-Einträge enthalten NAT-Bindungen; der neue Master nutzt identische NAT-Zuordnungen nur, wenn **beide Knoten dieselben NAT-Regeln und -Pools** haben (Konfigurationssynchronisierung, Abschnitt 7) |

**Grenzen (ausdrücklich):**

- Synchronisation ist asynchron: Verbindungen, die im letzten Sync-Intervall entstanden sind, können verloren gehen.
- Expectations (Conntrack-Helper, z. B. FTP) nur mit expliziter Konfiguration.
- Zustände außerhalb von Conntrack werden **nicht** synchronisiert: nftables-Meter/dynamische Sets
  (Rate-Limit-Zähler), QoS-Zustände, WireGuard-Sitzungen, Socket-Zustände lokaler Dienste, CGNAT-Zuordnungs-Logs
  des jeweils anderen Knotens (Protokollierung erfolgt pro Knoten und wird zentral zusammengeführt).
- Flowtables (später) umgehen Teile des Conntrack-Pfads; Zusammenspiel mit conntrackd ist vor Einführung zu prüfen.
- Last: Hohe Verbindungsraten (CGNAT) erzeugen hohen Sync-Verkehr; Dimensionierung nur nach Benchmark.

## 7. Konfigurationssynchronisierung in der HA-Gruppe

Die HA-Gruppe wird im Controller als Vorlage mit knotenspezifischen Parametern modelliert
([MULTI_ROUTER.md](MULTI_ROUTER.md)). Der Controller rendert pro Knoten eine eigene Revision; jeder Agent
validiert und wendet seine Revision unabhängig an.

| Gemeinsame Teile (identisch auf allen Knoten) | Knotenspezifische Teile |
|---|---|
| VIPs, VRIDs, VRRP-Instanzen, Sync-Group | Interface-Adressen, Router-ID, Loopbacks |
| Firewall-Zonen und -Regeln, Gruppen | VRRP-Basispriorität, Unicast-Quell-/Peer-Adressen |
| NAT-Regeln, NAT-Pools, CGNAT-Port-Block-Schema | Sync-Link-Adressen, conntrackd-Peer |
| QoS-Policies, Kunden-Services | BGP-Neighbor-Adressen und lokale Adressen, Upstream-spezifische Policies |
| Präfixzuständigkeit und Kopplungsregeln (Abschnitt 4) | Hardware-Zuordnung (Interface-Namen bei abweichender Hardware) |
| Tunnel-Definitionen mit VIP-Endpunkten | – |

Regeln:

- Änderungen an gemeinsamen Teilen erzeugen ein Deployment an **alle** Knoten der Gruppe; der Controller zeigt
  den Status je Knoten. Es gibt **keine** Atomarität über Knoten; während des Deployments können Knoten
  kurzzeitig unterschiedliche Revisionen haben. Reihenfolge: zuerst Backup, Verifikation, dann Master
  (Vorschlag; Stop-on-Failure).
- Der Controller prüft und zeigt **HA-Konsistenz** (Hash der gemeinsamen Teile je Knoten). Abweichung ⇒ Alarm
  `ha.config_divergent`.
- Standalone-Router ohne Controller haben keine automatische HA-Konfigurationssynchronisierung (siehe Offene Punkte).

## 8. Split-Brain

**Definition:** Beide Knoten sind gleichzeitig VRRP-Master für dieselbe Instanz.

| Erkennung | Umsetzung |
|---|---|
| Lokal | keepalived-Status beider Knoten via Agent; zusätzlich ein vom VRRP-Pfad unabhängiger Prüfpfad: Agent-zu-Agent-Statusabfrage über den Sync-Link (Vorschlag, authentifiziert über Agent-Zertifikate) |
| Netzseitig | Wechselnde MAC-Zuordnung der VIP bei Nachbarn (ARP/ND-Flapping), doppelte Gratuitous ARPs |
| Zentral | Controller sieht zwei Master in derselben HA-Gruppe ⇒ Alarm `ha.split_brain` (nur solange beide Agents verbunden sind) |

| Gegenmaßnahme | Wirkung |
|---|---|
| Mehrere unabhängige VRRP-Pfade | Unicast-Peering über zwei Links (z. B. Kunden-Segment und Sync-Link), damit ein einzelner Linkausfall nicht zu Split-Brain führt |
| Upstream-Tracking | Ein Knoten ohne funktionierende Upstreams senkt seine Priorität und gibt die Master-Rolle ab |
| **Fencing über Routing** | Erkennt ein Knoten Split-Brain und hat die niedrigere konfigurierte Basispriorität, zieht er seine Präfix-Announcements zurück bzw. prepended maximal (Self-Fencing). Damit fließt Rückverkehr nur zu einem Knoten. |
| Keine automatische Rückkehr | Nach Split-Brain kehrt der gefencte Knoten erst nach stabiler Peer-Kommunikation (Haltezeit, Vorschlag 120 s) zurück |
| Manuelle Eingriffsmöglichkeit | Wartungsmodus erzwingen (Abschnitt 9) |

Es gibt kein STONITH auf Hardware-Ebene; Fencing erfolgt ausschließlich über Routing und Priorität.

## 9. Geplanter Failover, Wartungsmodus, zeitversetzte Updates

| Ablauf | Schritte (Vorschlag) |
|---|---|
| **Geplanter Failover** | 1. Vorbedingungen prüfen (Peer gesund, conntrackd synchron, BGP-Sessions des Peers established). 2. Agent senkt Priorität über `track_file`. 3. keepalived wechselt; neuer Master übernimmt conntrackd-Cache; Agent tauscht Route-Maps. 4. Verifikation auf beiden Knoten (Rollen, Announcements, Health Checks). 5. Ergebnis als Job-Status und Audit-Eintrag. |
| **Wartungsmodus** | Knoten bleibt Backup unabhängig von Priorität; Präfixe gefencet (max. Prepend bzw. Withdraw); Alarme für erwartete Zustände unterdrückt; Ende nur explizit. Wartungsmodus des einzigen gesunden Knotens wird abgelehnt (Override mit Begründung). |
| **Zeitversetzte Updates** (REQ-HA-007, REQ-UPD-007) | Backup in Wartung → Update → Health Check → Wartung beenden → Wartezeit (Konvergenz) → geplanter Failover → zweiter Knoten analog. Abbruch bei Fehlschlag; kein automatisches Fortsetzen. Details: [UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md). |

Ein Controller- oder UI-Update löst keinen Rollenwechsel aus (REQ-UPD-008).

## 10. Tunnel in HA-Gruppen

| Tunnel | Vorgehen | Verhalten beim Failover |
|---|---|---|
| WireGuard | Endpunkt ist eine VIP. Beide Knoten haben das Interface mit **identischem Schlüsselpaar** (gemeinsamer Secret-Teil der HA-Gruppe, verschlüsselt verteilt nach [ADR-0018](../adr/ADR-0018-secrets-management.md)); Listen-Port identisch. Antworten müssen mit der VIP als Quelladresse gesendet werden. | Sitzungsschlüssel werden nicht synchronisiert. Der neue Master kennt die Sitzung nicht; der Peer baut nach seinen Timern einen neuen Handshake auf (Größenordnung Sekunden bis wenige zehn Sekunden, abhängig von `PersistentKeepalive` und Verkehr; im Labor zu messen). |
| GRE / GREtap / IPIP | Quelle ist VIP oder eine per Routing an die Rolle gekoppelte Loopback-Adresse; Interface existiert auf beiden Knoten. | Übernahme ohne Sitzungszustand; Routing über den Tunnel muss mit der Rolle konvergieren (OSPF/BGP über den Tunnel oder statisch, an Rolle gekoppelt). |
| VXLAN | Analog GRE (Quell-VTEP als VIP/Loopback) | wie GRE |

Gemeinsame Schlüssel erhöhen die Auswirkung einer Kompromittierung eines Knotens; dies ist im Threat Model
zu führen ([THREAT_MODEL.md](../security/THREAT_MODEL.md)).

## 11. Hochverfügbarkeit des Controllers

Router arbeiten ohne Controller weiter (REQ-ARCH-006, [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md)).
Ein Controller-Ausfall verhindert nur Änderungen, zentrale Sicht und Alarmierung über den Controller.

| Stufe | Inhalt | Zeitpunkt |
|---|---|---|
| 0 | Einzelner Controller, regelmäßige verschlüsselte Backups, dokumentierte Wiederherstellung ([BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md)) | Phase 1–6 |
| 1 | Cold/Warm Standby: PostgreSQL-Streaming-Replikation, zweite Controller-Instanz passiv; Umschaltung manuell bzw. über DNS/VIP | offen, [OQ-016](../memory/OPEN_QUESTIONS.md#oq-016) |
| 2 | Aktiv/Aktiv-Controller-Instanzen hinter Load Balancer, Leader-Election für Orchestrierung | offen, [OQ-016](../memory/OPEN_QUESTIONS.md#oq-016) |

Voraussetzungen schon ab Phase 1: zustandslose HTTP-Schicht (Sessions in der DB), idempotente Jobs, Agent kann
mehrere Controller-Endpunkte konfigurieren, Controller-CA unabhängig von der Instanz. Alarmierung muss einen
Controller-Ausfall extern sichtbar machen (z. B. externes Monitoring des Controllers,
[MONITORING.md](../operations/MONITORING.md)).

## 12. Fehlerszenarien

| # | Szenario | Erwartetes Verhalten (Soll, nicht getestet) |
|---|---|---|
| F1 | Master fällt komplett aus | Backup wird nach VRRP-Timeout Master, übernimmt conntrackd-Cache; BGP des Masters fällt (BFD), Backup-Präfixe ohne Prepend werden bevorzugt |
| F2 | Upstream-Link des Masters fällt | Tracking senkt Priorität ⇒ Rollenwechsel; Routing-Kopplung tauscht Präferenz |
| F3 | Sync-Link fällt aus | VRRP über zweiten Pfad bleibt intakt ⇒ kein Split-Brain; Alarm `ha.sync_link_down`; conntrackd nicht synchron ⇒ Failover verliert Zustände (Warnung) |
| F4 | Alle VRRP-Pfade unterbrochen | Split-Brain; Erkennung und Self-Fencing nach Abschnitt 8 |
| F5 | FRR auf Master stürzt ab | `vrrp_track_process` senkt Priorität; systemd startet FRR neu; Preempt-Verzögerung verhindert sofortige Rückkehr |
| F6 | `rp-agent` auf Master stürzt ab | Data Plane, keepalived, FRR laufen weiter; Rollenkopplung bleibt im letzten Zustand; nach Neustart Abgleich (Abschnitt 4) |
| F7 | Controller fällt aus | keine Auswirkung auf HA-Verhalten; keine Konfigurationsänderungen |
| F8 | Deployment schlägt auf einem Knoten fehl | Stop-on-Failure; Knoten rollt lokal zurück; HA-Konsistenzalarm, bis behoben |
| F9 | Commit Confirmed läuft auf einem Knoten ab | Lokaler Rollback; HA-Konsistenzalarm |
| F10 | Reboot beider Knoten gleichzeitig | Beide starten mit letzter confirmed-Revision; VRRP-Wahl nach Priorität; conntrack-Zustand verloren |
| F11 | Zurückkehrender Knoten mit veralteter Revision | Preempt-Verzögerung; Controller erkennt Revisionsabweichung; kein Preempt vor HA-Konsistenz (Vorschlag) |

## 13. Testanforderungen

Testarten nach [TEST_STRATEGY.md](../development/TEST_STRATEGY.md), Umgebung [LAB_ENVIRONMENT.md](../development/LAB_ENVIRONMENT.md):

| Test | Inhalt |
|---|---|
| Renderer/Golden Files | `keepalived.conf`, `conntrackd.conf`, Route-Maps für Rollenkopplung pro Knoten |
| netns-Topologie | Zwei Router-Namespaces, Upstream, Kunde; VRRP-Wechsel, conntrackd-Übernahme mit laufenden TCP-Verbindungen |
| Failover-Szenarien | F1–F11 automatisiert; gemessen werden Paketverlust, Unterbrechungsdauer, Verbindungserhalt |
| Split-Brain | Gezielte Trennung der VRRP-Pfade; Prüfung Self-Fencing und Rückkehr |
| BGP-Kopplung | Upstream (lab-upstream, AS64496) sieht korrekten Pfad vor/nach Wechsel |
| Tunnel | WireGuard-Handshake-Wiederaufbau nach Failover; GRE-Erreichbarkeit |
| Zeitversetzte Updates | Rollierendes Update einer HA-Gruppe ohne Verlust etablierter Verbindungen (Ziel, zu messen) |
| Langzeit | Flapping-Resistenz (Health-Check-Hysterese) |

Ergebnisse werden nur mit Protokoll als bestanden geführt (REQ-TST-005).

## Offene Punkte

- Controller-HA: [OQ-016](../memory/OPEN_QUESTIONS.md#oq-016).
- HA zwischen zwei Standalone-Routern ohne Controller (Konfigurationssynchronisierung): noch nicht als offene
  Frage erfasst; bis zur Klärung setzt HA-Konfigurationssynchronisierung einen Controller voraus.
- Mehr als zwei Knoten pro HA-Gruppe: nicht vorgesehen bis Phase 5 abgeschlossen ist.

## Referenzen

- keepalived: https://keepalived.readthedocs.io/
- conntrack-tools / conntrackd: https://conntrack-tools.netfilter.org/manual.html
- RFC 5798 (VRRPv3), RFC 5880/5882 (BFD), RFC 4724 (BGP Graceful Restart)
- FRRouting BFD/BGP: https://docs.frrouting.org/
- WireGuard: https://www.wireguard.com/protocol/
