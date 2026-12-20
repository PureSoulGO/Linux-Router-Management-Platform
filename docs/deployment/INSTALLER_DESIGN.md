# Installer-Design

> **Status:** Entwurf (Phase 0). Basiert auf [ADR-0007](../adr/ADR-0007-platform-abstraction.md),
> [ADR-0013](../adr/ADR-0013-privilege-separation.md), [ADR-0016](../adr/ADR-0016-native-router-services.md) und
> [ADR-0020](../adr/ADR-0020-packages-and-signed-updates.md) (alle `Proposed`).
> Anforderungen: REQ-INS-001 … REQ-INS-012, REQ-OS-005 … REQ-OS-008, REQ-SEC-023, REQ-EXT-007.
>
> **Wichtig:** In Phase 0 wird **nichts** installiert. Dieses Dokument beschreibt den geplanten Ablauf. Der Installer
> entsteht ab M-1.5 und wird ausschließlich im isolierten Labor ([LAB_ENVIRONMENT.md](../development/LAB_ENVIRONMENT.md))
> erprobt. Keine der hier beschriebenen Eigenschaften gilt als getestet.

Verwandte Dokumente: [OS_COMPATIBILITY.md](OS_COMPATIBILITY.md) (Zielplattformen),
[PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md) (Erkennung, Capabilities),
[AGENT_SECURITY.md](../security/AGENT_SECURITY.md) (Enrollment), [UPDATE_STRATEGY.md](UPDATE_STRATEGY.md),
[BACKUP_RECOVERY.md](BACKUP_RECOVERY.md).

---

## 1. Grundsätze

| # | Grundsatz | Konsequenz |
|---|---|---|
| I1 | **Der Installer ändert keine Netzwerkkonfiguration.** | Keine Änderung an Interfaces, Adressen, Routen, netplan/ifupdown/NetworkManager/systemd-networkd-Dateien, DNS oder sysctl-Forwarding. Netzwerkänderungen erfolgen später ausschließlich über die Configuration Engine mit Commit Confirmed (REQ-OS-008, REQ-INS-012). |
| I2 | **Keine Firewall-Default-Drop-Regeln bei der Installation.** | Der Installer legt keine nftables-Tabellen mit `policy drop` an und verändert keine fremden Tabellen. Es wird nie `flush ruleset` ausgeführt ([ADR-0005](../adr/ADR-0005-nftables-firewall-engine.md)). |
| I3 | **Prüfen statt annehmen.** | Jeder Schritt prüft den Ist-Zustand, bevor er handelt, und überspringt bereits erfüllte Schritte (Idempotenz, REQ-INS-011). |
| I4 | **Erst sichern, dann ändern.** | Jede Datei, die der Installer ändert oder ersetzt, wird vorher gesichert (REQ-INS-005). |
| I5 | **Plan vor Ausführung.** | Der Installer zeigt einen vollständigen Plan und führt ihn erst nach Bestätigung aus. Nicht-interaktiv nur mit ausdrücklichem `--yes` *und* vorab erzeugter Plan-Datei (`--plan-file`), deren Hash beim Ausführen übereinstimmen muss. |
| I6 | **Keine Standardpasswörter, keine Secrets in Logs.** | Erst-Admin über einmaligen Setup-Code; Tokens nie auf der Kommandozeile (REQ-SEC-023). |
| I7 | **Kontrollierter Abbruch.** | Bricht ein Schritt fehl, werden die bereits ausgeführten Schritte in umgekehrter Reihenfolge kompensiert (Abschnitt 9). |

Der Installer besteht aus dem Go-Binary `rp-installer` (Orchestrierung, Preflight, Plan, Zustand) und **minimalen**
Maintainer-Skripten der DEB-Pakete (Benutzer anlegen, Unit-Dateien registrieren). Maintainer-Skripte sind
nicht-interaktiv, idempotent und starten keine Netzwerkänderungen. Alles, was Rückfragen oder Entscheidungen
erfordert, liegt in `rp-installer`, nicht in `postinst`.

## 2. Aufruf (Vorschlag)

```
rp-installer preflight --role <standalone|agent|controller>         # nur prüfen, nichts ändern
rp-installer plan      --role <rolle> [Optionen] --out plan.json    # Plan erzeugen
rp-installer apply     --plan plan.json                             # Plan ausführen (fragt nach)
rp-installer status                                                 # Zustand der letzten Installation
rp-installer health                                                 # Post-Install Health Check erneut ausführen
rp-installer uninstall [--remove-nft-tables] [--purge-data]         # siehe Abschnitt 8
```

Rollenspezifische Optionen (Beispiele, Namen provisorisch):

| Option | Rolle | Zweck |
|---|---|---|
| `--controller-url https://controller.example.net:9443` | agent | Controller-Endpunkt (gRPC/mTLS, Port 9443, C-008) |
| `--controller-ca-fingerprint sha256:<hex>` | agent | Pinning der Controller-CA beim Enrollment (kein Trust-on-First-Use) |
| `--bootstrap-token-file <pfad>` bzw. Eingabe über stdin | agent | Bootstrap-Token. **Nie** als Kommandozeilenargument (sichtbar in `ps` und Shell-History). |
| `--database external --database-dsn-file <pfad>` | controller | externes PostgreSQL statt lokaler Installation |
| `--listen 192.0.2.10:8443` | controller, standalone | Bind-Adresse der Web-UI/REST-API ([OQ-010](../memory/OPEN_QUESTIONS.md#oq-010)) |
| `--tls acme|selfsigned|provided` | controller, standalone | Quelle des Server-Zertifikats |

## 3. Ablauf in Phasen

```mermaid
flowchart TD
  P1[1 Preflight] --> P2[2 Plan anzeigen + bestätigen]
  P2 --> P3[3 Backup vorhandener Konfiguration]
  P3 --> P4[4 Paketquellen + Signaturen]
  P4 --> P5[5 Pakete installieren]
  P5 --> P6[6 Benutzer + Gruppen]
  P6 --> P7[7 Helper + systemd-Units]
  P7 --> P8[8 PKI/TLS]
  P8 --> P9[9 Erst-Admin / Setup-Code]
  P9 --> P10[10 Agent-Registrierung]
  P10 --> P11[11 Management-Netzwerk erfassen]
  P11 --> P12[12 Health Check]
  P12 --> P13[13 Installationsprotokoll abschließen]
  P3 -. Fehler .-> RB[Rollback der ausgeführten Schritte]
  P5 -. Fehler .-> RB
  P8 -. Fehler .-> RB
  P10 -. Fehler .-> RB
```

### 3.1 Phase 1 – Preflight (nur lesend)

Preflight ändert nichts am System. Ergebnis ist ein Bericht mit den Stufen `ok`, `warn`, `block`. Ein `block`
verhindert die Installation. Ein `warn` muss im Plan ausdrücklich bestätigt werden.

| Prüfung | Quelle (Beispiele) | `block`, wenn … | `warn`, wenn … |
|---|---|---|---|
| Betriebssystem | `/etc/os-release` (`ID`, `VERSION_ID`) | nicht in [OS_COMPATIBILITY.md](OS_COMPATIBILITY.md) gelistet | Version gelistet, aber als „eingeschränkt“ markiert |
| Architektur | `uname -m` bzw. `runtime.GOARCH` | weder amd64 noch arm64 (REQ-OS-003) | – |
| Kernel | `uname -r`, `/proc/config.gz` bzw. `/boot/config-*` | Mindestversion der Zielplattform unterschritten | Kernel-Features für einzelne Funktionen fehlen (→ Capabilities) |
| Kernel-Module | `/proc/modules`, `modinfo` (nur lesend, kein `modprobe`) | – | `nf_tables`, `vrf`, `wireguard`, `8021q`, `bonding` usw. nicht ladbar → Funktion wird als nicht verfügbar markiert (REQ-OS-007) |
| systemd | `systemctl --version` | kein systemd als PID 1 | Version unterstützt benötigte Hardening-Optionen nicht |
| Hardware | `/proc/cpuinfo`, `/proc/meminfo`, `statvfs` | RAM oder freier Speicher unter Mindestwert der Rolle | unter Empfehlung |
| Interfaces | Netlink (RTM_GETLINK/GETADDR/GETROUTE) | – | keine Default-Route, Interfaces ohne Treiberinformation |
| Netzwerkmanager | Dienste und Dateien von systemd-networkd, NetworkManager, netplan, ifupdown, cloud-init (REQ-OS-006) | – | mehrere aktive Manager; cloud-init mit Netzwerkverwaltung aktiv |
| Firewalls | `nft -j list tables` (nur lesend), iptables-legacy/-nft, ufw, firewalld | iptables-legacy mit Regeln **und** nftables-Betrieb gewünscht (Konflikt, Detail in Phase 1 klären) | fremde nftables-Tabellen, ufw/firewalld aktiv (REQ-INS-003) |
| Ports | `/proc/net/tcp*`, Netlink sock_diag | 8443/9443 belegt (Controller/Standalone) | – |
| Konflikte | Pakete/Dienste | anderer Router-Stack aktiv (z. B. eine VyOS-artige Verwaltung, bird, quagga) | FRR bereits mit eigener Konfiguration aktiv; keepalived bereits konfiguriert (REQ-INS-006) |
| Paketverwaltung | `dpkg --audit`, apt-Sperren | defekter Paketzustand, laufende apt-Prozesse | ausstehende Neustarts (`/run/reboot-required`) |
| Zeit | systemd-timesyncd/chrony-Status | – | Uhr nicht synchronisiert (TLS- und TOTP-Probleme) |
| MAC-Frameworks | AppArmor-/SELinux-Status | – | Profile für die Plattform nicht ladbar |
| SSH-Session | Umgebungsvariable `SSH_CONNECTION` | – | siehe Abschnitt 5 |

Die Erkennung nutzt dieselben PAL-Detektoren wie der Agent ([PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md)),
damit Installer und Laufzeit nicht zu unterschiedlichen Ergebnissen kommen.

### 3.2 Phase 2 – Plan anzeigen und bestätigen

Der Plan listet jeden Schritt mit Art (`create`, `modify`, `skip`), betroffenen Dateien, Paketen und Diensten,
erwarteten Auswirkungen und Kompensation. Alle `warn`-Befunde aus dem Preflight stehen am Anfang. Der Plan wird
als JSON gespeichert und mit SHA-256 im Installationsprotokoll referenziert. Die Bestätigung erfolgt interaktiv
(Eingabe von `yes`) oder über `--plan-file` + `--yes` (Abschnitt 1, I5).

### 3.3 Phase 3 – Backup vorhandener Konfiguration

Ziel: `/var/backups/router-platform/preinstall-<timestamp>/` (Zeitstempel UTC, `YYYYMMDDTHHMMSSZ`), Rechte `0700 root:root`.

Gesichert werden (sofern vorhanden), unabhängig davon, ob der Installer sie ändern will:

- `/etc/network/`, `/etc/netplan/`, `/etc/systemd/network/`, `/etc/NetworkManager/system-connections/` (enthält ggf. Secrets → Rechte beibehalten, Verzeichnis 0700)
- `/etc/frr/`, `/etc/keepalived/`, `/etc/conntrackd/`
- `/etc/nftables.conf` und ein Abbild `nft -j list ruleset`, `iptables-save`/`ip6tables-save`
- `/etc/sysctl.conf`, `/etc/sysctl.d/`, `/etc/modules-load.d/`
- `/etc/apt/sources.list`, `/etc/apt/sources.list.d/`
- Beobachteter Netzwerkzustand als JSON (Links, Adressen, Routen, Regeln) – nur zur Dokumentation

Zusätzlich: `MANIFEST.json` mit Pfad, Größe, Modus, Eigentümer und SHA-256 jeder Datei. Das Backup wird **nie**
automatisch gelöscht, auch nicht bei Uninstall (Abschnitt 8). Eine Verschlüsselung dieses lokalen Backups ist
nicht vorgesehen, weil es auf demselben Host liegt wie die Originale. Der Schutz erfolgt über Dateirechte.

### 3.4 Phase 4 – Paketquellen und Signaturen

- Der Repository-Schlüssel wird als Keyring nach `/usr/share/keyrings/router-platform-archive-keyring.gpg`
  geschrieben (Name provisorisch, [OQ-001](../memory/OPEN_QUESTIONS.md#oq-001)).
- Die Quelle wird mit `signed-by` an genau diesen Keyring gebunden, bevorzugt im deb822-Format:

```
# /etc/apt/sources.list.d/router-platform.sources  (Entwurf)
Types: deb
URIs: https://packages.example.com/router-platform
Suites: <codename>
Components: stable
Signed-By: /usr/share/keyrings/router-platform-archive-keyring.gpg
```

- Kein `apt-key`, kein Eintrag in `/etc/apt/trusted.gpg.d/` (der Schlüssel wäre sonst für alle Quellen gültig).
- Der Fingerprint des Schlüssels wird gegen einen im Installer einkompilierten Wert geprüft. Abweichung → `block`.
- Der Kanal (stable/beta/nightly) ist eine eigene Komponente bzw. Suite ([UPDATE_STRATEGY.md](UPDATE_STRATEGY.md)).
- Nach `apt-get update` prüft der Installer, dass das InRelease der Quelle gültig signiert ist.

### 3.5 Phase 5 – Pakete installieren

| Rolle | Pakete (provisorisch) | Abhängigkeiten aus der Distribution |
|---|---|---|
| Standalone | `router-platform-standalone` (zieht `-agent` und `-controller`) | nftables, optional frr, keepalived, conntrackd, wireguard-tools |
| Agent | `router-platform-agent` | wie oben |
| Controller | `router-platform-controller` | postgresql (nur bei lokaler DB), optional VictoriaMetrics (siehe [CONTROLLER_DEPLOYMENT.md](CONTROLLER_DEPLOYMENT.md)) |

- Installation mit `apt-get install --no-install-recommends` und festen Versionen aus dem Plan.
- Der Installer merkt sich, welche Pakete **neu** installiert wurden (Zustandsdatei), damit ein Rollback nur diese entfernt.
- FRR und keepalived werden installiert, aber **nicht** aktiviert oder umkonfiguriert. Eine bestehende FRR-Konfiguration
  wird nur nach Backup und ausdrücklichem Import übernommen ([ADR-0004](../adr/ADR-0004-frrouting-routing-engine.md)).
- Quelle der FRR-Pakete (Distribution oder FRR-Repository) ist offen ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)).

### 3.6 Phase 6 – Benutzer und Gruppen

| Objekt | Art | Zweck |
|---|---|---|
| `rp-agent` | Systembenutzer, ohne Login-Shell, ohne Home | Agent-Prozess |
| `rp-controller` | Systembenutzer, ohne Login-Shell | Controller-Prozess (REQ-SEC-018) |
| `rp-admin` | Gruppe | Zugriff auf `rpctl` → `/run/router-platform/agent.sock` (TB4) |

Der Installer fügt **niemanden** automatisch zu `rp-admin` hinzu. Der Plan schlägt optional den aufrufenden
Benutzer (`SUDO_USER`) vor; dies muss ausdrücklich bestätigt werden.

### 3.7 Phase 7 – Helper und systemd-Units

- Units `rp-helper.service`, `rp-agent.service`, `rp-controller.service` (je nach Rolle) aus dem Paket.
- `rp-helper` mit dem Hardening-Profil aus [PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md)
  (u. a. `CapabilityBoundingSet=CAP_NET_ADMIN CAP_NET_RAW …`, `NoNewPrivileges=yes`, `ProtectSystem=strict`,
  `RestrictAddressFamilies=AF_UNIX AF_NETLINK AF_INET AF_INET6`, `SystemCallFilter=`).
- Verzeichnisse nach C-007: `/etc/router-platform/` (0750 root:rp-agent bzw. rp-controller),
  `/var/lib/router-platform/` (0750), `/run/router-platform/` über `RuntimeDirectory=`.
- Der Installer prüft nach dem Start mit `systemd-analyze security` (nur Bericht, keine Bedingung in Phase 1),
  dass die Hardening-Optionen wirksam sind.
- **Startreihenfolge:** `rp-helper` vor `rp-agent`. Ein frisch installierter Agent hat **keine** confirmed-Revision
  und wendet deshalb nichts an. Er beobachtet nur (alle Interfaces `external`).

### 3.8 Phase 8 – PKI/TLS

| Rolle | Aktion |
|---|---|
| Controller | Intermediate-CA erzeugen oder importieren. Root-CA bevorzugt offline (Import eines signierten Intermediate); alternativ Erzeugung einer Root lokal mit deutlicher Warnung und Exportanweisung. Server-Zertifikat für 9443 aus dem Intermediate. Server-Zertifikat für 8443 per ACME, aus der eigenen CA oder aus bereitgestellter Datei. Bundle-Signaturschlüssel (Ed25519) getrennt vom TLS-Schlüssel erzeugen. |
| Agent | Schlüsselpaar ECDSA P-256 lokal erzeugen (verlässt den Host nie), CSR vorbereiten. CA-Fingerprint aus `--controller-ca-fingerprint` speichern. |
| Standalone | Server-Zertifikat für 8443 (selbstsigniert aus lokaler CA, ACME optional). Keine Agent-PKI nötig, da Local Mode über Unix-Socket. |

Private Schlüssel werden mit 0600 im Besitz des jeweiligen Dienstbenutzers abgelegt oder mit dem lokalen KEK
(systemd-creds, TPM2 falls vorhanden) geschützt ([SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md)).

### 3.9 Phase 9 – Erst-Admin ohne Standardpasswort

- Es wird **kein** Benutzer mit Passwort angelegt. Der Installer erzeugt einen **einmaligen Setup-Code**
  (Vorschlag: 128 Bit Zufall, Base32 mit Gruppierung, Gültigkeit 60 min, nur ein erfolgreicher Einsatz).
- Ausgabe **nur** auf dem Terminal des Installers (stdout, TTY). Nicht im Installationsprotokoll, nicht in journald,
  nicht in Dateien. Gespeichert wird nur ein Hash (SHA-256) mit Ablaufzeit.
- Mit dem Setup-Code startet der Ersteinrichtungsassistent (Abschnitt 7), in dem das erste `super_admin`-Konto mit
  Passwort (Argon2id) und verpflichtendem zweitem Faktor angelegt wird.
- Abgelaufen oder verloren: `rpctl setup new-code` (nur root bzw. `rp-admin`, lokal, auditiert).
- Rolle Agent: entfällt. Lokaler Zugriff erfolgt über `rpctl` und die Gruppe `rp-admin` (Notfallzugang, [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020)).

### 3.10 Phase 10 – Agent-Registrierung (nur Rolle Agent)

1. Bootstrap-Token aus Datei oder stdin lesen. Datei nach erfolgreichem Lesen nicht automatisch löschen, aber den Benutzer darauf hinweisen.
2. Verbindung zu `--controller-url` aufbauen. Das Serverzertifikat muss zur gepinnten CA passen. Sonst Abbruch.
3. CSR (URI-SAN `urn:rp:router:<router-uuid>`) mit dem Token senden. Der Controller prüft Token (einmalig, TTL 24 h, an Router-ID gebunden) und signiert.
4. Zertifikat speichern, Token verwerfen (nur der Controller speichert dessen Hash).
5. Fehlschlag (Token abgelaufen, Controller nicht erreichbar): Die Installation gilt als **teilweise** abgeschlossen. Der Agent läuft autonom ohne Controller. Die Registrierung kann mit `rpctl enroll` nachgeholt werden. Es gibt keinen Rollback der übrigen Schritte.

Details: [AGENT_SECURITY.md](../security/AGENT_SECURITY.md), [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md).

### 3.11 Phase 11 – Management-Netzwerk erfassen

Der Installer **erfasst** das Management-Netzwerk, ändert es aber nicht (I1):

- Management-Interface = Interface der aktuellen SSH-Session (Abschnitt 5) bzw. das Interface der Default-Route, vom Benutzer im Plan bestätigt.
- Es wird mit Ownership `external` und der Markierung `management: true` im Agent-Zustand hinterlegt.
- Diese Markierung bewirkt, dass spätere Änderungen, die das Interface oder seinen Zugang betreffen, Warnungen und Commit Confirmed erzwingen (REQ-FW-010).
- Optional erfasst der Installer eine Management-IP-Allowlist (REQ-SEC-010) als **Vorschlag** für die spätere Konfiguration. Sie wird nicht als Firewall-Regel aktiviert (I2).

### 3.12 Phase 12 – Health Check

Siehe Abschnitt 6.

### 3.13 Phase 13 – Installationsprotokoll abschließen

Siehe Abschnitt 4.2.

## 4. Idempotenz, Zustandsdatei und Protokoll

### 4.1 Zustandsdatei

`/var/lib/router-platform/installer/state.json` (0600 root:root), atomar geschrieben (temporäre Datei + `rename`, `fsync`).

| Feld | Inhalt |
|---|---|
| `schema_version` | Version des Zustandsformats |
| `installer_version`, `role` | Version und Rolle |
| `plan_sha256` | Hash des ausgeführten Plans |
| `steps[]` | je Schritt: `id`, `status` (`pending`, `done`, `skipped`, `failed`, `compensated`), Zeitstempel, `artifacts` (angelegte Dateien, neu installierte Pakete, Benutzer), `backup_ref` |
| `backup_dir` | Pfad des Preinstall-Backups |

Wiederholbarkeit:

- Jeder Schritt hat eine **Prüffunktion** (Ist-Zustand erfüllt Soll?) und eine **Aktion**. Erfüllt → `skipped`.
- Ein erneuter Lauf nach Abbruch setzt beim ersten nicht erledigten Schritt fort, prüft aber auch erledigte Schritte erneut (das System kann sich zwischenzeitlich verändert haben).
- Ein zweiter vollständiger Lauf auf einem korrekt installierten System erzeugt einen Plan nur mit `skip`-Schritten. Das ist ein Testfall der Installer-Tests ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).
- Gleichzeitige Läufe werden durch eine Sperrdatei (`flock` auf `/run/router-platform/installer.lock`) verhindert.

### 4.2 Installationsprotokoll

| Eigenschaft | Festlegung (Vorschlag) |
|---|---|
| Ort | `/var/lib/router-platform/installer/install-<timestamp>.jsonl` (0600 root:root) und zusätzlich journald (`SYSLOG_IDENTIFIER=rp-installer`) |
| Format | JSON Lines, ein Ereignis pro Zeile: `ts`, `level`, `step`, `event`, `msg`, `details` |
| Inhalt | Preflight-Befunde, Plan-Hash, jede Aktion mit Ergebnis, geänderte Dateien mit Hash vorher/nachher, Paketversionen, Dauer, Health-Check-Ergebnis |
| **Keine Secrets** | Setup-Code, Bootstrap-Token, private Schlüssel, DB-Passwörter erscheinen nie. Felder mit Secret-Bezug werden als `***` maskiert. Ein Test prüft das Protokoll auf bekannte Testgeheimnisse. |
| Aufbewahrung | Wird nicht automatisch gelöscht, bleibt bei Uninstall erhalten. |

## 5. Schutz von Management-Interface und SSH

| Maßnahme | Beschreibung |
|---|---|
| Grundregel | Der Installer ändert keine Netzwerkkonfiguration und keine Firewall-Policy (I1, I2). |
| SSH-Erkennung | Ist `SSH_CONNECTION` gesetzt (`<client-ip> <client-port> <server-ip> <server-port>`), ermittelt der Installer über Netlink das Interface zur `server-ip`. Wird `sudo` genutzt, prüft er zusätzlich `SUDO_USER` und die Prozess-Vorfahren, da `sudo` Umgebungsvariablen entfernen kann. |
| Warnung | Im Plan erscheint eine deutlich hervorgehobene Warnung: „Diese Installation läuft über SSH auf Interface X (192.0.2.10). Das Interface wird als Management-Interface `external` markiert und vom Installer nicht verändert.“ |
| Ownership | Management-Interface bleibt `external`. Eine Übernahme als `managed` geht später nur explizit und mit Commit Confirmed ([PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md), [OQ-017](../memory/OPEN_QUESTIONS.md#oq-017)). |
| Dienste | `sshd` wird nicht neu gestartet oder umkonfiguriert. Netzwerkdienste (networkd, NetworkManager) werden nicht neu gestartet. |
| Konsole empfohlen | Bei Installation über SSH wird empfohlen, eine zweite Sitzung oder Out-of-Band-Zugang (IPMI, serielle Konsole, Proxmox-Konsole) bereitzuhalten. |
| Sessions | Der Installer läuft vorzugsweise in `tmux`/`screen` bzw. erkennt SIGHUP und schreibt den Zustand konsistent, bevor er sich beendet. |

## 6. Post-Install Health Check

`rp-installer health` (auch einzeln aufrufbar). Ergebnis je Punkt `pass`/`warn`/`fail`, im Protokoll gespeichert.

| # | Prüfung | Rolle |
|---|---|---|
| H-01 | Dienste aktiv: `rp-helper`, `rp-agent` bzw. `rp-controller` | alle |
| H-02 | Dienste laufen als vorgesehene Benutzer (nicht root, außer `rp-helper`) | alle |
| H-03 | Sockets existieren mit korrekten Rechten (`helper.sock` 0660 root:rp-agent, `agent.sock` Gruppe `rp-admin`) | Agent, Standalone |
| H-04 | Helper lehnt Verbindungen fremder UIDs ab (Negativtest über SO_PEERCRED) | Agent, Standalone |
| H-05 | Agent-Datenbank (SQLite) öffnet, Schema-Version aktuell, Integritätsprüfung ok | Agent, Standalone |
| H-06 | Capability-Bericht erzeugt, nicht verfügbare Funktionen aufgelistet | Agent, Standalone |
| H-07 | Netzwerkzustand unverändert: Vergleich Links/Adressen/Routen mit dem Abbild aus Phase 3 | Agent, Standalone |
| H-08 | Fremde nftables-Tabellen unverändert, keine `rp_`-Tabelle mit Drop-Policy | Agent, Standalone |
| H-09 | Controller erreichbar, mTLS-Handshake erfolgreich, Heartbeat empfangen | Agent |
| H-10 | Zertifikatslaufzeiten plausibel, Uhrzeit synchronisiert | alle |
| H-11 | HTTPS auf 8443 antwortet, TLS 1.3, Zertifikat passt zum Hostnamen | Controller, Standalone |
| H-12 | Datenbankverbindung, Migrationen vollständig | Controller, Standalone |
| H-13 | APT-Quelle mit `signed-by` und gültiger Signatur | alle |
| H-14 | Audit-Kette initialisiert, erstes Ereignis „installation completed“ vorhanden | alle |
| H-15 | Preinstall-Backup vorhanden, Manifest-Hashes stimmen | alle |

## 7. Grafischer Ersteinrichtungsassistent

Nur Rollen **Standalone** und **Controller** (der Agent hat keine Web-UI). Gestaltung und Bildschirme:
[UX_SPECIFICATION.md](../frontend/UX_SPECIFICATION.md). Der Assistent ist bis zur Fertigstellung nur über den
Setup-Code erreichbar; danach ist der Endpunkt dauerhaft deaktiviert.

| Schritt | Inhalt |
|---|---|
| W1 | Setup-Code eingeben (Rate-Limit, Sperre nach Fehlversuchen) |
| W2 | Erstes `super_admin`-Konto: Benutzername, Passwort (Mindestlänge, Prüfung gegen bekannte kompromittierte Passwörter optional), TOTP-Einrichtung verpflichtend, Passkey optional (ab M-6.1) |
| W3 | Systemidentität: Name, Standort, Zeitzone, Sprache (de/en) |
| W4 | TLS: Zertifikat prüfen bzw. ACME einrichten, CA-Fingerprint anzeigen (Controller: für Agent-Enrollment benötigt) |
| W5 | Systemübersicht: erkannte OS-/Kernel-Daten, Capabilities, Netzwerkmanager, Firewalls (nur Anzeige) |
| W6 | Interfaces: Liste mit Ownership; Management-Interface als `external` markiert und gesperrt. Keine Änderung im Assistenten. |
| W7 | Optionaler Import bestehender FRR-/nftables-Konfiguration als **Candidate** (nicht angewendet) |
| W8 | Backups und Benachrichtigungen (Ziel, Empfänger), optional |
| W9 | Controller: erstes Bootstrap-Token für einen Router erzeugen (einmalige Anzeige); Standalone: entfällt |
| W10 | Zusammenfassung, Abschluss, Audit-Eintrag |

## 8. Rollenunterschiede (Übersicht)

| Aspekt | Standalone | Agent | Controller |
|---|---|---|---|
| Pakete | `router-platform-standalone` | `router-platform-agent` | `router-platform-controller` |
| Dienste | helper, agent, controller (Local Mode) | helper, agent | controller (+ PostgreSQL lokal oder extern) |
| Datenbank | SQLite (Agent + Controller, [OQ-003](../memory/OPEN_QUESTIONS.md#oq-003)) | SQLite | PostgreSQL |
| Offene Ports | 8443 (Web/API) | keine eingehenden Management-Ports | 8443, 9443 |
| PKI | lokales Server-Zertifikat | Agent-Schlüssel + CSR, CA-Pinning | Intermediate-CA, Server-Zertifikate, Bundle-Signaturschlüssel |
| Erst-Admin | Setup-Code + Assistent | entfällt (lokal `rpctl`) | Setup-Code + Assistent |
| Registrierung | entfällt | Bootstrap-Token | erzeugt Bootstrap-Tokens |
| Management-Interface-Schutz | ja | ja | ja (Host-Netzwerk bleibt unverändert) |
| Routing-Dienste | FRR/keepalived installiert, nicht aktiviert | wie Standalone | keine |
| Alternative | – | – | Docker Compose, siehe [CONTROLLER_DEPLOYMENT.md](CONTROLLER_DEPLOYMENT.md) |

## 9. Recovery bei Abbruch

Jeder Schritt definiert eine Kompensation. Bei Fehler oder Abbruch (SIGINT, SIGTERM) werden die Schritte mit
Status `done` in umgekehrter Reihenfolge kompensiert:

| Schritt | Kompensation |
|---|---|
| Backup | keine (Backup bleibt erhalten) |
| Paketquelle | Quelldatei und Keyring entfernen, falls vom Installer angelegt |
| Pakete | nur die im Zustand als **neu installiert** vermerkten Pakete entfernen (`apt-get remove`, kein `purge` von Fremdpaketen) |
| Benutzer/Gruppen | nur selbst angelegte entfernen, wenn keine Dateien mehr gehören |
| Units | Dienste stoppen, deaktivieren |
| PKI | erzeugte Schlüssel sicher löschen; importierte Dateien unangetastet |
| Geänderte Dateien | aus dem Preinstall-Backup wiederherstellen und Hash prüfen |

Schlägt eine Kompensation fehl, stoppt der Installer, markiert den Zustand `failed` und gibt eine
schrittweise manuelle Anleitung mit Verweis auf das Backup aus. Da der Installer keine Netzwerkkonfiguration
ändert (I1), kann ein Abbruch das Routing nicht unterbrechen.

## 10. Uninstall

`rp-installer uninstall` (bzw. `apt-get remove` für die Pakete; `rp-installer` wird empfohlen, weil es zusätzlich prüft und protokolliert).

| Schritt | Standardverhalten | Option |
|---|---|---|
| 1. Preflight | Warnt, wenn eine Revision `pending-confirm` ist oder ein Apply läuft (dann Abbruch). | – |
| 2. Dienste stoppen | `rp-agent`, `rp-helper`, `rp-controller` stoppen und deaktivieren. **Kernel-Zustand bleibt unverändert** (Interfaces, Adressen, Routen, nftables). | – |
| 3. FRR, keepalived, conntrackd | Werden **nicht** gestoppt oder deinstalliert. Ihre gerenderten Konfigurationsdateien bleiben, damit Routing und VRRP weiterlaufen. | – |
| 4. Eigene nftables-Tabellen | Bleiben standardmäßig bestehen (Entfernen ändert das Filterverhalten). | `--remove-nft-tables`: entfernt nur `rp_*`-Tabellen nach Anzeige der Auswirkungen und ausdrücklicher Bestätigung. |
| 5. Pakete | `apt-get remove` der Plattformpakete | `--purge-data`: entfernt `/etc/router-platform/` und `/var/lib/router-platform/` **nach** Export der Revisionen nach `/var/backups/router-platform/uninstall-<timestamp>/` |
| 6. Backups | `/var/backups/router-platform/` wird **nie** gelöscht | – |
| 7. Paketquelle | bleibt | `--remove-repo` |
| 8. Abschluss | Protokoll + Hinweis | – |

**Wichtige Warnung (wird angezeigt):** Interfaces mit Ownership `managed` wurden durch den Agent konfiguriert,
nicht durch den Netzwerkmanager der Distribution. Ihr Zustand bleibt nach dem Uninstall bis zum nächsten Neustart
erhalten, wird danach aber **nicht** wiederhergestellt. Der Uninstall listet diese Interfaces auf. Ein Export in
das Format des Distributions-Netzwerkmanagers ist eine mögliche spätere Erweiterung (Phase 6 oder später).
Jede Aktion, die Routing unterbrechen könnte, erfordert eine ausdrückliche Bestätigung.

Controller-Uninstall: Datenbank und Volumes werden nur mit `--purge-data` und nach einem abschließenden Backup entfernt.

## 11. Offline- und Air-Gapped-Modus (spätere Erweiterung, REQ-EXT-007)

Nicht Teil von Phase 1. Vorgesehener Ansatz:

- **Signiertes Offline-Bundle** je Version, Distribution und Architektur: DEB-Pakete inkl. Abhängigkeiten, Repository-Metadaten, SBOM, Signaturen (cosign) und Checksummen. Der Installer prüft die Signatur gegen den einkompilierten Schlüssel, bevor etwas installiert wird.
- **Lokaler Mirror** (z. B. per `aptly` oder `reprepro`, Recherchestand 2026-12, nicht verifiziert) mit gespiegelter, original signierter Quelle; `signed-by` bleibt identisch.
- Kein ACME im Air-Gap: Zertifikate aus eigener CA.
- Updates erfolgen über neue Bundles; der Updater ([UPDATE_STRATEGY.md](UPDATE_STRATEGY.md)) unterstützt dann eine lokale Quelle.

## 12. Tests (Planung)

Installer-Tests laufen in Wegwerf-VMs des Labors (Debian 13, Debian 12, Ubuntu 24.04), nicht auf produktiven Systemen:
Neuinstallation je Rolle, Wiederholung (Idempotenz), Abbruch in jedem Schritt mit Rollback, Installation über SSH
mit Prüfung, dass die Sitzung erhalten bleibt, Vorhandensein fremder nftables-Tabellen und FRR-Konfiguration,
Uninstall mit und ohne Optionen, Prüfung des Protokolls auf Secrets. Details: [TEST_STRATEGY.md](../development/TEST_STRATEGY.md).
