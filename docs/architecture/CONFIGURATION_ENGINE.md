# Configuration Engine

> **Status:** Entwurf (Phase 0). Basiert auf ADR-0011, ADR-0012, ADR-0013 und ADR-0022 (alle `Proposed`).
> **Maßgeblich bei Widersprüchen:** die ADRs und [DECISIONS.md](../memory/DECISIONS.md) (insbesondere C-010).
> **Umsetzung:** Phase 2 (M-2.1 bis M-2.4), inkrementelle Anwendung je Feature in Phase 3–5.
> **Anforderungen:** REQ-CFG-001 bis REQ-CFG-021, REQ-ARCH-006/007, REQ-FW-010, REQ-RT-014, REQ-MR-007/008.

Die Configuration Engine ist das Herzstück der Plattform. Sie macht aus einer typisierten Absicht (Intent) einen
nachvollziehbar angewendeten, bestätigten und wiederherstellbaren Systemzustand – auch bei Abstürzen,
Neustarts und ohne Controller. Datenstrukturen stehen in [DATA_MODEL.md](DATA_MODEL.md), das Protokoll zwischen
Controller und Agent in [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md), die Netzwerkfunktionen in
[NETWORK_FEATURES.md](NETWORK_FEATURES.md).

## 1. Ziele

| # | Ziel | Anforderung |
|---|---|---|
| Z1 | Ein typisiertes, versioniertes, distributionsunabhängiges Modell ist die einzige maßgebliche Quelle. | REQ-CFG-001 |
| Z2 | Keine Änderung erreicht das System ohne vollständige Validierung, Plan und Journal. | REQ-CFG-004–008, 015 |
| Z3 | Jede Anwendung ist entweder bestätigt, oder der Router kehrt selbstständig zur letzten bestätigten Revision zurück. | REQ-CFG-011, 012 |
| Z4 | Ein Absturz in jedem Schritt führt deterministisch in einen bekannten Zustand. | REQ-CFG-017, 018 |
| Z5 | Externe Änderungen werden erkannt und nie stillschweigend übernommen. | REQ-CFG-016 |
| Z6 | Änderungen wirken so klein wie möglich; Routing-Dienste werden nicht unnötig neu gestartet. | REQ-CFG-019 |
| Z7 | Konfigurationszustand, beobachteter Zustand und dynamisch erlernte Daten bleiben getrennt. | REQ-CFG-020 |
| Z8 | Keine behauptete Atomarität über mehrere Dienste oder Router. Fehler sind explizite Zustände. | REQ-CFG-018, 021 |

## 2. Begriffe

Allgemeine Begriffe stehen im [Glossar](../GLOSSARY.md). Ergänzend gilt hier:

| Begriff | Bedeutung |
|---|---|
| Konfigurationsdokument | Vollständige Konfiguration eines Routers gemäß Schema (`schema_version`, `system`, `interfaces`, …). Struktur in [DATA_MODEL.md](DATA_MODEL.md). |
| Candidate-Session | Bearbeitungskontext eines Benutzers für genau einen Router: `base_revision` + Changeset. Mehrere Sessions pro Router sind erlaubt (privat, nicht geteilt). |
| Changeset | Geordnete Liste von Operationen (`set`, `delete`, `rename`, `replace`, `move`) auf Pfaden des Dokuments plus Metadaten (Autor, Kommentar, Ticket-Referenz). |
| Revision | Unveränderliches, vollständiges Konfigurationsdokument mit Nummer und Hash. Entsteht nur durch Commit, Rollback oder Recovery. |
| `running_revision` | Zeiger auf die aktuell angewendete Revision. |
| `confirmed_revision` | Zeiger auf die letzte bestätigte Revision. Ziel jedes automatischen Rollbacks. |
| Artefakt | Aus dem Modell gerenderte Zielkonfiguration (Netlink-Operationsliste, nftables-Ruleset, FRR-Konfiguration, `keepalived.conf`, `conntrackd.conf`, tc-Objekte). |
| Plan | Geordnete Liste von Schritten, die den beobachteten Zustand in den Soll-Zustand überführt. |
| Transaktion | Journalisierte Ausführung eines Plans (`apply`, `rollback`, `boot`, `reconcile`, `recovery`). |
| Schritt | Eine idempotente Helper-Operation mit Vorbedingung, Kompensation und Disruptionsklasse. |
| Engine-Zustand | Zustand der Configuration Engine eines Routers (Abschnitt 11). |

## 3. Zustandsmodell

### 3.1 Konfigurationszustände (C-010)

`candidate`, `running`, `confirmed` und `archived` sind die Zustände gemäß C-010, `pending-confirm` ist der
Übergangszustand. `running` und `confirmed` sind **Zeiger** und schließen sich nicht aus: Im Normalbetrieb zeigen
beide auf dieselbe Revision. Während `pending-confirm` zeigt `running` auf die neue, `confirmed` auf die vorherige
Revision.

In maschinenlesbaren Feldern (API, Datenbank, Protobuf) wird `pending_confirm` geschrieben (snake_case,
konsistent mit dem Deployment-Zustand `pending_confirm`). Der Text der Dokumentation verwendet `pending-confirm`.

| Zustand | Gilt für | Bedeutung | Persistiert in |
|---|---|---|---|
| `candidate` | Candidate-Session | Bearbeitbar, nicht angewendet; noch keine Revision | Controller `changesets`, Agent `candidate_sessions` |
| `applying` | Revision (intern) | Transaktion läuft (kein C-010-Zustand, nur Implementierungsdetail) | Agent `journal_transactions` |
| `pending-confirm` | Revision | Angewendet und verifiziert, Bestätigung ausstehend; Deadline läuft | Agent `confirm_state`, `revisions.status` |
| `confirmed` | Revision | Bestätigt (ausdrücklich oder durch Commit ohne Frist) | `revisions.status`, Zeiger `confirmed_revision` |
| `running` | Zeiger | Aktuell angewendete Revision | Agent `meta`/`confirm_state` |
| `archived` | Revision | Weder `running` noch `confirmed`; bleibt für Rollback, Diff und Audit erhalten. Feld `outcome` hält den Ausgang fest. | `revisions.status` |

Mögliche Werte von `outcome` einer archivierten Revision: `superseded` (regulär abgelöst), `apply_failed`,
`rolled_back` (Timeout, Abbruch, Neustart während `pending-confirm`), `discarded_on_recovery`.

### 3.2 Zustandsdiagramm einer Revision

```mermaid
stateDiagram-v2
  [*] --> candidate: Session öffnen (base_revision)
  candidate --> candidate: Changeset bearbeiten / validieren / Dry Run
  candidate --> [*]: verwerfen
  candidate --> applying: commit (Validierung ok, base_revision passt)
  applying --> pending_confirm: verify ok, Commit Confirmed
  applying --> confirmed: verify ok, Commit ohne Frist
  applying --> archived: Fehler → Kompensation ok (outcome apply_failed)
  applying --> rollback_failed: Kompensation fehlgeschlagen
  pending_confirm --> confirmed: confirm
  pending_confirm --> pending_confirm: extend (neue Deadline)
  pending_confirm --> archived: Timeout / cancel / Neustart → Rollback (outcome rolled_back)
  confirmed --> archived: neue Revision bestätigt (outcome superseded)
  archived --> [*]
  note right of pending_confirm
    running = diese Revision
    confirmed = vorherige Revision
  end note
```

`rollback_failed` ist kein Revisionszustand, sondern ein Engine-Zustand (Abschnitt 11); die Revision bleibt in
diesem Fall `running`, bis eine erfolgreiche Rollback- oder Recovery-Transaktion abgeschlossen ist.

### 3.3 Übergangstabelle

| Von | Ereignis | Bedingung | Nach | Seiteneffekte |
|---|---|---|---|---|
| – | Session öffnen | Berechtigung | `candidate` | `base_revision` = aktuelle `running_revision` |
| `candidate` | `validate` / `dry-run` | – | `candidate` | Ergebnis an Benutzer, keine Systemänderung |
| `candidate` | `commit` | keine Fehler; Warnungen quittiert; `base_revision == running_revision`; kein `pending-confirm` aktiv | `applying` | Revision wird erzeugt (Nummer, Hash), Journal-Transaktion `apply` |
| `candidate` | `commit` | `base_revision` veraltet | `candidate` | Fehler `config.commit.base_revision_mismatch`; Rebase anbieten (Abschnitt 8) |
| `candidate` | `commit` | `pending-confirm` aktiv | `candidate` | Fehler `config.commit.pending_confirm_active` |
| `applying` | alle Schritte ok, verify ok | Confirm-Frist angegeben | `pending-confirm` | Deadline persistiert (Agent + Helper) |
| `applying` | alle Schritte ok, verify ok | keine Frist | `confirmed` | Zeiger aktualisiert, Boot-Artefakte persistiert, vorherige confirmed → `archived` |
| `applying` | Schritt fehlgeschlagen oder verify fehlgeschlagen | – | `archived` | Kompensation in umgekehrter Reihenfolge, Verify gegen vorherige Revision; Ergebnis `apply_failed` |
| `pending-confirm` | `confirm` | Revision stimmt | `confirmed` | Boot-Artefakte persistiert, Helper-Deadline entschärft |
| `pending-confirm` | `extend <dauer>` | 1–60 min ab jetzt | `pending-confirm` | neue Deadline (Agent + Helper) |
| `pending-confirm` | Deadline abgelaufen / `cancel` / Neustart | – | `archived` | Rollback-Transaktion auf `confirmed_revision` als **neue** Revision (Quelle `system`) |
| `confirmed` | neue Revision bestätigt | – | `archived` | `outcome = superseded` |
| `archived` | `rollback --to <n>` | Revision existiert, migrierbar | – | Inhalt wird als neue Revision committed (Quelle wie Aufrufer, `rollback_of = n`) |

## 4. Changesets und Candidate-Sessions

- Eine Candidate-Session gehört genau einem Benutzer und einem Router. Andere Benutzer sehen sie nicht
  (Vorschlag; geteilte Sessions sind nicht vorgesehen, Vier-Augen läuft über Change Requests, siehe
  [AUTHORIZATION.md](../security/AUTHORIZATION.md)).
- Changeset-Operationen adressieren Pfade (JSON Pointer, RFC 6901, auf Basis der Objektnamen, siehe
  [DATA_MODEL.md](DATA_MODEL.md)) und halten die stabile Objekt-ID fest. `rename` ändert den Namen und alle
  Referenzen in einem Schritt.
- Der Candidate ist jederzeit als vollständiges Dokument darstellbar: `base_revision` + Changeset.
- Sessions verfallen nach Inaktivität (Vorschlag: 7 Tage, konfigurierbar) und werden dann verworfen
  (auditiert).
- Ort: Auf verwalteten Routern liegen Sessions im Controller. Für lokale Bearbeitung mit `rpctl` (Notfall und
  Standalone) hält der Agent eigene Sessions. Vorlagen (Phase 6) erzeugen Changesets mit Quelle `template`.

## 5. Validierung

### 5.1 Stufen

Die Validierung läuft in fester Reihenfolge; eine Stufe läuft nur, wenn die vorherige keine Fehler hatte (Stufe 4
und 5 laufen zusammen, damit Benutzer alle Policy-Hinweise auf einmal sehen). Controller **und** Agent validieren;
die Agent-Validierung ist maßgeblich, weil nur sie die aktuellen Capabilities und den beobachteten Zustand kennt.

| Stufe | Name | Prüft (Beispiele) | Anforderung |
|---|---|---|---|
| 1 | Syntax/Schema | Typen, Pflichtfelder, Wertebereiche (MTU 68–65535 bzw. Hardwaregrenze), Formate (Präfixe, Adressen, ASN, Namen), unbekannte Felder werden abgelehnt, `schema_version` unterstützt | REQ-CFG-004 |
| 2 | Semantik | Konsistenz innerhalb eines Objekts und Abschnitts: Adresse nicht Netz-/Broadcast-Adresse (außer /31, /32, /127, /128), keine doppelten Adressen, Präfix-Überlappungen innerhalb einer VRF, eBGP-Nachbar mit `remote_as ≠ local_as`, VLAN-ID 1–4094, MTU Kind ≤ Eltern-MTU, Tunnel-MTU inkl. Overhead | REQ-CFG-005, REQ-L2-007, REQ-TUN-004 |
| 3 | Referenzen und Abhängigkeitsgraph | Jede Referenz zeigt auf ein existierendes Objekt passenden Typs; keine Zyklen (z. B. Bond in Bridge in Bond); ein referenziertes Objekt kann nicht gelöscht werden; VRF-Zuordnung konsistent (Interface, Route, BGP-Instanz) | REQ-CFG-006 |
| 4 | Capability | Gegen den Capability-Snapshot des Zielrouters: Kernel-Modul/Feature vorhanden (VRF, WireGuard, CAKE, IFB), FRR-Daemon und Mindestversion, Hardware (Interface existiert bzw. `match` auflösbar) | REQ-CFG-007, REQ-OS-007 |
| 5 | Policy | Sicherheits- und Betriebsregeln, siehe 5.2 | REQ-FW-010, REQ-RT-014 |

### 5.2 Policy-Regeln (Auswahl, Vorschlag)

| Regel | Ergebnis | Code |
|---|---|---|
| **Lockout-Schutz:** Änderung betrifft das Management-Interface, dessen Adressen/Routen/VRF, die `local`-Input-Policy oder Regeln, die die aktuelle Management-Verbindung (Quell-/Zieladresse, Port der aktiven Controller-Verbindung bzw. SSH-Sitzungen laut beobachtetem conntrack) verwerfen würden | Warnung; Commit **nur** als Commit Confirmed möglich | `config.policy.management_lockout_risk` |
| Übernahme eines `external`-Interfaces in `managed` | Warnung; erzwingt Commit Confirmed und vorheriges Backup der Distributionskonfiguration | `config.policy.ownership_takeover` |
| **Route-Leak-Schutz (RFC 8212):** eBGP-Nachbar ohne explizite Import- oder Export-Policy je Adressfamilie | Fehler. Ohne Policy wird nichts importiert/exportiert; „alles“ muss ausdrücklich als Policy formuliert werden. | `config.policy.bgp_missing_policy` |
| Export-Policy eines eBGP-Upstreams erlaubt Präfixe, die nicht aus eigenen Präfixlisten bzw. Kundenpräfixen stammen (statische Analyse der Route-Map auf `permit` ohne Präfix-Match) | Warnung (Vier-Augen-Kandidat, [OQ-023](../memory/OPEN_QUESTIONS.md#oq-023)) | `config.policy.bgp_export_unrestricted` |
| eBGP-Nachbar ohne `max_prefix` | Warnung | `config.policy.bgp_missing_max_prefix` |
| Zugriff auf Objekte außerhalb der eigenen Ownership (fremde nftables-Tabellen, `external`-Interfaces) | Fehler | `config.policy.ownership_violation` |
| Mandanten-Ownership: Objekt mit `owner`-Tupel wird von einem Principal ohne passenden Scope geändert | Fehler | `config.policy.tenant_scope_violation` |
| Forward-Default-Policy `accept` in einer Zone mit Kundennetzen | Warnung | `config.policy.permissive_forward_default` |

Warnungen müssen beim Commit ausdrücklich quittiert werden (`acknowledge: [<code>, …]`). Regeln, die
Commit Confirmed erzwingen, lassen sich nicht quittieren, sondern nur durch Commit Confirmed erfüllen.

### 5.3 Fehlerformat

Jeder Befund hat Stufe, Schweregrad, Code (C-011), Pfad (JSON Pointer) und, wenn sinnvoll, Bezug zur Objekt-ID.
In der REST-API stehen die Befunde im Feld `errors` eines `application/problem+json`-Dokuments
([API_DESIGN.md](../api/API_DESIGN.md)).

```json
{
  "type": "about:blank",
  "title": "Unprocessable Content",
  "status": 422,
  "code": "config.validation.failed",
  "request_id": "01JF7Q4X2T6B3M9K0N5R8W1Y2Z",
  "errors": [
    {
      "stage": "reference",
      "severity": "error",
      "code": "config.validation.reference_missing",
      "path": "/protocols/bgp/neighbors/upstream-a/address_families/ipv4_unicast/import_policy",
      "object_id": "0193a0c2-5b1e-7c44-9d2a-6f0e1b2c3d4e",
      "message": "route_map 'rm-upstream-a-in' does not exist",
      "detail": { "ref_kind": "route_map", "ref_name": "rm-upstream-a-in" }
    },
    {
      "stage": "policy",
      "severity": "warning",
      "code": "config.policy.bgp_missing_max_prefix",
      "path": "/protocols/bgp/neighbors/upstream-a/address_families/ipv4_unicast",
      "message": "eBGP neighbor has no max_prefix limit",
      "acknowledgeable": true
    }
  ]
}
```

Meldungen sind englisch und stabil; die UI übersetzt anhand von `code`. Befunde enthalten nie Secret-Werte.

## 6. Dry Run

Ein Dry Run führt Validierung, Rendering und Planung aus, ohne das System zu verändern (REQ-CFG-008):

1. Validierung (alle Stufen) gegen aktuelle Capabilities.
2. Rendering aller betroffenen Artefakte.
3. Planung gegen einen frischen beobachteten Zustand (nur auf dem Agent; der Controller liefert ohne Agent-Kontakt
   einen „Offline-Dry-Run“ ohne Plan, deutlich gekennzeichnet).
4. Prüfungen durch Werkzeuge im Prüfmodus über typisierte Helper-Leseoperationen, zum Beispiel nftables-Prüflauf
   (`nft -c` bzw. Netlink-Batch ohne Commit, je nach [OQ-008](../memory/OPEN_QUESTIONS.md#oq-008)) und
   `frr-reload.py --test` (zeigt die Befehle, die ein Reload ausführen würde; [OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)).
5. Ergebnis: Befunde, Modell-Diff, Artefakt-Diff, geordneter Plan mit Disruptionsklassen je Schritt, betroffene
   Dienste (z. B. „BGP-Session `upstream-a` wird zurückgesetzt“).

Ein Dry Run erzeugt keine Revision und kein Journal; er wird auditiert (Ereignis `config.dry_run`).

## 7. Diff

| Diff-Art | Inhalt | Verwendung |
|---|---|---|
| Modell-Diff | Strukturell auf Basis stabiler Objekt-IDs: `added`, `removed`, `modified` (Feld alt/neu), `renamed`, `moved` (Reihenfolge in geordneten Listen wie Firewall-Regeln) | UI, CLI, Freigaben, Audit |
| Artefakt-Diff | Textuell (unified diff) bzw. strukturiert je Artefakt: FRR-Konfiguration, nftables-Ruleset je `rp_*`-Tabelle, `keepalived.conf`, Netlink-Operationsliste, tc-Objekte | Expertenansicht, Dry Run, Fehlersuche |
| Zustands-Diff | Soll gegen beobachteten Zustand | Drift (Abschnitt 14) |

Regeln:

- **Secrets** erscheinen in allen Diffs als `***`. Eine Änderung eines Secrets wird als „geändert“ angezeigt
  (erkannt über einen schlüsselgebundenen Fingerabdruck, siehe Abschnitt 9), nie mit Wert.
  Artefakte mit Secrets (z. B. BGP-Passwort in der FRR-Konfiguration) werden vor dem Diff maskiert.
- Diffs zwischen beliebigen zwei Revisionen sind möglich; liegen sie in verschiedenen Schemaversionen, wird die
  ältere vorher in die neuere migriert (Abschnitt 19).
- Große Diffs (z. B. tausende Firewall-Regeln) werden serverseitig paginiert und zusammengefasst.
- Dynamische Daten (RIB, LSDB, conntrack) erscheinen nie in einem Konfigurations-Diff.

## 8. Commit, Commit Confirmed, Rollback, Optimistic Locking

### 8.1 Commit

Ein Commit enthält: Candidate (bzw. Changeset-ID), `base_revision`, Kommentar (Pflicht, Vorschlag),
optional Ticket-Referenz, quittierte Warnungen, optional Confirm-Frist. Ablauf:

1. Controller prüft Berechtigung, Freigabestatus (Change Request, falls erforderlich), Validierung.
2. Controller erzeugt ein **signiertes Konfigurations-Bundle** (vollständiges Dokument, `base_revision`,
   Metadaten, Ed25519-Signatur) und stellt es als Deployment zu.
3. Agent prüft Signatur, Schemaversion, `base_revision == running_revision` und wiederholt die Validierung.
4. Agent vergibt die Revisionsnummer und startet die Apply-Pipeline (Abschnitt 10).

Lokale Commits über `rpctl` laufen ab Schritt 3 direkt im Agent (keine Controller-Signatur; Authentisierung über
`SO_PEERCRED`, Quelle `cli`). Auf einem verwalteten Router sind lokale Commits Notfallzugang (REQ-SEC-021):
sie werden auditiert, dem Controller nach Wiederverbindung gemeldet, und ausstehende Deployments mit veralteter
`base_revision` gehen in `conflict` ([MULTI_ROUTER.md](MULTI_ROUTER.md)).

### 8.2 Commit Confirmed

| Aspekt | Festlegung |
|---|---|
| Standard-Frist | 5 Minuten, konfigurierbar 1–60 Minuten (C-010) |
| Erzwungen | bei Policy-Regeln mit Lockout-Risiko oder Ownership-Übernahme; in UI/CLI vorausgewählt für alle Änderungen der Klassen aus [OQ-023](../memory/OPEN_QUESTIONS.md#oq-023) (Vorschlag) |
| Bestätigen | `confirm` über Controller (beweist zugleich, dass die Verbindung Agent → Controller noch funktioniert) oder lokal über `rpctl config confirm` |
| Verlängern | `extend` setzt die Deadline auf jetzt + Dauer (1–60 min). Jede Verlängerung wird auditiert. |
| Abbrechen | `cancel` löst den Rollback sofort aus |
| Neuer Commit während `pending-confirm` | abgelehnt (`config.commit.pending_confirm_active`). Erst bestätigen oder abbrechen. Gestapelte Confirms sind bewusst nicht vorgesehen (Einfachheit). |
| Zeitbasis | Laufender Timer auf monotoner Uhr (`CLOCK_BOOTTIME`); zusätzlich persistierte Wanduhr-Deadline (UTC) nur für die Wiederherstellung nach einem Agent-Neustart ohne Reboot. Nach einem Reboot gilt Abschnitt 13. |
| Rückfallsicherung | unabhängig vom Agent im Helper (Abschnitt 13a, [OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)) |

### 8.3 Rollback

- **Ziel:** die `confirmed_revision` (Standard) oder eine beliebige frühere Revision (`--to <n>`).
- **Immer als neue Revision:** Der Inhalt der Zielrevision (ggf. auf die aktuelle Schemaversion migriert) wird mit
  `rollback_of = <n>` als neue Revision committed und durchläuft **dieselbe** Pipeline inklusive Validierung
  (Capabilities können sich seit damals geändert haben). Die Historie wird nie umgeschrieben.
- Automatische Rollbacks (Timeout, `cancel`, Reboot während `pending-confirm`, Recovery) erzeugen ebenfalls eine
  neue Revision mit Quelle `system` und Verweis auf den Auslöser.
- Ein manueller Rollback auf eine beliebige Revision ist ein normaler Commit und kann als Commit Confirmed laufen.
- Ein automatischer Rollback auf `confirmed_revision` erfolgt ohne Confirm-Frist, denn er stellt einen bereits
  bestätigten Zustand wieder her.

### 8.4 Revisionen

| Feld | Inhalt |
|---|---|
| `number` | Monotone Ganzzahl pro Router. Der Agent ist der einzige Vergeber (lineare Historie). Nummern werden nie wiederverwendet; auch fehlgeschlagene Revisionen behalten ihre Nummer. |
| `hash` | SHA-256 über die kanonische JSON-Darstellung (RFC 8785, JCS) des Dokuments. Secret-Felder gehen nur als schlüsselgebundener Fingerabdruck (HMAC-SHA256 mit routerspezifischem Schlüssel) ein, damit der Hash kein Orakel für schwache Secrets ist. |
| `parent_number` | `base_revision` |
| `author` | Benutzer-ID bzw. Service-Account; bei lokaler CLI Unix-Benutzer (UID + Name) |
| `comment`, `ticket_ref` | Freitext, Ticket-Referenz (REQ-CFG-013) |
| `source` | `ui`, `api`, `cli`, `controller` (Orchestrierung, z. B. HA-Sync), `template`, `system` (automatischer Rollback, Recovery) |
| `rollback_of` | optional, Nummer der Zielrevision |
| `schema_version` | Schemaversion des Dokuments |
| `created_at`, `applied_at`, `confirmed_at` | Zeitstempel (UTC) |
| `status`, `outcome` | siehe Abschnitt 3 |
| `bundle_signature` | Ed25519-Signatur des Controllers (fehlt bei lokalen Commits) |

### 8.5 Optimistic Locking

- Jede Candidate-Session merkt sich `base_revision`. Der Commit gelingt nur, wenn `base_revision` gleich der
  `running_revision` des Routers ist und kein `pending-confirm` aktiv ist.
- REST: Die Konfigurationsressource eines Routers liefert ein `ETag` (abgeleitet aus Nummer und Hash der
  `running_revision`); Commits verlangen `If-Match`. Fehlt der Header: `428 Precondition Required`; passt er nicht:
  `412 Precondition Failed` mit `config.commit.base_revision_mismatch` ([API_DESIGN.md](../api/API_DESIGN.md)).
- Die maßgebliche Prüfung erfolgt im Agent; die Controller-Prüfung ist eine Vorprüfung.
- **Rebase:** Bei veralteter Basis kann der Benutzer sein Changeset auf die neue Revision anwenden lassen. Ein
  Rebase ist automatisch möglich, wenn sich die geänderten Pfade nicht überschneiden; sonst wird ein Konflikt mit
  beiden Werten angezeigt. Nach einem Rebase läuft die Validierung erneut.

## 9. Secrets in der Engine

Secret-Felder (BGP-Passwörter, WireGuard-Private-Keys, Pre-Shared-Keys, RPKI-Zugangsdaten u. a.) sind im Schema
als Typ `secret` markiert. Sie werden feldweise verschlüsselt gespeichert (AES-256-GCM, Envelope-Verfahren),
in API, Diff, Logs, Journal-Detailtexten und Backups maskiert und nur im Helper bzw. beim Rendern eines Artefakts
entschlüsselt. Artefakte, die Klartext-Secrets enthalten müssen (z. B. FRR-Konfiguration), werden in der
Agent-Datenbank verschlüsselt abgelegt und als Datei nur mit restriktiven Rechten geschrieben. WireGuard-Schlüssel
werden über Netlink gesetzt, nicht über Dateien. Details: [SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md).

## 10. Apply-Pipeline

`validate → plan → journal → execute → verify → pending-confirm → confirmed`

```mermaid
sequenceDiagram
  participant E as Engine (rp-agent)
  participant DB as SQLite (WAL)
  participant H as rp-helper
  participant S as System (Kernel/FRR/keepalived)
  E->>E: validate (Stufen 1–5)
  E->>H: Lese-Operationen (beobachteter Zustand)
  E->>E: render + plan (geordnete Schritte, Kompensationen)
  E->>DB: Transaktion + Schritte (planned), fsync
  loop je Schritt
    E->>DB: step started (pre_state), fsync
    E->>H: Operation (idempotent)
    H->>S: Netlink / nftables / frr-reload / D-Bus
    H-->>E: Ergebnis
    E->>DB: step done | failed, fsync
  end
  E->>H: Lese-Operationen
  E->>E: verify (Ist == Soll für alle Objekte des Plans)
  E->>DB: pending_confirm + Deadline | confirmed
  E->>H: ArmConfirmDeadline (nur bei Commit Confirmed)
```

### 10.1 validate

Wie Abschnitt 5, im Agent mit aktuellem Capability-Snapshot. Zusätzlich: Signatur, Schemaversion, Locking.

### 10.2 plan

1. **Render:** Jedes Feature-Modul rendert seine Artefakte aus dem Soll-Dokument.
2. **Observe:** Beobachteter Zustand der betroffenen Objekte (Netlink-Dumps, nftables-Tabellen `rp_*`,
   FRR-Running-Config über feste `vtysh`-Show-Kommandos im Helper, Datei-Hashes).
3. **Delta:** Je Modul Vergleich Soll ↔ Ist; daraus Schritte. Nur Objekte mit Ownership `managed` werden
   berücksichtigt.
4. **Ordnen:** Topologische Sortierung über den Abhängigkeitsgraph (10.3).
5. **Annotieren:** Jeder Schritt erhält `op`, Parameter, `precondition` (erwarteter Vorzustand bzw. dessen Hash),
   `compensation` (inverse Operation mit gesichertem Vorzustand), `idempotency_key`, `timeout`,
   `disruption` (`none`, `counters_reset`, `session_reset`, `traffic_interruption`, `service_reload`).

### 10.3 Abhängigkeitsgraph und Ordnung der Operationen

Kanten entstehen aus Referenzen im Modell (z. B. VLAN → Parent-Interface, Adresse → Interface, Route → VRF,
BGP-Nachbar → Route-Map → Prefix-List). Zwischen Ressourcenklassen gilt die folgende Grundordnung (Vorschlag):

| Stufe | Ressourcenklasse | Mechanismus |
|---|---|---|
| 1 | Kernel-Module, sysctl (ohne Forwarding) | `modules-load.d`-Datei bzw. Helper-Operation; sysctl über `/proc/sys` |
| 2 | VRFs | Netlink |
| 3 | Physische Interfaces (Status, MTU), Bonds, Bridges | Netlink |
| 4 | VLANs, Tunnel (GRE, GREtap, IPIP, VXLAN, WireGuard) | Netlink, genetlink |
| 5 | Adressen | Netlink |
| 6 | Statische Routen, ip rules | Netlink (bzw. FRR, falls statische Routen über FRR geführt werden, [ADR-0004](../adr/ADR-0004-frrouting-routing-engine.md)) |
| 7 | nftables (`rp_*`-Tabellen, atomar) | eine nftables-Transaktion |
| 7a | Forwarding-sysctl (erst nach geladener Firewall) | `/proc/sys` |
| 8 | tc / QoS (inkl. IFB) | Netlink |
| 9 | FRR | Konfigurationsdatei im Staging + `frr-reload.py` inkrementell ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)) |
| 10 | keepalived, conntrackd | Datei + `reload` über systemd |

**Abbau** (Löschen) erfolgt in umgekehrter Reihenfolge, und zwar **vor** dem Aufbau, wenn Ressourcen ersetzt
werden (z. B. Adresse von Interface A zu B verschieben: erst entfernen, dann hinzufügen). Innerhalb einer Stufe
bestimmt der Graph die Reihenfolge; unabhängige Schritte bleiben in Phase 2 sequenziell (Parallelisierung ist eine
spätere Optimierung).

### 10.4 journal (Write-Ahead)

- SQLite im WAL-Modus mit `synchronous=FULL` für Journal-Schreibvorgänge; jeder Zustandswechsel eines Schritts
  wird **vor** bzw. **nach** dem Helper-Aufruf dauerhaft geschrieben.
- Die Transaktion speichert Art (`apply`, `rollback`, `boot`, `reconcile`, `recovery`), Ziel- und Vorrevision,
  Zustand und den vollständigen Plan; jeder Schritt seinen gesicherten Vorzustand (`pre_state`) als Grundlage der
  Kompensation.
- Tabellen: `journal_transactions`, `journal_steps` ([DATA_MODEL.md](DATA_MODEL.md)).

Schritt-Zustände:

| Zustand | Bedeutung |
|---|---|
| `planned` | im Plan, nicht begonnen |
| `started` | vor dem Helper-Aufruf persistiert; Ergebnis nach einem Absturz unbekannt |
| `done` | Helper hat Erfolg gemeldet |
| `failed` | Helper hat Fehler gemeldet oder Timeout |
| `compensating` | Kompensation begonnen |
| `compensated` | Kompensation erfolgreich |
| `compensation_failed` | Kompensation fehlgeschlagen |
| `skipped` | nicht ausgeführt (z. B. nach Abbruch vor dem Schritt) |

Transaktions-Zustände: `planned`, `executing`, `verifying`, `compensating`, `committed` (Revision ist
`pending-confirm` oder `confirmed`), `compensated` (Ergebnis `apply_failed`), `failed` (Ergebnis
`rollback_failed`), `aborted` (vor dem ersten Schritt verworfen).

### 10.5 execute

- **Idempotenz:** Jede Helper-Operation hat „ensure“-Semantik (z. B. „Adresse X ist auf Interface Y vorhanden“).
  Eine Wiederholung nach unbekanntem Ergebnis ist ungefährlich. Der Helper prüft die `precondition`; weicht der
  Vorzustand unerwartet ab, bricht der Schritt mit `config.apply.precondition_failed` ab (Schutz vor gleichzeitigen
  externen Änderungen).
- **Kompensation:** Für objektbezogene Schritte die inverse Operation mit `pre_state`; für artefaktbezogene
  Schritte (nftables-Tabellen, FRR, keepalived) das Wiederanwenden des vorherigen Artefakts aus
  `rendered_artifacts`. Kompensationen sind ebenfalls idempotent.
- Bei einem Fehler werden alle Schritte mit Zustand `done` oder `started` in **umgekehrter** Reihenfolge
  kompensiert; danach wird gegen die vorherige `running_revision` verifiziert.
- Pro Router läuft höchstens **eine** Transaktion gleichzeitig (Agent-interner Lock; auch Updates warten darauf).

### 10.6 verify

- Erneute Beobachtung aller Objekte des Plans; Vergleich normalisiert (z. B. Reihenfolge, Default-Werte des
  Kernels). FRR: `frr-reload.py --test` gegen das Soll-Artefakt ergibt keine ausstehenden Änderungen (Vorschlag).
  nftables: Tabellen `rp_*` entsprechen strukturell dem Artefakt. keepalived/conntrackd: Konfigurationsdatei-Hash
  und erfolgreicher Reload laut systemd.
- **Verify prüft Konfiguration, nicht Protokollzustände.** Ob eine BGP-Session `Established` erreicht, ist
  Monitoring. Optionale Post-Commit-Health-Checks (z. B. Erreichbarkeit eines Gateways, BGP-Session innerhalb von
  N Sekunden etabliert) können als Bedingung für das automatische Bestätigen bzw. für einen sofortigen Rollback
  konfiguriert werden (Vorschlag, frühestens M-2.3, ausgebaut in Phase 6).

### 10.7 pending-confirm und confirmed

- Bei Commit Confirmed: `confirm_state` (Revision, Deadline) persistieren, Helper-Rückfallsicherung scharf
  schalten, Status an Controller.
- Beim Übergang nach `confirmed`: Zeiger setzen, **Boot-Artefakte persistieren** (z. B. `/etc/frr/frr.conf`,
  persistierte `rp_*`-nftables-Datei für `rp-boot-firewall`, `keepalived.conf`) durch atomares Schreiben
  (temporäre Datei, `fsync`, `rename`), vorherige confirmed-Revision archivieren, Rückfallsicherung entschärfen.
- Während `pending-confirm` wendet die Engine Artefakte aus einem Staging-Bereich unter
  `/var/lib/router-platform/` an. Boot-relevante Dateien enthalten bis zur Bestätigung den Stand der
  confirmed-Revision. Ein Reboot während `pending-confirm` startet daher immer mit dem bestätigten Stand.

## 11. Fehlerzustände der Engine

| Engine-Zustand | Bedeutung | Neue Commits | Reaktion |
|---|---|---|---|
| `in_sync` | `running == confirmed`, verify ok, keine Drift | ja | – |
| `applying` / `rolling_back` / `recovering` | Transaktion läuft | nein (Warteschlange im Controller) | – |
| `pending_confirm` | Bestätigung ausstehend | nein | Timer läuft |
| `drifted` | beobachteter Zustand weicht ab (Abschnitt 14) | ja | Meldung; Optionen nach 14.3 |
| `apply_failed` | Letzte Anwendung fehlgeschlagen, Kompensation und Verify auf vorherige Revision erfolgreich | ja | Revision `archived/apply_failed`; Ereignis + Alarm (Warnung); Fehlerdetails mit Schritt und Helper-Fehlercode. Zustand bleibt sichtbar, bis ein Commit gelingt oder der Benutzer quittiert. |
| `rollback_failed` | Kompensation oder Rollback fehlgeschlagen; Systemzustand ist ein Mischzustand | **nur** Rollback-/Recovery-Commits (oder `--force` durch `network_admin` mit Begründung, auditiert) | Alarm kritisch; automatische Wiederholung des Rollbacks mit Backoff (Vorschlag: 3 Versuche); danach manueller Eingriff (`rpctl system recover`). Journal und Artefakte bleiben erhalten. Paketweiterleitung wird nicht absichtlich gestoppt. |
| `degraded` | Revision angewendet, aber Teile nicht verifizierbar oder nicht anwendbar (z. B. Interface fehlt nach Hardwaretausch, Kernel-Modul nicht ladbar, FRR-Daemon läuft nicht, Boot-Recovery nach Zeitlimit unvollständig) | ja (ein Commit kann den Zustand beheben) | Alarm; betroffene Objekte werden einzeln gemeldet; periodischer Wiederholungsversuch für transiente Ursachen (FRR noch nicht bereit) |

Der Controller meldet einen dieser Zustände nie als Erfolg (P6, REQ-MR-007).

## 12. Crash Recovery

**Grundregel:** Eine `apply`-Transaktion, die beim Absturz nicht in einem Endzustand war, wird **immer
kompensiert** (Rückkehr zur vorherigen Revision), nie vorwärts vervollständigt. `rollback`-, `boot`- und
`recovery`-Transaktionen zielen auf einen bestätigten Zustand und werden **vorwärts vervollständigt**. Nur
bestätigte oder fristgerecht laufende `pending-confirm`-Zustände überleben einen Absturz.

Beim Start liest der Agent vor allem anderen das Journal (Zustand `recovering`):

| Absturz während | Persistierter Zustand | Auflösung beim Neustart |
|---|---|---|
| validate / plan | keine Transaktion | Nichts geändert. Deployment im Controller bleibt `delivering`/`applying`; nach Wiederverbindung meldet der Agent „unbekannt“; der Controller stellt erneut zu, wenn `base_revision` noch passt (Deployment-ID macht dies idempotent). |
| nach Journal-Eintrag, vor erstem Schritt | Transaktion `planned` | Transaktion `aborted`, Revision `archived/discarded_on_recovery`. |
| Schritt `started` | Ergebnis unbekannt | Objekt beobachten; Schritt als möglicherweise ausgeführt behandeln; alle `done`/`started`-Schritte idempotent kompensieren; verify gegen vorherige Revision. |
| zwischen Schritten | letzter Schritt `done` | Kompensation aller `done`-Schritte in umgekehrter Reihenfolge. |
| verify | alle Schritte `done`, Transaktion `verifying` | Kompensation (Revision nicht bestätigt) → `archived/rolled_back`, Grund `agent_crash_recovery`. |
| Kompensation | Transaktion `compensating` | Kompensation fortsetzen (idempotent). |
| Rollback-/Boot-/Recovery-Transaktion | beliebiger Schritt | Vorwärts vervollständigen (idempotent); bei Fehler `rollback_failed`. |
| `pending-confirm` | `confirm_state` mit Deadline | Deadline nicht abgelaufen: Timer mit Restzeit fortsetzen. Abgelaufen: Rollback. |
| Schreiben von `confirmed` | SQLite-Transaktion atomar | Entweder bereits `confirmed` oder noch `pending-confirm` → wie oben. |
| Persistieren der Boot-Artefakte nach `confirmed` | Revision `confirmed`, Dateien ggf. alt | Boot-Artefakte aus `rendered_artifacts` erneut atomar schreiben (Hash-Vergleich). |
| Helper-Absturz während eines Schritts | Schritt `started`, Agent erhält EOF | wie „Schritt `started`“, nachdem der Helper neu gestartet ist. |

Ein beschädigtes SQLite (`PRAGMA integrity_check` beim Start schlägt fehl) führt zu `degraded`: Der Agent ändert
nichts am System, meldet den Zustand und kann aus der letzten lokalen DB-Sicherung (vor jeder Migration und
periodisch, Vorschlag) bzw. aus dem Controller wiederhergestellt werden ([BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md)).

## 13. Reboot-Recovery

1. `rp-boot-firewall` lädt die persistierten `rp_*`-Tabellen der confirmed-Revision vor `network-pre.target`
   (Vorschlag M-3.3, [COMPONENTS.md](COMPONENTS.md)).
2. Die Distribution konfiguriert ihre `external`-Interfaces (inkl. Management). FRR und keepalived starten mit
   ihren persistierten, bestätigten Konfigurationsdateien.
3. `rp-agent` startet, führt die Crash Recovery (Abschnitt 12) aus und behandelt eine vorhandene
   `pending-confirm`-Revision als abgebrochen: Sie wird `archived/rolled_back` (Grund `reboot`), und es entsteht
   eine Rollback-Revision mit Quelle `system`.
4. Der Agent wendet die confirmed-Revision als `boot`-Transaktion vollständig an (der Kernel-Zustand der
   `managed`-Objekte ist nach dem Reboot verloren) und verifiziert sie, inkl. FRR-Abgleich.
5. Forwarding-sysctl wird erst nach dem nftables-Schritt gesetzt.
6. Danach `READY=1` an systemd und – falls konfiguriert – Verbindung zum Controller mit Meldung von Revision,
   Engine-Zustand und Drift.

Der Controller wird dafür nicht benötigt (REQ-ARCH-007).

## 13a. Unabhängige Rückfallsicherung (OQ-006)

Die Rückfallsicherung soll einen Rollback auch dann sicherstellen, wenn der Agent während `pending-confirm` hängt
oder wiederholt abstürzt. Vorschlag (Option a aus [OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)):

1. Beim Übergang nach `pending-confirm` ruft der Agent `ArmConfirmDeadline(revision, deadline, grace)` im Helper
   auf. Der Helper hält einen eigenen Timer (monotone Uhr) und persistiert die Deadline in seiner Statusdatei.
2. Bei `confirm`, erfolgreichem Rollback oder `extend` entschärft bzw. verschiebt der Agent den Helper-Timer.
3. Läuft die Deadline plus Kulanzzeit (Vorschlag: 60 s) ab, ohne dass der Agent den Rollback gemeldet hat:
   - **Stufe 1:** Der Helper startet `rp-agent.service` über systemd neu. Der Agent findet beim Start eine
     abgelaufene Deadline und rollt zurück.
   - **Stufe 2:** Meldet der Agent auch danach innerhalb einer weiteren Frist keinen Rollback, lädt der Helper die
     **persistierten, bereits gerenderten** Boot-Artefakte der confirmed-Revision für die lockout-relevanten Teile
     (nftables `rp_*`, FRR-Konfiguration über `frr-reload.py`). Der Helper rendert nichts und interpretiert kein
     Modell; er wendet nur vorhandene, zur confirmed-Revision gehörende Dateien an. Danach steht die Engine auf
     `degraded`, bis der Agent eine vollständige Recovery durchführt.
4. Fallen Agent und Helper zugleich aus oder rebootet der Router, greift die Reboot-Recovery (Abschnitt 13).

Alternative (b) – ein transienter systemd-Timer – wird im Spike M-2.3 mitbewertet.

## 14. Drift Detection

### 14.1 Erkennung

- **Ereignisgesteuert:** Netlink-Multicast-Gruppen (Links, Adressen, Routen mit Plattform-Protokollkennung, Regeln,
  Neighbor nur für Statistik) im Agent; nftables-Änderungsereignisse über eine Helper-Leseoperation.
- **Periodischer Abgleich:** Vollständiger Soll-Ist-Vergleich (Vorschlag: alle 5 Minuten, konfigurierbar) aller
  `managed`-Objekte, der `rp_*`-Tabellen, der FRR-Running-Config und der Hashes der verwalteten Dateien.
- Während einer laufenden Transaktion wird Drift unterdrückt und danach neu bewertet.

### 14.2 Klassifizierung

| Klasse | Beispiel | Schwere (Vorschlag) |
|---|---|---|
| `modified` | MTU eines `managed`-Interfaces extern geändert | Warnung |
| `missing` | `managed`-Adresse entfernt, Interface verschwunden (Hardware) | Warnung bis kritisch |
| `unexpected` | zusätzliche Regel in `rp_filter`, fremde Adresse auf `managed`-Interface | Warnung; in `rp_*`-Tabellen kritisch (sicherheitsrelevant) |
| `foreign_takeover` | Netzwerkmanager übernimmt ein `managed`-Interface | kritisch |
| `runtime_divergence` | FRR-Running-Config weicht ab (z. B. `vtysh`-Änderung) | Warnung |
| `foreign_info` | neue fremde nftables-Tabelle mit Hook vor `rp_*` | Info (Hinweis auf Koexistenz-Wirkung) |

**Keine Drift** sind: dynamische Routen von FRR, per DHCP gelernte Adressen auf DHCP-Interfaces, Neighbor-Einträge,
conntrack, Objekte auf `external`-Interfaces und in fremden nftables-Tabellen (außer `foreign_info`).

### 14.3 Optionen

| Option | Wirkung | Revision |
|---|---|---|
| Melden (Standard) | Ereignis in `drift_events`, Outbox, Controller, Alarm nach Schwere | keine |
| Als Candidate übernehmen | Der beobachtete Zustand wird als Changeset in eine neue Candidate-Session übertragen; normale Prüfung, Diff und Commit durch einen Menschen | erst beim Commit |
| Soll wiederherstellen | `reconcile`-Transaktion mit unveränderter `running_revision` über dieselbe Pipeline | keine neue Revision (Transaktion wird journalisiert und auditiert) |

Drift wird **nie automatisch übernommen**. Automatisches Wiederherstellen ist per Standard aus und kann pro
Ressourcenklasse aktiviert werden (Vorschlag: zuerst nur für `rp_*`-nftables-Tabellen). Wiederherstellen nach dem
bekannten Neustart eines verwalteten Daemons (FRR lädt seine confirmed-Datei, während eine `pending-confirm`-Revision
läuft) ist kein Drift-Fall, sondern Teil der Pipeline-Semantik.

## 15. Ownership und Koexistenz

| Bereich | Regel |
|---|---|
| Interfaces | Ownership `managed` oder `external` je Interface. Das Management-Interface ist nach der Installation `external`. Übernahme nur explizit, mit Backup der Distributionskonfiguration und Commit Confirmed ([PLATFORM_ABSTRACTION.md](PLATFORM_ABSTRACTION.md), [OQ-017](../memory/OPEN_QUESTIONS.md#oq-017)). Die Engine ändert `external`-Interfaces nie; Firewall-Zonen dürfen sie referenzieren. |
| nftables | Nur eigene Tabellen mit Präfix `rp_` (C-009); nie `flush ruleset`. Fremde Tabellen werden nur gelesen. Hinweis zur Semantik: Ein Paket muss **alle** Basis-Chains eines Hooks passieren; ein `drop` in einer fremden Tabelle kann die Plattform nicht übersteuern, ein `accept` in `rp_*` hebt fremde `drop`s nicht auf. Die Plattform zeigt fremde Tabellen mit Hooks und Prioritäten an. |
| FRR | FRR-Ownership `external` (Standard bei vorhandener Konfiguration) oder `managed`. Übernahme erst nach Backup und ausdrücklichem Import in eine Candidate-Session; nicht abbildbare Konfiguration blockiert die Übernahme (kein Rohtext-Durchreichen, Vorschlag). Danach gehört die gesamte FRR-Konfiguration der Plattform; Änderungen per `vtysh` sind Drift. |
| keepalived, conntrackd | analog FRR; nur relevant mit HA-Gruppe |
| sysctl, Module | nur die vom Modell gesetzten Schlüssel; eigene Drop-in-Datei für Module; Forwarding siehe Abschnitt 13 |
| Routing-Tabellen | Plattform-Routen tragen eine eigene Protokollkennung (`rtm_protocol`, Wert in Phase 3 festzulegen), damit sie von fremden und dynamischen Routen unterscheidbar sind |

## 16. Inkrementelle Anwendung ohne unnötige Neustarts

| Ziel | Mechanismus | Disruption |
|---|---|---|
| Interfaces, Adressen, Routen, Regeln | Netlink-Delta: nur geänderte Objekte | keine bis `traffic_interruption` (z. B. Bond-Mitglieder, Interface-Typwechsel) |
| nftables | Atomarer Ersatz der betroffenen `rp_*`-Tabellen in **einer** nftables-Transaktion (Löschen und Neuanlegen im selben Batch). Unveränderte Tabellen bleiben unberührt. | `counters_reset` (Zähler und dynamische Set-Elemente der ersetzten Tabelle; Monitoring behandelt das als Counter-Reset, REQ-MON-009). Feinere Granularität (Chain-/Set-Ebene) ist eine spätere Optimierung. |
| FRR | `frr-reload.py` wendet nur die Differenz an ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)) | einzelne Änderungen setzen Sessions zurück (z. B. `remote_as`, Update-Source); der Plan kennzeichnet sie als `session_reset` |
| keepalived | `reload` (SIGHUP über systemd), kein Restart | VRRP-Instanzänderungen können Transitionen auslösen |
| conntrackd | Verhalten bei Konfigurationsänderung ist in Phase 5 zu prüfen (unverifiziert, ob ein Reload ohne Neustart möglich ist) | ggf. `service_reload` |
| tc / QoS | `change`/`replace` statt Löschen und Neuanlegen, wo möglich | Statistiken der ersetzten Qdisc werden zurückgesetzt |

Die Disruptionsklasse jedes Schritts wird in Dry Run und Diff angezeigt (Gefahrenhinweis, REQ-UI-011).

## 17. Trennung von Soll, Ist und dynamischen Daten

| Art | In Revision | In Diff | In Drift | Speicherung |
|---|---|---|---|---|
| Soll (Konfiguration) | ja | ja | Referenz | Revisionen |
| Ist (beobachtet) | nein | nur Zustands-Diff | ja | `observed_snapshots` (begrenzt) |
| Dynamisch (RIB, LSDB, ARP/ND, conntrack, VRRP-Rolle) | nie | nie | nie | nicht persistiert; Abfrage on demand, paginiert |

Grundlage: [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), Abschnitt 7.

## 18. Bezug zu Multi-Router-Änderungen

Die Engine arbeitet **pro Router**. Jede Transaktion ist lokal; es gibt **keine globale Atomarität** über mehrere
Router. Orchestrierung (Wellen, Abbruchkriterien, HA-Gruppen-Synchronisierung, Offline-Router, `conflict`) liegt im
Controller und ist in [MULTI_ROUTER.md](MULTI_ROUTER.md) beschrieben. Der Controller zeigt pro Router den
tatsächlich gemeldeten Zustand an.

## 19. Schema-Versionierung und Migration (OQ-004)

- Das Dokument trägt `schema_version` (monotone Ganzzahl, Vorschlag). Die Schema-Quelle ist offen
  ([OQ-004](../memory/OPEN_QUESTIONS.md#oq-004); Vorschlag: Go-Typen mit generiertem JSON Schema).
- Migrationen sind reine, deterministische Funktionen `vN → vN+1`, nur vorwärts, mit Golden-File-Tests.
- Revisionen sind unveränderlich und bleiben in ihrer ursprünglichen Schemaversion gespeichert. Für Diff und
  Rollback wird in den Speicher migriert; ein Rollback erzeugt eine neue Revision in der aktuellen Version.
- Der Agent meldet unterstützte Schemaversionen in seinen Capabilities. Der Controller sendet ein Dokument in einer
  vom Agent unterstützten Version; ist ein Feature dort nicht darstellbar, lehnt er mit
  `config.schema.unsupported_by_agent` ab. Abwärtsmigration gibt es nicht. Das Kompatibilitätsfenster folgt
  [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021).
- Eine Schemaänderung, die bestehende Konfigurationen semantisch verändert, braucht einen ADR.

## 20. Grenzen und bekannte Risiken

| Risiko / Grenze | Gegenmaßnahme |
|---|---|
| Keine echte Atomarität über Kernel, nftables, FRR und keepalived hinweg | Geordnete Schritte, Journal, Kompensation, explizite Fehlerzustände |
| Kompensation kann selbst scheitern (z. B. Hardwarefehler) | `rollback_failed` mit Alarm, Wiederholung, manuelle Recovery; Boot-Artefakte der confirmed-Revision bleiben unangetastet |
| `frr-reload.py`-Verhalten unterscheidet sich zwischen FRR-Versionen; einzelne Änderungen setzen Sessions zurück | Mindestversion und Testmatrix ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)), Disruptionsklassen im Plan |
| Atomarer nftables-Tabellenersatz setzt Zähler und dynamische Sets zurück | Kennzeichnung im Plan; Counter-Reset-Behandlung im Monitoring; spätere feinere Granularität |
| Verify beweist keine korrekte Weiterleitung | Optionale Post-Commit-Health-Checks; Commit Confirmed für riskante Änderungen |
| Externe Werkzeuge (NetworkManager, cloud-init, Admin per `vtysh`) ändern verwaltete Objekte | Ownership-Modell, `precondition` je Schritt, Drift Detection |
| Zeitsprünge (NTP beim Boot) verfälschen Deadlines | Monotoner Timer; Wanduhr nur für Neustart ohne Reboot; Reboot verwirft `pending-confirm` |
| Zeitfenster beim Boot zwischen Interface-Aktivierung und Agent-Apply | `rp-boot-firewall` vor `network-pre.target`; Forwarding erst nach Firewall |
| Sehr große Konfigurationen (z. B. tausende Kunden-Regeln) — Leistung von Rendering, Diff und Apply unbekannt | Lasttests in Phase 8 (M-8.2); keine Leistungszusagen vorher (REQ-MON-012) |
| Beschädigte Agent-Datenbank | Integritätsprüfung beim Start, lokale DB-Sicherungen, Wiederherstellung aus Controller |

## 21. Testanforderungen

Die Testarten und -umgebungen beschreibt [TEST_STRATEGY.md](../development/TEST_STRATEGY.md). Für die Engine sind
mindestens erforderlich:

- Unit- und Property-Tests für Validierung, Diff, Kanonisierung/Hash, Planung und Ordnung (Graph ohne Zyklen,
  Abbau vor Aufbau).
- Fuzzing der Dokument-Parser, Pfad-Parser und Changeset-Anwendung (Go native fuzzing).
- **Crash-Injection-Tests:** gezielter Prozessabbruch (`SIGKILL`) des Agents bzw. Helpers vor und nach jedem
  Journal-Übergang (Failpoints), anschließend Prüfung, dass der Endzustand der Tabelle in Abschnitt 12 entspricht.
- Commit-/Confirm-/Rollback-Tests inkl. Timeout, `extend`, `cancel`, Verbindungsverlust während `pending-confirm`
  und Rückfallsicherung bei hängendem Agent.
- Netzwerk-Namespace-Tests für jedes Feature-Modul (Apply, Verify, Drift, Kompensation).
- Reboot-Persistence-Tests im Labor ([LAB_ENVIRONMENT.md](../development/LAB_ENVIRONMENT.md)), u. a. Reboot während
  `pending-confirm` und FRR-Start vor dem Agent.
- Migrationstests aller Schemaversionen mit Golden Files.
- Route-Leak-Tests: eBGP-Nachbar ohne Policy exportiert nichts (REQ-RT-014).

Ergebnisse gelten erst nach tatsächlicher Durchführung als belegt (C-006).
