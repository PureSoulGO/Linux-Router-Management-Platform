# ADR-0006: Netlink für die Netzwerkverwaltung

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `rp-helper` (schreibend), `rp-agent` (lesend, Beobachter, Drift), Feature-Module, PAL |
| Verwandte ADRs | [ADR-0002](ADR-0002-go-backend-and-agent.md), [ADR-0003](ADR-0003-linux-kernel-data-plane.md), [ADR-0007](ADR-0007-platform-abstraction.md), [ADR-0011](ADR-0011-declarative-configuration-model.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0022](ADR-0022-agent-based-configuration-persistence.md) |
| Anforderungen | REQ-L2-001 bis REQ-L2-007, REQ-TUN-001 bis REQ-TUN-004, REQ-RT-002 bis REQ-RT-005, REQ-QOS-001, REQ-QOS-002, REQ-CFG-016, REQ-CFG-020, REQ-SEC-019, REQ-OS-008 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Interfaces, Adressen, VLANs, Bonds, Bridges, VRFs, Tunnel, Routen, Policy-Regeln, Nachbareinträge und tc-Objekte
werden im Kernel konfiguriert ([ADR-0003](ADR-0003-linux-kernel-data-plane.md)). Die Distributionen bringen eigene
Netzwerkmanager mit (ifupdown, netplan mit systemd-networkd oder NetworkManager). Benutzereingaben dürfen nie als
Shell-Befehle ausgeführt werden (REQ-SEC-019). Externe Änderungen müssen erkannt werden (REQ-CFG-016), und der
Router muss nach einem Neustart ohne Controller seine Konfiguration wiederherstellen (REQ-ARCH-007).

## Problemstellung

Über welche Schnittstelle programmiert und beobachtet die Plattform den Netzwerkzustand des Kernels, und wo liegt die
Persistenz dieser Konfiguration?

## Betrachtete Alternativen

| Alternative | Strukturierte Fehler | Injection-Risiko | Beobachtung/Events | Distributionsunabhängigkeit | Bewertung |
|---|---|---|---|---|---|
| **Netlink direkt aus Go (Vorschlag)** | ++ (errno + Extended ACK) | ++ (keine Shell, binäre Attribute) | ++ (Multicast-Gruppen) | ++ | **empfohlen** |
| `ip`/`tc`/`bridge` per Shell-Aufruf (iproute2) | − (Text parsen, Sprache/Version abhängig) | − (Quoting, Argumentkonstruktion) | o (`ip monitor` parsen) | + | verworfen (nur eng begrenzte Ausnahmen) |
| systemd-networkd-Dateien erzeugen | o (Fehler asynchron im networkd-Log) | + | o (über networkd/D-Bus) | − (nicht überall aktiv; netplan/ifupdown-Systeme) | verworfen |
| NetworkManager über D-Bus | o | + | + | − (Server-Installationen oft ohne NM; Router-Features begrenzt) | verworfen |

## Vorgeschlagene Entscheidung

Vorschlag:

1. **Netlink** ist die Schnittstelle für alle Kernel-Netzwerkobjekte:

| Objekt | Netlink-Familie | Bibliothek (Vorschlag) |
|---|---|---|
| Links (physisch, VLAN, QinQ, Bond, Bridge, VRF, Dummy, GRE/GREtap, IPIP, VXLAN, IFB, WireGuard-Link) | rtnetlink `RTM_*LINK` | `vishvananda/netlink` |
| Adressen IPv4/IPv6 | rtnetlink `RTM_*ADDR` | `vishvananda/netlink` |
| Routen, Routing-Tabellen, ECMP, Blackhole | rtnetlink `RTM_*ROUTE` | `vishvananda/netlink` |
| Policy-Regeln (ip rules) | rtnetlink `RTM_*RULE` | `vishvananda/netlink` |
| Nachbarn (ARP/ND, statische Einträge) | rtnetlink `RTM_*NEIGH` | `vishvananda/netlink` |
| tc (qdisc, class, filter: HTB, CAKE, FQ-CoDel, IFB-Redirect) | rtnetlink `RTM_*QDISC/TCLASS/TFILTER` | `vishvananda/netlink`, bei Lücken `mdlayher/netlink` |
| WireGuard (Schlüssel, Peers, Endpoints) | Generic Netlink `wireguard` | `wgctrl` |

2. **Schreiben nur im Helper** ([ADR-0013](ADR-0013-privilege-separation.md)); der Agent öffnet Netlink-Sockets nur
   lesend (Dumps und Multicast-Abonnements benötigen kein `CAP_NET_ADMIN`).
3. **Persistenz liegt beim Agent**, nicht in Distributionsdateien: Das Soll ist die `confirmed`-Revision in SQLite
   ([ADR-0022](ADR-0022-agent-based-configuration-persistence.md)); beim Boot programmiert der Agent den Kernel daraus.
   Die Plattform erzeugt keine `/etc/network/interfaces`-, netplan- oder NM-Profile für `managed` Interfaces. Damit
   Distributionsmanager diese Interfaces nicht ebenfalls konfigurieren, ist eine Koordination nötig (z. B. networkd
   `Unmanaged=yes`, NM `unmanaged-devices`) – offen in [OQ-017](../memory/OPEN_QUESTIONS.md#oq-017).
4. **Interface Ownership:** Nur `managed` Interfaces werden verändert; `external` (z. B. das Management-Interface nach
   der Installation) nur beobachtet. Übernahme ausschließlich explizit mit Commit Confirmed.
5. **Eigentümerkennzeichnung von Routen:** Vom Agent gesetzte Routen tragen einen eigenen `rtm_protocol`-Wert
   (Vorschlag, konkreter Wert in Phase 3), damit sie von Kernel-, DHCP- und FRR-Routen (zebra) unterscheidbar sind
   und nur eigene Routen entfernt werden.
6. **Drift durch Events:** Der Agent abonniert die rtnetlink-Multicast-Gruppen (Link, IPv4/IPv6-Adressen, Routen,
   Regeln, Nachbarn) und gleicht zusätzlich periodisch per Dump ab (Events können bei Pufferüberlauf verloren gehen,
   `ENOBUFS`). Abweichungen vom Soll werden als Drift gemeldet, nicht automatisch überschrieben
   ([CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md)).
7. **Ausnahmen:** Wo eine Kernel-Funktion nachweislich nicht per Netlink-Bibliothek erreichbar ist, darf der Helper ein
   iproute2-Programm mit absolutem Pfad und fester argv-Vorlage aufrufen (nie Shell). Jede Ausnahme wird im
   Operationskatalog dokumentiert ([PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md)). sysctl-Werte
   schreibt der Helper über `/proc/sys` aus einer Allowlist.

## Begründung

- Strukturierte Fehler (Extended ACK) erlauben präzise Fehlermeldungen mit Fehlercode statt geparster Textausgaben.
- Keine Argumentkonstruktion für Shell-Programme: Command Injection ist strukturell ausgeschlossen (REQ-SEC-012, REQ-SEC-019).
- Distributionsunabhängig: Netlink ist auf allen Zielsystemen gleich, die Netzwerkmanager sind es nicht
  ([ADR-0007](ADR-0007-platform-abstraction.md)).
- Ereignisgesteuerte Drift-Erkennung ohne Polling von Textausgaben.

## Vorteile

- Ein Schreibpfad, ein Beobachtungspfad, gleiche Objekte im Plan, im Verify und in der Drift-Erkennung.
- Kompensationen (Rückbau) sind präzise, weil eigene Objekte eindeutig identifizierbar sind.
- Testbar in Netzwerk-Namespaces ohne Distributionsdienste ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Distributionsmanager (netplan/networkd, NM, ifupdown, cloud-init) überschreiben `managed` Interfaces. | Erkennung im PAL (REQ-OS-006); Koordination nach [OQ-017](../memory/OPEN_QUESTIONS.md#oq-017); Drift-Meldung. |
| Bibliothekslücken bei neuen Kernel-Attributen oder tc-Qdiscs. | Direkte Attributkodierung mit `mdlayher/netlink`; dokumentierte Ausnahmen (Punkt 7). |
| Event-Verluste unter Last. | Periodischer Voll-Abgleich; Event-Puffergröße konfigurierbar. |
| Boot-Fenster: Interfaces ohne Konfiguration, bis der Agent startet. | Frühe Startordnung der Units; Details in [CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md). |

## Sicherheitsauswirkungen

- Schreibender Netlink-Zugriff (`CAP_NET_ADMIN`) existiert nur im Helper (TB3). Der Helper prüft jede Operation erneut
  gegen Ownership (nur `managed` Interfaces, nur eigene Routen) und Schutzregeln (Management-Interface).
- Netlink-Sockets sind lokal; keine Netzwerkangriffsfläche.

## Auswirkungen auf Betrieb und Wartung

- Betreiber sehen Zustände weiterhin mit `ip`, `bridge`, `tc`, `wg`; Änderungen damit sind Drift.
- Distributionsdateien bleiben für `external` Interfaces in Betreiberhand; Uninstall stellt gesicherte Dateien wieder her
  ([INSTALLER_DESIGN.md](../deployment/INSTALLER_DESIGN.md)).

## Revisionsbedingungen

- Eine zentrale Netlink-Bibliothek wird nicht mehr gepflegt.
- Die Koordination mit Distributionsmanagern ([OQ-017](../memory/OPEN_QUESTIONS.md#oq-017)) erweist sich als nicht
  beherrschbar und Persistenz über networkd-Dateien wird vorteilhafter.
- Eine Userspace-Data-Plane ([ADR-0003](ADR-0003-linux-kernel-data-plane.md)) ersetzt Kernel-Objekte.

## Offene Punkte

- [OQ-017](../memory/OPEN_QUESTIONS.md#oq-017) Koordination mit netplan, NetworkManager, ifupdown.

## Referenzen

- `rtnetlink(7)`, `netlink(7)`: https://man7.org/linux/man-pages/man7/rtnetlink.7.html
- Kernel Netlink-Dokumentation: https://docs.kernel.org/userspace-api/netlink/intro.html
- WireGuard Netlink-API: https://www.wireguard.com/xplatform/
- Interne Dokumente: [PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md), [NETWORK_FEATURES.md](../architecture/NETWORK_FEATURES.md)
