# REST-API-Konzept

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0017](../adr/ADR-0017-api-versioning.md) (Proposed),
> [ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md) (Proposed) und
> [ADR-0018](../adr/ADR-0018-secrets-management.md) (Proposed).
> **Maßgeblich bei Widersprüchen:** die ADRs und [DECISIONS.md](../memory/DECISIONS.md).
> Die verbindliche Schnittstellenbeschreibung entsteht ab Phase 1 als OpenAPI-3.1-Dokument in `api/openapi/`
> ([REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md)). Dieses Dokument legt die Konventionen fest,
> an die sich die Spezifikation halten muss.

Abgedeckte Anforderungen: REQ-API-001 … REQ-API-011, REQ-SEC-008, REQ-SEC-009, REQ-SEC-011, REQ-SEC-012,
REQ-SEC-013, REQ-IAM-002, REQ-IAM-003, REQ-UI-008, REQ-UI-009, REQ-CFG-014, REQ-MR-007
([REQUIREMENTS.md](../REQUIREMENTS.md)).

Verwandte Dokumente: [AGENT_PROTOCOL.md](AGENT_PROTOCOL.md) (Controller↔Agent),
[AUTHENTICATION.md](../security/AUTHENTICATION.md), [AUTHORIZATION.md](../security/AUTHORIZATION.md),
[AUDIT_LOGGING.md](../security/AUDIT_LOGGING.md), [DATA_MODEL.md](../architecture/DATA_MODEL.md),
[CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md).

---

## 1. Grundsätze

| # | Grundsatz | Konsequenz |
|---|---|---|
| A1 | **API-first** (REQ-API-002) | Web-UI und `rpctl` (im Remote-Modus) nutzen ausschließlich die öffentliche REST-API. Es gibt keine UI-exklusiven Endpunkte. Eine Funktion gilt erst als fertig, wenn sie über die API erreichbar, dokumentiert und getestet ist ([DEFINITION_OF_DONE.md](../development/DEFINITION_OF_DONE.md)). |
| A2 | **OpenAPI 3.1 ist die Quelle** | Die Spezifikation in `api/openapi/` wird zuerst geändert. Server-Schnittstellen (Go) und der TypeScript-Client des Frontends werden daraus generiert; ein CI-Schritt prüft, dass generierter Code aktuell ist. JSON-Schemas der Konfigurationsobjekte werden aus dem Konfigurationsmodell referenziert ([OQ-004](../memory/OPEN_QUESTIONS.md#oq-004)). |
| A3 | **JSON, UTF-8** | Request- und Response-Bodies sind `application/json; charset=utf-8`, Fehler `application/problem+json`. Feldnamen in `snake_case`. Unbekannte Felder in Requests werden mit `validation.unknown_field` abgelehnt (keine stille Ignorierung). |
| A4 | **Zeitstempel RFC 3339** | Immer UTC mit `Z`, Millisekunden-Auflösung, z. B. `2026-12-20T14:03:11.204Z`. Dauern als ganzzahlige Sekunden mit Suffix im Feldnamen (`timeout_seconds`). |
| A5 | **IDs sind UUIDs** | Vorschlag: UUIDv7 (zeitlich sortierbar, gut für Cursor-Pagination und Indizes). IDs sind opak; Clients dürfen keine Semantik ableiten. Revisionsnummern sind die Ausnahme (monotone Ganzzahl pro Router). |
| A6 | **Absicht und Zustand getrennt** | Soll-Konfiguration (`/config/...`), beobachteter Zustand und dynamische Daten (`/state/...`) und Metriken liegen auf getrennten Pfaden ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md), Abschnitt 7). |
| A7 | **Ehrliche Antworten** | Ein `2xx` auf einen Commit heißt „angenommen", nicht „auf dem Router angewendet". Der tatsächliche Zustand ergibt sich aus Job und Deployment (REQ-MR-007). |
| A8 | **Mandantentrennung serverseitig** | Jede Abfrage wird serverseitig auf den Tenant und die Scopes des Aufrufers gefiltert (Default-Deny). Fremde Ressourcen liefern `404`, nicht `403`, um ihre Existenz nicht preiszugeben (REQ-IAM-003). |
| A9 | **Secrets werden nie zurückgegeben** | Geheime Felder (z. B. WireGuard-Private-Keys, BGP-MD5-Passwörter) sind write-only und erscheinen in Antworten, Diffs und Audit als `"***"` mit zusätzlichem Feld `<name>_set: true` ([SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md)). |

Basis-URL: `https://<controller>:8443/api/v1` (Port provisorisch, [OQ-010](../memory/OPEN_QUESTIONS.md#oq-010)).
Im Standalone-Betrieb stellt der Controller im Local Mode dieselbe API bereit.

## 2. Versionierung

Gemäß [ADR-0017](../adr/ADR-0017-api-versioning.md):

- **Major-Version im Pfad** (`/api/v1`). Ein neuer Major (`/api/v2`) entsteht nur bei inkompatiblen Änderungen und läuft
  eine Übergangszeit parallel.
- **Innerhalb von v1 nur additive Änderungen:** neue Endpunkte, neue optionale Request-Felder, neue Response-Felder,
  neue Enum-Werte. Clients müssen unbekannte Response-Felder und unbekannte Enum-Werte tolerieren (dokumentierte Client-Pflicht).
- **Inkompatibel** (nur mit neuem Major): Entfernen oder Umbenennen von Feldern, Änderung von Typen oder Semantik,
  neue Pflichtfelder, verschärfte Validierung bestehender Felder ohne Übergang.
- **Deprecation:** Veraltete Endpunkte oder Felder werden in der OpenAPI mit `deprecated: true` markiert und liefern die
  Header `Deprecation` (RFC 9745) und `Sunset` (RFC 8594) sowie einen `Link` auf die Migrationsnotiz. Mindestfrist bis zur
  Entfernung: Vorschlag zwei Minor-Releases bzw. sechs Monate, je nachdem was länger ist.
- Die Version des Controllers steht in `GET /api/v1/system/info` (`version`, `api_version`, `schema_version`).
- Die API-Version ist unabhängig von der Version des Konfigurationsmodells (`schema_version`, siehe
  [CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md)).

## 3. Authentifizierung

Details und Parameter: [AUTHENTICATION.md](../security/AUTHENTICATION.md).

| Verfahren | Einsatz | Transport | CSRF |
|---|---|---|---|
| **Session-Cookie** | Web-UI | `__Host-rp_session` (Secure, HttpOnly, SameSite=Strict); serverseitige Session, Idle-Timeout 30 min, absolut 12 h | Synchronizer-Token im Header `X-CSRF-Token` für alle zustandsändernden Methoden |
| **Bearer-Token** | Integrationen, Skripte, `rpctl` remote | `Authorization: Bearer rpt_<…>`; 256 Bit Zufall, gespeichert nur als SHA-256-Hash, Scopes, Ablaufdatum, Rotation | entfällt (kein Ambient-Credential) |
| **OIDC** (Phase 6) | Web-UI-Login über externen IdP | führt zu einer Session wie oben | wie Session |

Regeln:

- Login-Endpunkte (`POST /api/v1/auth/login`, `/auth/mfa/verify`, `/auth/logout`) sind die einzigen Endpunkte ohne
  vorherige Authentifizierung (plus `GET /api/v1/system/health` ohne Detailangaben). Sie unterliegen strengem Rate Limiting
  und Brute-Force-Schutz (REQ-SEC-011).
- Ein Request mit Cookie **und** Bearer-Token wird mit `400 auth.ambiguous_credentials` abgelehnt.
- Tokens werden nie in URLs akzeptiert (kein `?access_token=`), auch nicht für WebSocket (Abschnitt 14).
- Management-IP-Allowlists (REQ-SEC-010) gelten pro Benutzer, Token und global; Verstoß → `403 auth.ip_not_allowed`.
- Ein Token erbt nie mehr Rechte als sein Besitzer zum Zeitpunkt der Nutzung (Schnittmenge aus Token-Scopes und aktuellen
  Rollen des Besitzers). Ein Service-Account (`api_service`) ist ein eigener Principal ohne interaktives Login.

## 4. Scopes

Rechte ergeben sich aus **Rolle × Ressourcen-Scope** ([AUTHORIZATION.md](../security/AUTHORIZATION.md)). API-Tokens
schränken zusätzlich über **Token-Scopes** ein (REQ-API-003). Token-Scopes haben die Form `<bereich>:<aktion>`.

| Token-Scope | Erlaubt (sofern Rolle und Ressourcen-Scope es zulassen) |
|---|---|
| `inventory:read` / `inventory:write` | Sites, Router, HA-Gruppen, Capabilities lesen bzw. ändern |
| `config:read` | Candidate, Revisionen, Diffs lesen |
| `config:write` | Candidate bearbeiten, validieren |
| `config:commit` | Commit, Confirm, Rollback auslösen |
| `state:read` | Ist-Zustand und dynamische Daten (`/state/...`) |
| `metrics:read` | Metrikabfragen und Live-Abonnements |
| `changes:write` / `changes:approve` | Change-Requests anlegen bzw. freigeben (Vier-Augen) |
| `jobs:read` | Jobs und Deployments verfolgen |
| `backups:read` / `backups:write` | Backups auflisten/herunterladen bzw. erstellen/wiederherstellen |
| `audit:read` | Audit-Ereignisse lesen |
| `ipam:read` / `ipam:write` | IPAM-Pools, Präfixe, Adressen |
| `integrations:provision` | Produkt-Lebenszyklus über `/integrations/...` ([TRANSFIBRE_INTEGRATION.md](TRANSFIBRE_INTEGRATION.md)) |
| `webhooks:write` | Webhook-Abonnements verwalten |
| `admin:iam` | Benutzer, Rollen, Tokens anderer Principals (nie für `api_service` vergebbar) |

Ressourcen-Scopes (tenant, site, router, ha_group, customer_network, feature) werden pro Rollenzuweisung festgelegt,
nicht pro Token-Scope. Ein Token ohne passenden Token-Scope erhält `403 authz.scope_missing` mit dem fehlenden Scope im
Feld `required_scope`.

## 5. Ressourcenübersicht

Alle Pfade relativ zu `/api/v1`. „Phase" bezeichnet die erste Phase, in der der Endpunkt benötigt wird
([ROADMAP.md](../../ROADMAP.md)).

| Ressource | Pfade (Auswahl) | Zweck | Phase |
|---|---|---|---|
| System | `GET /system/info`, `GET /system/health` | Version, Schema-Version, Health (ohne Interna für Unauthentifizierte) | 1 |
| Auth | `/auth/login`, `/auth/mfa/verify`, `/auth/logout`, `/auth/sessions`, `/auth/passkeys/...`, `/auth/oidc/...` | Anmeldung, Sessions, MFA | 1 (Passkeys, OIDC: 6) |
| Tenants | `/tenants`, `/tenants/{id}` | Mandanten ([OQ-014](../memory/OPEN_QUESTIONS.md#oq-014)) | 1 |
| Customers | `/customers`, `/customers/{id}` | Endkunden eines Tenants, inkl. `external_refs` | 1 (Modell), 7 |
| Users | `/users`, `/users/{id}`, `/users/{id}/role-bindings`, `/users/me` | Benutzerverwaltung | 1 |
| Roles | `/roles`, `/roles/{name}` | Rollenkatalog (vordefinierte Rollen nur lesbar) | 1 |
| Tokens | `/tokens`, `/tokens/{id}`, `POST /tokens/{id}/rotate` | API-Tokens; Klartext nur in der Antwort auf Erstellen/Rotieren | 1 |
| Sites | `/sites`, `/sites/{id}` | Standorte | 1 (Basis), 6 |
| Routers | `/routers`, `/routers/{id}`, `POST /routers/{id}/enrollment-tokens`, `POST /routers/{id}/revoke` | Inventar, Enrollment, Revocation | 1 |
| Capabilities | `GET /routers/{id}/capabilities` | Erkannte Fähigkeiten inkl. Begründung für „nicht verfügbar" (REQ-OS-007) | 1 |
| Candidate | `GET/PATCH /routers/{id}/config/candidate`, `POST .../candidate/validate`, `POST .../candidate/dry-run`, `DELETE .../candidate` | Bearbeiten (JSON Merge Patch oder JSON Patch), Validierung, Dry Run, Verwerfen | 2 |
| Revisions | `GET /routers/{id}/config/revisions`, `GET .../revisions/{rev}`, `GET .../revisions/{rev}/artifacts` | Historie (Autor, Zeit, Kommentar, Ticket), gerenderte Artefakte (maskiert) | 2 |
| Diff | `GET /routers/{id}/config/diff?from=<rev>&to=<rev|candidate>&format=model|rendered` | Modell- und Artefakt-Diff (REQ-CFG-009) | 2 |
| Commit | `POST /routers/{id}/config/commit` | Candidate → neue Revision → Deployment (Job, 202) | 2 |
| Confirm | `POST /routers/{id}/config/confirm` | Bestätigung einer `pending-confirm`-Revision | 2 |
| Rollback | `POST /routers/{id}/config/rollback` | Rollback auf eine Revision (Default: letzte `confirmed`) über die normale Pipeline (Job, 202) | 2 |
| State | `GET /routers/{id}/state/interfaces`, `.../state/routes`, `.../state/bgp/neighbors`, `.../state/bgp/rib`, `.../state/ospf/neighbors`, `.../state/ospf/lsdb`, `.../state/neighbors` (ARP/ND), `.../state/conntrack`, `.../state/firewall/counters`, `.../state/vrrp`, `.../state/tunnels`, `.../state/drift`, `.../state/services` | Ist-Zustand und dynamisch erlernte Daten, live vom Agent abgefragt, paginiert, nie Teil von Revisionen | 1 (Basis) – 5 |
| HA-Gruppen | `/ha-groups`, `/ha-groups/{id}`, `POST .../failover`, `POST .../maintenance` | HA-Gruppen, geplanter Failover, Wartungsmodus | 5 |
| Templates | `/templates`, `/templates/{id}`, `POST .../render-preview` | Vorlagen und gemeinsame Policies | 6 |
| Change Requests | `/change-requests`, `/change-requests/{id}`, `POST .../submit`, `.../approve`, `.../reject`, `.../schedule`, `.../cancel` | Change Management, Vier-Augen, Zeitpläne | 6 |
| Deployments | `/deployments`, `/deployments/{id}`, `/deployments/{id}/targets` | Zustellung von Revisionen mit Zustand pro Router | 2 |
| Jobs | `/jobs`, `/jobs/{id}`, `POST /jobs/{id}/cancel` | Asynchrone Vorgänge | 2 |
| Backups | `/backups`, `/backups/{id}`, `GET .../download`, `POST .../restore`, `/backup-targets` | Konfigurations- und DB-Backups, Ziele (S3) | 2 (lokal), 6 |
| Audit | `GET /audit-events`, `GET /audit-events/{id}`, `GET /audit-events/verify` | Audit-Abfrage, Ketten-Verifikation (nur lesend) | 1 |
| Alerts | `/alerts`, `/alerts/{id}/acknowledge`, `/alert-rules`, `/notification-channels` | Alarme und Benachrichtigungskanäle ([OQ-011](../memory/OPEN_QUESTIONS.md#oq-011)) | 6 |
| Metrics | `GET /metrics/query`, `GET /metrics/query_range` | Abgeleitete, mandantengefilterte Metrikabfragen (kein direkter Zugriff auf VictoriaMetrics) | 6 |
| Webhooks | `/webhooks`, `/webhooks/{id}`, `POST .../test`, `GET .../deliveries` | Abonnements und Zustellprotokoll | 6 |
| Updates | `/updates/channels`, `/updates/available`, `/updates/rollouts` | Software-Updates, rollierende Rollouts | 6 |
| IPAM | `/ipam/pools`, `/ipam/prefixes`, `/ipam/addresses`, `POST /ipam/pools/{id}/allocate`, `/ipam/vrfs`, `/ipam/asns` | Interne IPAM, Autorität pro Pool ([NETBOX_INTEGRATION.md](NETBOX_INTEGRATION.md)) | 7 |
| Integrations | `/integrations/netbox/...`, `/integrations/transfibre/services`, `/integrations/transfibre/services/{id}/{provision|modify|suspend|unsuspend|terminate}` | Externe Systeme ([TRANSFIBRE_INTEGRATION.md](TRANSFIBRE_INTEGRATION.md)) | 7 |
| WebSocket | `GET /ws` (Upgrade) | Live-Status und Live-Metriken | 6 |

Konfigurationsobjekte innerhalb eines Routers (Interfaces, BGP-Nachbarn, Firewall-Regeln …) sind **keine** eigenen
Top-Level-REST-Ressourcen, sondern Teile des Candidate-Dokuments. Für komfortablen Zugriff bietet die API
Unterpfade wie `GET/PATCH /routers/{id}/config/candidate/interfaces/{name}`; sie wirken immer auf den Candidate und
nie direkt auf das System. Begründung: eine Quelle der Wahrheit, ein Commit-Pfad ([ADR-0011](../adr/ADR-0011-declarative-configuration-model.md)).

## 6. Pagination, Filter, Sortierung, Feldauswahl

### 6.1 Cursor-Pagination

```
GET /api/v1/routers?limit=50&cursor=eyJrIjoiMDE5M...
```

| Parameter / Feld | Bedeutung |
|---|---|
| `limit` | 1–500, Default 50. Für `/state/...`-Endpunkte mit großen Datenmengen (RIB, conntrack) Default 100, Maximum 1000. |
| `cursor` | Opaque, vom Server signiert (HMAC), enthält Sortschlüssel und Filter-Hash. Ein Cursor mit anderen Filtern → `400 validation.cursor_mismatch`. |
| Antwort `data` | Array der Elemente |
| Antwort `page.next_cursor` | `null` am Ende |
| Antwort `page.total` | Nur, wenn günstig ermittelbar; sonst fehlt das Feld. Für große Tabellen gibt es `page.total_estimate`. |

Offset-Pagination wird nicht angeboten (instabil bei Änderungen, teuer bei großen Tabellen; REQ-UI-009).

Für dynamische Daten vom Agent (z. B. BGP-RIB mit 1 Mio. Einträgen) ist der Cursor an einen **Snapshot** gebunden,
sofern die Quelle das unterstützt; sonst ist die Konsistenz zwischen Seiten ausdrücklich nicht garantiert und die Antwort
enthält `page.consistency: "live"`.

### 6.2 Filter

- Gleichheit: `filter[status]=online`, mehrere Werte als Liste: `filter[status]=online,degraded`.
- Operatoren als Suffix: `filter[created_at][gte]=2026-12-01T00:00:00Z`, `[lte]`, `[gt]`, `[lt]`, `[ne]`, `[prefix]`.
- Netzwerkspezifisch für `/state/routes` und `/ipam/...`: `filter[prefix][contains]=192.0.2.10` (Longest-Match-Suche),
  `filter[prefix][within]=198.51.100.0/24`, `filter[prefix][exact]=2001:db8::/48`.
- Volltextsuche: `q=<text>` nur auf dafür freigegebenen Feldern; globale Suche über `GET /search?q=` (Phase 6, REQ-UI-005).
- Erlaubte Filterfelder sind pro Endpunkt in der OpenAPI aufgezählt; unbekannte Filter → `400 validation.unknown_filter`.

### 6.3 Sortierung

`sort=-created_at,name` – Komma-Liste, `-` für absteigend. Nur indizierte Felder sind sortierbar
(Liste in der OpenAPI). Die Sortierung ist immer um die ID als Tie-Breaker ergänzt, damit Cursor stabil sind.

### 6.4 Feldauswahl und Einbettung

- `fields=id,name,status` reduziert die Antwort (Sparse Fieldsets). `id` wird immer geliefert.
- `include=site,capabilities` bettet verbundene Ressourcen ein, nur dokumentierte Relationen, maximal eine Ebene.

## 7. Idempotency Keys

REQ-API-004. Gilt für alle `POST`-Endpunkte, die Ressourcen anlegen oder Aktionen auslösen
(Pflicht für `commit`, `rollback`, `/integrations/...`, `enrollment-tokens`, `backups`, `restore`; empfohlen für alle übrigen).

| Aspekt | Festlegung (Vorschlag) |
|---|---|
| Header | `Idempotency-Key: <1–255 Zeichen, empfohlen UUID>` |
| Geltungsbereich | pro Principal (Benutzer bzw. Token-Besitzer) und Endpunkt |
| Speicherdauer | 24 h ab erster Verarbeitung (für `/integrations/...` 7 Tage, weil Panel-Wiederholungen länger dauern können) |
| Gespeichert | Hash des Keys, SHA-256 über Methode + Pfad + kanonischen Body, Status, Antwort (ohne Secrets) |
| Wiederholung mit identischem Request | Gespeicherte Antwort wird erneut geliefert, Header `Idempotent-Replayed: true`. Kein zweites Audit-Ereignis der Aktion, aber ein Zugriffslog-Eintrag. |
| Gleicher Key, anderer Body | `422 conflict.idempotency_key_reused` |
| Gleicher Key, Erstverarbeitung läuft noch | `409 conflict.idempotency_in_progress` mit `Retry-After` |
| Fehlender Key, wo Pflicht | `400 validation.idempotency_key_required` |

Bei asynchronen Aktionen liefert die Wiederholung dieselbe Job-ID; der Client kann so nach einem Netzwerkfehler gefahrlos
erneut senden.

## 8. Optimistic Locking

REQ-CFG-014. Jede veränderbare Ressource liefert einen `ETag`.

- Normale Ressourcen: `ETag` = starke Versionskennung (`"v17"` aus einer Versionsspalte).
- Candidate eines Routers: `ETag` kodiert `base_revision` und die Changeset-Version, z. B. `"r42-c7"`.
- Schreibende Requests (`PUT`, `PATCH`, `DELETE`, sowie `POST .../config/commit`) **müssen** `If-Match` senden.
  - fehlt der Header → `428 Precondition Required`, Code `conflict.precondition_required`;
  - passt er nicht → `412 Precondition Failed`, Code `conflict.etag_mismatch`, im Body `current_etag` und – beim Candidate –
    `current_base_revision`, damit der Client einen Rebase anbieten kann.
- Ein Commit gegen eine `base_revision`, die nicht mehr die aktuelle Running-Revision des Routers ist, wird mit
  `409 config.base_revision_outdated` abgelehnt; die UI bietet Diff gegen die neue Basis und Rebase an.

## 9. Asynchrone Jobs

REQ-API-005. Vorgänge, die den Router berühren oder länger als ca. 1 s dauern können, sind asynchron:
Commit, Rollback, Backup/Restore, Update-Rollouts, Diagnostics, Provisionierung über Integrationen, große Exporte.

```
POST /api/v1/routers/0193d6f2-.../config/commit      → 202 Accepted
Location: /api/v1/jobs/0193d6f4-7a1c-7c3e-9d0a-5b2e1f6a9c01
```

```json
{
  "job": {
    "id": "0193d6f4-7a1c-7c3e-9d0a-5b2e1f6a9c01",
    "type": "config.commit",
    "status": "running",
    "created_at": "2026-12-20T14:03:11.204Z",
    "links": { "self": "/api/v1/jobs/0193d6f4-...", "deployment": "/api/v1/deployments/0193d6f4-..." }
  }
}
```

### Statusmodell

| Job-Status | Bedeutung | Terminal |
|---|---|---|
| `queued` | angenommen, wartet auf Ausführung | nein |
| `running` | in Bearbeitung (Teilfortschritt in `progress`) | nein |
| `waiting` | wartet auf externes Ereignis (z. B. Router offline, Confirm, Freigabe); Grund in `waiting_reason` | nein |
| `succeeded` | vollständig erfolgreich | ja |
| `partially_failed` | bei Multi-Router-Jobs: mindestens ein Ziel fehlgeschlagen | ja |
| `failed` | fehlgeschlagen; Fehler als Problem-Objekt in `error` | ja |
| `cancelled` | abgebrochen (nur möglich, solange kein Schritt auf einem Router begonnen hat) | ja |

Router-spezifische Zustände stehen **nicht** im Job, sondern im Deployment pro Ziel:
`queued`, `offline_waiting`, `delivering`, `applying`, `pending_confirm`, `confirmed`, `failed`, `rolled_back`,
`conflict`, `cancelled` ([MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md)). Ein Commit-Job ist erst `succeeded`, wenn
alle Ziele `confirmed` sind; `pending_confirm` hält den Job in `waiting`. So meldet die API nie Erfolg für nicht
bestätigte Änderungen (REQ-MR-007).

Clients verfolgen Jobs per Polling (`GET /jobs/{id}`, Header `Retry-After` als Hinweis), per WebSocket-Abonnement
`job:{id}` oder per Webhook `job.completed`. Abgeschlossene Jobs werden Vorschlag 90 Tage aufbewahrt
([OQ-024](../memory/OPEN_QUESTIONS.md#oq-024)).

## 10. Fehlerformat (RFC 9457)

REQ-API-009, C-011. Alle Fehler werden als `application/problem+json` geliefert.

```json
{
  "type": "https://docs.router-platform.invalid/problems/config.validation.reference_missing",
  "title": "Referenced object does not exist",
  "status": 422,
  "detail": "Interface 'eth1.300' references VLAN parent 'bond1', which is not defined in the candidate.",
  "instance": "/api/v1/routers/0193d6f2-1b7e-7a44-8c51-3f0e2a9b7d10/config/candidate/validate",
  "code": "config.validation.reference_missing",
  "request_id": "req_0193d6f5c2a87b1e",
  "errors": [
    {
      "pointer": "/interfaces/vlans/eth1.300/parent",
      "code": "config.validation.reference_missing",
      "detail": "Unknown interface 'bond1'."
    }
  ]
}
```

| Feld | Pflicht | Bedeutung |
|---|---|---|
| `type` | ja | URI der Fehlerbeschreibung. Die Domain ist bis zum Branding ein Platzhalter (`.invalid`, [OQ-001](../memory/OPEN_QUESTIONS.md#oq-001)). |
| `title`, `status`, `detail`, `instance` | ja (`detail` optional) | gemäß RFC 9457; `title`/`detail` englisch, die UI übersetzt anhand von `code` |
| `code` | ja | stabiler, maschinenlesbarer Code; Teil des API-Vertrags (Änderung = inkompatibel) |
| `request_id` | ja | identisch mit Response-Header `X-Request-ID`, im Server-Log und Audit auffindbar |
| `errors[]` | nein | Einzelfehler mit JSON Pointer (RFC 6901) auf das betroffene Feld |
| `retryable` | nein | `true`, wenn eine Wiederholung desselben Requests (mit gleichem `Idempotency-Key`) sinnvoll ist |
| `retry_after_seconds`, `required_scope`, `current_etag`, `capability` … | nein | codespezifische Zusatzfelder, in der OpenAPI dokumentiert |

Regeln: Keine Stacktraces, SQL-Fragmente, internen Pfade, Hostnamen oder Secrets in Fehlern. `internal.*`-Fehler enthalten
nur `request_id`; Details stehen ausschließlich im Server-Log. Die UI zeigt `code` und `request_id` kopierbar an (REQ-UI-008,
[UX_SPECIFICATION.md](../frontend/UX_SPECIFICATION.md)).

### Katalog der Fehlercode-Präfixe

| Präfix | Typischer Status | Bedeutung | Beispiele |
|---|---|---|---|
| `auth.` | 401, 403 | Authentifizierung fehlgeschlagen oder unzulässig | `auth.invalid_credentials`, `auth.mfa_required`, `auth.session_expired`, `auth.token_expired`, `auth.ip_not_allowed`, `auth.ambiguous_credentials`, `auth.csrf_invalid` |
| `authz.` | 403 (404 bei fremdem Tenant) | Autorisierung | `authz.forbidden`, `authz.scope_missing`, `authz.four_eyes_required`, `authz.self_approval_forbidden` |
| `validation.` | 400, 422 | Request-Ebene (Syntax, Parameter) | `validation.invalid_json`, `validation.unknown_field`, `validation.unknown_filter`, `validation.cursor_mismatch`, `validation.idempotency_key_required` |
| `config.` | 409, 422 | Konfigurationsmodell und Commit-Ablauf | `config.validation.reference_missing`, `config.validation.semantic`, `config.validation.mtu_inconsistent`, `config.base_revision_outdated`, `config.no_pending_confirm`, `config.management_access_at_risk`, `config.export_policy_missing` |
| `conflict.` | 409, 412, 422, 428 | Nebenläufigkeit und Idempotenz | `conflict.etag_mismatch`, `conflict.precondition_required`, `conflict.idempotency_key_reused`, `conflict.idempotency_in_progress`, `conflict.resource_exists`, `conflict.external_id_taken`, `conflict.operation_in_progress` |
| `capability.` | 422 | Zielrouter kann die Funktion nicht (REQ-CFG-007) | `capability.missing` mit Feld `capability` und `reason` (z. B. „kernel module `vrf` not loaded") |
| `router.` | 409, 503, 504 | Zustand/Erreichbarkeit des Routers | `router.offline`, `router.revoked`, `router.busy` (laufende Transaktion), `router.state_query_timeout`, `router.version_incompatible` |
| `job.` | 404, 409 | Job-Lebenszyklus | `job.not_cancellable`, `job.already_finished` |
| `rate_limit.` | 429 | Rate Limit überschritten | `rate_limit.exceeded`, `rate_limit.login_locked` |
| `ipam.` | 409, 422 | IPAM-Zuweisungen und Autorität | `ipam.pool_exhausted`, `ipam.overlap`, `ipam.authority_external` |
| `integration.` | 404, 422, 502 | Integrationen (TransFibre, NetBox) | `integration.product_unknown`, `integration.parameter_out_of_range`, `integration.quota_exceeded`, `integration.upstream_unavailable` |
| `internal.` | 500, 503 | Unerwarteter Fehler, Abhängigkeit nicht verfügbar | `internal.error`, `internal.database_unavailable`, `internal.dependency_unavailable` |

Weitere Präfixe (z. B. `backup.`, `update.`) dürfen per Ergänzung dieses Katalogs eingeführt werden; Codes
werden nie wiederverwendet.

## 11. HTTP-Statuscodes

| Status | Verwendung |
|---|---|
| 200 OK | Erfolgreiches Lesen, synchrone Änderung mit Antwortkörper |
| 201 Created | Ressource angelegt, `Location`-Header |
| 202 Accepted | Asynchroner Job angelegt, `Location: /api/v1/jobs/{id}` |
| 204 No Content | Erfolgreiches Löschen / Aktion ohne Körper |
| 400 Bad Request | Syntaktisch ungültiger Request (`validation.*`) |
| 401 Unauthorized | Nicht oder nicht mehr authentifiziert |
| 403 Forbidden | Authentifiziert, aber nicht berechtigt (innerhalb des eigenen Tenants) |
| 404 Not Found | Existiert nicht oder ist für den Aufrufer nicht sichtbar |
| 405 Method Not Allowed | Methode nicht unterstützt |
| 409 Conflict | Zustandskonflikt (`config.base_revision_outdated`, `router.busy`, `conflict.resource_exists`) |
| 412 Precondition Failed | `If-Match` passt nicht |
| 413 Content Too Large | Body größer als Limit (Vorschlag 1 MiB, Backup-Uploads gesondert) |
| 415 Unsupported Media Type | Falscher `Content-Type` |
| 422 Unprocessable Content | Semantisch ungültig (Konfigurationsvalidierung, Capabilities) |
| 428 Precondition Required | `If-Match` fehlt |
| 429 Too Many Requests | Rate Limit, mit `Retry-After` |
| 500 Internal Server Error | Unerwarteter Fehler |
| 503 Service Unavailable | Wartung, Datenbank nicht verfügbar; `Retry-After` |
| 504 Gateway Timeout | Live-Abfrage beim Agent hat das Zeitlimit überschritten |

## 12. Rate Limiting

REQ-SEC-011. Token-Bucket pro Principal und zusätzlich pro Quell-IP; strengere Buckets für Login, MFA,
Token-Erstellung und Live-Abfragen an Router (`/state/...`, weil sie Last auf dem Router erzeugen).

Header (Vorschlag nach dem IETF-Entwurf „RateLimit header fields for HTTP"; Entwurfsstand ändert sich, Recherchestand
2026-12, nicht verifiziert):

```
RateLimit-Policy: "default";q=600;w=60
RateLimit: "default";r=412;t=17
Retry-After: 17            (nur bei 429)
```

Bis zur Stabilisierung des Standards dokumentiert die OpenAPI die exakte Header-Form; Clients sollen sich primär auf
`429` + `Retry-After` verlassen. Login-Sperren (`rate_limit.login_locked`) verraten nicht, ob der Benutzer existiert.

## 13. Webhooks

REQ-API-006 (Phase 6). Webhooks informieren externe Systeme über Ereignisse. Sie sind Hinweise, keine Quelle der
Wahrheit: Empfänger sollen den aktuellen Zustand per API nachladen.

### 13.1 Ereignistypen (Auswahl)

| Ereignis | Auslöser |
|---|---|
| `job.completed` | Job erreicht einen Terminalzustand (inkl. Status und Fehlercode) |
| `deployment.target_changed` | Deployment-Zustand eines Routers ändert sich (z. B. `pending_confirm`, `rolled_back`, `conflict`) |
| `config.committed`, `config.confirmed`, `config.rolled_back` | Revisionsereignisse |
| `router.online`, `router.offline`, `router.drift_detected`, `router.enrolled`, `router.revoked` | Inventar und Zustand |
| `ha.failover` | VRRP-Rollenwechsel in einer HA-Gruppe |
| `alert.firing`, `alert.resolved` | Alarme |
| `change_request.submitted`, `.approved`, `.rejected` | Change Management |
| `service.provisioned`, `service.modified`, `service.suspended`, `service.unsuspended`, `service.terminated`, `service.failed` | Integrationen ([TRANSFIBRE_INTEGRATION.md](TRANSFIBRE_INTEGRATION.md)) |
| `webhook.test` | manueller Test |

Abonnements filtern nach Ereignistyp und werden auf den Tenant und die Ressourcen-Scopes des anlegenden Principals
beschränkt; ein Webhook sieht nie Ereignisse, die sein Besitzer nicht lesen dürfte.

### 13.2 Format und Signatur

```
POST <webhook-url>
Content-Type: application/json
Webhook-Id: evt_0193d6f7a0b2...
Webhook-Timestamp: 1797775391
Webhook-Signature: v1=5b0d0b8c3c...   (hex, HMAC-SHA256)
```

- Signaturbasis: `<Webhook-Id>.<Webhook-Timestamp>.<raw body>`; Schlüssel: pro Abonnement erzeugtes Secret (256 Bit),
  nur bei Erstellung/Rotation einmalig angezeigt, verschlüsselt gespeichert.
- Rotation: zwei gleichzeitig gültige Secrets während einer Übergangszeit (mehrere `v1=`-Werte im Header).
- Empfänger-Pflicht (dokumentiert): Signatur in konstanter Zeit prüfen, Zeitstempel-Toleranz ±5 min, `Webhook-Id` zur
  Duplikaterkennung speichern (Replay-Schutz).
- Body: `{ "id", "type", "occurred_at", "tenant_id", "data": { … } }`; keine Secrets, nur IDs und Zustände.

### 13.3 Zustellung und Wiederholungen

- At-least-once. Erfolgreich ist nur `2xx` innerhalb von 10 s.
- Wiederholungen mit exponentiellem Backoff und Jitter (Vorschlag: 30 s, 2 min, 10 min, 30 min, 1 h, 3 h, 6 h, 12 h;
  danach `failed`). Nach anhaltenden Fehlern (Vorschlag 24 h) wird das Abonnement `disabled` und ein Alarm erzeugt.
- Reihenfolge ist nicht garantiert; `occurred_at` und Ressourcen-Versionen ermöglichen Ordnung beim Empfänger.
- Zustellprotokoll unter `/webhooks/{id}/deliveries` (Status, Latenz, Antwortcode, gekürzter Antwortkörper ohne Header).
- Redirects werden nicht verfolgt.

### 13.4 SSRF-Schutz

REQ-SEC-012. Webhook-Ziele (und alle anderen vom Benutzer konfigurierbaren ausgehenden URLs, z. B. Discord-Kanäle,
NetBox, S3-Endpunkte) laufen durch denselben Egress-Filter:

1. **Nur HTTPS**, Zertifikatsprüfung gegen das System-CA-Bundle (plus optional explizit hinterlegte CA), kein
   `InsecureSkipVerify`.
2. **Ziel-Adressen werden nach der DNS-Auflösung geprüft.** Verboten sind ohne ausdrückliche Freigabe durch
   `super_admin` (Allowlist auf Präfix-Ebene, auditiert): Loopback, RFC 1918, `100.64.0.0/10`, Link-Local
   (`169.254.0.0/16`, `fe80::/10`), ULA `fc00::/7`, Multicast, unspezifizierte Adressen, IPv4-mapped IPv6 solcher Ziele,
   Cloud-Metadaten-Adressen sowie die eigenen Management-Netze des Controllers und aller Router.
3. **DNS-Rebinding-Schutz:** Auflösung genau einmal pro Zustellung; die Verbindung wird zur geprüften IP aufgebaut
   (eigener Dialer, SNI/Host bleibt der Name). Jede aufgelöste Adresse muss die Prüfung bestehen.
4. Keine Redirects, Antwortgröße begrenzt (Vorschlag 64 KiB gelesen), Timeouts (Connect 5 s, gesamt 10 s).
5. Ausgehender Proxy optional konfigurierbar; die Prüfung gilt dann für das Ziel, nicht nur für den Proxy.

## 14. WebSocket

REQ-API-007, REQ-UI-007 (Phase 6). Endpunkt `GET /api/v1/ws` mit Subprotokoll `rp.v1`.

**Authentifizierung**

- UI: Session-Cookie beim Upgrade; zusätzlich Prüfung des `Origin`-Headers gegen die konfigurierte Controller-Origin
  (Schutz vor Cross-Site WebSocket Hijacking).
- Integrationen: Bearer-Token im `Authorization`-Header des Upgrade-Requests. Wo der Client das nicht kann, wird ein
  kurzlebiges, einmaliges Ticket über `POST /api/v1/ws/tickets` (Gültigkeit 30 s) als erste Nachricht
  `{"op":"auth","ticket":"…"}` gesendet – nie als Query-Parameter, damit es nicht in Logs landet. Bis zur erfolgreichen
  Authentifizierung nimmt der Server nur diese Nachricht an und schließt die Verbindung nach 5 s (Close-Code 4401).
- Ablauf oder Widerruf von Session/Token beendet die Verbindung (Close-Code 4401); Rechteänderungen werden spätestens
  nach 60 s wirksam (Abonnements werden neu autorisiert).

**Nachrichtenformat** (JSON, ein Objekt pro Frame)

```json
{ "op": "subscribe", "id": "c1", "topic": "router.state:0193d6f2-1b7e-7a44-8c51-3f0e2a9b7d10" }
{ "op": "subscribed", "id": "c1", "topic": "router.state:0193d6f2-...", "snapshot": { "status": "online", "revision": 42 } }
{ "op": "event", "topic": "router.state:0193d6f2-...", "seq": 118, "ts": "2026-12-20T14:05:00.000Z", "data": { "status": "degraded" } }
{ "op": "unsubscribe", "id": "c2", "topic": "router.state:0193d6f2-..." }
{ "op": "error", "id": "c3", "code": "authz.forbidden", "request_id": "req_..." }
{ "op": "ping" } / { "op": "pong" }
```

**Topics** (Auswahl): `router.state:{id}`, `router.metrics.live:{id}?interfaces=eth0,eth1&interval=1s`,
`job:{id}`, `deployment:{id}`, `alerts`, `audit` (nur mit `audit:read`), `fleet.summary`.
Jedes Abonnement wird einzeln autorisiert. Live-Metriken lösen auf dem Controller ein `LiveMetricsSubscribe` zum Agent aus
([AGENT_PROTOCOL.md](AGENT_PROTOCOL.md)); mehrere Browser-Abonnements desselben Routers werden gebündelt.

**Backpressure**

- Pro Verbindung begrenzte Sende-Warteschlange (Vorschlag 1 000 Nachrichten / 1 MiB). Für Zustandstopics werden bei Stau
  ältere Updates zusammengefasst (latest-wins); für Metriken werden Samples verworfen und ein
  `{"op":"gap","topic":…,"dropped":n}` gesendet. Ereignistopics (Jobs, Alerts) verwerfen nicht still, sondern schließen das
  Abonnement mit `resync_required`; der Client lädt per REST nach.
- Limits: Vorschlag max. 50 Abonnements und 5 Live-Metrik-Abonnements pro Verbindung, max. Intervall-Auflösung 1 s.
- `seq` ist pro Topic monoton; Lücken zeigen dem Client verpasste Nachrichten an.
- Keepalive: Server-Ping alle 20 s, Verbindung wird nach 60 s ohne Pong geschlossen.

## 15. Audit-Pflicht

REQ-API-011, REQ-SEC-015. Jeder schreibende Aufruf (`POST`, `PUT`, `PATCH`, `DELETE`) erzeugt – erfolgreich oder abgelehnt
nach Authentifizierung – ein Audit-Ereignis mit: Principal (Benutzer/Token-ID, nie Token-Klartext), Rolle, Tenant,
Quell-IP, User-Agent, `request_id`, Methode, Pfad-Template, Ressourcen-IDs, Ergebnis (Status, `code`), bei
Konfigurationsänderungen Changeset- bzw. Revisions-ID und Diff-Hash (Diff selbst mit maskierten Secrets in der Revision).
Zusätzlich auditiert werden lesende Zugriffe auf sensible Daten: Backup-Downloads, Audit-Exporte, Token-Listen,
Abfragen von `/state/conntrack` (personenbezogene Verbindungsdaten). Fehlgeschlagene Logins werden auditiert.
Format und Hash-Verkettung: [AUDIT_LOGGING.md](../security/AUDIT_LOGGING.md).

## 16. Beispiel-Requests

Alle Adressen sind Dokumentationsadressen (C-005); der Controller-Hostname ist ein Platzhalter.

**Candidate ändern (Adresse an Interface)**

```http
PATCH /api/v1/routers/0193d6f2-1b7e-7a44-8c51-3f0e2a9b7d10/config/candidate/interfaces/eth1
Host: controller.example.invalid:8443
Authorization: Bearer rpt_<redacted>
Content-Type: application/merge-patch+json
If-Match: "r42-c0"

{ "addresses": ["192.0.2.1/24", "2001:db8:10::1/64"], "mtu": 1500, "description": "lab uplink" }
```

→ `200 OK`, `ETag: "r42-c1"`, Body: aktualisiertes Objekt plus `validation`-Kurzstatus.

**Diff ansehen**

```http
GET /api/v1/routers/0193d6f2-.../config/diff?from=42&to=candidate&format=model
```

**Commit Confirmed**

```http
POST /api/v1/routers/0193d6f2-.../config/commit
Idempotency-Key: 6f1c2f0e-3b9a-4f63-8d2e-0c9a1b7e5d44
If-Match: "r42-c1"
Content-Type: application/json

{ "comment": "Add uplink addressing", "ticket_ref": "CHG-1042", "confirm": { "mode": "confirmed", "timeout_seconds": 300 } }
```

→ `202 Accepted`, `Location: /api/v1/jobs/0193d6f4-...`. Bei einer Änderung am Management-Zugang ohne `confirm.mode =
confirmed` → `422 config.management_access_at_risk` (REQ-FW-010).

**Bestätigen**

```http
POST /api/v1/routers/0193d6f2-.../config/confirm
Content-Type: application/json

{ "revision": 43 }
```

**Longest-Match in der RIB**

```http
GET /api/v1/routers/0193d6f2-.../state/routes?filter[vrf]=default&filter[prefix][contains]=198.51.100.77&limit=10
```

**BGP-Nachbarn (dynamisch)**

```http
GET /api/v1/routers/0193d6f2-.../state/bgp/neighbors?filter[remote_as]=64496
```

## 17. SDKs (spätere Erweiterung)

REQ-EXT-009 (Kann, Phase 7+). Go- und TypeScript-SDKs werden aus der OpenAPI generiert und erst nach einer
Entscheidung über Lizenz ([OQ-002](../memory/OPEN_QUESTIONS.md#oq-002)) und Veröffentlichungsweg als eigenes Modul
ausgeliefert (Regel 1 in [REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md)). Bis dahin nutzt nur das eigene
Frontend einen generierten Client. `rpctl` nutzt im Remote-Modus intern einen generierten Go-Client.

## 18. API-Tests

Rahmen: [TEST_STRATEGY.md](../development/TEST_STRATEGY.md).

| Testart | Inhalt |
|---|---|
| Spezifikations-Lint | OpenAPI-Validierung und Stilregeln (z. B. mit einem OpenAPI-Linter): `snake_case`, Problem-Responses an jedem Endpunkt, `Idempotency-Key` an Pflicht-POSTs, Pagination-Schema |
| Vertragstests | Server-Antworten werden gegen die OpenAPI-Schemas validiert (in Integrationstests als Middleware aktiv) |
| Kompatibilitätsprüfung | CI vergleicht die OpenAPI mit der des letzten Releases und schlägt bei inkompatiblen Änderungen innerhalb von v1 fehl |
| Autorisierungsmatrix | Tabellengetriebene Tests: jede Rolle × jeder Endpunkt × eigener/fremder Tenant; erwartet 2xx/403/404 nach Matrix in [AUTHORIZATION.md](../security/AUTHORIZATION.md) |
| Idempotenz und Locking | Wiederholungen, parallele Requests, falsche/fehlende `If-Match` |
| Fehlerformat | Jeder Fehlerpfad liefert RFC-9457-Objekt mit `code` und `request_id`, ohne interne Details |
| Sicherheit | CSRF, Cookie-Attribute, CORS (Default: keine Cross-Origin-Freigabe), SSRF-Filter (inkl. DNS-Rebinding mit Test-Resolver), Header-Injection, große Bodies |
| Fuzzing | Go native fuzzing für Parser (Filter-Syntax, Cursor, Patch-Dokumente) |
| WebSocket | Authentifizierung, Origin, Abo-Autorisierung, Backpressure-Verhalten |
| E2E | Commit/Confirm/Rollback über API gegen Agent in Netzwerk-Namespaces |

## 19. Offene Punkte

- Schema-Quelle des Konfigurationsmodells und damit der JSON-Schemas in der OpenAPI: [OQ-004](../memory/OPEN_QUESTIONS.md#oq-004).
- Mandantenmodell (Tenant vs. Customer) und damit die Pfadstruktur von `/tenants` und `/customers`: [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014).
- Ports: [OQ-010](../memory/OPEN_QUESTIONS.md#oq-010). Aufbewahrungsfristen für Jobs, Webhook-Zustellprotokolle und Idempotenzdaten: [OQ-024](../memory/OPEN_QUESTIONS.md#oq-024).
- Vier-Augen-pflichtige Änderungsklassen (Auslöser für `authz.four_eyes_required`): [OQ-023](../memory/OPEN_QUESTIONS.md#oq-023).
