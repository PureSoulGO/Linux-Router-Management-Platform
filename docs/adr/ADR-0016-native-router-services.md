# ADR-0016: Native systemd-Dienste statt privilegierter Container auf Routern

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `rp-agent`, `rp-helper`, FRR, keepalived, conntrackd, `rp-controller`, `rp-installer`, `rp-updater`, Paketierung |
| Verwandte ADRs | [ADR-0003](ADR-0003-linux-kernel-data-plane.md), [ADR-0008](ADR-0008-controller-agent-architecture.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0020](ADR-0020-packages-and-signed-updates.md), [ADR-0022](ADR-0022-agent-based-configuration-persistence.md) |
| Anforderungen | REQ-GEN-001, REQ-ARCH-006, REQ-ARCH-007, REQ-ARCH-008, REQ-INS-007, REQ-UPD-008, REQ-SEC-001 |

## Kontext

Router-Komponenten müssen den Netzwerkzustand des **Host**-Kernels verändern, vor allem anderen Diensten booten
und über Updates hinweg den Paketfluss nicht unterbrechen. Der Controller ist dagegen eine gewöhnliche
Webanwendung mit Datenbank und wird in Hosting-Umgebungen häufig per Docker bzw. Portainer betrieben.

## Problemstellung

Wie werden die Komponenten pro Installationsrolle ausgeführt: als native systemd-Dienste, in Containern oder in
einem Orchestrator?

## Betrachtete Alternativen

| Alternative | Bewertung |
|---|---|
| **Router-Komponenten nativ (systemd), Controller nativ oder per Docker Compose** | **Vorgeschlagen.** |
| Alles in privilegierten Containern (`--privileged`, `--network host`) | **Abgelehnt für Router.** Ein privilegierter Container mit Host-Netzwerk hat praktisch root-Rechte auf dem Host; die Isolation ist Schein. Zusätzlich: Abhängigkeit von Container-Runtime beim Boot, Image-Updates ersetzen Prozesse samt Zustand, Konflikte mit FRR/keepalived der Distribution. |
| Kubernetes (auch k3s) auf Routern | **Abgelehnt.** Erhebliche Komplexität, eigene Netzwerk- und iptables/nftables-Eingriffe (CNI, kube-proxy), Control Plane des Clusters wird Abhängigkeit des Routing-Betriebs. Widerspricht P1 und P7. |
| Controller nur nativ | Möglich, aber verfehlt verbreitete Betriebsgewohnheiten (Portainer). |

## Vorgeschlagene Entscheidung

1. **Rollen Standalone Router und Router Agent:** `rp-helper`, `rp-agent` und – im Standalone – `rp-controller`
   laufen als native systemd-Units aus DEB-Paketen ([ADR-0020](ADR-0020-packages-and-signed-updates.md)). FRR,
   keepalived und conntrackd werden aus Distributionspaketen bzw. dem offiziellen FRR-Repository als native
   Dienste genutzt ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)).
2. **Boot-Reihenfolge (Vorschlag):**
   `rp-helper.service` → `rp-agent.service` (wendet letzte confirmed-Revision an) →
   `frr.service`/`keepalived.service`/`conntrackd.service` (mit gerenderter, persistierter Konfiguration
   startfähig, auch wenn der Agent fehlschlägt). Die konkreten `After=`/`Wants=`-Beziehungen und das Verhältnis
   zu `network-online.target` und dem Netzwerkmanager der Distribution werden in M-1.5/M-3.1 festgelegt
   ([OQ-017](../memory/OPEN_QUESTIONS.md#oq-017)).
3. **Entkopplung:** FRR, keepalived und conntrackd sind **keine** Kindprozesse des Agents. Neustart, Absturz
   oder Update von Agent, Helper oder Controller beendet keinen Routing-Dienst (REQ-UPD-008).
   Paket-Maintainer-Skripte starten Routing-Dienste nicht automatisch neu.
4. **Rolle Management Controller:** `rp-controller` wahlweise
   - nativ (DEB-Paket, systemd-Unit, PostgreSQL der Distribution), oder
   - per **Docker Compose** (Datei unter `deploy/compose/`), **Portainer-kompatibel**: keine Build-Kontexte,
     nur signierte Images aus der Registry, Konfiguration über Umgebungsvariablen und Docker-Secrets,
     benannte Volumes, Healthchecks, Container laufen als non-root mit `read_only`-Root-Dateisystem und
     `cap_drop: [ALL]`. PostgreSQL und VictoriaMetrics als eigene Services im Compose-Stack.
   Details in [CONTROLLER_DEPLOYMENT.md](../deployment/CONTROLLER_DEPLOYMENT.md).
5. **Kein Container mit `privileged`, `network_mode: host` + `NET_ADMIN` für Plattformkomponenten.**
   Ein Containerbetrieb des Agents ist ausdrücklich nicht vorgesehen.

## Begründung

- **Kernel-Zugriff:** Der Agent-Pfad braucht ohnehin Host-Netzwerk und `CAP_NET_ADMIN`; ein Container bringt
  keine Isolation, nur zusätzliche Abhängigkeiten. systemd-Sandboxing ([ADR-0013](ADR-0013-privilege-separation.md))
  bietet gezieltere Härtung.
- **Boot-Reihenfolge:** Routing muss vor oder unabhängig von Container-Runtimes stehen; eine Runtime-Störung darf
  das Routing nicht verhindern (REQ-ARCH-007).
- **Updates ohne Routing-Neustart:** Paketbasierte Updates ersetzen nur die betroffenen Binaries; der
  Kernel-Zustand bleibt unberührt.
- **Controller:** Er ist nicht am Pakettransport beteiligt; Container bieten dort echte Vorteile
  (reproduzierbare Umgebung, einfache Updates, Portainer-Betrieb).

## Vorteile

- Einfache, transparente Prozessstruktur; journald-Logs ohne Umwege.
- Nutzung der Distribution für Kernel-nahe Komponenten und Sicherheitsupdates.
- Controller-Betrieb flexibel (nativ oder Container).

## Nachteile und Risiken

- Abhängigkeit von Paketversionen der Distribution (FRR-Versionen unterscheiden sich, siehe
  [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md)).
- Zwei Controller-Betriebsarten müssen getestet und dokumentiert werden.
- Ohne Container ist das Zurückrollen von Software auf Paketmechanismen angewiesen (REQ-UPD-006).

## Sicherheitsauswirkungen

- Keine Container-Escape-Fragestellung auf Routern, da keine privilegierten Container.
- systemd-Hardening und AppArmor/SELinux wirken direkt.
- Controller-Container: non-root, keine Capabilities, signierte Images (cosign), Secrets über Docker-Secrets
  ([ADR-0018](ADR-0018-secrets-management.md)).

## Auswirkungen auf Betrieb und Wartung

- Installer installiert und aktiviert Units, legt Benutzer an (REQ-INS-007); Deinstallation entfernt Units,
  ohne Data-Plane-Zustand zu verändern ([INSTALLER_DESIGN.md](../deployment/INSTALLER_DESIGN.md)).
- Reboot-Persistenz-Tests prüfen Boot ohne Controller (REQ-ARCH-007).
- Compose-Datei wird mit jeder Release-Version versioniert und signiert ausgeliefert.

## Revisionsbedingungen

- Eine unterstützte Zielplattform erlaubt keine nativen Pakete (z. B. immutable OS).
- Bedarf, den Agent auf Container-Hosts (z. B. als Netzwerkfunktion in Kubernetes) zu betreiben.
- systemd steht auf einer künftigen Zielplattform nicht zur Verfügung.

## Referenzen

- systemd.unit(5): https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html
- Docker Compose Specification: https://docs.docker.com/reference/compose-file/
- Docker Secrets in Compose: https://docs.docker.com/compose/how-tos/use-secrets/
- Portainer Stacks: https://docs.portainer.io/
- Docker Engine Security (privileged mode): https://docs.docker.com/engine/security/
