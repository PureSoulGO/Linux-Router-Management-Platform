# ADR-0013: Privilege Separation zwischen Agent und Helper

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `rp-agent`, `rp-helper`, `rp-controller`, `rpctl`, `rp-installer`, Paketierung (systemd-Units, AppArmor-/SELinux-Profile) |
| Verwandte ADRs | [ADR-0006](ADR-0006-netlink-network-management.md), [ADR-0008](ADR-0008-controller-agent-architecture.md), [ADR-0009](ADR-0009-grpc-mtls.md), [ADR-0012](ADR-0012-commit-confirmed-and-rollback.md), [ADR-0016](ADR-0016-native-router-services.md), [ADR-0018](ADR-0018-secrets-management.md) |
| Anforderungen | REQ-SEC-001, REQ-SEC-012, REQ-SEC-018, REQ-SEC-019, REQ-SEC-020, REQ-SEC-021, REQ-INS-007, REQ-OS-006 |

## Kontext

Ein Router muss Netzwerkzustand im Kernel verändern (Interfaces, Adressen, Routen, nftables, tc, sysctl) und
Dienste wie FRR, keepalived und conntrackd steuern. Dafür sind Privilegien nötig, vor allem `CAP_NET_ADMIN`.
Gleichzeitig verarbeitet der Agent Daten aus nicht vollständig vertrauenswürdigen Quellen: Konfigurations-Bundles
vom Controller (TB2), lokale Kommandos über `rpctl` (TB4), Ausgaben externer Programme und Netlink-Ereignisse.
Der Agent ist der komplexeste Prozess auf dem Router (Configuration Engine, gRPC, SQLite, Drift, Telemetrie)
und damit der wahrscheinlichste Ort für Fehler. Die Vertrauensgrenzen TB1–TB4 sind in
[SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md) beschrieben, die Details in
[PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md).

## Problemstellung

Wie werden Privilegien so verteilt, dass eine Kompromittierung des Agents, des Controllers oder eines
Konfigurations-Bundles nicht zu beliebiger Codeausführung als root führt, ohne die notwendigen
Netzwerkoperationen unmöglich oder unwartbar zu machen?

## Betrachtete Alternativen

| Alternative | Beschreibung | Bewertung |
|---|---|---|
| A. Agent läuft als root | Ein Prozess mit allen Rechten. | **Abgelehnt.** Jede Schwachstelle im gRPC-, Parser- oder SQLite-Pfad wird zu root-Codeausführung. Widerspricht REQ-SEC-001. |
| B. sudo-Regeln für den Agent | Agent ruft `sudo ip …`, `sudo nft …` auf. | **Abgelehnt.** sudo-Regeln mit Argumenten sind schwer korrekt zu beschränken (Wildcards, Argument-Injection, `nft -f` mit beliebigem Inhalt). Führt zu Shell- und String-Konstruktion (REQ-SEC-019). |
| C. polkit-Regeln | Autorisierung über D-Bus/polkit-Actions. | **Abgelehnt als Hauptmechanismus.** polkit deckt Netlink- und nftables-Operationen nicht ab; eigene D-Bus-Dienste wären ein zusätzlicher Helper mit mehr Komplexität. Bleibt für systemd-Steuerung unnötig, da der Helper selbst privilegiert ist. |
| D. Capabilities direkt im Agent | Agent läuft unprivilegiert mit `AmbientCapabilities=CAP_NET_ADMIN`. | **Abgelehnt.** Der gesamte Agent-Code (inkl. Netzwerk-Stack zum Controller) hätte `CAP_NET_ADMIN`; damit kann er Firewall und Routing beliebig ändern. Dienststeuerung und Dateischreibzugriffe in `/etc/frr` blieben ungelöst. |
| E. **Getrennter Helper mit typisiertem Operationskatalog** | Unprivilegierter Agent, kleiner privilegierter `rp-helper`, der nur definierte Operationen ausführt. | **Vorgeschlagen.** Kleine Angriffsfläche, prüfbarer Code, klare Audit-Punkte. |

## Vorgeschlagene Entscheidung

1. **Prozess- und Benutzermodell**

   | Prozess | Benutzer/Gruppe | Privilegien |
   |---|---|---|
   | `rp-controller` | `rp-controller` | keine; niemals root (REQ-SEC-018) |
   | `rp-agent` | `rp-agent` | keine Capabilities; Netlink nur lesend |
   | `rp-helper` | root, `CapabilityBoundingSet` eingeschränkt | Kern: `CAP_NET_ADMIN`, `CAP_NET_RAW`; endgültige Liste in Phase 1 (M-1.3) |
   | `rpctl` | aufrufender Benutzer, Gruppe `rp-admin` | Zugriff nur auf `/run/router-platform/agent.sock` |
   | `rp-installer`, `rp-updater` | root, nur während Installation/Update | keine Dauerprozesse |

2. **IPC:** `/run/router-platform/helper.sock`, Modus `0660 root:rp-agent`. Der Helper prüft per `SO_PEERCRED`,
   dass die UID die von `rp-agent` ist, und lehnt alles andere ab. Nachrichten sind Protobuf-typisiert
   ([ADR-0009](ADR-0009-grpc-mtls.md)), mit Größenlimit pro Nachricht.
3. **Operationskatalog statt generischer Befehle:** Der Helper kennt ausschließlich benannte Operationen, z. B.
   `LinkCreate`, `LinkSetAttrs`, `AddrReplace`, `RouteReplace`, `RuleReplace`, `SysctlSet` (nur Allowlist unter
   `net.*`), `NftApplyTables` (nur Tabellen mit Präfix `rp_`), `TcApply`, `FrrWriteConfig` + `FrrReload`,
   `KeepalivedWriteConfig` + `KeepalivedReload`, `ConntrackdWriteConfig`, `ServiceAction` (nur Units der
   Allowlist), `WireguardSetDevice`, `ConfirmDeadlineArm`/`Disarm` ([OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)).
   Jede Operation validiert ihre Parameter **erneut** (Namensmuster, Wertebereiche, Präfix-Regeln, Schutz des
   Management-Interfaces) und ist einzeln testbar. Es gibt **keine** Operation „run command“, „write file“ mit
   frei wählbarem Pfad oder „apply raw ruleset“.
4. **Verbot von Shell-Aufrufen:** Externe Programme (z. B. `/usr/bin/nft`, `/usr/lib/frr/frr-reload.py`,
   `/usr/bin/vtysh`) werden nur aus einer festen Allowlist mit absoluten Pfaden und festen argv-Vorlagen per
   `execve` gestartet, nie über `/bin/sh -c`. Variable Inhalte gehen über stdin oder in Dateien mit vom Helper
   bestimmtem Pfad. Umgebung wird geleert, Timeout und Ausgabegrößenlimit sind Pflicht. Pfade werden beim
   Start auf Eigentümer root und fehlende Schreibrechte für andere geprüft.
5. **systemd-Hardening für `rp-helper` (Ausgangspunkt, Feinschliff in Phase 1):**
   `NoNewPrivileges=yes`, `CapabilityBoundingSet=` (nur benötigte), `ProtectSystem=strict`,
   `ReadWritePaths=` minimal (z. B. `/etc/frr`, `/etc/keepalived`, `/etc/conntrackd`, `/run/router-platform`,
   `/var/lib/router-platform/helper`), `ProtectHome=yes`, `PrivateTmp=yes`, `PrivateDevices=yes`,
   `ProtectKernelModules=yes` (falls Modulladen nicht benötigt wird, siehe Offene Punkte), `ProtectControlGroups=yes`,
   `RestrictAddressFamilies=AF_UNIX AF_NETLINK AF_INET AF_INET6`, `RestrictNamespaces=yes`,
   `LockPersonality=yes`, `MemoryDenyWriteExecute=yes`, `SystemCallArchitectures=native`,
   `SystemCallFilter=@system-service` plus benötigte Ausnahmen, `UMask=0077`.
   `ProtectKernelTunables=yes` ist **nicht** möglich, weil `net.*`-sysctls geschrieben werden; stattdessen wird
   der Schreibpfad über die `SysctlSet`-Allowlist begrenzt. Agent und Controller erhalten zusätzlich
   `PrivateUsers`/`ProtectKernelTunables`/`ProtectClock` und `CapabilityBoundingSet=` leer.
6. **Mandatory Access Control:** AppArmor-Profile (Debian, Ubuntu) für `rp-helper` und `rp-agent` werden mit dem
   Paket ausgeliefert, zunächst im `complain`-Modus während der Labortests, im `enforce`-Modus ab Freigabe.
   SELinux-Policy-Module folgen mit RPM-Zielplattformen ([ADR-0020](ADR-0020-packages-and-signed-updates.md)).
   Die PAL erkennt, welches MAC-System aktiv ist (REQ-OS-006, [ADR-0007](ADR-0007-platform-abstraction.md)).
7. **Code-Grenze:** `internal/helper` importiert weder `controller`, `api`, `auth` noch `store/postgres`
   ([REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md)). Jede neue Helper-Operation braucht Review
   mit Sicherheitsfokus und Fuzz-Tests ihrer Parametervalidierung.

## Begründung

Die Kombination aus kleinem privilegiertem Prozess, typisierten Operationen und erneuter Validierung
begrenzt den Schaden eines kompromittierten Agents auf das, was der Operationskatalog erlaubt. Dieses Muster
(privilegierter Monitor, unprivilegierter Worker) ist bei OpenSSH und vielen Systemdiensten bewährt. Die
Alternativen B–D verlagern die Beschränkung in schwer prüfbare String- oder Regelmengen oder geben dem
komplexesten Prozess die meisten Rechte.

## Vorteile

- Kompromittierung des Agents ergibt keine beliebige root-Codeausführung.
- Der Helper ist klein genug für gezielte Reviews, Fuzzing und Security-Audit (M-8.1).
- Jede privilegierte Aktion ist ein benannter, auditierbarer Aufruf.
- Command Injection ist strukturell ausgeschlossen, da keine Shell beteiligt ist (REQ-SEC-012, REQ-SEC-019).

## Nachteile und Risiken

- Zusätzlicher Prozess und IPC-Schnittstelle; jede neue Netzwerkfunktion braucht neue Helper-Operationen.
- Ein zu grob geschnittener Katalog (z. B. „beliebiges nftables-Ruleset“) würde die Trennung aushöhlen.
  Gegenmaßnahme: Helper prüft Tabellenpräfix `rp_`, verweigert `flush ruleset` und Management-Lockout-Muster.
- Der Helper selbst bleibt ein hochwertiges Ziel; Fehler darin sind kritisch.
- Hardening-Optionen können auf älteren systemd-Versionen fehlen; Debian 12 und Ubuntu 24.04 sind vor
  Phase 1 zu prüfen (Recherchestand 2026-12, nicht verifiziert).
- AppArmor-Profile können legitime Operationen blockieren; Fehlersuche wird aufwendiger.

## Sicherheitsauswirkungen

Positiv: Least Privilege (REQ-SEC-001), keine generische Befehlsausführung (REQ-SEC-020), Peer-Credential-
Prüfung an TB3. Neue Pflichten: Threat-Model-Einträge für den Helper ([THREAT_MODEL.md](../security/THREAT_MODEL.md)),
Fuzzing aller Operationsparser, Audit jeder privilegierten Operation (lokal im Agent, [ADR-0022](ADR-0022-agent-based-configuration-persistence.md)).
Secrets (z. B. WireGuard-Schlüssel, BGP-Passwörter) passieren den Helper nur in dafür vorgesehenen Feldern und
werden nicht geloggt ([ADR-0018](ADR-0018-secrets-management.md)).

## Auswirkungen auf Betrieb und Wartung

- Installer legt Benutzer `rp-agent`, `rp-controller`, Gruppe `rp-admin` und die Units an (REQ-INS-007).
- `rp-helper` startet vor `rp-agent` (`Before=`/`Requires=`), beide unabhängig von FRR/keepalived.
- Neustart von Agent oder Helper ändert den Data-Plane-Zustand nicht.
- Debugging erfolgt über journald und `rpctl diagnostics`, nicht über Shell-Zugriff durch die Plattform.

## Revisionsbedingungen

- Ein Feature benötigt Privilegien, die sich nicht als typisierte Operation abbilden lassen.
- Messungen zeigen, dass der IPC-Overhead die Anwendung großer Konfigurationen (z. B. viele tausend Routen)
  unvertretbar verlangsamt.
- systemd- oder Kernel-Entwicklungen (z. B. feingranulare Netlink-Berechtigungen) erlauben ein einfacheres Modell.
- Ein Security-Audit findet strukturelle Schwächen im Katalog-Ansatz.

## Offene Punkte

- Endgültige Capability-Liste (z. B. ob `CAP_SYS_MODULE` für Kernel-Module nötig ist oder Module über
  `/etc/modules-load.d/` zur Boot-Zeit geladen werden) – Klärung in M-1.3.
- Ort der Commit-Confirmed-Rückfallsicherung: [OQ-006](../memory/OPEN_QUESTIONS.md#oq-006).
- Ausgestaltung des Notfallzugangs über `rpctl`: [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020).

## Referenzen

- systemd.exec(5), Abschnitte Security/Sandboxing: https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
- capabilities(7): https://man7.org/linux/man-pages/man7/capabilities.7.html
- unix(7), `SO_PEERCRED`: https://man7.org/linux/man-pages/man7/unix.7.html
- AppArmor: https://apparmor.net/ · SELinux Project: https://github.com/SELinuxProject
- OWASP OS Command Injection Defense Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html
