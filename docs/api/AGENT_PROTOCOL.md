# Agent-Protokolle (Controller↔Agent, Agent↔Helper, lokale Agent-API)

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md),
> [ADR-0009](../adr/ADR-0009-grpc-mtls.md), [ADR-0012](../adr/ADR-0012-commit-confirmed-and-rollback.md),
> [ADR-0013](../adr/ADR-0013-privilege-separation.md), [ADR-0019](../adr/ADR-0019-monitoring-and-metrics-storage.md)
> und [ADR-0022](../adr/ADR-0022-agent-based-configuration-persistence.md) (alle Proposed).
> **Maßgeblich bei Widersprüchen:** die ADRs und [DECISIONS.md](../memory/DECISIONS.md).
> Die Protobuf-Skizzen sind **Entwurf**; die verbindlichen Definitionen entstehen in Phase 1 (M-1.3) in `proto/`.

Abgedeckte Anforderungen: REQ-ARCH-006, REQ-ARCH-007, REQ-SEC-002, REQ-SEC-003, REQ-SEC-019, REQ-SEC-020,
REQ-SEC-021, REQ-MR-001, REQ-MR-007, REQ-MR-008, REQ-MR-010, REQ-CFG-011, REQ-CFG-015, REQ-CFG-016, REQ-CFG-017,
REQ-UPD-005, REQ-MON-006, REQ-MON-010 ([REQUIREMENTS.md](../REQUIREMENTS.md)).

Verwandte Dokumente: [AGENT_SECURITY.md](../security/AGENT_SECURITY.md) (PKI, Enrollment, Revocation),
[PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md) (Helper-Härtung, Operationskatalog),
[CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md) (Apply-Pipeline, Journal),
[MONITORING.md](../operations/MONITORING.md) (Metriken), [API_DESIGN.md](API_DESIGN.md) (REST für Benutzer).

---

## 1. Überblick

| Kanal | Teilnehmer | Transport | Richtung des Verbindungsaufbaus | Inhalt |
|---|---|---|---|---|
| **K1 AgentSession** | rp-agent ↔ rp-controller | gRPC über HTTP/2, mTLS (TLS 1.3), Port 9443 | Agent → Controller (ausgehend) | Konfiguration, Status, Ereignisse, Live-Daten, Zertifikatserneuerung |
| **K2 Enrollment** | rp-agent → rp-controller | gRPC unär, Server-TLS (Agent pinnt Controller-CA), Bootstrap-Token | Agent → Controller | Erstregistrierung, CSR |
| **K3 Metrik-Pfad** | rp-agent → Metrik-Ingest | HTTPS, Prometheus remote_write, Client-Zertifikat | Agent → Controller-Host | Zeitreihen |
| **K4 Helper-IPC** | rp-agent ↔ rp-helper | Unix-Socket `/run/router-platform/helper.sock`, Protobuf, `SO_PEERCRED` | Agent → Helper | Typisierte privilegierte Operationen |
| **K5 Lokale Agent-API** | rpctl / Local-Mode-Controller ↔ rp-agent | gRPC über Unix-Socket `/run/router-platform/agent.sock` (rpctl) bzw. `/run/router-platform/agent-ctrl.sock` (Local-Mode-Controller) | Client → Agent | Gleiche Semantik wie K1, lokal autorisiert |

Grundregel: Der Agent ist für die Router-Konfiguration **autoritativ über die Anwendung**, der Controller über die
**Absicht**. Kein Kanal erlaubt generische Befehlsausführung (REQ-SEC-020).

## 2. Kanal K1: AgentSession

### 2.1 Verbindungsaufbau

1. Agent löst die konfigurierte Controller-Adresse auf (`/etc/router-platform/agent.yaml`) und baut TLS 1.3 auf.
   Client-Zertifikat: ECDSA P-256, URI-SAN `urn:rp:router:<router-uuid>`. Der Agent akzeptiert nur Serverzertifikate,
   die unter der **gepinnten Controller-CA** ausgestellt sind und den konfigurierten Namen tragen.
2. Der Controller prüft Zertifikatskette, Gültigkeit und Sperrliste (bei **jedem** Verbindungsaufbau) und leitet die
   Router-ID ausschließlich aus dem URI-SAN ab – nie aus Nachrichteninhalten.
3. Der Agent öffnet den Stream `AgentSession.Connect` und sendet als erste Nachricht `Hello`.
4. Der Controller antwortet mit `HelloAck` (ausgehandelte Protokollversion, Session-ID, Parameter) oder schließt mit
   `FAILED_PRECONDITION` (inkompatible Version) bzw. `PERMISSION_DENIED` (gesperrt).
5. Unmittelbar danach: `Capabilities`, `StatusReport` (aktuelle Revisionen, Journalzustand), ggf. `DriftReport`,
   anschließend Abarbeitung der Outbox (`EventBatch`).

Pro Router ist genau **eine** aktive Session zulässig. Eine neue Session mit gleicher Identität ersetzt die alte
(die alte wird mit `ABORTED` geschlossen, Audit-Ereignis `agent.session_replaced`, Alarm bei häufigem Wechsel – Hinweis
auf geklontes Zertifikat).

### 2.2 Service-Skizze (Protobuf, Entwurf)

```protobuf
syntax = "proto3";
package rp.agent.v1;

import "google/protobuf/timestamp.proto";
import "google/protobuf/duration.proto";

// Kanal K1. Der Agent ist gRPC-Client, der Controller gRPC-Server.
service AgentSession {
  rpc Connect(stream AgentMessage) returns (stream ControllerMessage);
}

// Kanal K2 (getrennter Service, ohne Client-Zertifikat erreichbar).
service Enrollment {
  rpc Enroll(EnrollRequest) returns (EnrollResponse);
}

// ---------- Umschläge ----------

message Envelope {
  string message_id   = 1;  // UUIDv7, eindeutig pro Absender; Basis der Idempotenz
  string correlation_id = 2; // message_id der auslösenden Nachricht (Antworten, Acks)
  google.protobuf.Timestamp sent_at = 3;
  uint64 stream_seq   = 4;  // monoton pro Session und Richtung (Diagnose, Lückenerkennung)
}

message AgentMessage {
  Envelope env = 1;
  oneof body {
    Hello            hello            = 10;
    Capabilities     capabilities     = 11;
    Heartbeat        heartbeat        = 12;
    StatusReport     status_report    = 13;
    ApplyStatus      apply_status     = 14;
    DriftReport      drift_report     = 15;
    StateResponse    state_response   = 16;
    LiveMetrics      live_metrics     = 17;
    EventBatch       event_batch      = 18;
    CertificateRenewRequest cert_renew_request = 19;
    Ack              ack              = 20;
  }
}

message ControllerMessage {
  Envelope env = 1;
  oneof body {
    HelloAck         hello_ack        = 10;
    Heartbeat        heartbeat        = 11;
    DeployRevision   deploy_revision  = 12;
    Confirm          confirm          = 13;
    Rollback         rollback         = 14;
    StateQuery       state_query      = 15;
    LiveMetricsSubscribe   live_subscribe   = 16;
    LiveMetricsUnsubscribe live_unsubscribe = 17;
    CertificateRenewResponse cert_renew_response = 18;
    CancelRequest    cancel           = 19;
    Ack              ack              = 20;
  }
}

// ---------- Sitzung ----------

message Hello {
  string agent_version        = 1;  // SemVer, z. B. "1.4.2"
  uint32 protocol_major       = 2;  // Wire-Protokoll-Major
  uint32 protocol_minor_max   = 3;  // höchste unterstützte Minor
  uint32 config_schema_max    = 4;  // höchste unterstützte Konfigurationsmodell-Version
  string boot_id              = 5;  // /proc/sys/kernel/random/boot_id (Neustart-Erkennung)
  string install_role         = 6;  // "agent" | "standalone"
  uint64 running_revision     = 7;
  uint64 confirmed_revision   = 8;
  string confirmed_sha256     = 9;
  uint64 outbox_pending       = 10;
}

message HelloAck {
  string session_id           = 1;
  uint32 protocol_minor       = 2;  // ausgehandelt = min(Agent, Controller)
  google.protobuf.Duration heartbeat_interval = 3; // Default 15 s
  uint32 max_in_flight        = 4;  // Flusskontrolle, siehe 2.6
  uint32 max_message_bytes    = 5;
}

message Capabilities {
  string os_id = 1; string os_version = 2; string kernel = 3; string arch = 4;
  repeated Capability items = 5;    // Modell in PLATFORM_ABSTRACTION.md
  string capabilities_sha256 = 6;   // nur bei Änderung vollständig senden
}
message Capability { string name = 1; bool available = 2; string version = 3; string reason = 4; }

message Heartbeat {
  google.protobuf.Timestamp now = 1;
  uint64 running_revision = 2;
  string agent_state = 3;          // "idle" | "applying" | "pending_confirm" | "degraded"
}

message StatusReport {
  uint64 running_revision = 1;
  uint64 confirmed_revision = 2;
  string agent_state = 3;
  string open_deployment_id = 4;              // laufende oder pending-confirm Transaktion
  google.protobuf.Timestamp confirm_deadline = 5;
  repeated uint64 local_revisions = 6;        // lokal (rpctl) erzeugte, dem Controller unbekannte Revisionen
}

// ---------- Konfiguration ----------

message DeployRevision {
  string deployment_id   = 1;      // Idempotenzschlüssel auf Agent-Seite
  uint64 revision        = 2;
  uint64 base_revision   = 3;      // muss der running_revision des Agents entsprechen
  uint32 schema_version  = 4;
  bytes  bundle          = 5;      // kanonisches JSON des Modells (Secrets verschlüsselt für diesen Router)
  string bundle_sha256   = 6;
  bytes  signature       = 7;      // Ed25519 über (router_id || revision || base_revision || bundle_sha256)
  string signing_key_id  = 8;
  ConfirmPolicy confirm  = 9;
  bool   dry_run         = 10;     // nur validate + plan, Ergebnis via ApplyStatus
  string author = 11; string comment = 12; string ticket_ref = 13;
}
message ConfirmPolicy {
  enum Mode { MODE_UNSPECIFIED = 0; IMMEDIATE = 1; CONFIRMED = 2; }
  Mode mode = 1;
  google.protobuf.Duration timeout = 2;  // Default 5 min, 1–60 min
}

message ApplyStatus {
  string deployment_id = 1;
  uint64 revision = 2;
  enum Phase {
    PHASE_UNSPECIFIED = 0; RECEIVED = 1; VALIDATING = 2; PLANNING = 3; JOURNALED = 4;
    EXECUTING = 5; VERIFYING = 6; PENDING_CONFIRM = 7; CONFIRMED = 8;
    FAILED = 9; ROLLED_BACK = 10; CONFLICT = 11; REJECTED = 12;
  }
  Phase phase = 3;
  uint32 step = 4; uint32 steps_total = 5;
  google.protobuf.Timestamp confirm_deadline = 6;
  ProblemDetail error = 7;              // code im Schema der REST-API (z. B. config.validation.*)
  string rendered_diff_sha256 = 8;
  repeated StepResult steps = 9;        // nur in Endzuständen, gekürzt
}

message Confirm   { string deployment_id = 1; uint64 revision = 2; string confirmed_by = 3; }
message Rollback  { string rollback_id = 1; uint64 target_revision = 2; /* 0 = letzte confirmed */ string reason = 3; }

message DriftReport {
  uint64 revision = 1;
  repeated DriftItem items = 2;         // Pfad im Modell, erwartet, beobachtet (Secrets maskiert)
  google.protobuf.Timestamp observed_at = 3;
}

// ---------- Ist-Zustand und Live-Daten ----------

message StateQuery {
  string query_id = 1;
  string kind = 2;                      // "interfaces" | "routes" | "bgp.neighbors" | "bgp.rib" | "conntrack" | ...
  map<string,string> filter = 3;        // validierte Filter aus der REST-API
  uint32 limit = 4; string cursor = 5;
  google.protobuf.Duration deadline = 6;
}
message StateResponse {
  string query_id = 1;
  bytes  items_json = 2;                // Seite als JSON-Array (Schema je kind)
  string next_cursor = 3;
  bool   consistent_snapshot = 4;
  ProblemDetail error = 5;
}

message LiveMetricsSubscribe   { string subscription_id = 1; repeated string series = 2; google.protobuf.Duration interval = 3; google.protobuf.Duration ttl = 4; }
message LiveMetricsUnsubscribe { string subscription_id = 1; }
message LiveMetrics { string subscription_id = 1; repeated Sample samples = 2; }

// ---------- Ereignisse (Outbox) ----------

message EventBatch {
  repeated OutboxEvent events = 1;
}
message OutboxEvent {
  string event_id = 1;                  // UUIDv7; Controller dedupliziert
  uint64 outbox_seq = 2;                // monoton pro Router (persistiert)
  string type = 3;                      // "audit.local" | "config.rolled_back" | "ha.role_changed" | ...
  google.protobuf.Timestamp occurred_at = 4;
  bytes  payload_json = 5;
  string audit_prev_hash = 6;           // für lokale Audit-Kette (AUDIT_LOGGING.md)
}

// ---------- Zertifikate ----------

message CertificateRenewRequest  { bytes csr_der = 1; }   // neuer Schlüssel, auf dem Router erzeugt
message CertificateRenewResponse { bytes certificate_der = 1; repeated bytes chain_der = 2; ProblemDetail error = 3; }

message EnrollRequest  { string bootstrap_token = 1; string expected_router_id = 2; bytes csr_der = 3; Hello hello = 4; }
message EnrollResponse { bytes certificate_der = 1; repeated bytes chain_der = 2; bytes config_signing_pubkey = 3; string controller_endpoint = 4; }

// ---------- Hilfstypen ----------

message Ack {
  string acked_message_id = 1;
  enum Result { RESULT_UNSPECIFIED = 0; ACCEPTED = 1; DUPLICATE = 2; REJECTED = 3; }
  Result result = 2;
  ProblemDetail error = 3;
  uint64 acked_outbox_seq = 4;          // nur für EventBatch: höchste lückenlos gespeicherte Sequenz
}
message CancelRequest { string target_message_id = 1; }
message ProblemDetail { string code = 1; string detail = 2; string pointer = 3; }
message StepResult    { uint32 index = 1; string op = 2; string status = 3; string error_code = 4; }
message DriftItem     { string path = 1; string expected = 2; string observed = 3; }
message Sample        { string series = 1; int64 ts_ms = 2; double value = 3; }
```

### 2.3 Nachrichtenübersicht

| Nachricht | Richtung | Antwort/Bestätigung | Idempotenz über |
|---|---|---|---|
| Hello / HelloAck | A→C / C→A | – | Session |
| Capabilities | A→C | Ack | `capabilities_sha256` |
| Heartbeat | beide | Gegen-Heartbeat | – |
| StatusReport | A→C | Ack | Revision + Zustand |
| DeployRevision | C→A | Ack (Empfang), danach ApplyStatus-Folge | `deployment_id` |
| ApplyStatus | A→C | Ack | `deployment_id` + `phase` |
| Confirm | C→A | Ack + ApplyStatus `CONFIRMED` | `deployment_id` + `revision` |
| Rollback | C→A | Ack + ApplyStatus-Folge | `rollback_id` |
| DriftReport | A→C | Ack | Revision + Hash der Items |
| StateQuery / StateResponse | C→A / A→C | StateResponse ist die Antwort | `query_id` |
| LiveMetricsSubscribe/Unsubscribe, LiveMetrics | C→A / A→C | best effort, ohne Ack | `subscription_id` |
| EventBatch | A→C | Ack mit `acked_outbox_seq` | `event_id` |
| CertificateRenewRequest/Response | A→C / C→A | Response | CSR-Public-Key |

### 2.4 Verarbeitung von DeployRevision im Agent

1. **Prüfen:** Signatur (Ed25519, Schlüssel aus Enrollment, nicht der TLS-Schlüssel), `bundle_sha256`, Router-ID in der
   Signaturbasis, `schema_version` ≤ `config_schema_max`. Fehler → `ApplyStatus REJECTED` mit `config.signature_invalid`
   bzw. `router.version_incompatible`.
2. **Basis prüfen:** `base_revision` ≠ eigene `running_revision` → `ApplyStatus CONFLICT` (`config.base_revision_outdated`);
   der Controller setzt das Deployment auf `conflict` und wendet **nicht** automatisch erneut an (REQ-MR-007).
3. **Laufende Transaktion:** Ist der Agent in `applying` oder `pending_confirm` einer anderen Revision → `REJECTED` mit
   `router.busy`. Es gibt keine Warteschlange im Agent; Reihenfolge verantwortet der Controller.
4. **Bekannte `deployment_id`:** keine erneute Anwendung; der Agent sendet den aktuellen `ApplyStatus` dieser Deployment-ID.
5. Danach die Apply-Pipeline (validate → plan → journal → execute → verify → pending-confirm → confirmed) nach
   [CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md). Jede Phase erzeugt `ApplyStatus`.
6. Commit-Confirmed-Deadline läuft **lokal** (Journal + unabhängige Rückfallsicherung, [OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)).
   `Confirm` nach Ablauf → `config.no_pending_confirm`; der Rollback ist dann bereits erfolgt und wird per
   `ApplyStatus ROLLED_BACK` (und Outbox-Ereignis) gemeldet.

### 2.5 Reihenfolge- und Zustellgarantien

- **At-least-once** für alle zustandsrelevanten Nachrichten (DeployRevision, Confirm, Rollback, ApplyStatus, DriftReport,
  EventBatch). Unbestätigte Nachrichten werden nach Reconnect erneut gesendet.
- **Idempotenz über IDs:** Empfänger speichern verarbeitete IDs (`deployment_id`, `rollback_id`, `event_id`) und
  antworten auf Duplikate mit `Ack DUPLICATE` und dem aktuellen Zustand. Agent: persistent in SQLite; Controller: in PostgreSQL.
- **Reihenfolge:** Innerhalb einer Session liefert gRPC die Nachrichten einer Richtung geordnet. Über Reconnects hinweg
  wird nicht auf Transportreihenfolge vertraut: ApplyStatus trägt `phase` (der Controller ignoriert Rückschritte in der
  Phasenreihenfolge für dieselbe `deployment_id`), Outbox-Ereignisse tragen `outbox_seq`.
- **Outbox:** Der Agent löscht Ereignisse erst nach `Ack` mit `acked_outbox_seq` ≥ Sequenz. Der Controller bestätigt nur
  lückenlos persistierte Sequenzen. Größenlimit (Vorschlag 64 MiB oder 100 000 Ereignisse); bei Überlauf werden zuerst
  Metrik-Zusammenfassungen, nie Audit-Ereignisse verworfen; ist nur noch Audit übrig, stoppt die Annahme neuer lokaler
  Änderungen nicht, aber der Agent meldet `outbox_overflow` als kritisches Ereignis und schreibt weiter in den lokalen
  Audit-Speicher (die Hash-Kette bleibt lokal vollständig).
- **Keine Exactly-once-Behauptung.**

### 2.6 Flusskontrolle

- HTTP/2-Flusskontrolle des Transports plus anwendungsseitiges Fenster: höchstens `max_in_flight` (Vorschlag 32)
  unbestätigte Nachrichten pro Richtung, ausgenommen Heartbeat und LiveMetrics.
- Maximale Nachrichtengröße (Vorschlag 16 MiB, ausgehandelt in `HelloAck`); Konfigurations-Bundles darüber werden in
  Phase 2 in Chunks übertragen (Erweiterung, additiv).
- `StateResponse` ist seitenweise (`limit`, `cursor`); der Controller fordert nie eine komplette RIB an.
- LiveMetrics: Agent sendet höchstens mit dem angeforderten Intervall (Minimum 1 s) und verwirft bei Stau ältere Samples.
  Abonnements haben eine `ttl` (Vorschlag 120 s) und müssen erneuert werden; der Agent beendet verwaiste Abos selbst.
- Gleichzeitige StateQueries pro Router begrenzt (Vorschlag 4); weitere → `router.busy`. Der Agent führt Abfragen mit
  niedriger Priorität aus, damit Apply und Routing-Dienste nicht verdrängt werden.

### 2.7 Timeouts

| Vorgang | Wert (Vorschlag) | Verhalten bei Überschreitung |
|---|---|---|
| TLS-Handshake + Hello | 10 s | Verbindung schließen, Backoff |
| Heartbeat-Intervall | 15 s | – |
| Offline-Markierung im Controller | 3 verpasste Heartbeats = 45 s | Router `offline`, Deployments → `offline_waiting` |
| Agent erkennt toten Controller | 45 s ohne Heartbeat | Stream schließen, Reconnect |
| Ack für DeployRevision | 30 s | erneut senden (gleiche `deployment_id`) |
| StateQuery | Default 10 s, max. 60 s (`deadline`) | REST: `504 router.state_query_timeout` |
| Gesamtdauer Apply | durch Pipeline begrenzt (Schritt-Timeouts im Helper) | Agent kompensiert, `FAILED` |
| Reconnect-Backoff | 1 s Start, Faktor 2, max. 60 s, ±20 % Jitter | – |

Zusätzlich gRPC-Keepalive auf Transportebene (Vorschlag 30 s), damit NAT-Zustände auf dem Weg nicht ablaufen.

### 2.8 Verhalten bei Verbindungsabbruch

| Situation | Agent | Controller |
|---|---|---|
| Abbruch im Leerlauf | Reconnect mit Backoff; Routing unverändert (REQ-ARCH-006) | Router nach 45 s `offline`; ausstehende Deployments `offline_waiting` |
| Abbruch während `applying` | Pipeline läuft lokal zu Ende (oder kompensiert); Ergebnis über Outbox und ApplyStatus nach Reconnect | Deployment bleibt `applying` bis zur Meldung; nach Reconnect zeigt `Hello.running_revision` den Stand |
| Abbruch während `pending_confirm` | Deadline läuft lokal weiter; ohne Confirm → Rollback | Confirm kann nach Reconnect nur zugestellt werden, solange die Deadline nicht abgelaufen ist; UI zeigt Countdown als „unsicher" |
| Controller dauerhaft weg | autonomer Betrieb mit letzter confirmed-Revision; lokale Änderungen über `rpctl` möglich (lokal auditiert) | – |
| Reconnect nach lokalen Änderungen | `Hello` meldet neue `running_revision`; Revisionen mit Herkunft `local` werden hochgeladen | Abgleich ohne automatisches Überschreiben; Konflikt wird angezeigt ([MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md)) |
| Zertifikat abgelaufen (lange offline) | Reconnect scheitert; Agent meldet lokal (journald, `rpctl status`) | Re-Enrollment mit neuem Bootstrap-Token erforderlich ([AGENT_SECURITY.md](../security/AGENT_SECURITY.md)) |

### 2.9 Zertifikatserneuerung

Ab 2/3 der Laufzeit (30 Tage → nach 20 Tagen) erzeugt der Agent ein neues Schlüsselpaar, sendet `CertificateRenewRequest`
über die bestehende mTLS-Session und nutzt das neue Zertifikat ab dem nächsten Verbindungsaufbau. Der private Schlüssel
verlässt den Router nie. Scheitert die Erneuerung, versucht der Agent es stündlich erneut und meldet ab 90 % Laufzeit ein
kritisches Ereignis.

### 2.10 Versionierung und Kompatibilität

- **Protokoll-Major** (`rp.agent.v1`) ändert sich nur bei inkompatiblen Änderungen; neuer Major = neues Protobuf-Paket,
  Controller bedient beide während einer Übergangszeit.
- **Protokoll-Minor** wird in `Hello`/`HelloAck` ausgehandelt; neue Felder und Nachrichten sind additiv. Protobuf-Regeln:
  Feldnummern nie wiederverwenden (`reserved`), keine Typänderungen, neue `oneof`-Varianten werden von älteren Empfängern
  ignoriert und mit `Ack REJECTED` (`router.version_incompatible`) beantwortet, nie stillschweigend verworfen.
- **Konfigurationsschema:** Der Controller sendet nur Bundles mit `schema_version` ≤ `config_schema_max` des Agents und
  validiert Capabilities vorher. Ältere Agents erhalten keine Funktionen, die sie nicht kennen (`capability.missing`).
- **Produktversion:** Controller unterstützt Agents der Minor-Versionen N und N-1 derselben Major-Version
  ([OQ-021](../memory/OPEN_QUESTIONS.md#oq-021), [UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)). Außerhalb des
  Fensters: Session wird angenommen, aber nur für Status, Ereignisse und Updates genutzt; Deployments werden mit
  `router.version_incompatible` abgelehnt.
- CI-Prüfung: `buf breaking` (oder gleichwertig) gegen das letzte Release (Vorschlag, [TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).

## 3. Kanal K3: Metrik-Pfad (remote_write)

Bewusst **getrennt** vom Konfigurations-Stream ([ADR-0019](../adr/ADR-0019-monitoring-and-metrics-storage.md)):
Metrikvolumen darf weder Deployments noch Heartbeats verzögern, und ein Ausfall des Metrikspeichers darf die
Konfigurationsverwaltung nicht beeinträchtigen.

| Aspekt | Festlegung (Vorschlag) |
|---|---|
| Protokoll | Prometheus remote_write (Protobuf + Snappy) über HTTPS |
| Endpunkt | Metrik-Ingest am Controller-Host (vmagent hinter dem TLS-Terminator des Controllers), Pfad z. B. `/ingest/v1/write` |
| Authentifizierung | dasselbe Agent-Client-Zertifikat (mTLS); Router-ID aus dem URI-SAN |
| Label-Erzwingung | Ingest überschreibt bzw. setzt `router_id` und `tenant_id` serverseitig; vom Agent gesendete gleichnamige Labels werden verworfen (verhindert Fremdzuordnung) |
| Metriknamen | Präfix `rp_`, Katalog in [MONITORING.md](../operations/MONITORING.md) |
| Intervall | Standard 30 s Scrape-äquivalent im Agent (Vorschlag), konfigurierbar |
| Pufferung | begrenzter Puffer im Agent (Vorschlag 30 min bzw. 32 MiB auf Disk), danach Verwerfen der ältesten Daten; kein Einfluss auf Routing |
| Limits | Serienlimit pro Router am Ingest, Ablehnung mit HTTP 429; Kardinalitätsschutz (keine Labels mit Kunden-IP oder Port) |
| Live-Daten hoher Auflösung | **nicht** über remote_write, sondern on demand über `LiveMetricsSubscribe` in K1 |

## 4. Kanal K4: Agent↔Helper

Rahmen und Härtung: [PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md), [ADR-0013](../adr/ADR-0013-privilege-separation.md).

### 4.1 Transport und Authentifizierung

- Unix-Stream-Socket `/run/router-platform/helper.sock`, Modus `0660`, `root:rp-agent`, Verzeichnis nicht weltweit lesbar.
- Der Helper prüft für **jede Verbindung** `SO_PEERCRED`: UID muss die von `rp-agent` sein; sonst sofortiges Schließen und
  Audit-Eintrag `helper.peer_rejected`. Es gibt keine weiteren Clients (insbesondere nicht `rpctl` oder den Controller).
- Framing: 4-Byte-Längenpräfix (Big Endian) + Protobuf-Nachricht; maximale Länge (Vorschlag 4 MiB), Überschreitung →
  Verbindung schließen.
- Request/Response **pro Operation**, synchron. Der Agent darf mehrere Verbindungen öffnen; der Helper serialisiert
  zustandsändernde Operationen global (ein Schreib-Lock), lesende Operationen dürfen parallel laufen.

### 4.2 Nachrichten (Entwurf)

```protobuf
syntax = "proto3";
package rp.helper.v1;

message HelperRequest {
  uint32 protocol_version = 1;
  string transaction_id = 2;     // Transaktion der Apply-Pipeline (aus dem Journal)
  uint32 step_id        = 3;     // Schritt innerhalb der Transaktion
  string request_id     = 4;     // eindeutig pro Request; Wiederholung liefert gespeichertes Ergebnis
  bool   compensation   = 5;     // true = kompensierender Schritt
  uint32 timeout_ms     = 6;     // vom Helper auf ein Maximum je Operation begrenzt
  oneof op {
    LinkSetRequest        link_set        = 10;   // Netlink: Interface-Attribute (MTU, up/down, Master)
    LinkAddRequest        link_add        = 11;   // VLAN, Bond, Bridge, Dummy, VRF, Tunnel-Typen
    LinkDelRequest        link_del        = 12;
    AddrRequest           addr            = 13;
    RouteRequest          route           = 14;
    RuleRequest           rule            = 15;   // ip rules
    SysctlSetRequest      sysctl_set      = 16;   // nur Schlüssel aus Allowlist
    ModuleLoadRequest     module_load     = 17;   // nur Module aus Allowlist
    NftApplyRequest       nft_apply       = 18;   // atomarer Ersatz einer rp_*-Tabelle
    TcApplyRequest        tc_apply        = 19;
    WireguardSetRequest   wg_set          = 20;
    FileWriteRequest      file_write      = 21;   // nur feste Zielpfade (frr.conf-Fragment, keepalived.conf, conntrackd.conf)
    ServiceActionRequest  service_action  = 22;   // reload/restart nur für Allowlist-Units (frr, keepalived, conntrackd)
    FrrReloadRequest      frr_reload      = 23;   // feste argv-Vorlage für frr-reload.py
    ConfirmDeadlineRequest confirm_deadline = 24; // unabhängige Rückfallsicherung (OQ-006)
    ReadRequest           read            = 25;   // privilegierte Lesezugriffe (z. B. WireGuard-Peers, conntrack)
  }
}

message HelperResponse {
  string request_id = 1;
  enum Status { STATUS_UNSPECIFIED = 0; OK = 1; NOOP = 2; FAILED = 3; REJECTED = 4; TIMEOUT = 5; }
  Status status = 2;
  string error_code = 3;          // siehe 4.4
  string detail = 4;              // ohne Secrets
  bytes  observed_state = 5;      // Zustand nach Ausführung für die Verifikation (typisiert je Operation)
  bytes  compensation_hint = 6;   // vorheriger Zustand, den der Agent im Journal speichert
}
```

### 4.3 Regeln

1. **Erneute Validierung:** Der Helper vertraut dem Agent nicht. Jede Operation prüft Typen, Wertebereiche,
   Interface-Ownership (keine Änderung an `external`-Interfaces außer bei expliziter, im Request signalisierter
   Übernahme), Tabellennamen (`rp_`-Präfix), Pfade und Unit-Namen gegen feste Allowlists.
2. **Keine Shell:** Externe Programme (`nft`, `frr-reload.py`, `vtysh`, `systemctl` über D-Bus bevorzugt) nur mit
   absolutem Pfad aus der Allowlist und fester argv-Vorlage; Benutzerdaten nur als validierte Einzelargumente oder über
   stdin (z. B. `nft -j -f -`, [OQ-008](../memory/OPEN_QUESTIONS.md#oq-008)). Leere Umgebung, festes Arbeitsverzeichnis.
3. **Transaktions- und Schritt-IDs** dienen Idempotenz und Audit: Ein wiederholter Request mit gleicher `request_id` liefert
   das gespeicherte Ergebnis (Helper hält einen kleinen Ringpuffer der letzten Ergebnisse, Vorschlag 1 024 Einträge;
   nach Helper-Neustart prüft der Agent den Zustand über `ReadRequest`, statt blind zu wiederholen).
4. **Idempotente Operationen:** Jede Operation ist als „setze Zielzustand" formuliert; ist er bereits erreicht → `NOOP`.
5. Der Helper schreibt für jede zustandsändernde Operation einen strukturierten Log-Eintrag (journald) mit
   `transaction_id`, `step_id`, Operation, Ergebnis – ohne Secrets.
6. Commit-Confirmed-Rückfallsicherung (Vorschlag, [OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)): `ConfirmDeadlineRequest`
   hinterlegt Deadline und Revision im Helper; bleibt die Bestätigung aus und ist der Agent nicht ansprechbar, stellt der
   Helper die letzte confirmed-Revision aus den persistierten, signierten Artefakten wieder her.

### 4.4 Fehlercodes (Helper)

| Code | Bedeutung |
|---|---|
| `helper.peer_rejected` | `SO_PEERCRED` passt nicht (nur Log/Audit, keine Antwort) |
| `helper.protocol_unsupported` | `protocol_version` unbekannt |
| `helper.validation_failed` | Parameter verletzen Typ/Bereich/Allowlist |
| `helper.ownership_violation` | Ziel-Interface/-Tabelle gehört nicht der Plattform |
| `helper.not_allowed` | Operation, Pfad, Modul, sysctl oder Unit nicht in der Allowlist |
| `helper.busy` | Schreib-Lock belegt, Timeout beim Warten |
| `helper.netlink_error` | Kernel lehnte ab (errno im `detail`) |
| `helper.exec_failed` | Allowlist-Programm mit Exit-Code ≠ 0 (stderr gekürzt, bereinigt) |
| `helper.timeout` | Operation überschritt `timeout_ms` |
| `helper.precondition_failed` | Vorzustand weicht ab (z. B. Interface existiert nicht mehr) |
| `helper.internal` | unerwarteter Fehler |

Der Agent bildet diese Codes auf Apply-Fehler (`config.apply.*`) ab und entscheidet über Kompensation; der Helper
kompensiert nie selbstständig (Ausnahme: Rückfallsicherung nach 4.3 Punkt 6).

## 5. Kanal K5: Lokale Agent-API

Zweck: Notfallzugang und lokale Bedienung über `rpctl` (REQ-SEC-021, [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020)) sowie
Anbindung des Controllers im Local Mode (Standalone, [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md)).

| Aspekt | Festlegung (Vorschlag) |
|---|---|
| Socket | `/run/router-platform/agent.sock`, `0660`, `rp-agent:rp-admin` (rpctl) und – nur Standalone – `/run/router-platform/agent-ctrl.sock`, `0660`, `rp-agent:rp-controller` (Local-Mode-Controller). Die Trennung verhindert, dass Mitglieder von `rp-admin` sich als Controller ausgeben ([COMPONENTS.md](../architecture/COMPONENTS.md)). |
| Transport | gRPC über Unix-Socket |
| Authentifizierung | `SO_PEERCRED`: an `agent.sock` sind UID 0 und Mitglieder von `rp-admin` (bzw. lesend `rp-viewer`) erlaubt, an `agent-ctrl.sock` ausschließlich die UID von `rp-controller`. Kein Passwort; der Zugriff auf den Host ist die Authentifizierung. |
| Autorisierung | `rp-admin`/root: volle lokale Rechte. Local-Mode-Controller: volle Rechte, setzt aber seine eigene Benutzer-RBAC davor durch und übergibt den handelnden Benutzer als `actor` (wird lokal auditiert). |
| Service | `LocalAgent` mit denselben Semantiken wie K1, aber als unäre/streamende RPCs statt Nachrichtenumschlägen: `GetStatus`, `GetCapabilities`, `GetCandidate`/`EditCandidate`/`ValidateCandidate`/`DiffCandidate`, `Commit`, `Confirm`, `Rollback`, `ListRevisions`, `QueryState`, `WatchApply` (Stream), `WatchEvents` (Stream), `ExportBackup`, `ControllerLink` (Status/Trennen) |
| Konflikt mit Controller | Vorschlag (abgestimmt mit [CLI.md](../architecture/CLI.md)): Lokale schreibende Zugriffe auf einem **verwalteten** Router erfordern `--emergency` und einen Kommentar, erzeugen Revisionen mit Herkunft `local`, ein kritisches Ereignis und ein lokales Audit und werden nach Reconnect an den Controller gemeldet ([OQ-031](../memory/OPEN_QUESTIONS.md#oq-031)). |
| Audit | Jeder schreibende Aufruf → lokaler Audit-Eintrag (UID, Benutzername, PID, Befehl), Weiterleitung über Outbox |

Die gleiche Validierungs- und Apply-Logik gilt für K1 und K5 („ein Pfad für Konfigurationsänderungen"). Unterschiede
liegen nur in Transport und Authentifizierung. CLI-Details: [CLI.md](../architecture/CLI.md).

## 6. Tests

Nach [TEST_STRATEGY.md](../development/TEST_STRATEGY.md), Schwerpunkte:

- Protobuf-Kompatibilitätsprüfung gegen letztes Release; Fuzzing aller Protobuf-Decoder im Helper und Agent (Go native fuzzing).
- Netzwerk-Namespace-Tests: Verbindungsabbruch in jeder Apply-Phase, Duplikate, Neuordnung über Reconnect, abgelaufene
  Confirm-Deadline während Offline-Phase, Outbox-Überlauf.
- Sicherheitstests: falsche UID am Helper-/Agent-Socket, gefälschte Router-ID im Payload, gesperrtes Zertifikat,
  manipulierte Bundle-Signatur, Label-Spoofing am Metrik-Ingest.
- Crash-Tests: Kill von Agent bzw. Helper zwischen Schritten; Wiederanlauf aus dem Journal.

## 7. Offene Punkte

- Rückfallsicherung Commit Confirmed: [OQ-006](../memory/OPEN_QUESTIONS.md#oq-006).
- nftables-Anwendungsweg im Helper: [OQ-008](../memory/OPEN_QUESTIONS.md#oq-008). FRR-Anwendung: [OQ-005](../memory/OPEN_QUESTIONS.md#oq-005).
- Ports und Bind-Adressen: [OQ-010](../memory/OPEN_QUESTIONS.md#oq-010). Kompatibilitätsfenster: [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021).
- Details des lokalen Notfallzugangs: [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020).
