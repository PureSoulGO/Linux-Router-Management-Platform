# Privilege Separation

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0013](../adr/ADR-0013-privilege-separation.md), [ADR-0006](../adr/ADR-0006-netlink-network-management.md)
> und [ADR-0016](../adr/ADR-0016-native-router-services.md) (alle Proposed).
> **Maßgebliche Quellen:** [DECISIONS.md](../memory/DECISIONS.md), [SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md) (TB3, TB4),
> [THREAT_MODEL.md](THREAT_MODEL.md) (TM-004 … TM-006, TM-094, TM-100, TM-101).
> **Anforderungen:** REQ-SEC-001, REQ-SEC-018, REQ-SEC-019, REQ-SEC-020, REQ-INS-007. **Umsetzung:** Gerüst M-1.3, Operationen je Feature-Meilenstein.

Kernidee: Nur **ein** kleiner Prozess (`rp-helper`) besitzt Netzwerk-Privilegien. Er bietet einen festen Katalog typisierter
Operationen an, validiert jede Eingabe selbst und kennt **keine** generische Befehlsausführung. Alles andere – Controller, Web-UI,
API, Agent – läuft unprivilegiert.

## 1. Prozessmodell

| Prozess | Benutzer / Gruppe | Privilegien | Rolle | Anmerkung |
|---|---|---|---|---|
| `rp-controller` | `rp-controller` / `rp-controller` | keine Capabilities | Controller, Web-UI, REST-API | **Niemals root** (REQ-SEC-018). Im Container non-root. Bindet 8443/9443 (> 1024, keine Capability nötig). |
| `rp-agent` | `rp-agent` / `rp-agent` | keine Capabilities | Configuration Engine, Journal, Drift, Kommunikation | Liest Netlink unprivilegiert (Links, Adressen, Routen). Privilegierte Lese-Zugriffe (nftables, WireGuard, conntrack) gehen über Helper-Leseoperationen. |
| `rp-helper` | `root` | eingeschränktes `CapabilityBoundingSet`, Kern: `CAP_NET_ADMIN`, `CAP_NET_RAW` (endgültige Liste in Phase 1, Abschnitt 6.3) | Ausführung typisierter Operationen | Kein Netzwerk-Listener, nur Unix-Socket. Importiert keine Controller-, API-, Auth- oder PostgreSQL-Pakete ([REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md)). |
| `rpctl` | aufrufender Benutzer | keine | CLI | Spricht mit `agent.sock` bzw. mit der REST-API ([CLI.md](../architecture/CLI.md)). |
| `rp-installer` | `root` | voll (nur während der Installation) | Installation, Systembenutzer, Units | Läuft nicht dauerhaft. |
| `rp-updater` | `root` | voll (nur während des Updates) | Paketaktualisierung über den Paketmanager | Wird gezielt gestartet (z. B. systemd-Unit mit `Type=oneshot`), läuft nicht dauerhaft. |
| FRR, keepalived, conntrackd | Distributionsstandard | Distributionsstandard | Routing, VRRP, State-Sync | Werden nicht von der Plattform gehärtet (A-01 im Threat Model), nur konfiguriert und über feste Units neu geladen. |

```
rpctl (rp-admin) ──agent.sock──▶ rp-agent (unprivilegiert) ──helper.sock──▶ rp-helper (root, CAP_NET_ADMIN/RAW)
rp-controller (Local Mode) ──agent-ctrl.sock──┘                                       │
                                                                                 ├─ Netlink (Links, Adressen, Routen, Regeln, WireGuard)
                                                                                 ├─ nftables (Netlink bzw. nft -j -f -, OQ-008)
                                                                                 ├─ feste Dateien: frr.conf-Fragmente, keepalived.conf, conntrackd.conf
                                                                                 └─ systemd D-Bus: Reload fester Units
```

## 2. Systembenutzer und Gruppen

| Name | Typ | Zweck |
|---|---|---|
| `rp-controller` | System-User + Gruppe, Shell `/usr/sbin/nologin`, kein Home außer Zustandsverzeichnis | Controller-Prozess |
| `rp-agent` | System-User + Gruppe, `nologin` | Agent-Prozess; die Gruppe `rp-agent` darf `helper.sock` öffnen |
| `rp-admin` | Gruppe | Lokale Administratoren: Zugriff auf `agent.sock` (Schreibrechte) |
| `rp-viewer` | Gruppe (Vorschlag) | Lokaler Lesezugriff über `rpctl` ohne Änderungsrechte |

Der Installer legt Benutzer und Gruppen idempotent an (REQ-INS-007, REQ-INS-011). Es werden keine Passwörter für diese
Konten gesetzt.

## 3. Sockets und Dateirechte

| Pfad | Besitzer | Modus | Zugelassene Peers (SO_PEERCRED) | Protokoll |
|---|---|---|---|---|
| `/run/router-platform/helper.sock` | `root:rp-agent` | `0660` | UID von `rp-agent` (exakt; root-Ausnahme nur für Diagnose durch `rpctl helper ping`, Vorschlag) | Protobuf, längenpräfixiert |
| `/run/router-platform/agent.sock` | `rp-agent:rp-admin` | `0660` | UID 0, Mitglieder von `rp-admin` (schreibend), `rp-viewer` (lesend) | gRPC über Unix-Socket |
| `/run/router-platform/agent-ctrl.sock` (nur Standalone) | `rp-agent:rp-controller` | `0660` | ausschließlich UID von `rp-controller` (Local Mode) | gRPC über Unix-Socket |
| `/run/router-platform/` | `root:rp-agent` | `0750` (+ `rp-admin` über ACL oder getrennte Unterverzeichnisse, in Phase 1 festzulegen) | – | – |
| `/var/lib/router-platform/agent/` | `rp-agent:rp-agent` | `0700` | – | SQLite, Journal, Revisionen |
| `/var/lib/router-platform/helper/` | `root:root` | `0700` | – | Rückfallsicherung Commit Confirmed ([OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)) |
| `/etc/router-platform/` | `root:rp-agent` | `0750`, Dateien `0640` | – | Bootstrap-Konfiguration, keine Secrets im Klartext |

Die Sockets werden über systemd-Socket-Units bzw. `RuntimeDirectory=` angelegt, damit Rechte reproduzierbar sind. Die
Peer-Prüfung erfolgt **zusätzlich** zu den Dateirechten bei jeder Verbindung; abgelehnte Verbindungen erzeugen einen
lokalen Audit-Eintrag (rate-limitiert).

## 4. Helper-Operationskatalog

Jede Operation ist eine Protobuf-Nachricht mit typisierten Feldern. Es gibt keine Felder vom Typ „Befehl", „Pfad",
„Argumentliste" oder „Skript". Neue Operationen erfordern ein Security-Review ([SECURITY_CHECKLIST.md](SECURITY_CHECKLIST.md)).

### 4.1 Schreibende Operationen

| Operation | Zweck | Mechanismus | Validierung im Helper (zusätzlich zum Agent) |
|---|---|---|---|
| `LinkCreate` | Interface anlegen (vlan, bond, bridge, dummy, vrf, wireguard, gre, gretap, ipip, vxlan, ifb) | Netlink | Name nach Regex (4.3); `kind` aus Enum; Parent existiert und ist `managed`; VLAN-ID 1–4094; Bond-Modus aus Enum; Tunnel-Endpunkte gültige IP-Literale |
| `LinkDelete` | Interface entfernen | Netlink | Nur Interfaces, die im Helper-Besitzregister als `managed` geführt sind; niemals das als Management markierte Interface ohne Commit-Confirmed-Kontext |
| `LinkSet` | Status, MTU, Master, Alias, MAC | Netlink | MTU 68–65535 (bzw. 1280 für IPv6-tragende Interfaces); Alias nach Freitextregeln (4.3); MAC unicast |
| `AddrReplace` | Adressen eines Interfaces auf Sollmenge setzen | Netlink | Präfix syntaktisch gültig (`netip.Prefix`), keine Multicast-/Loopback-Adressen auf Nicht-Loopback, Interface `managed` |
| `RouteReplace` / `RouteDelete` | Statische Routen inkl. Blackhole/Unreachable, Tabelle, Metrik | Netlink | Tabelle 1–2^32−1 ohne reservierte Kernel-Tabellen (253–255) außer `main` (254) explizit; Next-Hop gültig; Protokoll-Markierung `rp` (eigene `rtproto`-ID), nur Routen mit dieser Markierung werden gelöscht |
| `RuleReplace` | ip rules (PBR) | Netlink | Priorität im reservierten Bereich der Plattform (Vorschlag 10000–29999); keine Änderung an Kernel-Standardregeln |
| `NftApplyTables` | Eigene nftables-Tabellen atomar ersetzen | Netlink (`google/nftables`) oder `nft -j -f -` ([OQ-008](../memory/OPEN_QUESTIONS.md#oq-008)) | Ausschließlich Tabellen mit Präfix `rp_`; kein `flush ruleset`; JSON-Struktur gegen Schema geprüft; Kommentare nach Freitextregeln; Größenlimit |
| `FrrApplyConfig` | Generierte FRR-Konfiguration anwenden | Schreiben an festen Pfad + `frr-reload.py` ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)) | Inhalt aus vom Renderer erzeugtem strukturiertem Modell; Zeilen ohne Steuerzeichen; nur erlaubte Top-Level-Blöcke; Vorabprüfung mit `frr-reload.py --test`; Backup der vorherigen Datei |
| `KeepalivedApplyConfig` | keepalived-Konfiguration schreiben und neu laden | fester Pfad + `ServiceReload` | Strukturierte Eingabe, keine `notify`-/`track_script`-Skripte aus Eingaben (nur fest installierte Skripte der Plattform), VRID 1–255 |
| `ConntrackdApplyConfig` | conntrackd-Konfiguration | fester Pfad + `ServiceReload` | Sync-Interface `managed`, Adressen gültig |
| `SysctlSet` | Kernel-Parameter setzen | Schreiben nach `/proc/sys/…` | Nur Schlüssel aus fester **Allowlist** (z. B. `net.ipv4.ip_forward`, `net.ipv6.conf.<if>.forwarding`, `net.ipv4.conf.<if>.rp_filter`, `net.ipv6.conf.<if>.accept_ra`, `net.netfilter.nf_conntrack_max`); Werte typisiert mit Wertebereich je Schlüssel; `<if>` nach Interface-Regex |
| `ModuleLoad` | Kernel-Modul laden | `modprobe` (absoluter Pfad) | Nur Module aus Allowlist (z. B. `8021q`, `bonding`, `vrf`, `wireguard`, `ifb`, `nf_conntrack`) |
| `WireguardConfigure` | Private Key, Listen-Port, Peers | Netlink (`wgctrl`) | Schlüssel 32 Byte; Allowed-IPs gültige Präfixe; Endpoint IP-Literal + Port; Private Key nur im Speicher, nie geloggt |
| `TcApply` | qdiscs/classes/filters (HTB, CAKE, FQ-CoDel, IFB) | Netlink | qdisc-Typ aus Enum; Raten > 0 mit Obergrenze; Handles im Plattformbereich |
| `ServiceReload` | Reload/Restart fester Dienste | systemd D-Bus | Unit-Name aus fester Liste: `frr.service`, `keepalived.service`, `conntrackd.service` (ggf. distributionsabhängig über PAL); Aktion aus Enum (`reload`, `restart`) |
| `ArtifactPersist` | Boot-relevante gerenderte Artefakte persistieren | Schreiben an feste Pfade | Zielpfad aus Enum (nicht aus Eingabe), atomares Schreiben (temp + rename), Dateirechte fest |
| `ConfirmDeadlineArm` | Unabhängige Rückfallsicherung für Commit Confirmed aktivieren ([OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)) | Helper-interner Timer + persistente Datei | Revision und Deadline (1–60 min); Rückfallziel ist eine im Helper gespeicherte Operationsliste der letzten confirmed-Revision |
| `ConfirmDeadlineDisarm` | Rückfallsicherung deaktivieren | – | Nur passend zur aktuell scharfen Revision; Idempotenz |

### 4.2 Lesende Operationen (privilegiert)

| Operation | Zweck | Validierung |
|---|---|---|
| `NftListTables` | Ist-Zustand eigener **und** fremder Tabellen lesen (Drift, Koexistenz) | Rückgabe strukturiert, Größenlimit |
| `WireguardShow` | Peers, Handshakes, Zähler | Private Keys werden **nie** zurückgegeben |
| `ConntrackQuery` | conntrack-Einträge (paginiert, gefiltert) | Filter typisiert, Limit pro Abfrage |
| `FrrShow` | Feste Liste von `vtysh`-Show-Befehlen (z. B. BGP-Summary, Neighbor-Detail) | Befehl aus Enum, Parameter (VRF-Name, Neighbor-IP) typisiert validiert; JSON-Ausgabe |
| `DiagPing` / `DiagTraceroute` | Vordefinierte Diagnose | Ziel IP-Literal, Anzahl/Timeout begrenzt, Quell-VRF validiert |

Ob die Leseoperationen im Helper oder über zusätzliche Gruppenmitgliedschaften des Agents (z. B. `frrvty`) realisiert werden,
wird in Phase 1 je Fall entschieden; Ziel ist die kleinste Rechtemenge.

### 4.3 Eingabevalidierung (gilt für alle Operationen)

| Eingabe | Regel |
|---|---|
| Interface-Name | `^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,14}$` (max. 15 Byte, entspricht `IFNAMSIZ` − 1); keine Namen `.`/`..`; kein `/`, `:`, Leerzeichen; reservierte Namen (`lo` nur lesend, `all`, `default`) abgelehnt |
| VRF-/Tabellennamen | wie Interface-Namen |
| Freitext (Alias, Description, Kommentare) | gültiges UTF-8, nur druckbare Zeichen, **keine** Steuerzeichen (U+0000–U+001F, U+007F, U+2028/2029), max. 255 Byte (Alias: max. 128 Byte, Vorschlag); Renderer escapen zusätzlich kontextspezifisch |
| IP-Adressen/Präfixe | Parsen mit `net/netip`; keine Zonen-IDs, außer wo ausdrücklich erlaubt |
| Zahlen | Wertebereich pro Feld definiert, Überlauf geprüft |
| Pfade | **Nie aus Eingaben.** Alle Zieldateien sind im Helper fest kodiert oder über ein Enum wählbar. |
| Nachrichtengröße | Maximalgröße pro Operation (z. B. 4 MiB für nftables/FRR, 64 KiB sonst) |
| Unbekannte Felder | Abgelehnt (strikte Deserialisierung) |

Validierungsfehler liefern strukturierte Fehlercodes (z. B. `helper.validation.ifname_invalid`) ohne Echo der vollständigen Eingabe.

## 5. Ausführung externer Programme

Wo Netlink nicht ausreicht (`frr-reload.py`, ggf. `nft`, `modprobe`, `vtysh`, `ping`), gelten:

| Regel | Umsetzung |
|---|---|
| Allowlist | Feste Tabelle Programm → absoluter Pfad (aus der PAL je Distribution, beim Start geprüft: Datei gehört root, nicht gruppen-/weltschreibbar) |
| Keine Shell | `exec.Command` mit argv-Vorlage, niemals `sh -c`; keine Glob-/Variablenexpansion |
| argv-Vorlagen | Feste Argumente; variable Teile nur aus validierten, typisierten Feldern; `--` vor Positionsargumenten, wo das Programm es unterstützt |
| Eingaben | Bevorzugt über stdin (z. B. `nft -j -f -`) statt über Dateien oder argv |
| Umgebung | Bereinigt: nur `PATH=/usr/sbin:/usr/bin:/sbin:/bin`, `LANG=C.UTF-8`; keine geerbten Variablen |
| Timeouts | Pro Programm (z. B. 30 s für `frr-reload.py`, 10 s für `nft`), danach `SIGTERM`, dann `SIGKILL` (Prozessgruppe) |
| Ausgabe | stdout/stderr begrenzt (z. B. 1 MiB), Secrets werden vor dem Logging maskiert |
| Arbeitsverzeichnis | festes, leeres Verzeichnis |
| Exit-Code | Auswertung; Nicht-Null = Fehler mit Code und gekürzter Ausgabe |

## 6. systemd-Hardening

### 6.1 Entwurf: `rp-helper.service`

> **Entwurf – nicht getestet.** Die Direktiven müssen in Phase 1 auf Debian 12/13 und Ubuntu 24.04 geprüft werden
> (unterschiedliche systemd-Versionen). Einige Härtungsoptionen kollidieren mit benötigten Funktionen (siehe Kommentare).

```ini
[Unit]
Description=router-platform privileged network helper (DRAFT)
Before=rp-agent.service

[Service]
Type=notify
ExecStart=/usr/lib/router-platform/rp-helper
User=root
RuntimeDirectory=router-platform
RuntimeDirectoryPreserve=yes
StateDirectory=router-platform/helper
StateDirectoryMode=0700

CapabilityBoundingSet=CAP_NET_ADMIN CAP_NET_RAW
AmbientCapabilities=
NoNewPrivileges=yes
SecureBits=noroot-locked

ProtectSystem=strict
ReadWritePaths=/etc/frr /etc/keepalived /etc/conntrackd
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectClock=yes
ProtectHostname=yes
ProtectKernelLogs=yes
ProtectControlGroups=yes
# ProtectKernelTunables=yes  -> kollidiert mit SysctlSet (/proc/sys); stattdessen ReadWritePaths gezielt (Phase 1)
# ProtectKernelModules=yes   -> kollidiert mit ModuleLoad; Alternative: Module im Installer via modules-load.d
RestrictAddressFamilies=AF_UNIX AF_NETLINK AF_INET AF_INET6
RestrictNamespaces=yes
RestrictRealtime=yes
RestrictSUIDSGID=yes
LockPersonality=yes
MemoryDenyWriteExecute=yes
SystemCallArchitectures=native
SystemCallFilter=@system-service
SystemCallFilter=~@mount @reboot @swap @obsolete @debug @cpu-emulation @raw-io
UMask=0077
MemoryMax=256M
TasksMax=64

[Install]
WantedBy=multi-user.target
```

Hinweis zu `SecureBits=noroot-locked`: Diese Option verhindert, dass root automatisch alle Capabilities erhält; sie muss mit dem
Start externer Programme (`frr-reload.py` ist Python und ruft `vtysh` auf) gemeinsam getestet werden. Gegebenenfalls entfällt sie
zugunsten des Bounding Sets allein.

### 6.2 Entwurf: `rp-agent.service`

```ini
[Unit]
Description=router-platform agent (DRAFT)
Requires=rp-helper.service
After=rp-helper.service network-online.target
Wants=network-online.target

[Service]
Type=notify
ExecStart=/usr/lib/router-platform/rp-agent
User=rp-agent
Group=rp-agent
SupplementaryGroups=
StateDirectory=router-platform/agent
StateDirectoryMode=0700
LoadCredentialEncrypted=agent-kek:/etc/router-platform/credentials/agent-kek.cred

CapabilityBoundingSet=
AmbientCapabilities=
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectKernelLogs=yes
ProtectControlGroups=yes
ProtectClock=yes
ProtectHostname=yes
RestrictAddressFamilies=AF_UNIX AF_NETLINK AF_INET AF_INET6
RestrictNamespaces=yes
RestrictRealtime=yes
RestrictSUIDSGID=yes
LockPersonality=yes
MemoryDenyWriteExecute=yes
SystemCallArchitectures=native
SystemCallFilter=@system-service
SystemCallFilter=~@privileged @resources @mount @reboot @swap @obsolete @debug
UMask=0077
MemoryMax=512M
Restart=on-failure
RestartSec=2s

[Install]
WantedBy=multi-user.target
```

Prüfung jeder Unit mit `systemd-analyze security <unit>`; das Ergebnis wird im Phasenbericht dokumentiert (keine Zielzahl vorab behauptet).

### 6.3 Offene Punkte zur Capability-Liste (Phase 1)

| Kandidat | Wofür | Bewertung |
|---|---|---|
| `CAP_NET_ADMIN` | Netlink-Schreiboperationen, nftables, tc, WireGuard | erforderlich |
| `CAP_NET_RAW` | Diagnose (ping/traceroute), ggf. Raw-Sockets | erforderlich, solange Diagnose im Helper liegt |
| `CAP_SYS_MODULE` | `ModuleLoad` | vermeiden; bevorzugt Module über `modules-load.d` durch den Installer |
| `CAP_DAC_OVERRIDE` / `CAP_FOWNER` / `CAP_CHOWN` | Schreiben von `/etc/frr/*` mit Besitzer `frr` | vermeiden durch passende Dateirechte (root als Besitzer der von der Plattform erzeugten Dateien, Gruppe `frr` lesend) |
| `CAP_KILL` | Signale an FRR | nicht nötig; Reload über systemd D-Bus |

## 7. Mandatory Access Control

- **AppArmor** (Debian/Ubuntu Standard): Profile für `rp-helper`, `rp-agent` und `rp-controller` im Paket (`packaging/apparmor/`),
  zunächst im `complain`-Modus während der Labortests, `enforce` ab Produktionsfreigabe (Vorschlag). Profile listen die festen
  Pfade und ausführbaren Programme aus Abschnitt 5.
- **SELinux** (spätere RHEL-Familie, REQ-OS-002): eigene Policy-Module in `packaging/selinux/`; bis dahin wird SELinux nur erkannt
  (REQ-OS-006) und die Installation verweigert, falls Konflikte zu erwarten sind.
- MAC ist zusätzliche Verteidigung; die Sicherheit darf nicht davon abhängen, dass MAC aktiv ist.

## 8. Webanwendung niemals als root

- `rp-controller` startet als `rp-controller`; ein Start als UID 0 bricht mit Fehler ab (Prüfung im Code).
- Ports 8443/9443 benötigen keine Capability. Soll 443 genutzt werden, geschieht das über einen vorgeschalteten Reverse Proxy
  oder `net.ipv4.ip_unprivileged_port_start` (Betreiberentscheidung), **nicht** über `CAP_NET_BIND_SERVICE` am Controller (Vorschlag).
- Container-Image: `USER` non-root, read-only Root-Dateisystem, keine zusätzlichen Capabilities, `no-new-privileges`
  ([CONTROLLER_DEPLOYMENT.md](../deployment/CONTROLLER_DEPLOYMENT.md)).

## 9. Tests (geplant)

| Test | Art |
|---|---|
| Verbindung zu `helper.sock` von fremder UID → abgelehnt | netns/Integration |
| Jede Operation mit ungültigen Namen, Pfadfragmenten, Steuerzeichen, Überlängen | Unit (tabellengetrieben) + Fuzzing |
| `NftApplyTables` mit Tabelle ohne `rp_`-Präfix → abgelehnt; fremde Tabellen bleiben unverändert | netns |
| `SysctlSet` mit nicht gelistetem Schlüssel → abgelehnt | Unit |
| `ServiceReload` mit fremder Unit → abgelehnt | Unit |
| Externe Programme: Umgebung leer, Timeout greift, keine Shell | Unit/Integration |
| `systemd-analyze security` für alle Units | Labor (Ergebnis dokumentieren) |
| Import-Graph: `internal/helper` importiert keine verbotenen Pakete | CI-Prüfung |
