# CLI (`rpctl`)

> **Status:** Entwurf (Phase 0). Basiert auf ADR-0008, ADR-0009, ADR-0013 und ADR-0017 (alle `Proposed`).
> Binary-Name provisorisch (C-003, [OQ-001](../memory/OPEN_QUESTIONS.md#oq-001)). Notfallzugang:
> [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020).
> **Anforderungen:** REQ-SEC-019, REQ-SEC-021, REQ-API-002, REQ-CFG-008 bis REQ-CFG-013.
> **Umsetzung:** M-1.5 (Grundgerüst, `system`, `agent enroll`, `audit verify`); Konfigurationskommandos Phase 2.

`rpctl` ist die Kommandozeile der Plattform für Administration, Automatisierung und den **Notfallzugang ohne
Controller**. Die CLI enthält **keine eigene Fachlogik**: Validierung, Diff, Commit, Rollback und Autorisierung
finden immer im Agent bzw. Controller statt. Die CLI ruft dieselben APIs auf wie Web-UI und Integrationen.
Einzige lokale Logik: Argument-Parsing, Pfad-Vervollständigung anhand des eingebetteten Schemas, Darstellung.

## 1. Betriebsmodi

| Aspekt | Lokal | Remote |
|---|---|---|
| Ziel | `rp-agent` über `/run/router-platform/agent.sock` | `rp-controller` über REST `/api/v1` (HTTPS, Port 8443) |
| Protokoll | Agent-API (gRPC über Unix-Socket, [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md)) | REST ([API_DESIGN.md](../api/API_DESIGN.md)) |
| Authentisierung | `SO_PEERCRED` des Sockets: nur `root` oder Mitglieder der Gruppe `rp-admin` (TB4) | API-Token (`Authorization: Bearer rpt_…`) mit Scopes |
| Autorisierung | Mitgliedschaft `rp-admin` = volle lokale Rechte am Router (Vorschlag; ein Lese-Gruppenrecht ist offen, [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020)) | RBAC des Controllers (Rolle × Scope) |
| Reichweite | genau der lokale Router | alle Router, auf die der Token Rechte hat (`--router` erforderlich) |
| Verfügbarkeit | ohne Controller, ohne Netzwerk | benötigt Controller |
| Audit | Agent schreibt `local_audit` mit UID, Benutzername und PID; Weiterleitung über die Outbox | Controller-Audit (jeder schreibende Aufruf, REQ-API-011) |

**Moduswahl:** `--local` bzw. `--remote <profil>` explizit; ohne Angabe gilt das Standardprofil aus der
Profil-Datei. Existiert kein Profil und ist `agent.sock` vorhanden, wird der lokale Modus verwendet. Die CLI zeigt
den aktiven Modus und das Ziel bei jedem schreibenden Kommando an.

**Lokaler Modus auf einem verwalteten Router:** Schreibende Konfigurationskommandos verlangen `--emergency` und
einen Kommentar. Die CLI weist darauf hin, dass ausstehende Deployments mit veralteter `base_revision` danach in
`conflict` gehen ([MULTI_ROUTER.md](MULTI_ROUTER.md)). Lesende Kommandos sind ohne Einschränkung möglich.

**Standalone Router:** Beide Modi stehen zur Verfügung. Remote gegen den lokalen Controller (Local Mode) ist der
Regelfall; der lokale Agent-Modus ist der Notfallweg, falls `rp-controller` nicht läuft.

## 2. Kommandostruktur

Allgemeine Form: `rpctl [globale Optionen] <bereich> <kommando> [argumente] [optionen]`

### 2.1 Globale Optionen

| Option | Bedeutung |
|---|---|
| `--local` / `--remote <profil>` | Modus und Ziel |
| `--router <name\|uuid>` | Zielrouter (remote; lokal implizit) |
| `-o, --output table\|json\|yaml` | Ausgabeformat |
| `--no-color` | keine Farben (auch über `NO_COLOR`) |
| `-y, --yes` | Bestätigungsabfragen beantworten (siehe Abschnitt 5) |
| `--timeout <dauer>` | Zeitlimit für die Anfrage bzw. das Warten auf Jobs |
| `--request-id` | zeigt die Request-ID jeder Anfrage an (Fehlersuche) |

### 2.2 Konfiguration (`rpctl config`)

| Kommando | Funktion | API-Entsprechung (Prinzip) |
|---|---|---|
| `config show [pfad] [--revision n\|--candidate\|--running\|--confirmed]` | Konfiguration bzw. Teilbaum anzeigen (Secrets `***`) | GET Konfiguration/Revision |
| `config edit [pfad]` | Candidate (bzw. Teilbaum) als YAML in `$EDITOR`; nach dem Speichern wird das Changeset berechnet und validiert; bei Fehlern erneut öffnen mit Fehlerkommentaren am Pfad | Changeset-Operationen + Validate |
| `config set <pfad…> <wert>` | Wert setzen, z. B. `rpctl config set interfaces eth1 mtu 9000` | Changeset `set` |
| `config set --path /interfaces/eth1/mtu --value 9000` | gleiche Operation mit JSON Pointer (für Skripte) | Changeset `set` |
| `config set <pfad…> --secret-stdin` | Secret-Feld aus stdin bzw. verdecktem Prompt | Changeset `set` |
| `config delete <pfad…>` | Objekt oder Wert löschen | Changeset `delete` |
| `config rename <pfad…> <neuer-name>` | Objekt umbenennen inkl. Referenzen | Changeset `rename` |
| `config load <datei> [--merge\|--replace]` | Dokument bzw. Teilbaum aus Datei in den Candidate | Changeset `replace` |
| `config diff [--against running\|confirmed\|<n>] [--artifacts]` | Modell-Diff (Standard) bzw. Artefakt-Diff | Diff |
| `config validate` | alle Validierungsstufen | Validate |
| `config dry-run` | Validierung, Plan, Artefakt-Diff, Disruptionsklassen | Dry Run |
| `config commit -m <kommentar> [--ticket <ref>] [--confirm [dauer]] [--ack <code>…]` | Commit; `--confirm` ohne Wert = 5m, erlaubt 1m–60m | Commit (`If-Match`) |
| `config confirm` | `pending-confirm` bestätigen | Confirm |
| `config confirm --extend <dauer>` | Frist verlängern | Extend |
| `config confirm --cancel` | sofortiger Rollback | Cancel |
| `config rollback [--to <n>] [--confirm [dauer]] -m <kommentar>` | Rollback als neue Revision (Standard: auf `confirmed`) | Rollback |
| `config session list\|new\|switch <id>\|discard` | Candidate-Sessions verwalten | Changesets |
| `config rebase` | eigenes Changeset auf die aktuelle Revision anwenden | Rebase |
| `config revisions [--limit n]` / `config revision show <n>` | Revisionshistorie (Nummer, Hash, Autor, Quelle, Kommentar, Ticket, Ergebnis) | Revisions |
| `config status` | Engine-Zustand, `running`/`confirmed`, Restzeit einer Confirm-Frist, Drift | Status |

Pfade werden wie im Konfigurationsmodell geschrieben ([DATA_MODEL.md](DATA_MODEL.md)): Segmente durch Leerzeichen
getrennt (`interfaces bond0.100 vrf`) oder als JSON Pointer mit `--path`. Weil Namen Punkte enthalten
(`bond0.100`), gibt es **keine** Punktnotation. Der letzte Parameter ist der Wert; welche Segmente Pfad und welche
Wert sind, ergibt sich aus dem Schema.

### 2.3 Betriebsdaten (`rpctl show`)

Nur lesend; große Ergebnisse werden serverseitig paginiert (`--limit`, `--cursor`, `--all` mit Warnung).

| Kommando | Inhalt |
|---|---|
| `show interfaces [name] [--stats]` | Status, MTU, Adressen, Ownership, Zähler |
| `show addresses` | Adressen je Interface und VRF |
| `show routes [--vrf v] [--prefix p] [--protocol p]` | RIB/FIB-Auszug (dynamische Daten, paginiert) |
| `show bgp summary\|neighbors [n]\|routes [--neighbor n] [--received\|--advertised]` | BGP |
| `show ospf neighbors\|interfaces\|database`, `show ospf6 …` | OSPF |
| `show bfd peers`, `show rpki cache\|roa [--prefix p]` | BFD, RPKI |
| `show firewall rules [--zone z] [--counters]`, `show firewall foreign-tables` | Firewall inkl. fremder nftables-Tabellen (nur lesend) |
| `show nat rules`, `show conntrack [--filter …]` | NAT, conntrack (paginiert, gefiltert) |
| `show vrrp`, `show ha` | HA-Status |
| `show wireguard [name]`, `show tunnels` | Tunnel (ohne Private Keys) |
| `show drift [--open]` | Drift-Ereignisse |

### 2.4 System, Agent, Audit, Backup

| Kommando | Funktion | Modus |
|---|---|---|
| `system status` | Version, Rolle, Engine-Zustand, Controller-Verbindung, Dienste (FRR, keepalived), Zertifikatslaufzeit | beide |
| `system capabilities [--json]` | Capability-Snapshot (OS, Kernel, Module, FRR-Version, Netzwerkmanager) | beide |
| `system health` | Health Check (wie nach Installation) | beide |
| `system recover` | Recovery aus `rollback_failed`/`degraded` anstoßen (Rollback-/Recovery-Transaktion) | lokal; remote mit Rolle `network_admin` |
| `drift adopt <id>…` / `drift restore <id>…` / `drift ack <id>…` | Drift als Candidate übernehmen, Soll wiederherstellen, quittieren | beide |
| `agent enroll --controller <url> --token-file <datei>\|--token-stdin [--ca-fingerprint sha256:…]` | Enrollment; der Agent erzeugt Schlüssel und CSR, die CLI übergibt nur Parameter | lokal |
| `agent status` | Verbindung, Heartbeat, Outbox-Füllstand | lokal |
| `agent wipe` | Agent-Schlüssel, Zertifikate, Datenbank und gerenderte Artefakte mit Secrets löschen (Außerbetriebnahme, [AGENT_SECURITY.md](../security/AGENT_SECURITY.md)); doppelte Bestätigung | lokal |
| `agent freeze` / `agent unfreeze` | Lokaler „Management-Freeze": Der Agent nimmt vom Controller keine Deployments mehr an, bis lokal aufgehoben ([DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md), Szenario kompromittierter Controller; Vorschlag) | lokal |
| `setup new-code` | Neuen einmaligen Setup-Code für den Erst-Admin erzeugen ([AUTHENTICATION.md](../security/AUTHENTICATION.md)) | lokal (Controller-Host) |
| `store verify` / `store restore --from <export>` / `store resync` | Integrität des lokalen Agent-Speichers prüfen, aus lokalem Export wiederherstellen bzw. Revisionen vom Controller neu abrufen ([BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md)) | lokal |
| `helper ping` | Diagnose der Helper-Verbindung (nur root; Vorschlag) | lokal |
| `audit list [--since t] [--actor a] [--action x]` | Audit-Einträge | beide |
| `audit verify [--from seq] [--to seq] [--checkpoint id]` | Hash-Kette und Checkpoint-Signaturen prüfen; Ergebnis mit erster fehlerhafter Sequenz | beide |
| `backup create [--kind router_config\|controller_db]`, `backup list`, `backup show <id>`, `backup verify <id>`, `backup restore <id> [--interface-map datei]` | Backups | remote (zentral); lokal: Export/Import des Agent-Zustands |
| `deployments list\|show <id>\|cancel <id>`, `jobs show <id>\|wait <id>` | Deployments und asynchrone Jobs | remote |
| `profile add\|list\|use\|remove` | Remote-Profile (URL, CA, Token-Datei) | – |
| `completion bash\|zsh\|fish` | Shell-Completion-Skript ausgeben | – |
| `version` | Version von CLI und Gegenstelle, Kompatibilität | beide |

## 3. Ausgabeformate

- `table` (Standard auf einem Terminal): menschenlesbar, gekürzte Spalten, Statusfarben nur bei TTY.
- `json`: entspricht der API-Darstellung der Ressource (stabil innerhalb einer API-Major-Version); Listen als
  `{ "items": [...], "next_cursor": "..." }`. Geeignet für `jq`.
- `yaml`: wie `json`; `config show -o yaml` ist wieder als `config load` verwendbar (Secrets als `***`, die beim
  Laden den bestehenden Wert behalten, siehe [DATA_MODEL.md](DATA_MODEL.md)).
- Diffs: unified diff mit Farben bei TTY; `-o json` liefert den strukturierten Diff.
- Fehler gehen nach **stderr**: bei `table` als lesbarer Text mit Code, Pfad und Request-ID; bei `json` das
  `application/problem+json`-Dokument unverändert.
- Ausgabe von Fortschritt (Jobs, Apply) nur bei TTY; `--quiet` unterdrückt sie.

## 4. Exit-Codes

| Code | Bedeutung |
|---|---|
| 0 | Erfolg (bei `commit --confirm`: angewendet, Bestätigung ausstehend; Status in der Ausgabe) |
| 1 | allgemeiner bzw. unerwarteter Fehler |
| 2 | Aufruffehler (Syntax, unbekannte Option, fehlende Bestätigung im nicht-interaktiven Modus) |
| 3 | Validierung fehlgeschlagen (Fehler oder nicht quittierte Warnungen) |
| 4 | Konflikt: `base_revision` veraltet, `pending-confirm` aktiv, Deployment `conflict` |
| 5 | Authentisierung oder Autorisierung verweigert |
| 6 | Objekt nicht gefunden |
| 7 | Gegenstelle nicht erreichbar (Socket, Controller, Router offline) |
| 8 | Zeitlimit überschritten (Ergebnis unbekannt; Status mit `config status` bzw. `jobs show` prüfen) |
| 10 | Anwendung fehlgeschlagen, auf vorherige Revision zurückgesetzt (`apply_failed`, `rolled_back`) |
| 11 | kritischer Engine-Zustand (`rollback_failed`, `degraded`) |
| 12 | Audit-Verifikation fehlgeschlagen |
| 130 | durch Benutzer abgebrochen (SIGINT) |

Die Codes sind Teil der stabilen CLI-Schnittstelle; Änderungen nur mit Major-Version.

## 5. Sicherheit

| Thema | Regel |
|---|---|
| Keine Secrets in argv | Secrets, Bootstrap-Tokens und API-Tokens werden **nie** als Kommandozeilenargument angenommen (sichtbar in `ps`, `/proc`, Shell-Historie). Eingabe über verdeckten Prompt, `--…-stdin` oder `--…-file`. Ein Argument, das wie ein Token (`rpt_…`) aussieht, wird abgelehnt. |
| Token-Ablage | Profil-Datei `~/.config/rpctl/config.yaml` verweist auf eine Token-Datei. Die CLI verweigert Dateien, die für Gruppe oder andere lesbar sind (wie SSH). `RPCTL_TOKEN` als Umgebungsvariable ist für CI zulässig und wird dokumentiert, aber nicht empfohlen. |
| TLS | Remote nur HTTPS; Prüfung gegen System-CAs oder die im Profil hinterlegte CA bzw. deren Fingerabdruck. Kein Schalter zum Abschalten der Zertifikatsprüfung. |
| Bestätigungsabfragen | Vor gefährlichen Aktionen zeigt die CLI Zusammenfassung, Disruptionsklassen und Policy-Warnungen und fragt nach: Commit mit Lockout-Risiko oder Ownership-Übernahme, Rollback, `confirm --cancel`, `system recover`, `backup restore`, Löschen von BGP-Nachbarn, Interfaces oder Firewall-Policies, `--emergency`. Im nicht-interaktiven Betrieb ohne `--yes` bricht die CLI mit Exit-Code 2 ab. `--yes` ersetzt **keine** Policy: Erzwungenes Commit Confirmed bleibt erzwungen. |
| Keine Shell | Die CLI führt keine Benutzereingaben als Shell-Befehle aus (REQ-SEC-019). `$EDITOR` wird ohne Shell mit der temporären Datei als einzigem Argument gestartet; die Datei liegt in einem 0700-Verzeichnis und wird danach gelöscht. |
| Audit lokaler Aktionen | Jede schreibende lokale Aktion wird im Agent mit UID, Benutzername, PID, Kommando-Zusammenfassung (ohne Secrets), Ergebnis und ggf. `--emergency`-Begründung protokolliert. Die CLI selbst schreibt kein Audit; maßgeblich ist die Gegenstelle. |
| Ausgaben | Secrets werden von der Gegenstelle bereits maskiert geliefert; die CLI hat keinen Modus, sie im Klartext anzuzeigen. |
| Rechte | `rpctl` ist kein setuid-Binary. Lokale Rechte ergeben sich ausschließlich aus der Socket-Prüfung im Agent. |

## 6. Shell-Completion

- `rpctl completion bash|zsh|fish` gibt ein Skript aus; die Pakete installieren es in die üblichen Verzeichnisse
  der Distribution.
- Statische Vervollständigung: Bereiche, Kommandos, Optionen, Konfigurationspfade aus dem eingebetteten Schema der
  CLI-Version.
- Dynamische Vervollständigung (Objektnamen, Routernamen, Revisionsnummern): nur über **lesende** Aufrufe mit
  kurzem Zeitlimit; schlägt die Abfrage fehl, wird still auf statische Vervollständigung zurückgefallen. Keine
  Secrets in Vervollständigungen, kein Caching von Antworten auf der Festplatte.

## 7. Beispiele

```console
# Lokaler Notfallzugang (Benutzer in Gruppe rp-admin): MTU ändern, prüfen, mit Bestätigungsfrist committen
$ rpctl --local config set interfaces eth1 mtu 9000
$ rpctl --local config diff
$ rpctl --local config commit -m "Jumbo frames upstream A" --ticket OPS-1234 --confirm 5m
$ rpctl --local config confirm

# Remote: BGP-Passwort setzen (Eingabe verdeckt), Dry Run, Commit
$ rpctl --remote prod --router edge-r1 config set protocols bgp instances default neighbors upstream-a password --secret-stdin
$ rpctl --remote prod --router edge-r1 config dry-run
$ rpctl --remote prod --router edge-r1 config commit -m "Rotate BGP password upstream-a" --confirm

# Rollback auf eine bestimmte Revision
$ rpctl --remote prod --router edge-r1 config rollback --to 41 -m "Revert firewall change" --confirm 10m

# Enrollment (Token aus Datei, CA-Fingerabdruck prüfen)
$ sudo rpctl --local agent enroll --controller https://ctrl.example.net:9443 \
    --token-file /root/bootstrap.token --ca-fingerprint sha256:<fingerprint>
```

## 8. Testanforderungen

Siehe [TEST_STRATEGY.md](../development/TEST_STRATEGY.md). Für `rpctl` zusätzlich: Golden-Tests der Ausgaben
(`table`, `json`, `yaml`), Tests der Exit-Codes je Fehlerklasse, Tests, dass Token-ähnliche Argumente und
zu offene Token-Dateien abgelehnt werden, Socket-Tests mit unberechtigter UID, sowie End-to-End-Tests des
lokalen Notfallzugangs bei gestopptem Controller.
