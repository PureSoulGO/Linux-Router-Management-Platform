# Audit Logging

> **Status:** Entwurf (Phase 0). Basiert auf den Festlegungen in [DECISIONS.md](../memory/DECISIONS.md) und den ADRs
> [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md), [ADR-0018](../adr/ADR-0018-secrets-management.md) (Proposed).
> **Anforderungen:** REQ-SEC-015, REQ-API-011, REQ-MR-009, REQ-NAT-004 (Abgrenzung). **Bedrohungen:** TM-070 … TM-075.
> **Umsetzung:** M-1.4 (Audit Engine, Hash-Kette, Verifikation), M-6.3 (zentrale Sammlung, Export).

Die **Audit Engine** ist ein Modul in `rp-controller` und `rp-agent` (`internal/audit/`). Sie protokolliert, **wer was wann
mit welchem Ergebnis** getan hat, manipulationserkennbar und ohne Secrets. Betriebslogs (Debug, Fehler) gehen getrennt davon
strukturiert an journald ([MONITORING.md](../operations/MONITORING.md)); sie sind kein Audit.

## 1. Ereignismodell

### 1.1 Pflichtfelder

| Feld | Typ | Beschreibung |
|---|---|---|
| `id` | UUIDv7 | Eindeutig, zeitlich sortierbar |
| `seq` | uint64 | Lückenlose Sequenznummer pro Audit-Strom (Controller bzw. Router) |
| `time` | RFC 3339 mit Millisekunden, UTC | Zeitpunkt des Ereignisses |
| `actor` | Objekt | `type` (`user`, `service_account`, `api_token`, `agent`, `system`, `local_os_user`), `id`, `display` (Name zum Zeitpunkt), bei Token zusätzlich `token_id` (nicht das Token) |
| `tenant_id` | UUID oder `null` | Mandant der Ressource; `null` nur bei globalen Ereignissen |
| `action` | String | Punktgetrennt, z. B. `config.commit`, `auth.login.failed` |
| `resource` | Objekt | `type`, `id`, optional `router_id`, `customer_id` |
| `result` | Enum | `success`, `failure`, `denied` |
| `request_id` | String | Korrelation mit API-Antwort (`request_id` im Problem-Details-Objekt) und Logs |
| `source_ip` | IP oder `null` | Quell-IP der Anfrage; lokale Ereignisse: `null` + `source` = `local` |
| `revision` | uint64 oder `null` | Konfigurationsrevision, wenn betroffen |
| `prev_hash` | Hex (SHA-256) | Hash des vorherigen Ereignisses im Strom |
| `hash` | Hex (SHA-256) | Hash dieses Ereignisses (Abschnitt 2) |

### 1.2 Optionale Felder

`reason` (Freitext/Kommentar, z. B. Begründung eines Emergency Change), `ticket_ref`, `change_request_id`, `details`
(strukturiert, je Aktion definiertes Schema, **keine** Secrets), `error_code` (API-Fehlercode nach C-011), `user_agent`
(gekürzt), `external_actor` (von Integrationen übermittelte Akteur-Referenz, als `unverified` markiert, TM-122).

### 1.3 Ereigniskatalog (Kategorien)

| Kategorie | Beispiele für `action` | Quelle |
|---|---|---|
| `auth` | `auth.login.success`, `auth.login.failed`, `auth.logout`, `auth.mfa.enrolled`, `auth.mfa.reset`, `auth.recovery_code.used`, `auth.session.revoked`, `auth.reauth`, `auth.setup.completed`, `auth.oidc.jit_provisioned` | Controller |
| `token` | `token.created`, `token.rotated`, `token.revoked`, `token.expired_use` | Controller |
| `iam` | `user.created`, `user.disabled`, `role_binding.created`, `role_binding.deleted`, `tenant.created`, `customer.created` | Controller |
| `authz` | `authz.denied` (rate-limitiert, aggregiert bei Flut) | Controller, Agent |
| `config` | `config.changeset.created`, `config.validated`, `config.commit`, `config.commit_confirmed`, `config.confirm`, `config.rollback`, `config.rollback.automatic`, `config.drift.detected`, `config.conflict` | Controller, Agent |
| `change` | `change.submitted`, `change.approved`, `change.rejected`, `change.scheduled`, `change.emergency` | Controller |
| `deploy` | `deploy.queued`, `deploy.delivered`, `deploy.applied`, `deploy.failed`, `deploy.cancelled` | Controller, Agent |
| `agent` | `router.enrolled`, `router.enrollment.rejected`, `router.cert.renewed`, `router.revoked`, `router.connected`, `router.disconnected`, `router.identity_conflict` | Controller |
| `local` | `local.rpctl.command` (schreibende Befehle), `local.break_glass`, `local.socket.rejected` | Agent |
| `helper` | `helper.operation.failed`, `helper.guard.armed`, `helper.guard.fired` (erfolgreiche Einzeloperationen werden über `deploy.applied` zusammengefasst) | Agent |
| `secret` | `secret.revealed`, `secret.rotated`, `kek.rotated` | Controller, Agent |
| `backup` | `backup.created`, `backup.restored`, `backup.restore.failed`, `backup.deleted` | Controller, Agent |
| `update` | `update.started`, `update.completed`, `update.failed`, `update.rolled_back` | Controller, Agent |
| `ha` | `ha.failover.planned`, `ha.maintenance.entered`, `ha.maintenance.left` (automatische VRRP-Wechsel sind Betriebsereignisse, kein Audit) | Controller, Agent |
| `integration` | `integration.configured`, `webhook.created`, `netbox.sync.applied` | Controller |
| `settings` | `settings.security.changed`, `settings.four_eyes.changed`, `settings.allowlist.changed` | Controller |
| `audit` | `audit.checkpoint`, `audit.export.failed`, `audit.verify.failed`, `audit.gap.detected` | Controller, Agent |

Jeder schreibende API-Aufruf erzeugt mindestens ein Audit-Ereignis (REQ-API-011). Lesende Zugriffe werden nur bei sensiblen
Daten protokolliert (Secret-Klartext, Audit-Export, Kundendaten-Export).

**Abgrenzung CGNAT-Zuordnungsprotokolle** (REQ-NAT-004): Diese sind Betriebs-/Rechtsdaten mit eigenem Volumen und eigener
Aufbewahrung und werden **nicht** im Audit-Strom gespeichert ([OQ-024](../memory/OPEN_QUESTIONS.md#oq-024)).

## 2. Hash-Kette

```
hash_n = SHA-256( prev_hash_n || canonical_json(event_n ohne hash) )
prev_hash_0 = SHA-256("rp-audit-genesis" || stream_id)
```

- `canonical_json`: deterministische Serialisierung (sortierte Schlüssel, keine Leerzeichen, UTF-8, Zahlen ohne Exponent) –
  dieselbe Kanonisierung wie für Konfigurationsrevisionen (Vorschlag: RFC 8785 JCS).
- Jeder Audit-Strom (Controller; je Router) hat eine eigene Kette mit `stream_id`.
- Ereignisse werden in einer Transaktion mit der auslösenden Änderung geschrieben (gleiche DB-Transaktion), damit kein
  Commit ohne Audit-Eintrag existiert. Ein Fehler beim Audit-Schreiben bricht die Aktion ab (fail closed) – Ausnahme:
  Lesezugriffe und `authz.denied`.
- Serialisierung: Ein einzelner Schreiber pro Strom (Advisory Lock in PostgreSQL), damit `seq` lückenlos bleibt.
- Datenbankrechte: Der Controller-DB-Benutzer hat auf der Audit-Tabelle nur `INSERT` und `SELECT` (Vorschlag: getrennter
  Benutzer bzw. Rolle für den Audit-Schreibpfad; Löschen nach Aufbewahrungsfrist nur durch separaten Wartungsjob mit eigenem
  Benutzer, Abschnitt 6).

## 3. Signierte Checkpoints

- Periodisch (Vorschlag: alle 5 min oder alle 1000 Ereignisse, was zuerst eintritt) und bei Dienstende erzeugt die Audit Engine
  einen **Checkpoint**: `{stream_id, seq, hash, time, key_id}` mit Ed25519-Signatur.
- Der Checkpoint-Schlüssel ist getrennt vom Bundle-Signaturschlüssel und vom TLS-Schlüssel (Klasse K1, [SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)).
- Checkpoints werden in der DB gespeichert **und** in den externen Export geschrieben. Erst der externe Checkpoint schützt gegen
  das Abschneiden der Kette (TM-072), weil ein Angreifer mit DB-Zugriff den externen Stand nicht ändern kann.
- Router: Der Agent signiert lokale Checkpoints mit einem eigenen Schlüssel (abgeleitet bzw. getrennt vom Agent-TLS-Schlüssel,
  in Phase 1 festzulegen); der Controller speichert die empfangenen Router-Checkpoints.

## 4. Verifikation: `rpctl audit verify`

```
rpctl audit verify [--stream <id>|--all] [--from-seq N] [--to-seq M] [--checkpoints <datei|export>] [--format json]
```

Prüft (Vorschlag):

1. Lückenlosigkeit von `seq`.
2. Für jedes Ereignis: `hash` neu berechnen, `prev_hash` stimmt mit Vorgänger überein.
3. Jeder Checkpoint: Signatur gültig, `hash` an Position `seq` stimmt.
4. Optional: Abgleich mit extern exportierten Checkpoints (erkennt Abschneiden und Neuschreiben der Kette).
5. Für Router-Ströme: Übereinstimmung zwischen lokaler Kette und an den Controller übertragener Kette.

Ausgabe: Ergebnis pro Strom, erste fehlerhafte `seq`, Art des Fehlers. Exit-Code ≠ 0 bei jedem Befund. Ein periodischer Job im
Controller führt dieselbe Prüfung aus und erzeugt bei Fehlern `audit.verify.failed` sowie einen Alarm. Die Prüfung ist auch
offline auf einem Export möglich (ohne Controller), damit ein Prüfer nicht der zu prüfenden Instanz vertrauen muss.

## 5. Audit auf Routern und Weiterleitung

- Der Agent schreibt lokale Ereignisse (lokale `rpctl`-Befehle, Break-Glass, automatische Rollbacks, Helper-Fehler,
  abgelehnte Socket-Verbindungen, empfangene Deployments) in einen eigenen hash-verketteten Speicher in SQLite.
- **Weiterleitung über die Outbox:** Ereignisse werden in Reihenfolge an den Controller übertragen und dort per `seq` bestätigt.
  Der Controller übernimmt die Ereignisse unverändert (eigene Kette des Routers) und prüft die Kette beim Empfang.
- Bei Controller-Ausfall bleiben Ereignisse lokal; Outbox-Limit siehe TM-095. Audit-Ereignisse haben die höchste Priorität und
  werden zuletzt verworfen; wird dennoch verworfen, entsteht ein Ereignis `audit.gap.detected` mit dem verlorenen `seq`-Bereich.
- Lokale Abfrage: `rpctl audit list` (Gruppe `rp-admin`/`rp-viewer`).
- Grenzen: root auf dem Router kann den lokalen Speicher manipulieren (A-02); die zeitnahe Weiterleitung begrenzt das Zeitfenster.

## 6. Export und Aufbewahrung

### 6.1 Export

| Ziel | Format | Hinweis |
|---|---|---|
| Syslog über TLS | RFC 5424 über TLS (RFC 5425), strukturierte Daten bzw. JSON in MSG | Empfohlen für unabhängige Ablage beim Betreiber (SIEM). Zertifikatsprüfung des Ziels Pflicht. |
| Datei-/API-Export | JSON Lines inkl. Checkpoints | Für Prüfungen und `rpctl audit verify` offline |
| Webhooks | Ausgewählte Ereignisse (z. B. `auth.mfa.reset`, `local.break_glass`) | Benachrichtigung, kein Ersatz für Archiv |

Exportfehler werden protokolliert und wiederholt (persistente Warteschlange); der Export blockiert nie den Betrieb.

### 6.2 Aufbewahrung ([OQ-024](../memory/OPEN_QUESTIONS.md#oq-024))

Die Fristen sind eine **Entscheidung des Projektinhabers** unter Berücksichtigung gesetzlicher und vertraglicher Vorgaben.
Technischer Vorschlag bis zur Klärung:

| Datenart | Vorschlag | Bemerkung |
|---|---|---|
| Controller-Audit | konfigurierbar, Standard 400 Tage | Löschung nur in ganzen, durch Checkpoints abgeschlossenen Blöcken; ein Lösch-Checkpoint dokumentiert den neuen Anfang der Kette |
| Router-lokales Audit | bis zur bestätigten Übertragung + 30 Tage, begrenzt durch Speicherlimit | – |
| Externer Export | Betreiberentscheidung | außerhalb der Plattform |

## 7. Datenschutz

- **Keine Secrets** im Audit (nur „Feld geändert"); Prüfung durch Canary-Tests ([SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)).
- **Datenminimierung:** Personenbezogene Daten nur, soweit für die Nachvollziehbarkeit nötig (Akteur-ID, Anzeigename, Quell-IP).
  Keine vollständigen Request-Bodies, keine Passwörter, keine fehlgeschlagenen Benutzernamen im Klartext, wenn sie wie Passwörter
  aussehen könnten (Vorschlag: bei `auth.login.failed` nur, wenn der Benutzername existiert; sonst gehasht).
- **Pseudonymisierung nach Kontolöschung:** Das Audit bleibt unveränderlich; die Zuordnung `actor.id → Person` wird in der
  Benutzertabelle entfernt bzw. pseudonymisiert (der in `display` gespeicherte Name bleibt Teil der Kette – deshalb wird empfohlen,
  `display` auf einen Benutzernamen statt auf Klarnamen zu beschränken). Rechtliche Bewertung: Projektinhaber ([OQ-024](../memory/OPEN_QUESTIONS.md#oq-024)).
- **Mandantensicht:** Kunden sehen kein Betreiber-Audit; ein eigenes, gefiltertes Kunden-Audit (nur eigene Aktionen) ist für Phase 7
  vorgesehen ([AUTHORIZATION.md](AUTHORIZATION.md)).
- Zugriff auf das Audit-Log ist selbst auditiert, wenn exportiert wird.

## 8. Tests (geplant)

| Test | Art |
|---|---|
| Kettenaufbau und Verifikation, Manipulation eines Feldes → erkannt an exakter `seq` | Unit |
| Löschen eines Ereignisses, Vertauschen, Abschneiden (mit externem Checkpoint) → erkannt | Unit/Integration |
| Commit ohne Audit unmöglich (Audit-Fehler → Commit schlägt fehl) | Integration |
| DB-Benutzer kann kein `UPDATE`/`DELETE` auf Audit-Tabelle | Integration (PostgreSQL) |
| Router-Outbox: Controller-Ausfall, Wiederverbindung, Reihenfolge und Lücken | netns/E2E |
| Syslog-TLS-Export mit falschem Zielzertifikat → kein Export, Fehlerereignis | Integration |
| Canary-Secret erscheint nie im Audit | Integration |
