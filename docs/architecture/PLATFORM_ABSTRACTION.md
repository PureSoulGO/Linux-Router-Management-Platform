# Platform Abstraction Layer (PAL)

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0007](../adr/ADR-0007-platform-abstraction.md) (Proposed).
> Verwandt: [ADR-0006](../adr/ADR-0006-netlink-network-management.md), [ADR-0013](../adr/ADR-0013-privilege-separation.md),
> [ADR-0005](../adr/ADR-0005-nftables-firewall-engine.md), [ADR-0004](../adr/ADR-0004-frrouting-routing-engine.md).
> Anforderungen: REQ-OS-001 … REQ-OS-008, REQ-INS-002, REQ-INS-003, REQ-INS-006, REQ-INS-012, REQ-CFG-007, REQ-MR-004
> ([REQUIREMENTS.md](../REQUIREMENTS.md)). Unterstützte Distributionen: [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md).
>
> Alle Versions- und Pfadangaben in diesem Dokument sind **Recherchestand 2026-12, nicht verifiziert** (C-006).
> Nichts davon wurde auf Zielsystemen getestet.

## 1. Zweck und Abgrenzung

Die PAL kapselt alles, was sich zwischen Distributionen, Kernel-Builds und Host-Konfigurationen unterscheidet.
Feature-Module ([NETWORK_FEATURES.md](NETWORK_FEATURES.md)) und die Configuration Engine
([CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md)) sprechen **nie** direkt mit `dpkg`, `/etc/os-release` oder
dem Netzwerkmanager der Distribution, sondern nur mit der PAL.

| Die PAL macht | Die PAL macht nicht |
|---|---|
| Host-Eigenschaften erkennen (Detect) | Netzwerkkonfiguration anwenden (das tun Feature-Module über `rp-helper`) |
| Daraus Capabilities ableiten | Geschäftslogik oder Validierung des Konfigurationsmodells |
| Distributionsspezifisches über Adapter abbilden (Paketnamen, Pfade, Dienstnamen, Koexistenz mit Netzwerkmanagern) | Pakete eigenmächtig installieren (nur Installer/Updater, nach Bestätigung) |
| Konflikte melden (fremde Firewalls, Netzwerkmanager, cloud-init) | Fremde Konfiguration stillschweigend ändern (REQ-OS-008, P5) |

Code-Ort: `internal/pal/{detect,capabilities,adapters}` ([REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.md)).

## 2. Aufbau

```
                     ┌──────────────────────────────────────────┐
  rp-agent ────────▶ │ pal.Platform                             │
  rp-installer       │  ├─ detect/       Probes (read-only)     │──▶ /etc/os-release, /proc, /sys,
  (Controller nur    │  ├─ capabilities/ Ableitung + Schema     │    /lib/modules, D-Bus (systemd,
   über gemeldete    │  └─ adapters/     debian, ubuntu,        │    NetworkManager, firewalld)
   Capabilities)     │                   (später rhel, fedora)  │
                     └───────────────┬──────────────────────────┘
                                     │ privilegierte Lesezugriffe nur als typisierte Helper-Operation
                                     ▼
                                 rp-helper (z. B. ReadFRRDaemons, ListNftTables, ReadAppArmorProfiles)
```

1. **Detect** besteht aus kleinen, unabhängigen Probes. Jede Probe ist rein lesend, hat einen Timeout
   (Vorschlag: 2 s je Probe), liefert ein strukturiertes `Fact` mit Quelle und Fehler und darf nie die Ausführung
   der anderen Probes blockieren.
2. **Capabilities** leitet aus den Facts Capabilities ab (Abschnitt 4). Die Ableitungsregeln sind deklarativ und
   unit-testbar mit aufgezeichneten Facts (Fixtures pro Distribution).
3. **Adapters** bilden distributionsspezifisches Wissen ab: Paketnamen, Dienstnamen, Pfade,
   Netzwerkmanager-Koexistenz. Die Auswahl erfolgt über `ID` und `ID_LIKE` aus `os-release`.

**Grundregeln der Erkennung**

- Erkennung lädt **keine** Kernel-Module, startet keine Dienste und schreibt keine Dateien. Ein Modul, das
  vorhanden, aber nicht geladen ist, gilt als `available` (ladbar). Geladen wird es erst beim Anwenden einer
  Konfiguration durch `rp-helper` (Ressourcen-Ordnung Schritt 1, siehe [CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md)).
- Lesezugriffe, die root erfordern (z. B. `/etc/frr/daemons` mit restriktiven Rechten, AppArmor-Profilliste,
  vollständiges nftables-Ruleset), laufen als **typisierte Leseoperation** des Helpers, nie über eine Shell
  ([ADR-0013](../adr/ADR-0013-privilege-separation.md), [PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md)).
- Externe Programme (z. B. `vtysh`, `nft`, `dpkg-query`) nur aus der Allowlist des Helpers mit absolutem Pfad und
  fester argv-Vorlage. Wo eine Datei- oder D-Bus-Quelle existiert, wird sie bevorzugt.
- Erkennung läuft beim Installer-Preflight, beim Agent-Start, periodisch (Vorschlag: 15 min) und nach
  Paket-Updates. Änderungen der Capability-Menge werden als Ereignis an den Controller gemeldet.

## 3. Erkennungsumfang

### 3.1 Betriebssystem, Architektur, Kernel

| Merkmal | Quelle (bevorzugt → Fallback) | Verwendung |
|---|---|---|
| Distribution | `/etc/os-release` → `/usr/lib/os-release`: `ID`, `VERSION_ID`, `VERSION_CODENAME`, `ID_LIKE` | Adapterauswahl; Unterstützungsstatus gegen [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md) |
| Architektur | `uname(2)` `machine` (`x86_64`, `aarch64`) bzw. `runtime.GOARCH` | Paketauswahl, Unterstützungsmatrix (REQ-OS-003) |
| Kernel-Version | `uname(2)` `release`, geparst als `major.minor.patch` + Distributionssuffix | Feature-Mindestversionen |
| Kernel-Config | `/proc/config.gz` (falls `CONFIG_IKCONFIG_PROC`) → `/boot/config-<release>` | `y` = eingebaut, `m` = Modul, nicht gesetzt = fehlt |
| Module | `/lib/modules/<release>/modules.builtin`, `modules.dep` (bzw. `.bin`), `/sys/module/<name>` (geladen) | Status pro Modul |
| Virtualisierung | `systemd-detect-virt`-Äquivalent über `/sys/class/dmi/id`, `/proc/cpuinfo` (nur Information) | Hinweise (z. B. virtio-Offloads, Labor) |

Bei Unterschieden zwischen Config und Moduldateien (z. B. fehlendes `linux-modules-extra` auf Ubuntu-Cloud-Kerneln)
gilt die Moduldatei-Sicht; die Capability wird `degraded` oder `unavailable` mit Begründung.

**Geprüfte Kernel-Funktionen (Startmenge):**

| Modul / Config-Symbol | Capability | Zweck |
|---|---|---|
| `vrf` / `CONFIG_NET_VRF` | `kernel.vrf` | VRF (REQ-RT-004) |
| `bonding` / `CONFIG_BONDING` | `kernel.bonding` | Bonds, LACP (REQ-L2-004) |
| `8021q` / `CONFIG_VLAN_8021Q` | `kernel.vlan` | VLAN, QinQ (REQ-L2-003) |
| `bridge` / `CONFIG_BRIDGE`, `CONFIG_BRIDGE_VLAN_FILTERING` | `kernel.bridge`, `kernel.bridge.vlan_filtering` | Bridges (REQ-L2-005) |
| `wireguard` / `CONFIG_WIREGUARD` | `kernel.wireguard` | WireGuard (REQ-TUN-001) |
| `gre`, `ip_gre`, `ip6_gre` / `CONFIG_NET_IPGRE`, `CONFIG_IPV6_GRE` | `kernel.tunnel.gre`, `kernel.tunnel.gretap` | GRE, GREtap (REQ-TUN-002) |
| `ipip`, `ip6_tunnel` / `CONFIG_NET_IPIP`, `CONFIG_IPV6_TUNNEL` | `kernel.tunnel.ipip` | IPIP (REQ-TUN-002) |
| `vxlan` / `CONFIG_VXLAN` | `kernel.vxlan` | VXLAN (REQ-TUN-003) |
| `ifb` / `CONFIG_IFB` | `kernel.ifb` | Ingress-Shaping (REQ-QOS-002) |
| `sch_cake`, `sch_fq_codel`, `sch_htb` | `kernel.qdisc.cake`, `kernel.qdisc.fq_codel`, `kernel.qdisc.htb` | QoS (REQ-QOS-001) |
| `nf_tables` (+ `nft_ct`, `nft_nat`, `nft_limit`, `nft_counter`, …) | `kernel.nftables` | Firewall (REQ-FW-*) |
| `nf_conntrack`, `nf_conntrack_netlink` | `kernel.conntrack`, `kernel.conntrack.netlink` | Stateful Firewall, conntrackd (REQ-FW-005, REQ-HA-004) |
| `nf_nat` | `kernel.nat` | NAT (REQ-NAT-*) |
| `nf_flow_table` (später) | `kernel.flowtable` | Flowtables (REQ-EXT-006) |
| `CONFIG_IP_MULTIPLE_TABLES`, `CONFIG_IPV6_MULTIPLE_TABLES` | `kernel.policy_routing` | PBR (REQ-RT-003) |
| `CONFIG_MPLS_ROUTING` (später) | `kernel.mpls` | MPLS (REQ-EXT-003) |

Die Liste ist Teil des Codes, nicht der Konfiguration. Neue Feature-Module ergänzen ihre Einträge (Abschnitt 8).

### 3.2 systemd

- Version: D-Bus-Property `org.freedesktop.systemd1.Manager.Version` (lesend) → Fallback `systemctl --version`.
- Relevante Merkmale: Unterstützung von `systemd-creds` und TPM2 (Secrets, [SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md)),
  verfügbare Hardening-Direktiven in Unit-Dateien (ältere systemd-Versionen ignorieren unbekannte Direktiven
  mit Warnung; der Installer prüft per `systemd-analyze verify`/`security`, ob die Härtung tatsächlich wirkt).
- Zustand relevanter Units: `frr`, `keepalived`, `conntrackd`, `systemd-networkd`, `NetworkManager`,
  `networking` (ifupdown), `nftables`, `ufw`, `firewalld`, `docker`, `fail2ban`, `cloud-init*`.

### 3.3 Paketmanager und Paketnamen

| Familie | Erkennung | Abfrage (read-only) |
|---|---|---|
| Debian/Ubuntu | `ID`/`ID_LIKE` enthält `debian`; `/usr/bin/dpkg-query` vorhanden | `dpkg-query -W -f '${Package}\t${Version}\t${db:Status-Abbrev}\n' <pkg…>` (feste argv) |
| RHEL-Familie (später) | `ID_LIKE` enthält `rhel`/`fedora`; `rpm` vorhanden | `rpm -q --qf …` (später) |

**Paketnamen-Mapping** (logischer Name → Distributionspaket; Recherchestand 2026-12, nicht verifiziert):

| Logischer Name | Debian 12/13, Ubuntu 24.04 | RHEL-Familie | Anmerkung |
|---|---|---|---|
| `iproute2` | `iproute2` | später (`iproute`) | Diagnose; Anwendung über Netlink (ADR-0006) |
| `nftables` | `nftables` | später | `nft` für Import/Diagnose, ggf. Anwendung (OQ-008) |
| `frr` | `frr` | später | Distributions- oder FRR-Upstream-Repository ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)) |
| `frr-reload` | `frr-pythontools` (liefert `frr-reload.py`, zu verifizieren) | später | benötigt `python3` |
| `keepalived` | `keepalived` | später | VRRP (ADR-0015) |
| `conntrackd` | `conntrackd` | später (`conntrack-tools`) | Sync |
| `conntrack` | `conntrack` | später (`conntrack-tools`) | Diagnose, Conntrack-Ansicht |
| `wireguard-tools` | `wireguard-tools` | später | nur für Diagnose; Konfiguration über Netlink (wgctrl) |
| `ethtool` | `ethtool` | später | Offloads, Ringgrößen (später REQ-EXT-006) |
| `kmod` | `kmod` | später | Modulladen durch Helper |
| `kernel-extra-modules` | Debian: in `linux-image-*` enthalten; Ubuntu: ggf. `linux-modules-extra-<release>` | später | Ubuntu-Cloud-Kernel können Module auslagern (zu verifizieren) |

Der Adapter liefert die Mapping-Tabelle; Feature-Module fordern nur logische Namen an.

### 3.4 FRRouting

| Merkmal | Quelle |
|---|---|
| Installiert, Version | Paketabfrage (3.3); zusätzlich `vtysh -c 'show version'` über Helper (feste argv), weil Upstream-Pakete Versionen abweichend benennen |
| Aktivierte Daemons | `/etc/frr/daemons` (`bgpd=yes`, `ospfd=yes`, `ospf6d=yes`, `bfdd=yes`, …) über Helper-Leseoperation |
| RPKI-Modul | `bgpd_options` enthält `-M rpki`; Modul `bgpd_rpki.so` im FRR-Modulverzeichnis vorhanden |
| Konfigurationsmodus | integrierte Konfiguration (`/etc/frr/frr.conf`, `vtysh.conf`: `service integrated-vtysh-config`) |
| Bestehende Konfiguration | Hash der vorhandenen `frr.conf`; nicht leer ⇒ Übernahme nur nach Backup/Import (ADR-0004) |

Capabilities: `frr.present`, `frr.bgpd`, `frr.ospfd`, `frr.ospf6d`, `frr.bfdd`, `frr.rpki`, `frr.reload`
(mit `detected_version`). Mindestversion: [OQ-005](../memory/OPEN_QUESTIONS.md#oq-005).

### 3.5 Mandatory Access Control

| MAC | Erkennung | Konsequenz |
|---|---|---|
| AppArmor | `/sys/module/apparmor/parameters/enabled` = `Y`; geladene Profile über Helper (`/sys/kernel/security/apparmor/profiles`) | Plattformprofile für `rp-agent`/`rp-helper` (`packaging/apparmor/`); vorhandene Profile für `frr`, `keepalived` erkennen, damit gerenderte Pfade erlaubt sind |
| SELinux | `/sys/fs/selinux/enforce` (0/1), Policy-Name aus `/etc/selinux/config` | Auf Debian/Ubuntu i. d. R. nicht aktiv; für RHEL-Familie später eigenes Policy-Modul (`packaging/selinux/`) |

Ein aktives MAC-System wird nie deaktiviert. Fehlende Profile sind ein Installer-Befund, kein Workaround-Anlass
(REQ-SEC-023).

### 3.6 Netzwerkmanager

| Manager | Erkennung | Konfigurationsorte |
|---|---|---|
| systemd-networkd | Unit `systemd-networkd.service` aktiv; D-Bus `org.freedesktop.network1` | `/etc/systemd/network/`, `/run/systemd/network/`, `/usr/lib/systemd/network/` |
| NetworkManager | Unit aktiv; D-Bus `org.freedesktop.NetworkManager`; Gerätestatus `managed` | `/etc/NetworkManager/`, Keyfiles in `system-connections/` |
| netplan | `/etc/netplan/*.yaml`, `/lib/netplan/`, `/run/netplan/`; Renderer (`networkd`/`NetworkManager`) aus YAML | generiert nach `/run/systemd/network/10-netplan-*` bzw. NM-Profile |
| ifupdown | Paket `ifupdown`; `/etc/network/interfaces` (+ `interfaces.d/`); Unit `networking.service` | dto. |
| ifupdown2 | Paket `ifupdown2` (Unterscheidung über Paketabfrage, `ifquery --version`) | dto.; zustandsbehaftet (`ifreload`) |

Pro Interface ermittelt die PAL, **welcher** Manager es verwaltet (`managed_by`), z. B. über networkd-D-Bus
(`AdministrativeState`), NM-Gerätestatus, Stanza in `/etc/network/interfaces` oder netplan-Eintrag.
Mehrere aktive Manager sind ein Befund (Warnung), kein Abbruch.

### 3.7 cloud-init

Erkennung: Paket `cloud-init`, Units `cloud-init*.service`, `/run/cloud-init/`, Datasource (`/run/cloud-init/ds-identify.log`).

**Kritisch:** cloud-init rendert die Netzwerkkonfiguration beim Boot erneut (z. B. `/etc/netplan/50-cloud-init.yaml`
auf Ubuntu, `/etc/network/interfaces.d/50-cloud-init` auf ifupdown-basierten Images) und überschreibt damit
Änderungen. Bevor die Plattform ein Interface auf `managed` umstellt, muss das Netzwerk-Rendering von cloud-init
deaktiviert sein:

```yaml
# /etc/cloud/cloud.cfg.d/99-router-platform-disable-network-config.cfg (vom Installer, nach Backup und Bestätigung)
network: {config: disabled}
```

Die zuletzt von cloud-init gerenderte Konfiguration bleibt erhalten und wird zur `external`-Ausgangslage. Ist
cloud-init aktiv und das Rendering nicht deaktiviert, ist `host.netconfig.cloud_init_safe` = `unavailable`
und jede Übernahme eines Interfaces wird abgelehnt (`config.validation.capability_unavailable`).

### 3.8 Vorhandene Firewalls

| Quelle | Erkennung | Risiko für Routing |
|---|---|---|
| nftables (fremde Tabellen) | Netlink-Dump bzw. `nft -j list ruleset` über Helper; alle Tabellen ohne Präfix `rp_` | Basis-Ketten am Hook `forward`/`input` mit `policy drop` verwerfen Pakete **unabhängig** davon, was `rp_*`-Tabellen akzeptieren (ein `accept` beendet nur die eigene Kette) |
| iptables-nft | Tabellen `ip filter`, `ip nat`, `ip6 filter` mit xtables-Kompatibilitätsausdrücken im nftables-Ruleset | wie oben |
| iptables-legacy | `iptables-legacy-save`/`ip6tables-legacy-save` (Allowlist) liefert Regeln; `/proc/net/ip_tables_names` | Legacy- und nftables-Hooks wirken parallel; schwer nachvollziehbar |
| ufw | Paket + `/etc/ufw/ufw.conf` `ENABLED=yes`; Unit aktiv | setzt Default-Forward-Policy (i. d. R. DROP) |
| firewalld | D-Bus `org.fedoraproject.FirewallD1`; Unit aktiv | eigene `inet firewalld`-Tabelle; kann bei Reload Regeln neu laden |
| Docker | Unit `docker` aktiv; Ketten `DOCKER`, `DOCKER-USER`, `DOCKER-FORWARD` | Docker setzt die iptables-`FORWARD`-Policy auf DROP und `ip_forward=1` – auf Routern kritisch |
| fail2ban | Unit aktiv; nftables-Tabelle `f2b-*` oder iptables-Ketten `f2b-*` | i. d. R. nur `input`; unkritisch, aber zu dokumentieren |

Befunde werden als `host.firewall.*`-Facts gemeldet. Der Installer zeigt sie an (REQ-INS-003, REQ-INS-006);
die Plattform ändert fremde Tabellen **nie** (C-009, [ADR-0005](../adr/ADR-0005-nftables-firewall-engine.md)).
Ein fremder `forward`-Hook mit Drop-Policy führt zur Capability `firewall.forward_path` = `degraded` mit Hinweis,
dass Weiterleitung blockiert sein kann.

## 4. Capability-Modell

### 4.1 Schema

```json
{
  "id": "kernel.wireguard",
  "status": "available",
  "reason": null,
  "detected_version": "6.12.0",
  "source": "modules.dep",
  "detected_at": "2026-12-20T10:00:00Z",
  "details": {"loaded": false}
}
```

| Feld | Typ | Bedeutung |
|---|---|---|
| `id` | string, punktgetrennt, Kleinbuchstaben | Stabiler Bezeichner; Namensräume `kernel.*`, `frr.*`, `pkg.*`, `host.*`, `firewall.*`, `ha.*`, `feature.*` |
| `status` | `available` \| `unavailable` \| `degraded` | `degraded` = nutzbar mit Einschränkung (Grund im Feld `reason`) |
| `reason` | string \| null, maschinenlesbarer Code + optionaler Text | z. B. `module_missing`, `version_below_minimum`, `foreign_forward_drop_policy`, `cloud_init_network_enabled` |
| `detected_version` | string \| null | Version der Komponente (Kernel, FRR, keepalived …) |
| `source` | string | Herkunft des Facts (Diagnose) |
| `detected_at` | RFC 3339 | Zeitpunkt der letzten Erkennung |
| `details` | Objekt | capabilityspezifisch, schemagebunden |

`status` ist dreiwertig; „unbekannt" ist kein Status: eine fehlgeschlagene Probe ergibt `unavailable` mit
`reason: probe_failed`, damit Validierung konservativ entscheidet.

### 4.2 Beispiele

| `id` | `status` | `reason` | `detected_version` | Bedeutung |
|---|---|---|---|---|
| `kernel.vrf` | `available` | – | `6.1.0` | VRF nutzbar |
| `kernel.qdisc.cake` | `unavailable` | `module_missing` | `6.8.0` | `sch_cake` fehlt (z. B. ausgelagerte Module) |
| `frr.bgpd` | `available` | – | `8.4.4` | bgpd aktiviert |
| `frr.rpki` | `unavailable` | `module_not_installed` | `8.4.4` | RPKI-Modul nicht geladen/vorhanden |
| `frr.reload` | `degraded` | `python3_missing` | – | inkrementelles Anwenden nicht möglich |
| `host.netconfig.cloud_init_safe` | `unavailable` | `cloud_init_network_enabled` | – | Interfaces nicht übernehmbar |
| `firewall.forward_path` | `degraded` | `foreign_forward_drop_policy` | – | fremde Kette (z. B. Docker) kann Forwarding blockieren |
| `ha.keepalived` | `available` | – | `2.2.8` | VRRP möglich |
| `ha.conntrackd` | `unavailable` | `package_missing` | – | Conntrack-Sync nicht möglich |

### 4.3 Wirkung

| Ebene | Wirkung |
|---|---|
| **Feature-Module** | Jedes Modul deklariert benötigte Capabilities pro Konfigurationsobjekt (`Capabilities()` in [NETWORK_FEATURES.md](NETWORK_FEATURES.md)). |
| **Validierung** (REQ-CFG-007) | Capability-Validierung ist eine eigene Stufe nach Syntax-, Semantik- und Referenzprüfung. `unavailable` ⇒ Fehler `config.validation.capability_unavailable` mit Pfad, Capability-ID und `reason`. `degraded` ⇒ Warnung, die im Diff und beim Commit sichtbar ist. Der Controller validiert gegen die zuletzt gemeldeten Capabilities; der Agent validiert **erneut** gegen die aktuellen (maßgeblich). |
| **API** | `GET /api/v1/routers/{id}/capabilities` (paginiert, Filter `filter[status]=`); Capabilities sind Teil der Router-Ressource-Zusammenfassung. Details: [API_DESIGN.md](../api/API_DESIGN.md). |
| **UI** (REQ-OS-007) | Nicht verfügbare Funktionen werden nicht versteckt, sondern deaktiviert mit Begründung („Auf diesem Router nicht verfügbar: Kernelmodul `sch_cake` fehlt“). `degraded` als Warnhinweis. Siehe [UX_SPECIFICATION.md](../frontend/UX_SPECIFICATION.md). |
| **Vorlagen / Multi-Router** | Vorlagen werden pro Zielrouter gegen dessen Capabilities geprüft ([MULTI_ROUTER.md](MULTI_ROUTER.md)). |
| **Capability-Verlust** | Fällt eine Capability nach einem Update weg, während die bestätigte Revision sie nutzt, meldet der Agent einen Befund (`capability.regression`) und Drift; er ändert nichts eigenmächtig. |

## 5. Interface Ownership

### 5.1 Modell

| Zustand | Bedeutung | Wer ändert |
|---|---|---|
| `external` | Interface wird von einem anderen Werkzeug verwaltet (Netzwerkmanager, cloud-init, manuell). Die Plattform beobachtet und kann es referenzieren (z. B. als Firewall-Zone oder Next-Hop), konfiguriert aber keine L2/L3-Eigenschaften. | Netzwerkmanager / Admin |
| `managed` | Die Plattform ist alleiniger Eigentümer von Link-Zustand, MTU, Adressen, Kind-Interfaces. Der bisherige Manager ist für dieses Interface deaktiviert. | nur die Plattform |

Regeln:

1. Nach der Installation sind **alle** vorhandenen Interfaces `external`; das Management-Interface (das Interface
   der aktuellen SSH-Sitzung bzw. der Default-Route zum Controller) ist besonders markiert (REQ-INS-012).
2. Von der Plattform **erzeugte** Interfaces (VLAN, Bond, Bridge, Tunnel, Dummy, VRF) sind immer `managed`.
3. Übergang `external → managed` nur explizit, als eigene Konfigurationsänderung mit Backup der betroffenen
   Fremdkonfiguration und **erzwungenem Commit Confirmed** ([ADR-0012](../adr/ADR-0012-commit-confirmed-and-rollback.md)).
   Die Übernahme importiert den Ist-Zustand als Ausgangskonfiguration, damit der erste Commit keine Änderung am
   Datenpfad bewirkt.
4. Übergang `managed → external` gibt das Interface zurück: Die Koexistenzmaßnahme (5.2) wird entfernt, die
   gesicherte Fremdkonfiguration auf Wunsch wiederhergestellt.
5. Ein Interface, das gleichzeitig von einem anderen Manager verwaltet wird, darf nicht `managed` sein
   (Validierungsfehler `config.validation.interface_owner_conflict`).

### 5.2 Koexistenzstrategien pro Netzwerkmanager

Die konkrete Strategie ist offen ([OQ-017](../memory/OPEN_QUESTIONS.md#oq-017)). Diese Tabelle fasst die
Optionen zusammen; alle sind Vorschläge und **im Labor zu verifizieren**.

| Manager | Option A (bevorzugter Vorschlag) | Option B | Besonderheiten / Risiken |
|---|---|---|---|
| systemd-networkd | Drop-in `/etc/systemd/network/05-rp-<ifname>.network` mit `[Match] Name=<ifname>` und `[Link] Unmanaged=yes` (lexikalisch vor anderen Dateien, erste passende Datei gewinnt) | Vorhandene `.network`-Datei sichern und entfernen | networkd entfernt standardmäßig „fremde" Routen und Regeln (`ManageForeignRoutes=`, `ManageForeignRoutingPolicyRules=` in `networkd.conf`). Ohne Anpassung kann ein `networkctl reload` oder Neustart plattformeigene Routen löschen. Vorschlag: Drop-in `networkd.conf.d/` mit `ManageForeignRoutes=no` und `ManageForeignRoutingPolicyRules=no` (nach Bestätigung). |
| netplan (Renderer networkd) | Interface aus der netplan-YAML entfernen (Backup, minimale Änderung, `netplan generate` validieren) **plus** networkd-Drop-in wie oben | Nur networkd-Drop-in mit Namen, der lexikalisch vor `10-netplan-*` liegt | netplan regeneriert `/run/systemd/network` bei jedem Boot; Option B ist fragil, wenn netplan Dateinamen ändert. Bei cloud-init-Images zuerst 3.7. |
| netplan (Renderer NetworkManager) | wie NetworkManager | – | – |
| NetworkManager | `/etc/NetworkManager/conf.d/90-router-platform.conf` mit `[keyfile] unmanaged-devices=interface-name:<ifname>` | udev-Regel `ENV{NM_UNMANAGED}="1"` | NM-Reload nötig (Helper-Operation über D-Bus, nicht Shell). |
| ifupdown | Stanza des Interface aus `/etc/network/interfaces` bzw. `interfaces.d/` entfernen (Backup) | `auto`/`allow-hotplug` entfernen, Stanza auskommentieren | ifupdown verändert nur konfigurierte Interfaces; `ifdown` beim Herunterfahren betrifft nur diese. |
| ifupdown2 | wie ifupdown | – | `ifreload -a` ist zustandsbehaftet und kann von ihm erzeugte Interfaces entfernen; Verhalten gegenüber fremden Interfaces ist zu verifizieren. |
| cloud-init | Netzwerk-Rendering deaktivieren (3.7) **vor** jeder Übernahme | – | sonst Überschreiben beim nächsten Boot |

Gemeinsam für alle Strategien: Änderungen an Fremdkonfiguration werden als **typisierte Helper-Operationen**
mit Backup unter `/var/backups/router-platform/` ausgeführt, im Audit protokolliert und sind Teil der
Kompensation der Transaktion.

## 6. Adapter-Schnittstelle (Skizze)

Die Skizze ist nicht bindend; die endgültige Form entsteht in M-1.2.

```go
package pal

// Facts ist das Ergebnis aller Probes (rein lesend erhoben).
type Facts struct {
    OS          OSRelease          // ID, VersionID, Codename, IDLike
    Arch        string             // "amd64", "arm64"
    Kernel      KernelInfo         // Release, Version, Config map[string]Tristate, Modules map[string]ModuleState
    Systemd     SystemdInfo        // Version, Units map[string]UnitState
    Packages    map[string]PackageState // logischer Name -> installiert/Version
    FRR         *FRRInfo           // nil, wenn nicht installiert
    MAC         MACInfo            // AppArmor, SELinux
    NetManagers []NetManagerInfo   // inkl. Zuordnung Interface -> Manager
    CloudInit   *CloudInitInfo
    Firewalls   []ForeignFirewall
    Errors      []ProbeError       // fehlgeschlagene Probes, nie stillschweigend verworfen
}

// Adapter kapselt distributionsspezifisches Wissen. Implementierungen: debian, ubuntu (später rhel, fedora).
type Adapter interface {
    Name() string
    Matches(os OSRelease) bool                 // Auswahl über ID / ID_LIKE
    SupportStatus(f Facts) SupportStatus       // supported_planned | supported_verified | unsupported (+ Grund)
    PackageName(logical string) (string, bool) // Paketnamen-Mapping
    ServiceName(logical string) (string, bool) // z. B. "frr" -> "frr.service"
    Paths() PathSet                            // FRR-Konfiguration, Modulverzeichnisse, netplan-Pfade …
    // Koexistenz: liefert typisierte Helper-Operationen (keine Shell), inkl. Kompensation.
    PlanInterfaceTakeover(ifname string, f Facts) ([]helper.Op, error)
    PlanInterfaceRelease(ifname string, f Facts) ([]helper.Op, error)
    PlanCloudInitNetworkDisable(f Facts) ([]helper.Op, error)
}

// Platform ist der Einstiegspunkt für Agent und Installer.
type Platform interface {
    Detect(ctx context.Context) (Facts, error)
    Capabilities(f Facts) []Capability
    Adapter() Adapter
}
```

## 7. Neue Distribution hinzufügen

1. **Recherche** (Dokument im PR): Kernel-Versionen und -Konfiguration, Paketnamen und -Versionen (FRR, nftables,
   keepalived, conntrackd), Netzwerkmanager-Standard, MAC-System, Support-Lebenszyklus. Als „Recherchestand,
   nicht verifiziert" kennzeichnen.
2. **Fixtures:** `os-release`, Kernel-Config, `modules.dep`-Auszug und Paketabfragen eines realen Systems als
   Testdaten unter `internal/pal/detect/testdata/<distro>/` (ohne Hostnamen, Adressen oder Secrets).
3. **Adapter** implementieren, Mapping-Tabelle ergänzen, Unit-Tests für `Matches`, Mapping und Capability-Ableitung.
4. **Paketierung** (z. B. RPM, REQ-EXT-008) und MAC-Profile (SELinux) – getrennte Arbeitspakete.
5. **Verifikation** nach dem Verfahren in [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md); erst danach
   Statuswechsel auf „verifiziert". Ohne Verifikation lehnt der Installer die Distribution ab (Override nur mit
   explizitem Flag und Warnung im Installationsprotokoll).
6. ADR-Revision prüfen, falls die Distribution ein grundlegend anderes Modell mitbringt (z. B. immutable OS).

## 8. Tests

| Testart | Inhalt |
|---|---|
| Unit | Parser (`os-release`, Kernel-Config, `modules.dep`, `/etc/frr/daemons`, netplan-YAML), Capability-Regeln mit Fixtures |
| Fuzzing | Parser für `os-release`, Kernel-Config, netplan-YAML, `nft -j`-Ausgabe |
| Integration (netns/VM) | Erkennung auf Debian 12/13, Ubuntu 24.04 (amd64, arm64) im Labor; Vergleich mit erwarteter Capability-Menge |
| Koexistenz | Übernahme/Rückgabe pro Netzwerkmanager inkl. Neustart (Reboot-Persistenz, cloud-init-Rendering) |
| Fremd-Firewall | Docker, ufw, firewalld, fail2ban parallel installiert: Befund korrekt, keine fremde Tabelle verändert |

Details: [TEST_STRATEGY.md](../development/TEST_STRATEGY.md), [LAB_ENVIRONMENT.md](../development/LAB_ENVIRONMENT.md).
