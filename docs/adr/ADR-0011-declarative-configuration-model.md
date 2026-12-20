# ADR-0011: Deklaratives, typisiertes und versioniertes Konfigurationsmodell

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | Configuration Engine (`internal/config`: model, validate, diff, migrate), Feature-Module, `rp-controller`, `rp-agent`, `rpctl`, REST-API, Web-UI |
| Verwandte ADRs | [ADR-0004](ADR-0004-frrouting-routing-engine.md), [ADR-0005](ADR-0005-nftables-firewall-engine.md), [ADR-0006](ADR-0006-netlink-network-management.md), [ADR-0007](ADR-0007-platform-abstraction.md), [ADR-0012](ADR-0012-commit-confirmed-and-rollback.md), [ADR-0017](ADR-0017-api-versioning.md), [ADR-0018](ADR-0018-secrets-management.md) |
| Anforderungen | REQ-CFG-001 bis REQ-CFG-009, REQ-CFG-013, REQ-CFG-014, REQ-CFG-020, REQ-ARCH-009, REQ-UPD-004, REQ-SEC-013, REQ-API-010 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Die Plattform braucht ein typisiertes, versioniertes, distributionsunabhängiges Konfigurationsmodell als maßgebliche
Quelle (REQ-CFG-001). Daraus werden Netlink-Operationen ([ADR-0006](ADR-0006-netlink-network-management.md)),
nftables-Regelwerke ([ADR-0005](ADR-0005-nftables-firewall-engine.md)), `frr.conf`
([ADR-0004](ADR-0004-frrouting-routing-engine.md)) und `keepalived.conf` gerendert. Gefordert sind Validierung auf
mehreren Ebenen, Diff, Dry Run, Revisionen mit Hash und Optimistic Locking (REQ-CFG-004 bis REQ-CFG-014), sowie die
strikte Trennung von Konfiguration, beobachtetem Zustand und dynamischen Daten (REQ-CFG-020). Das Modell muss Upgrades
überleben (REQ-UPD-004) und Secrets kennen (REQ-SEC-013).

## Problemstellung

In welcher Form wird die Router-Konfiguration modelliert, aus welcher Quelle wird das Schema abgeleitet, und wie werden
Versionierung, Hashing und Secrets behandelt?

## Betrachtete Alternativen

| Alternative | Validierbarkeit / Typsicherheit | Diff-Qualität | API-/UI-Tauglichkeit | Werkzeugaufwand | Bewertung |
|---|---|---|---|---|---|
| **Deklaratives Dokument, Schema aus Go-Typen mit generiertem JSON Schema (Vorschlag)** | ++ | ++ (strukturierter Modell-Diff) | ++ (JSON, OpenAPI 3.1 nutzt JSON Schema) | + | **empfohlen** |
| Imperatives CLI-Modell im Stil von VyOS/Junos-`set`-Befehlen als Quelle | o (Baum implizit durch Befehle) | + (Befehls-Diff) | − (REST/UI müssten Befehle erzeugen) | o | verworfen als Quelle; als CLI-Eingabesyntax denkbar |
| YANG / OpenConfig | ++ | + | o (Abbildung auf JSON via RFC 7951 möglich, OpenConfig deckt Linux-Spezifika wie nftables/tc nur teilweise ab) | − (Toolchain, Lernkurve, Erweiterungsmodule) | später als Export/Interop-Schnittstelle |
| Protobuf als kanonisches Schema | + | o (Default-Werte, `oneof`-Semantik erschweren Diff) | o (JSON-Mapping vorhanden) | + | Alternative ([OQ-004](../memory/OPEN_QUESTIONS.md#oq-004)) |
| CUE als Schema und Constraint-Sprache | ++ (Constraints deklarativ) | + | o | − (zusätzliche Sprache, Go-API in Entwicklung) | Alternative ([OQ-004](../memory/OPEN_QUESTIONS.md#oq-004)) |

## Vorgeschlagene Entscheidung

Vorschlag:

1. **Deklarativ:** Pro Router existiert ein Konfigurationsdokument, das den vollständigen Soll-Zustand beschreibt
   (Intent). Abschnitte entsprechen Feature-Modulen (`interfaces`, `vlans`, `routing.static`, `bgp`, `firewall`, `nat`,
   `qos`, `tunnels`, `vrrp`, …; [NETWORK_FEATURES.md](../architecture/NETWORK_FEATURES.md)).
2. **Schema-Quelle (Vorschlag, [OQ-004](../memory/OPEN_QUESTIONS.md#oq-004)):** Go-Typen in `internal/config/model`
   sind die Quelle; daraus wird JSON Schema (Draft 2020-12, kompatibel mit OpenAPI 3.1) generiert und für API, UI-Formulare
   und Fremdwerkzeuge veröffentlicht.
3. **Listen mit stabilen Schlüsseln:** Sammlungen werden als Maps mit fachlichem Schlüssel (z. B. Interface-Name,
   Peer-Adresse, Regel-ID) modelliert, nicht als positionsabhängige Arrays, damit Diffs, Optimistic Locking und
   Mehrbenutzer-Änderungen stabil sind. Reihenfolge, wo fachlich relevant (Firewall-Regeln), über explizite
   Sequenzfelder.
4. **Validierungsstufen:** Syntax (Schema) → Semantik (z. B. Präfix gültig, MTU-Kette konsistent) → Referenzen und
   Abhängigkeiten → Capabilities des Zielrouters ([ADR-0007](ADR-0007-platform-abstraction.md)). Fehler mit
   maschinenlesbarem Code (`config.validation.reference_missing`, C-011) und JSON-Pointer auf das betroffene Feld.
   Controller **und** Agent validieren.
5. **Schema-Versionierung:** Jedes Dokument trägt `schema_version` (ganzzahlig). Migrationen sind reine Funktionen
   vN → vN+1 in `internal/config/migrate`, getestet mit Fixtures, nur vorwärts. Der Controller migriert Revisionen vor der
   Zustellung auf die vom Agent gemeldete Version; ein Agent lehnt unbekannte (neuere) Versionen ab. Alte Revisionen
   bleiben unverändert archiviert und werden bei Rollback migriert.
6. **Kanonisches JSON und Hash:** Revisions-Hash = SHA-256 über die kanonische JSON-Darstellung (Vorschlag: JSON
   Canonicalization Scheme, RFC 8785). Revision = monotone Ganzzahl pro Router + Hash; Optimistic Locking über
   `base_revision` (API: ETag/If-Match).
7. **Secrets-Felder** sind im Schema markiert (Go-Struct-Tag und Schema-Erweiterung, z. B. `x-rp-secret: true`).
   Sie werden in API-Antworten, Diffs, Logs und Exporten als `***` maskiert; im Dokument steht eine Referenz auf das
   verschlüsselt gespeicherte Secret (mit Versionskennung), sodass der Hash Änderungen erkennt, ohne Klartext zu enthalten
   ([ADR-0018](ADR-0018-secrets-management.md)).
8. **Ausgeschlossen:** beobachteter Zustand und dynamisch erlernte Daten (RIB, LSDB, ARP/ND, conntrack) sind nie Teil
   des Modells (REQ-CFG-020).
9. **CLI-Syntax:** `rpctl` darf eine `set`/`delete`-artige Eingabesyntax anbieten, die in Changeset-Operationen auf das
   deklarative Modell übersetzt wird ([CLI.md](../architecture/CLI.md)); Quelle bleibt das Dokument.

## Begründung

- Ein deklaratives Dokument ermöglicht vollständige Validierung vor dem Apply, Diff gegen beliebige Revisionen und
  Rollback durch erneutes Anwenden einer früheren Revision ([ADR-0012](ADR-0012-commit-confirmed-and-rollback.md)).
- Go-Typen als Quelle halten Controller und Agent ohne Codegenerator-Kette konsistent ([ADR-0001](ADR-0001-modular-monorepo.md))
  und liefern JSON Schema für OpenAPI 3.1 ([ADR-0017](ADR-0017-api-versioning.md)).
- YANG/OpenConfig deckt Linux-spezifische Funktionen nur teilweise ab und erhöht den Werkzeugaufwand erheblich; als
  spätere Interop-Schicht bleibt es möglich.

## Vorteile

- Ein Modell für API, UI, CLI, Agent und Renderer.
- Reproduzierbare Hashes, nachvollziehbare Historie (REQ-CFG-013).
- Renderer sind austauschbar (z. B. andere Data Plane, [ADR-0003](ADR-0003-linux-kernel-data-plane.md)).

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Modell wird zu groß oder zu linuxnah. | Feature-Modul-Grenzen, Review-Pflicht für Modelländerungen, Intent statt Kernel-Objekten. |
| Migrationsfehler beschädigen Revisionen. | Nur vorwärts, Fixtures je Version, Property-/Fuzz-Tests, Original-Revision bleibt archiviert. |
| Kanonisierung abweichend zwischen Implementierungen (z. B. Zahlenformate). | Eine Implementierung im Go-Code; Hash nur dort berechnen; Testvektoren. |
| Ganzes Dokument pro Router wird bei großen Konfigurationen (viele Kundennetze) groß. | Effiziente Speicherung, Diff-basierte Übertragung; Grenzwerte in Lasttests ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)). |

## Sicherheitsauswirkungen

- Strenge Schema-Validierung ist erste Verteidigungslinie gegen Injection in Renderer (z. B. Zeilenumbrüche in
  Beschreibungen, die in `frr.conf` landen). Renderer escapen bzw. lehnen Steuerzeichen ab; der Helper validiert erneut.
- Secrets nie im Klartext in Revisionen, Diffs oder Logs (REQ-SEC-013).
- Fuzzing der Decoder und Validatoren ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).

## Auswirkungen auf Betrieb und Wartung

- Export/Import des Dokuments als JSON (z. B. für Backups, Migration auf Ersatzrouter mit Interface-Mapping, REQ-BKP-005).
- Jede Modelländerung erfordert Migration, Schema-Update, Doku in [DATA_MODEL.md](../architecture/DATA_MODEL.md).

## Revisionsbedingungen

- Spike zu [OQ-004](../memory/OPEN_QUESTIONS.md#oq-004) zeigt, dass Protobuf oder CUE die Validierung wesentlich vereinfacht.
- Kundenanforderung nach standardisierter YANG/OpenConfig-Schnittstelle (dann zusätzlich, nicht anstelle).

## Offene Punkte

- [OQ-004](../memory/OPEN_QUESTIONS.md#oq-004) Schema-Quelle.

## Referenzen

- JSON Schema 2020-12: https://json-schema.org/specification · OpenAPI 3.1: https://spec.openapis.org/oas/v3.1.0
- RFC 8785 (JSON Canonicalization Scheme), RFC 6901 (JSON Pointer), RFC 7950/7951 (YANG, YANG-JSON)
- OpenConfig: https://www.openconfig.net/ · CUE: https://cuelang.org/
- Interne Dokumente: [CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md), [DATA_MODEL.md](../architecture/DATA_MODEL.md)
