# ADR-0017: Versionierung der REST-API

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | REST-API in `rp-controller`, `api/openapi/`, Webinterface, `rpctl`, Integrationen (TransFibre, NetBox, Webhooks), Agent-Protokoll (nur Abgrenzung) |
| Verwandte ADRs | [ADR-0009](ADR-0009-grpc-mtls.md), [ADR-0014](ADR-0014-react-typescript-frontend.md), [ADR-0020](ADR-0020-packages-and-signed-updates.md), [ADR-0021](ADR-0021-transfibre-and-netbox-integration.md) |
| Anforderungen | REQ-API-001 bis REQ-API-011, REQ-UPD-003, REQ-UPD-005, REQ-INT-001, REQ-EXT-009 |

## Kontext

Die REST-API ist die einzige Schnittstelle für UI, CLI (im verwalteten Modus) und externe Systeme wie das
TransFibre-Panel (REQ-API-002). Externe Integrationen werden unabhängig von unseren Releases aktualisiert; eine
inkompatible Änderung kann Provisionierungsprozesse von Kunden unterbrechen. Das Gesamtdesign der API steht in
[API_DESIGN.md](../api/API_DESIGN.md), das interne Agent-Protokoll in [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md).

## Problemstellung

Wie wird die öffentliche API versioniert und weiterentwickelt, sodass Clients stabil bleiben, Änderungen
vorhersehbar sind und die Spezifikation maschinenlesbar und überprüfbar ist?

## Betrachtete Alternativen

| Alternative | Vorteile | Nachteile | Bewertung |
|---|---|---|---|
| **Major-Version im URL-Pfad (`/api/v1`)** | Sichtbar, einfach zu routen, zu cachen und zu dokumentieren; Proxys und Logs zeigen die Version | Neue Major-Version dupliziert Routen | **Vorgeschlagen** |
| Version im Header (`API-Version: 1`) | Saubere URLs | Unsichtbar in Logs und Browsern, fehleranfällig bei Integrationen, schwierigere Proxy-Regeln | Nicht gewählt |
| Media-Type-Versionierung (`application/vnd.rp.v1+json`) | REST-puristisch, feingranular pro Ressource | Komplex für Clients und Codegeneratoren | Nicht gewählt |
| Datumsbasierte Versionen pro Request | Feingranulare Evolution | Hoher Implementierungsaufwand (Transformationsschichten) | Nicht gewählt |
| GraphQL | Flexible Abfragen | Autorisierung pro Feld und Mandant komplex, Caching und Rate Limiting schwieriger, schlechter passend zu Jobs/Idempotenz; zweite Schnittstellenart | Abgelehnt |

## Vorgeschlagene Entscheidung

1. **Pfad-Major-Version:** Alle öffentlichen Endpunkte liegen unter `/api/v1/…`, inklusive WebSocket
   `/api/v1/ws`. Eine neue Major-Version (`/api/v2`) entsteht nur bei unvermeidbaren inkompatiblen Änderungen und
   braucht einen ADR.
2. **OpenAPI 3.1 als Quelle der Wahrheit:** Die Spezifikation in `api/openapi/` ist maßgeblich. Server-Schnittstellen
   und TypeScript-/Go-Client-Typen werden daraus generiert; die CI prüft, dass generierter Code aktuell ist und
   dass Implementierung und Spezifikation übereinstimmen (Contract-Tests).
3. **Kompatibilitätsregeln innerhalb einer Major-Version** – erlaubt (additiv):
   neue Endpunkte, neue optionale Request-Felder, neue Response-Felder, neue Enum-Werte **nur** dort, wo die
   Spezifikation sie als erweiterbar kennzeichnet, neue Fehlercodes `code` innerhalb bestehender HTTP-Status.
   Nicht erlaubt: Entfernen/Umbenennen von Feldern, Typänderungen, neue Pflichtfelder, geänderte Semantik,
   strengere Validierung bestehender Felder ohne Deprecation. Clients müssen unbekannte Felder ignorieren
   (in [API_DESIGN.md](../api/API_DESIGN.md) als Client-Pflicht dokumentiert).
4. **Automatische Prüfung:** Ein OpenAPI-Diff gegen die zuletzt veröffentlichte Spezifikation läuft in der CI und
   blockiert inkompatible Änderungen ohne ausdrückliche Freigabe.
5. **Deprecation-Policy:**
   - Veraltete Elemente werden in OpenAPI mit `deprecated: true` markiert und im CHANGELOG angekündigt.
   - Antworten betroffener Endpunkte tragen den Header `Deprecation` (RFC 9745, Recherchestand 2026-12, nicht
     verifiziert) und, sobald ein Abschaltdatum feststeht, `Sunset` (RFC 8594) sowie
     `Link: <…>; rel="deprecation"` auf die Migrationsdokumentation.
   - Nutzung veralteter Endpunkte wird pro API-Client gemessen, damit Betreiber betroffene Integrationen erkennen.
   - **Mindestunterstützungsdauer (Vorschlag):** veraltete Felder/Endpunkte mindestens 12 Monate bzw. zwei
     Minor-Releases (je nachdem, was länger ist); eine abgelöste Major-Version mindestens 12 Monate parallel zur
     neuen. Die endgültigen Fristen legt der Projektinhaber fest.
6. **Versionsinformation:** `GET /api/v1/meta/version` liefert Produktversion, API-Version und unterstützte
   Agent-Protokollversionen. Die API-Spezifikation trägt ihre eigene `info.version` (SemVer).
7. **Getrennte interne Protokollversionierung:** Das gRPC-Protokoll Agent↔Controller und die Helper-IPC sind
   **nicht** Teil der öffentlichen API. Sie werden über Protobuf-Paketnamen (z. B. `rp.agent.v1`) und eine beim
   Verbindungsaufbau ausgehandelte Protokollversion versioniert; die Regeln des Kompatibilitätsfensters
   N/N-1 gelten dort ([ADR-0009](ADR-0009-grpc-mtls.md), [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021)).

## Begründung

URL-Versionierung ist für Integrationspartner wie Hosting-Panels am einfachsten zu verstehen und zu betreiben.
OpenAPI 3.1 ist mit JSON Schema 2020-12 abgestimmt und erlaubt Codegenerierung für UI, CLI und spätere SDKs
(REQ-EXT-009). Additive Evolution mit maschinell geprüften Regeln vermeidet häufige Major-Sprünge.

## Vorteile

- Stabile, vorhersehbare Schnittstelle für externe Systeme.
- Eine Spezifikation für Dokumentation, Validierung, Tests und Codegenerierung.
- Deprecation ist für Clients maschinenlesbar erkennbar.

## Nachteile und Risiken

- Additive Evolution erzeugt über Zeit Altlasten (veraltete Felder bleiben lange erhalten).
- Werkzeugunterstützung für OpenAPI 3.1 ist uneinheitlicher als für 3.0 (Recherchestand 2026-12, nicht
  verifiziert); die Generatorwahl erfolgt in M-1.5.
- Erweiterbare Enums erfordern disziplinierte Clients.

## Sicherheitsauswirkungen

- Alle Versionen unterliegen denselben Autorisierungs- und Mandantenprüfungen; alte Versionen dürfen keine
  Sicherheitslücken konservieren. Sicherheitsrelevante Korrekturen dürfen Verhalten auch innerhalb einer
  Major-Version verschärfen (mit Ankündigung im Security Advisory).
- Request-Validierung gegen das Schema am Rand (Größenlimits, Typen) reduziert Angriffsfläche (REQ-SEC-012).

## Auswirkungen auf Betrieb und Wartung

- Jede Release enthält die veröffentlichte OpenAPI-Datei; Änderungen erscheinen im CHANGELOG.
- Betreiber sehen in Metriken und Audit, welche Clients veraltete Endpunkte nutzen.

## Revisionsbedingungen

- Häufige inkompatible Änderungen werden notwendig (Hinweis auf Modellierungsfehler).
- Integrationspartner verlangen nachweislich ein anderes Versionsschema.
- OpenAPI 3.1-Werkzeuge erweisen sich als unzureichend.

## Referenzen

- OpenAPI Specification 3.1: https://spec.openapis.org/oas/v3.1.0
- RFC 8594 (Sunset Header): https://www.rfc-editor.org/rfc/rfc8594
- RFC 9745 (Deprecation Header): https://www.rfc-editor.org/rfc/rfc9745
- RFC 9457 (Problem Details): https://www.rfc-editor.org/rfc/rfc9457
- Semantic Versioning 2.0.0: https://semver.org/
