# Laborumgebung (Proxmox)

> **Status:** Entwurf (Phase 0). Planungsdokument für [REQ-TST-003](../REQUIREMENTS.md) und [REQ-TST-004](../REQUIREMENTS.md);
> das Labor existiert noch nicht und wurde **nicht** in Betrieb genommen. Details zu Ressourcen und Zugriff sind offen
> ([OQ-019](../memory/OPEN_QUESTIONS.md#oq-019)). Nutzung erst nach ausdrücklicher Freigabe durch den Projektinhaber.
> Einsatz der Testarten: [TEST_STRATEGY.md](TEST_STRATEGY.md).

## 1. Zweck

Das Labor ist die Stufe **E3** der Teststrategie: realistische VMs mit echten Distributionskernen, Neustarts, HA-Paaren und
Routing-Protokollen. Es ergänzt die automatisierten Namespace- und VM-Tests in CI (E2) und dient der Abnahme von Meilensteinen
(erstmals M-1.5 Labor-Bootstrap, verpflichtend M-3.5) und Releases.

## 2. Topologie

```
 Proxmox-Host (dessen eigenes Management-Netz ist NICHT Teil des Labors) · Pool: rp-lab
 Alle Bridges vmbr-lab-* ohne physischen Uplink.  ═ = Bridge,  ╪ = Kreuzung ohne Verbindung

 Data-/Control-Plane:
                        ┌──────────────────────────────────────┐
                        │ lab-upstream (FRR, AS64496)          │  simuliertes "Internet"
                        │ 203.0.113.0/24 · 2001:db8:f000::/36  │
                        └───────┬──────────────────┬───────────┘
                   vmbr-lab-up1 │                  │ vmbr-lab-up2
                  ┌─────────────┴┐  vmbr-lab-sync ┌┴─────────────┐     ┌───────────────┐
                  │ lab-r1       ├────────────────┤ lab-r2       │     │ lab-r3 (opt.) │
                  │ Debian 13    │  (HA-Sync)     │ Ubuntu 24.04 │     │ Debian 12     │
                  │ AS65010      │                │ AS65010      │     │ AS65010       │
                  └──┬────────┬──┘                └──┬────────┬──┘     └───────┬───────┘
                     │        │                      │        │                │
   vmbr-lab-core ════╪════════╧══════════════════════╪════════╧════════════════╧══  iBGP/OSPF/BFD
                     │                               │
   vmbr-lab-cust ════╧═══════════════╤═══════════════╧══  VRRP-VIP 192.0.2.1 / 2001:db8:0:10::1
                                     │
                       ┌─────────────┴─────────────────────────┐
                       │ lab-customer (FRR, AS65020)           │  simuliertes Kundensystem
                       │ 198.51.100.128/25 · 2001:db8:c000::/40│
                       └───────────────────────────────────────┘

 Management Plane (getrennt):
   lab-ctrl ──┬── lab-r1 ──┬── lab-r2 ──┬── lab-r3 ──┬── lab-upstream ──┬── lab-customer
 ═════════════╧════════════╧════════════╧════════════╧══════════════════╧══════  vmbr-lab-mgmt
   lab-ctrl (Debian 13): rp-controller, PostgreSQL · Agents verbinden sich ausgehend zu lab-ctrl:9443
```

| VM | Rolle | OS | ASN | Mindestausstattung (Vorschlag) |
|---|---|---|---|---|
| `lab-ctrl` | Test-Controller (Management Controller, PostgreSQL, optional VictoriaMetrics) | Debian 13 | – | 4 vCPU, 8 GiB RAM, 40 GiB |
| `lab-r1` | Test-Router (Router Agent, HA-Partner A) | Debian 13 | AS65010 | 2 vCPU, 2 GiB RAM, 16 GiB, 5 NICs |
| `lab-r2` | Test-Router (Router Agent, HA-Partner B) | Ubuntu 24.04 LTS | AS65010 | 2 vCPU, 2 GiB RAM, 16 GiB, 5 NICs |
| `lab-r3` | optional: Standalone-Router bzw. dritter Agent, Debian-12-Abdeckung | Debian 12 | AS65010 | 2 vCPU, 2 GiB RAM, 16 GiB |
| `lab-upstream` | Simulierter Upstream/Transit (FRR, nicht von der Plattform verwaltet) | Debian 13 | AS64496 | 1 vCPU, 1 GiB RAM |
| `lab-customer` | Simuliertes Kundensystem (FRR für BGP-Kunden, Verkehrsquelle/-senke) | Debian 13 | AS65020 | 1 vCPU, 1 GiB RAM |

`lab-upstream` und `lab-customer` werden bewusst **nicht** von der Plattform verwaltet, damit sie als unabhängige Gegenstelle
die Wirkung der Plattform-Konfiguration beobachten können. Für AMD64 und ARM64 gilt: Das Proxmox-Labor deckt zunächst
AMD64 ab; ARM64 wird über CI (E2) oder separate Hardware abgedeckt ([OQ-019](../memory/OPEN_QUESTIONS.md#oq-019)).

## 3. Netze und Bridges

| Bridge | Zweck | Teilnehmer | Uplink |
|---|---|---|---|
| `vmbr-lab-mgmt` | Labor-Management (Agent → Controller gRPC/mTLS 9443, Web/API 8443, SSH der Entwickler) | alle VMs | keiner; Zugang ausschließlich über einen kontrollierten Zugangsweg (§5) |
| `vmbr-lab-up1` | Transit-Link r1 ↔ upstream | lab-r1, lab-upstream | keiner |
| `vmbr-lab-up2` | Transit-Link r2 ↔ upstream | lab-r2, lab-upstream | keiner |
| `vmbr-lab-cust` | Kunden-Segment mit VRRP-Gateway | lab-r1, lab-r2, lab-customer | keiner |
| `vmbr-lab-core` | Router-Backbone (iBGP, OSPF, BFD, Tunnel-Underlay) | lab-r1, lab-r2, lab-r3 | keiner |
| `vmbr-lab-sync` | Dedizierter HA-Sync-Link (conntrackd FTFW, VRRP-Unicast optional) | lab-r1, lab-r2 | keiner |

Hinweis: Die Bridge-Namen sind Vorschlag. Ob Proxmox VE Namen dieser Form (statt `vmbrN`) oder SDN-VNets erfordert, ist
zu prüfen (Recherchestand 2026-12, nicht verifiziert); die Zuordnung der Zwecke bleibt davon unberührt.

Das **Labor-Management-Netz ist vom Management-Netz des Proxmox-Hosts und von allen Produktivnetzen getrennt**. Der
Proxmox-Host selbst hat auf den Labor-Bridges keine IP-Adresse.

## 4. Adressplan

Alle Adressen sind Dokumentationspräfixe oder für Labore zugelassene Bereiche (C-005 in [DECISIONS.md](../memory/DECISIONS.md)).

| Netz | IPv4 | IPv6 | Bemerkung |
|---|---|---|---|
| Labor-Management | `10.99.0.0/24` (RFC 1918) | `fd00:99::/64` (ULA) | ctrl `.10`, r1 `.11`, r2 `.12`, r3 `.13`, upstream `.20`, customer `.30` |
| Transit r1 ↔ upstream | `198.51.100.0/31` | `2001:db8:0:1::/64` | upstream `.0`/`::1`, r1 `.1`/`::2` |
| Transit r2 ↔ upstream | `198.51.100.2/31` | `2001:db8:0:2::/64` | upstream `.2`/`::1`, r2 `.3`/`::2` |
| Kunden-Segment | `192.0.2.0/26` | `2001:db8:0:10::/64` | VRRP-VIP `.1`/`::1`, r1 `.2`, r2 `.3`, customer `.10` |
| Router-Backbone | `10.99.10.0/24` | `fd00:99:10::/64` | r1 `.1`, r2 `.2`, r3 `.3` |
| Loopbacks Test-Router | `192.0.2.250/32`–`192.0.2.252/32` | `2001:db8:0:ff::1–3/128` | Router-IDs, iBGP-Quellen |
| HA-Sync | `10.99.20.0/30` | `fd00:99:20::/64` | ausschließlich conntrackd/VRRP-Sync |
| Von AS65010 announced | `192.0.2.128/25` | `2001:db8:1000::/36` | „eigene“ Präfixe der Test-Router |
| Von AS64496 (Upstream) announced | `203.0.113.0/24` | `2001:db8:f000::/36` | simuliertes „Internet“, zusätzlich Default-Route optional |
| Von AS65020 (Kunde) announced | `198.51.100.128/25` | `2001:db8:c000::/40` | Kundenpräfix für Leak-/Filtertests |
| CGNAT-Tests | `100.64.0.0/22` (RFC 6598) | – | Phase 5 |
| Tunnel-Overlays | `10.99.30.0/24` | `fd00:99:30::/48` | WireGuard, GRE, VXLAN (Phase 4) |

ASNs: Test-Router AS65010 (privat), Kunde AS65020 (privat), Upstream AS64496 (Dokumentations-ASN). Für Szenarien mit
zusätzlichen Peers stehen AS64497–64511 und AS65536–65551 zur Verfügung.

## 5. Zugriff und Isolation

| Regel | Umsetzung (Vorschlag) |
|---|---|
| Kein Uplink | Alle `vmbr-lab-*` ohne physischen Port; keine Route vom Proxmox-Host in Labornetze. |
| Entwicklerzugang | Über die Proxmox-Konsole oder einen dedizierten Jump-Host mit Bein in `vmbr-lab-mgmt`, erreichbar nur über ein separates Zugangsnetz bzw. VPN. Kein direkter Zugang aus Produktivnetzen. |
| Paketquellen | Installation von Distributionspaketen über einen Paket-Cache bzw. Spiegel (z. B. apt-cacher-ng) im Management-Netz des Labors oder über temporären, protokollierten Egress; Entscheidung offen ([OQ-019](../memory/OPEN_QUESTIONS.md#oq-019)). Kein allgemeiner Internetzugang der Test-Router. |
| Plattform-Artefakte | Aus CI-Builds bzw. dem nightly-/beta-Kanal ([RELEASE_PROCESS.md](RELEASE_PROCESS.md)), Signaturprüfung bleibt aktiv. |
| Zeit | NTP-Quelle innerhalb des Labors (z. B. `lab-ctrl`), da Zertifikatslaufzeiten und Commit-Confirmed-Deadlines zeitabhängig sind. |

## 6. Snapshots und Reset

| Snapshot | Inhalt | Verwendung |
|---|---|---|
| `base-os` | Frisch installierte Distribution, Labor-Management-IP, SSH-Schlüssel des Labors, keine Plattform-Pakete | Installer-Tests, Neuaufbau |
| `rp-<version>` | Plattform in Version `<version>` installiert, enrolled, Basiskonfiguration confirmed | Update-Tests N-1 → N, Szenarien |
| `scenario-<name>` | Ausgangszustand eines Szenarios | Wiederholbare Szenarien |

- **Reset:** Rollback aller VMs eines Szenarios auf denselben Snapshot-Namen, danach Prüfung von Zeit, Erreichbarkeit und Version.
- Snapshots werden nach Ablauf (Vorschlag: zwei Releases) entfernt; `base-os` je Distribution wird bei neuen Point-Releases neu erzeugt.
- Testprotokolle nennen den verwendeten Snapshot ([TEST_STRATEGY.md](TEST_STRATEGY.md), §5).

## 7. Automatisierung

- Automatisierung liegt unter `test/lab/` ([REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md)), Werkzeug offen (Vorschlag: Go-Werkzeug gegen die Proxmox-REST-API oder Ansible mit Proxmox-Modulen).
- **Proxmox-API-Token mit minimalen Rechten:** eigener Proxmox-Benutzer (z. B. `rp-lab-automation@pve`), Token mit Privilege Separation, eigene Rolle nur mit den nötigen `VM.*`-Rechten (Power-Management, Snapshots, Konsole, Konfiguration) und – falls Klonen nötig – lesendem Zugriff auf Vorlagen; die Rolle wird **nur auf den Pool `rp-lab`** vergeben. Keine Rechte auf `Sys.*`, Storage-Administration, Benutzerverwaltung oder andere Pools.
- **Zugangsdaten nie im Repository:** Token-ID und Secret werden zur Laufzeit aus Umgebungsvariablen bzw. dem Secret-Store des Entwicklers oder CI gelesen. Der Secret-Scan in CI ([GIT_WORKFLOW.md](GIT_WORKFLOW.md), §9) prüft `test/lab/` zusätzlich.
- TLS-Prüfung gegen die Proxmox-API bleibt aktiv (Labor-CA bzw. Fingerprint-Pinning).
- Laufende Automatisierung prüft vor jeder Aktion, dass die Ziel-VM im Pool `rp-lab` liegt und den Namenspräfix `lab-` trägt (zweite Absicherung zusätzlich zu den Token-Rechten).

## 8. Verbindliche Regeln

1. **Keine Verbindung zu Produktivnetzen**, weder auf Layer 2 noch über Routing, NAT oder VPN.
2. **Keine echten Präfixe announcen.** Nur die Präfixe aus §4. FRR auf `lab-upstream` und `lab-customer` ist mit Filtern konfiguriert, die nur diese Präfixe zulassen.
3. **BGP nur zwischen Laborsystemen.** Keine Sessions zu externen Peers, Route-Servern oder RPKI-Validatoren außerhalb des Labors; RPKI-Tests verwenden einen Validator innerhalb des Labors mit lokal erzeugten Test-ROAs.
4. **Freigabe vor erster Nutzung:** Der Projektinhaber gibt Topologie, Proxmox-Host, Ressourcen und Zugangsweg vor der ersten Inbetriebnahme ausdrücklich frei ([REQ-DOC-008](../REQUIREMENTS.md)).
5. **Keine Produktivdaten** (Konfigurationen, Kundendaten, Zertifikate) im Labor.
6. Änderungen an der Labortopologie werden in diesem Dokument nachgezogen.

## 9. Szenarien

| ID | Szenario | Ablauf (Kurz) | Erwartung | Pflicht ab |
|---|---|---|---|---|
| LAB-S1 | BGP-Transit | r1/r2 eBGP zu upstream (AS64496) und zu customer (AS65020), iBGP über Core; Export-Policies setzen | customer erreicht `203.0.113.0/24`; upstream sieht nur `192.0.2.128/25` und `198.51.100.128/25` | M-4.1 |
| LAB-S2 | Route-Leak-Test | Export-Policy entfernen bzw. fehlerhaft setzen; Kunde announced zusätzlich fremdes Präfix | ohne Policy kein eBGP-Export ([REQ-RT-014](../REQUIREMENTS.md)); upstream-Routen gelangen nie zurück zum Upstream; fremde Kundenpräfixe gefiltert | M-4.1 |
| LAB-S3 | HA-Paar | VRRP-VIP im Kunden-Segment, conntrackd über `vmbr-lab-sync`; Master hart ausschalten, Sync-Link trennen, geplanter Failover | Übernahme durch Backup, bestehende Verbindungen bleiben (gemessene Unterbrechung protokolliert), Split-Brain-Gegenmaßnahme greift ([HIGH_AVAILABILITY.md](../architecture/HIGH_AVAILABILITY.md)) | M-5.2 |
| LAB-S4 | Commit-Confirmed-Lockout | Firewall-Änderung, die den Management-Zugang über `vmbr-lab-mgmt` sperrt, mit Commit Confirmed (1 min) | Warnung vor dem Commit ([REQ-FW-010](../REQUIREMENTS.md)); nach Ablauf lokaler Rollback ohne Controller; Zugang wiederhergestellt | M-2.3 (funktional), M-3.5 (Labor) |
| LAB-S5 | Reboot-Test | Harter Reset von r1 mit und ohne erreichbaren Controller sowie während `pending-confirm` | r1 startet mit letzter confirmed-Revision, BGP-Sessions kommen wieder, keine Abhängigkeit vom Controller ([REQ-ARCH-007](../REQUIREMENTS.md)) | M-3.5 |
| LAB-S6 | Controller-Ausfall | `lab-ctrl` ausschalten, Dauerverkehr customer ↔ upstream | kein Verkehrsverlust, Agents in Backoff, saubere Wiederverbindung ([REQ-ARCH-006](../REQUIREMENTS.md)) | M-3.5 |
| LAB-S7 | Update N-1 → N | Rollierendes Update r2 → r1 bei aktivem Verkehr | kein Routing-Neustart durch Controller-Update ([REQ-UPD-008](../REQUIREMENTS.md)); HA-Partner zeitversetzt | M-6.4 |

## 10. Offene Punkte

Zu klären mit [OQ-019](../memory/OPEN_QUESTIONS.md#oq-019): verfügbare Hardware und Ressourcen, Proxmox-Version,
Zugangsweg (Jump-Host/VPN), Paketquelle im Labor, Bridge-Benennung bzw. SDN, ARM64-Abdeckung, ob CI (E2) Runner im selben
Proxmox-Cluster betreiben darf (Trennung vom Labor-Pool) sowie Verantwortlichkeit für Betrieb und Snapshots.
