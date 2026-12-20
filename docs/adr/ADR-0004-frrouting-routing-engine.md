# ADR-0004: FRRouting als Routing Engine

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | FRRouting (bgpd, ospfd, ospf6d, bfdd, staticd, zebra), `rp-agent` (Renderer, Planer, Beobachter), `rp-helper`, PAL |
| Verwandte ADRs | [ADR-0003](ADR-0003-linux-kernel-data-plane.md), [ADR-0007](ADR-0007-platform-abstraction.md), [ADR-0011](ADR-0011-declarative-configuration-model.md), [ADR-0012](ADR-0012-commit-confirmed-and-rollback.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0024](ADR-0024-licensing-and-third-party-compliance.md) |
| Anforderungen | REQ-RT-001, REQ-RT-005 bis REQ-RT-012, REQ-RT-014, REQ-CFG-019, REQ-CFG-020, REQ-OS-005, REQ-MON-003 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Gefordert sind BGP (eBGP, iBGP, MP-BGP, Route Reflectors, umfangreiche Policies, Max-Prefix), RPKI Origin
Validation, OSPFv2/v3, BFD, Redistribution und Route-Leak-Schutz nach RFC 8212 (REQ-RT-006 bis REQ-RT-014).
Routing-Dienste dürfen nicht unnötig neu gestartet werden (REQ-CFG-019). Dynamisch erlernte Daten sind strikt vom
Konfigurationszustand getrennt (REQ-CFG-020). Die Data Plane ist der Kernel ([ADR-0003](ADR-0003-linux-kernel-data-plane.md)),
die Routing-Suite muss daher Routen über Netlink in die Kernel-FIB programmieren.

## Problemstellung

Welche Routing-Suite wird eingesetzt, wie wird ihre Konfiguration aus dem Modell angewendet, und welche
FRR-Versionen werden unterstützt?

## Betrachtete Alternativen

| Alternative | Protokollumfang | Kernel-FIB-Integration | Distributionsverfügbarkeit | Lizenz | Bewertung |
|---|---|---|---|---|---|
| **FRRouting (Vorschlag)** | ++ (BGP, OSPFv2/v3, BFD, RPKI, IS-IS, PIM, EVPN, …) | ++ (zebra) | ++ (Debian/Ubuntu-Pakete, offizielles Repo) | GPLv2+ | **empfohlen** |
| BIRD 2/3 | + (BGP, OSPF, BFD, RPKI; kein vollständiges EVPN/MPLS-Ökosystem wie FRR) | + | + | GPLv2+ | gute Alternative, v. a. für Route Server |
| GoBGP | o (nur BGP; OSPF/BFD fehlen) | − (FIB-Programmierung über zebra-Anbindung oder eigenen Code) | o (Go-Modul) | Apache-2.0 | verworfen als Hauptengine |
| OpenBGPD (Portable) | o (BGP; OSPF in separatem Projekt, Portable-Variante eingeschränkt) | o | − | ISC | verworfen |

## Vorgeschlagene Entscheidung

Vorschlag:

1. **FRRouting** ist die Routing Engine. Genutzte Daemons: `zebra` (immer), `bgpd`, `ospfd`, `ospf6d`, `bfdd`,
   `staticd`. RPKI über das bgpd-Modul **rpki** (rtrlib, Laden per `-M rpki`; unter Debian/Ubuntu Paket
   `frr-rpki-rtrlib`, Recherchestand 2026-12, nicht verifiziert). Aktivierte Daemons werden in `/etc/frr/daemons`
   aus dem Modell abgeleitet.
2. **Apply-Weg (Vorschlag, [OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)):** Der Agent rendert eine vollständige
   integrierte Konfiguration (`frr.conf`, `service integrated-vtysh-config`). Der Helper validiert sie mit
   `frr-reload.py --test` und wendet sie mit `frr-reload.py --reload` **inkrementell** an (kein Daemon-Neustart).
   Beide Aufrufe sind feste argv-Vorlagen in der Helper-Allowlist ([ADR-0013](ADR-0013-privilege-separation.md)).

| Apply-Weg | Bewertung |
|---|---|
| `frr-reload.py` (Vorschlag) | Berechnet Diff zwischen laufender und Ziel-Konfiguration, wendet nur Deltas an. Bewährt, aber textbasiert; Diff-Logik in Python mit bekannten Grenzfällen. |
| `vtysh -c`/`-f` mit eigenem Diff | Volle Kontrolle, aber eigene Diff-Logik für FRR-Syntax wäre umfangreich und fehleranfällig. |
| Northbound gRPC / `mgmtd` (YANG) | Strukturiert und transaktional; laut Recherche nicht für alle Daemons/Features vollständig, gRPC-Modul in Distributionspaketen evtl. nicht gebaut (Recherchestand 2026-12, nicht verifiziert). Evaluation in M-4.1. |

3. **Versionslage (Recherchestand 2026-12, nicht verifiziert):** Ubuntu 24.04 liefert laut Recherche FRR 8.4.4,
   Debian 12 vermutlich 8.4.x, die Version in Debian 13 ist unbekannt und zu verifizieren; Upstream ist 10.x.
   Optionen: (a) Distributionspaket, (b) offizielles FRR-Debian-Repository `deb.frrouting.org` mit gepinnter
   Major-Version. Mindestversion und Bezugsquelle entscheidet [OQ-005](../memory/OPEN_QUESTIONS.md#oq-005);
   die erkannte Version wird als Capability geführt ([ADR-0007](ADR-0007-platform-abstraction.md)),
   Features ohne Unterstützung werden bei der Validierung abgelehnt.
4. **Ownership von `frr.conf`:** Ist FRR bei der Installation bereits konfiguriert, gilt die bestehende
   Konfiguration als `external`. Die Plattform übernimmt `frr.conf` erst nach Sicherung und ausdrücklichem Import
   (REQ-OS-008, REQ-INS-005). Danach ist das Modell die maßgebliche Quelle; Änderungen per `vtysh` werden als
   Drift erkannt (Vergleich `show running-config` mit gerenderter Ziel-Konfiguration), nicht übernommen.
5. **Boot-Persistenz:** Die gerenderte `frr.conf` der letzten `confirmed`-Revision liegt auf der Platte, sodass FRR
   auch ohne laufenden Agent korrekt startet ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md), 6.3).
6. **Dynamische Daten** (BGP-RIB, Adj-RIB-In/Out, OSPF-LSDB, Nachbarzustände) werden nie Teil einer Revision oder
   eines Diffs. Abfragen erfolgen bei Bedarf über eine Allowlist von `show … json`-Befehlen, paginiert.
7. **Route-Leak-Schutz:** eBGP-Sessions ohne explizite Export-/Import-Policy werden in der Validierung abgelehnt;
   zusätzlich wird `bgp ebgp-requires-policy` im Rendering explizit gesetzt (REQ-RT-014, RFC 8212).
8. **Lizenz:** FRR (GPLv2+) wird ausschließlich als separater Prozess genutzt, nicht gelinkt. Die Prüfung erfolgt
   im separaten Lizenzprozess ([ADR-0024](ADR-0024-licensing-and-third-party-compliance.md)).

## Begründung

- FRR deckt als einzige betrachtete Suite alle Muss-Protokolle und die späteren Erweiterungen (EVPN, MPLS,
  FlowSpec, REQ-EXT-003) ab und integriert sich über zebra direkt mit Kernel-FIB und VRFs.
- `frr-reload.py` ermöglicht inkrementelle Anwendung ohne Session-Resets (REQ-CFG-019) bei vertretbarem Aufwand.
- Die Trennung der dynamischen Daten verhindert, dass große Tabellen (z. B. Full Table) Revisionen und Diffs aufblähen.

## Vorteile

- Breite Nutzung bei ISPs und Hostern, aktive Upstream-Entwicklung, offizielle Paketquellen.
- Bekannte CLI für Betreiber, nützlich in Notfällen und für Diagnostics.
- JSON-Ausgaben für Beobachtung und Monitoring (REQ-MON-003).

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Textbasierte Konfiguration: Renderer und `frr-reload.py` können divergieren (z. B. Defaults, die FRR nicht ausgibt). | Golden-File-Tests je FRR-Version; FRR-Integrationstests in Namespaces ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)); Verify-Schritt vergleicht nach dem Apply. |
| Versionsunterschiede 8.4 vs. 10.x (Syntax, Defaults). | Versions-Capability; Renderer pro unterstützter Major-Linie; Kompatibilitätsmatrix in [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md). |
| `frr-reload.py` wird je Distribution in einem Zusatzpaket geliefert (z. B. `frr-pythontools`, Recherchestand). | Paketabhängigkeit und Erkennung im PAL. |
| Ein FRR-Absturz betrifft dynamische Routen. | systemd-Restart durch FRR-Unit, Monitoring und Alarm; nicht Aufgabe des Agents, FRR zu „reparieren“. |

## Sicherheitsauswirkungen

- `rp-agent` erhält keinen Schreibzugriff auf `/etc/frr/` und ist nicht Mitglied der Gruppe `frrvty`; Schreiben und
  `frr-reload.py`/`vtysh` laufen ausschließlich über den Helper mit festen Vorlagen (TB3).
- BGP-Passwörter (TCP-MD5) und RPKI-Zugangsdaten sind Secrets: maskiert in Diffs und Logs, Datei-Rechte der
  gerenderten `frr.conf` restriktiv ([ADR-0018](ADR-0018-secrets-management.md)).
- Route-Leak-Schutz und Max-Prefix sind Pflichtvalidierungen; Tests siehe BGP Route Leak Prevention Tests.

## Auswirkungen auf Betrieb und Wartung

- FRR-Updates folgen der gewählten Bezugsquelle; Major-Updates erfordern Renderer-Tests und werden über die
  Kompatibilitätsmatrix freigegeben.
- Betreiber können `vtysh` lesend nutzen; schreibende Eingriffe erscheinen als Drift.

## Revisionsbedingungen

- Northbound/`mgmtd` deckt alle genutzten Daemons stabil ab (Wechsel des Apply-Wegs, neuer ADR).
- FRR-Upstream oder die Distributionen ändern Lizenz, Paketierung oder `frr-reload.py`-Verfügbarkeit grundlegend.
- Labortests zeigen wiederholt Session-Resets durch `frr-reload.py` bei Änderungen, die inkrementell sein sollten.

## Offene Punkte

- Apply-Weg und Mindestversion: [OQ-005](../memory/OPEN_QUESTIONS.md#oq-005).

## Referenzen

- FRRouting Dokumentation: https://docs.frrouting.org/ · Debian-Repository: https://deb.frrouting.org/
- RFC 4271 (BGP-4), RFC 4760 (MP-BGP), RFC 4456 (Route Reflection), RFC 8212 (Default eBGP Route Propagation Behavior),
  RFC 6811 (RPKI Origin Validation), RFC 8210 (RPKI-to-Router v1), RFC 2328 (OSPFv2), RFC 5340 (OSPFv3), RFC 5880 (BFD)
- Interne Dokumente: [NETWORK_FEATURES.md](../architecture/NETWORK_FEATURES.md), [CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md), [LICENSING.md](../development/LICENSING.md)
