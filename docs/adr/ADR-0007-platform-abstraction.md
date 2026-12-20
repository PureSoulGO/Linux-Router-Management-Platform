# ADR-0007: Platform Abstraction Layer mit Capability-Modell

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `internal/pal` (detect, capabilities, adapters), `rp-agent`, `rp-installer`, `rp-updater`, `rp-controller` (Validierung, UI) |
| Verwandte ADRs | [ADR-0003](ADR-0003-linux-kernel-data-plane.md), [ADR-0004](ADR-0004-frrouting-routing-engine.md), [ADR-0005](ADR-0005-nftables-firewall-engine.md), [ADR-0006](ADR-0006-netlink-network-management.md), [ADR-0011](ADR-0011-declarative-configuration-model.md), [ADR-0020](ADR-0020-packages-and-signed-updates.md) |
| Anforderungen | REQ-OS-001 bis REQ-OS-008, REQ-CFG-007, REQ-MR-004, REQ-INS-002, REQ-INS-003 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Erste Zielplattformen sind Debian 13, Debian 12 und Ubuntu 24.04 LTS (REQ-OS-001), später RHEL-Derivate und Fedora
(REQ-OS-002). Sie unterscheiden sich in Paketnamen und -versionen (z. B. FRR, [ADR-0004](ADR-0004-frrouting-routing-engine.md)),
Netzwerkmanagern (ifupdown, netplan/networkd, NetworkManager), MAC-Systemen (AppArmor, SELinux), Kernel-Versionen
und vorinstallierten Firewalls. Der Controller verwaltet Router mit unterschiedlichen Systemen gleichzeitig (REQ-MR-004)
und muss nicht verfügbare Funktionen eindeutig anzeigen (REQ-OS-007).

## Problemstellung

Wie kapselt die Plattform Distributionsunterschiede, sodass Kernlogik und Konfigurationsmodell distributionsunabhängig
bleiben und Funktionen nur dort angeboten werden, wo sie tatsächlich verfügbar sind?

## Betrachtete Alternativen

| Alternative | Erweiterbarkeit auf neue Distributionen | Korrektheit (Annahme vs. Erkennung) | Komplexität | Bewertung |
|---|---|---|---|---|
| **PAL mit Adaptern pro Distribution + Capability Detection zur Laufzeit (Vorschlag)** | + (neuer Adapter, Kern unverändert) | ++ (beobachtete Fähigkeiten) | o | **empfohlen** |
| Hardcoding (`if debian … else if ubuntu …` verteilt im Code) | −− | − (Annahmen nach Versionsnummer) | + (anfangs) | verworfen |
| Ansible-ähnlicher Ansatz (deklarative Rollen/Playbooks pro Distribution, Fakten-Sammlung, externe Tasks) | + | o (Facts, aber Ausführung über Shell-Module) | − (zusätzliche Laufzeit, Python, Shell-Ausführung widerspricht REQ-SEC-019) | verworfen |

## Vorgeschlagene Entscheidung

Vorschlag:

1. **Erkennung (`pal/detect`):** Der Agent ermittelt beim Start und periodisch:
   `/etc/os-release` (`ID`, `ID_LIKE`, `VERSION_ID`, `VERSION_CODENAME`), Architektur, Kernel-Version und verfügbare
   Module, Paketmanager und installierte Paketversionen (dpkg-Datenbank lesend), systemd-Version und Dienstzustände,
   FRR-Version und Daemons, keepalived/conntrackd, aktiver Netzwerkmanager (ifupdown, netplan, systemd-networkd,
   NetworkManager), cloud-init, AppArmor/SELinux, vorhandene Firewalls (nftables-Tabellen, iptables-legacy, firewalld,
   ufw, Docker, fail2ban) (REQ-OS-005, REQ-OS-006).
2. **Adapter (`pal/adapters/<id>`):** Je unterstützter Distribution ein Adapter, ausgewählt über `ID`/`VERSION_ID`
   (Fallback über `ID_LIKE` nur für Erkennung, nie für „unterstützt“). Ein Adapter liefert z. B. Paketnamen,
   Dienstnamen, Pfade (`frr-reload.py`, Unit-Namen), Koordination mit dem Netzwerkmanager und Installationsschritte.
   Adapter enthalten **keine** Fachlogik.
3. **Capability-Modell (`pal/capabilities`):** Fähigkeiten werden als versionierte, benannte Capabilities mit Wert und
   Herkunft geführt, z. B. `kernel.vrf`, `kernel.nft.flowtable`, `frr.bgpd`, `frr.version`, `frr.rpki`,
   `tc.qdisc.cake`, `wireguard`, `keepalived.vrrpv3`, `netmgr.kind`. Der Agent meldet sie an den Controller.
4. **Nutzung:** Die Validierung prüft jede Konfiguration gegen die Capabilities des Zielrouters (REQ-CFG-007);
   Controller und UI zeigen nicht verfügbare Funktionen als „nicht verfügbar“ mit Grund an (REQ-OS-007).
   Auch der Agent validiert vor dem Apply erneut gegen die aktuelle Erkennung.
5. **Unterstützungsstatus** einer Distribution ist eine Projektentscheidung und steht in
   [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md); nicht gelistete Systeme werden erkannt, aber als
   „nicht unterstützt“ gekennzeichnet. Der Installer bricht dort ohne ausdrückliche Bestätigung ab.

## Begründung

- Fähigkeiten statt Annahmen (Leitprinzip P8 in [SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md)):
  Backports, Zusatzpakete und angepasste Kernel machen Versionsnummern als Proxy unzuverlässig.
- Adapter isolieren den Aufwand für neue Distributionen (REQ-OS-002) an einer Stelle.
- Ein Ansible-ähnlicher Ansatz würde Shell-Ausführung und eine zweite Laufzeit einführen und widerspricht
  Privilege Separation ([ADR-0013](ADR-0013-privilege-separation.md)).

## Vorteile

- Einheitliches Modell, gemischte Flotten im selben Controller.
- Klare Fehlermeldungen vor dem Apply statt Fehlern im Kernel.
- Testbar: Erkennung gegen Fixture-Dateisysteme (os-release, dpkg-Status) ohne echte Distribution.

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Capability-Explosion und inkonsistente Benennung. | Zentrale Registry mit Namenskonvention und Dokumentation in [PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md). |
| Fehlerhafte Erkennung führt zu falscher Ablehnung oder Zulassung. | Fixture-Tests pro Adapter; Labortests auf Debian 12/13 und Ubuntu 24.04 (M-3.5). |
| Capabilities ändern sich zur Laufzeit (Paket-Update, Modul entladen). | Periodische und ereignisgesteuerte Neuerkennung; Änderungen als Ereignis an den Controller. |
| Kompatibilität wird mit Erkennung verwechselt. | Erkennung ≠ Unterstützung; Unterstützung nur nach Tests (C-006). |

## Sicherheitsauswirkungen

- Erkennung erfolgt lesend und unprivilegiert im Agent; wo Root nötig ist (z. B. Lesen bestimmter Dateien), über eine
  definierte Helper-Operation.
- Externe Programme zur Erkennung (falls unvermeidlich) nur aus fester Allowlist mit absoluten Pfaden.
- Gemeldete Capabilities sind Router-Aussagen; der Controller vertraut ihnen nur für Validierung/UI, nicht für
  Autorisierungsentscheidungen.

## Auswirkungen auf Betrieb und Wartung

- Neue Distributionsversionen erfordern einen Adapter-Review und Labortests vor Freigabe.
- Betreiber sehen in der UI pro Router OS, Kernel, FRR-Version und Capabilities (Diagnose, Support).

## Revisionsbedingungen

- Aufnahme einer Distributionsfamilie mit grundlegend anderem Modell (z. B. Immutable/OSTree-Systeme).
- Adapter beginnen Fachlogik zu enthalten (Architekturerosion).

## Offene Punkte

- [OQ-017](../memory/OPEN_QUESTIONS.md#oq-017) Koordination mit Netzwerkmanagern · [OQ-022](../memory/OPEN_QUESTIONS.md#oq-022) Supportdauer Debian 12.

## Referenzen

- `os-release(5)`: https://www.freedesktop.org/software/systemd/man/latest/os-release.html
- Interne Dokumente: [PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md), [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md), [INSTALLER_DESIGN.md](../deployment/INSTALLER_DESIGN.md)
