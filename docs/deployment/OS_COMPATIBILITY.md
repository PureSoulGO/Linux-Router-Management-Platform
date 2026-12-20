# Betriebssystem-Kompatibilität

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0007](../adr/ADR-0007-platform-abstraction.md) und
> [ADR-0020](../adr/ADR-0020-packages-and-signed-updates.md) (Proposed).
> Anforderungen: REQ-OS-001 … REQ-OS-003, REQ-INS-002, REQ-MR-004 ([REQUIREMENTS.md](../REQUIREMENTS.md)).
> Erkennung und Adapter: [PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md).
>
> **Keine** Kombination in diesem Dokument ist verifiziert. Alle Versions- und Lebenszyklusangaben sind
> **Recherchestand 2026-12, nicht verifiziert** (C-006) und vor jeder Zusage gegen die offiziellen Quellen
> (Abschnitt 8) zu prüfen.

## 1. Statuswerte

| Status | Bedeutung |
|---|---|
| **geplant, nicht verifiziert** | Zielplattform laut Auftrag; Adapter vorgesehen; keine Tests durchgeführt |
| **in Verifikation** | Laborinstallation und CI-Matrix laufen; Ergebnisse noch unvollständig |
| **verifiziert** | Verifikationsverfahren (Abschnitt 6) für ein bestimmtes Release der Plattform vollständig bestanden, mit Protokoll |
| **eingeschränkt** | verifiziert mit dokumentierten Einschränkungen (fehlende Capabilities) |
| **abgekündigt** | Unterstützung endet zu einem angekündigten Datum |
| **nicht unterstützt** | Installer verweigert die Installation (Override nur mit explizitem Flag, Warnung im Protokoll) |

## 2. Unterstützungsmatrix (erste Zielplattformen)

| Distribution | Codename | amd64 | arm64 | Router Agent / Standalone | Management Controller (nativ) | Status |
|---|---|---|---|---|---|---|
| Debian 13 | trixie | ja | ja | geplant | geplant | geplant, nicht verifiziert |
| Debian 12 | bookworm | ja | ja | geplant | geplant | geplant, nicht verifiziert |
| Ubuntu 24.04 LTS | noble | ja | ja | geplant | geplant | geplant, nicht verifiziert |

Der Controller kann zusätzlich als Container (Docker Compose) betrieben werden; dafür gilt die Kompatibilität des
Container-Hosts nach [CONTROLLER_DEPLOYMENT.md](CONTROLLER_DEPLOYMENT.md). Router-Komponenten laufen nie im
Container ([ADR-0016](../adr/ADR-0016-native-router-services.md)).

## 3. Plattformdetails (Recherchestand 2026-12, nicht verifiziert)

| Merkmal | Debian 13 „trixie" | Debian 12 „bookworm" | Ubuntu 24.04 „noble" |
|---|---|---|---|
| Kernel | 6.12 (LTS-Kernel) | 6.1 (LTS-Kernel) | GA-Kernel 6.8; HWE-Kernel aus späteren Point-Releases (höhere Versionen, zu verifizieren) |
| systemd | 257 (zu verifizieren) | 252 (zu verifizieren) | 255 (zu verifizieren) |
| FRR (Distribution) | zu verifizieren | 8.4.x | 8.4.4 |
| FRR (Upstream-Repository) | 10.x (deb.frrouting.org, Verfügbarkeit pro Distribution/Architektur zu verifizieren) | 10.x (dto.) | 10.x (dto.) |
| nftables | zu verifizieren | 1.0.6 (zu verifizieren) | 1.0.9 (zu verifizieren) |
| keepalived, conntrackd | zu verifizieren | zu verifizieren | zu verifizieren |
| Standard-Netzwerkmanager | ifupdown (Installation per Debian-Installer) | ifupdown | netplan mit Renderer systemd-networkd (Server) |
| Cloud-Images | cloud-init; Netzwerk-Backend des Images zu verifizieren | cloud-init; Netzwerk-Backend zu verifizieren | cloud-init rendert netplan (`50-cloud-init.yaml`) |
| MAC | AppArmor aktiv | AppArmor aktiv | AppArmor aktiv |
| iptables-Standard | iptables-nft (zu verifizieren) | iptables-nft | iptables-nft |
| Firewall vorinstalliert | keine | keine | ufw installiert, standardmäßig inaktiv (zu verifizieren) |

Konsequenzen für die Plattform:

- **FRR-Versionsspanne** 8.4.x bis 10.x muss vom Renderer abgedeckt werden oder es wird eine Mindestversion
  festgelegt ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)). Die Wahl der Quelle (Distribution vs. FRR-Upstream-Repository)
  beeinflusst Sicherheitsupdates und Supportzuständigkeit.
- **Netzwerkmanager-Koexistenz** unterscheidet sich grundsätzlich zwischen Debian (ifupdown) und Ubuntu (netplan/networkd)
  ([OQ-017](../memory/OPEN_QUESTIONS.md#oq-017)).
- **Ubuntu-HWE-Kernel** ändern die Kernel-Version innerhalb derselben Distribution; Capabilities werden daher
  immer aus dem laufenden Kernel abgeleitet, nie aus der Distribution.
- **Ubuntu-Cloud-Kernel** können Module (z. B. Qdiscs) in separate Pakete auslagern; das ist bei der Capability-Erkennung
  zu berücksichtigen.

## 4. Support-Lebenszyklen

Recherchestand 2026-12, nicht verifiziert ([OQ-022](../memory/OPEN_QUESTIONS.md#oq-022)):

| Distribution | Regulärer Support (Sicherheitsupdates) | Erweiterter Support | Vorschlag Plattform-Support |
|---|---|---|---|
| Debian 13 | Debian Security Team ca. 3 Jahre ab Release (2025-08) | Debian LTS bis ca. 5 Jahre ab Release | bis Ende Debian LTS |
| Debian 12 | Debian Security Team bis ca. 2026-06 (damit befindet sich Debian 12 zum Recherchestand bereits im LTS-Zeitraum) | Debian LTS bis ca. 2028-06 | bis Ende Debian LTS ([OQ-022](../memory/OPEN_QUESTIONS.md#oq-022)) |
| Ubuntu 24.04 LTS | Standard-Support bis ca. 2029-05 | Ubuntu Pro/ESM länger (kostenpflichtig bzw. eingeschränkt kostenlos) | bis Ende Standard-Support; ESM nur nach Owner-Entscheid |

Regeln (Vorschlag):

1. Eine Distribution wird mindestens 6 Monate vor Ende der Plattform-Unterstützung als **abgekündigt** markiert
   (Release Notes, UI-Hinweis am Router, Alarm).
2. Nach Ende der Unterstützung erhalten Router weiterhin Agent-Updates nur, solange die Build-Pipeline sie ohne
   Mehraufwand erzeugt; Sicherheitsfixes werden nicht garantiert.
3. Neue Major-Releases einer Distribution werden frühestens nach erfolgreicher Verifikation (Abschnitt 6) aufgenommen.

## 5. Spätere Plattformen

| Plattform | Einordnung | Besondere Themen |
|---|---|---|
| Weitere Ubuntu-LTS-Versionen (z. B. 26.04) | REQ-OS-002, K, Phase 8+ | netplan-Version, Kernel, FRR-Version; vermutlich geringster Adapteraufwand |
| Rocky Linux, AlmaLinux (RHEL-Familie) | REQ-OS-002, K, Phase 8+ | RPM-Pakete (REQ-EXT-008), eigenes Repository (dnf, GPG); **SELinux im Enforcing-Modus**: eigenes Policy-Modul für `rp-agent`/`rp-helper` (Domänen, Socket-Labels unter `/run/router-platform/`, Zugriff auf FRR-/keepalived-Konfiguration), Kontexte für gerenderte Dateien, Interaktion mit den SELinux-Policies von FRR und keepalived; Netzwerkmanager NetworkManager; firewalld standardmäßig aktiv; FRR-Verfügbarkeit (EPEL bzw. FRR-Upstream-RPMs) zu prüfen; RHEL-Kernel mit Backports (Kernel-Version allein nicht aussagekräftig ⇒ Capability-Erkennung zwingend) |
| Fedora | REQ-OS-002, K, Phase 8+ | Kurzer Lebenszyklus (ca. 13 Monate); SELinux wie oben; eher Entwicklungs-/Testplattform |
| Weitere (z. B. openSUSE, Arch) | nicht geplant | nur auf Anforderung mit ADR |

Vorgehen für neue Distributionen: [PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md), Abschnitt 7.

## 6. Verifikationsverfahren

Eine Kombination (Distribution × Version × Architektur × Plattform-Release × Rolle) wird erst nach diesem
Verfahren als **verifiziert** geführt:

| Schritt | Inhalt | Nachweis |
|---|---|---|
| 1. Laborinstallation | Frische Installation aus offiziellem Image im Proxmox-Labor ([LAB_ENVIRONMENT.md](../development/LAB_ENVIRONMENT.md)); zusätzlich Cloud-Image mit cloud-init | Installationsprotokoll von `rp-installer` |
| 2. Erkennung | PAL-Facts und Capabilities entsprechen der erwarteten Menge (Fixture im Repo) | Testprotokoll, Fixture-Diff |
| 3. Funktionstests | Testsuite der jeweiligen Phase (netns, Topologien, FRR-Integration, Firewall, Commit/Rollback, Reboot-Persistenz) | CI-Lauf mit Artefakten |
| 4. Installer/Update/Uninstall | Idempotenz, Update von N-1, Rollback, Uninstall/Recovery | Testprotokoll |
| 5. Koexistenz | Netzwerkmanager-Übernahme/-Rückgabe, cloud-init-Deaktivierung, Fremd-Firewalls | Testprotokoll |
| 6. Sicherheit | systemd-Hardening wirksam (`systemd-analyze security`), AppArmor-Profile im Enforce-Modus ohne Verstöße | Protokoll |
| 7. CI-Matrix | Kombination ist Teil der regelmäßigen CI-Matrix (Vorschlag: nightly für alle verifizierten Kombinationen; arm64 auf nativen Runnern oder Labor-VMs) | grüne Läufe über mindestens 14 Tage (Vorschlag) |
| 8. Dokumentation | Eintrag in dieser Matrix mit Plattform-Release, Datum, Link zum Protokoll, bekannten Einschränkungen | Review im PR |

Verifikation gilt pro Plattform-Release; eine Regression in der CI setzt den Status auf **in Verifikation** zurück.
Ergebnisse werden nie ohne tatsächliche Durchführung eingetragen (REQ-TST-005).

## 7. Mindestanforderungen an Hardware (Vorschlag)

Nicht gemessen; Werte sind Planungsannahmen und werden nach Benchmarks (REQ-MON-012, M-8.2) ersetzt.

| Rolle | CPU | RAM | Speicher | Netzwerk | Anmerkung |
|---|---|---|---|---|---|
| Router Agent (ohne Full Table) | 2 Kerne | 2 GiB | 16 GiB | ≥ 2 Interfaces (Management getrennt empfohlen) | Kundennahe Router, Labor |
| Router Agent (mit BGP Full Tables) | 4 Kerne | 8 GiB (pro zusätzlichem Full-Table-Feed mehr) | 32 GiB | NIC mit Multiqueue empfohlen | RAM-Bedarf von FRR hängt stark von Anzahl Feeds und Pfaden ab |
| Standalone Router | 4 Kerne | 4 GiB (+ Bedarf für Full Tables) | 32 GiB | wie oben | Controller im Local Mode + Agent |
| HA-Knoten | wie Router Agent | wie Router Agent | wie Router Agent | zusätzlich dedizierter Sync-Link | [HIGH_AVAILABILITY.md](../architecture/HIGH_AVAILABILITY.md) |
| Management Controller (bis ca. 50 Router) | 4 Kerne | 8 GiB | 100 GiB SSD | – | inkl. PostgreSQL und VictoriaMetrics |
| Management Controller (Planungsgröße 500 Router) | 8–16 Kerne | 32 GiB | ≥ 500 GiB SSD/NVMe | – | Annahme gemäß [OQ-015](../memory/OPEN_QUESTIONS.md#oq-015); Aufbewahrung nach [OQ-024](../memory/OPEN_QUESTIONS.md#oq-024) |

Allgemein: 64-Bit-CPU (amd64 oder arm64), systemd als Init-System, Zeitsynchronisation (NTP/chrony bzw.
systemd-timesyncd) aktiv – Zertifikatsprüfung und Audit-Zeitstempel setzen korrekte Zeit voraus.

## 8. Referenzen

- Debian Releases: https://www.debian.org/releases/ · Debian LTS: https://wiki.debian.org/LTS
- Ubuntu Release Cycle: https://ubuntu.com/about/release-cycle · Ubuntu Kernel Lifecycle: https://ubuntu.com/kernel/lifecycle
- Paketversionen: https://packages.debian.org/ · https://packages.ubuntu.com/
- FRRouting Debian-Repository: https://deb.frrouting.org/
- cloud-init Netzwerkkonfiguration: https://cloudinit.readthedocs.io/
