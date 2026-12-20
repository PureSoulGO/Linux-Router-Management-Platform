# ADR-0021: Integration von TransFibre-Panel und NetBox

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | REST-API, `internal/authz`, IPAM-Modul im Controller, Integrationsmodul NetBox, Webhooks, Audit Engine |
| Verwandte ADRs | [ADR-0017](ADR-0017-api-versioning.md), [ADR-0018](ADR-0018-secrets-management.md), [ADR-0023](ADR-0023-resource-ownership-and-tenant-isolation.md), [ADR-0011](ADR-0011-declarative-configuration-model.md) |
| Anforderungen | REQ-GEN-003, REQ-INT-001 bis REQ-INT-006, REQ-API-003, REQ-API-004, REQ-API-005, REQ-API-006, REQ-IAM-003 |

## Kontext

Das TransFibre-Hosting-Panel soll Produkte (z. B. IP-Transit, BGP-Transit, GRE-Transit, WireGuard-VPN, private
Netze) automatisiert auf Routern bereitstellen (REQ-INT-002). Die Plattform muss jedoch vollständig ohne das
Panel funktionieren (REQ-GEN-003), und das Panel darf keinen uneingeschränkten Administratorzugriff erhalten
(REQ-INT-004). Viele Betreiber nutzen NetBox als Source of Truth für IP-Adressen; zugleich wird eine eigene IPAM
benötigt (REQ-INT-005, REQ-INT-006). Die Schnittstelle des Panels ist noch unbekannt
([OQ-018](../memory/OPEN_QUESTIONS.md#oq-018)). Details: [TRANSFIBRE_INTEGRATION.md](../api/TRANSFIBRE_INTEGRATION.md),
[NETBOX_INTEGRATION.md](../api/NETBOX_INTEGRATION.md).

## Problemstellung

Wie werden externe Systeme angebunden, sodass Provisionierung automatisierbar, nachvollziehbar und idempotent ist,
die Mandantentrennung erhalten bleibt und es für jede IP-Ressource genau eine maßgebliche Quelle gibt?

## Betrachtete Alternativen

| Alternative | Bewertung |
|---|---|
| **Panel als gewöhnlicher API-Client mit eingeschränktem Service-Account** | **Vorgeschlagen.** Nutzt dieselbe öffentliche, versionierte API wie alle Clients. |
| Panel mit direktem Datenbankzugriff | **Abgelehnt.** Umgeht Validierung, Autorisierung, Audit und Commit-Pipeline; koppelt an internes Schema. |
| Panel als Super-Admin | **Abgelehnt.** Verstößt gegen REQ-INT-004; eine Kompromittierung des Panels würde alle Router und Mandanten betreffen. |
| Plattform ruft Panel-spezifische Schnittstellen aktiv ab (Pull-Integration) | Nicht als Primärweg; erst nach Klärung von [OQ-018](../memory/OPEN_QUESTIONS.md#oq-018) bewertbar. |
| NetBox immer maßgeblich | **Abgelehnt.** Macht NetBox zur Pflicht und zum Single Point of Failure für Provisionierung; widerspricht REQ-INT-006. |
| Interne IPAM immer maßgeblich, NetBox nur Spiegel | Möglich, verfehlt aber Betreiber mit NetBox als bestehender Source of Truth. |
| Bidirektionale Synchronisierung derselben Objekte | **Abgelehnt.** Führt zu Konflikten ohne eindeutige Autorität. |

## Vorgeschlagene Entscheidung

### TransFibre-Panel

1. Das Panel ist ein **API-Client** der öffentlichen REST-API `/api/v1` ([ADR-0017](ADR-0017-api-versioning.md)).
   Es gibt keine panel-spezifischen Hintertüren oder privaten Endpunkte.
2. **Service-Account** mit Rolle `api_service`, eingeschränkt auf **genau einen Tenant** und eine minimale Menge an
   **Scopes** (z. B. `services:write`, `customers:write`, `ipam:allocate`, `jobs:read`), API-Token mit Präfix `rpt_`,
   Ablaufdatum, Rotation und optionaler IP-Allowlist (REQ-SEC-009, REQ-SEC-010). Kein Zugriff auf Benutzerverwaltung,
   Router-Enrollment, PKI, Management-Interfaces oder Systemeinstellungen.
3. **Externe Referenzen:** Objekte tragen `external_refs` mit `system` (z. B. `transfibre`), `type`
   (`customer`, `product`, `service`) und `id`. Eindeutigkeit pro `(tenant_id, system, type, id)`. Damit ist jede
   provisionierte Ressource Kunde, Produkt, Service und Router zuordenbar (REQ-INT-003,
   [ADR-0023](ADR-0023-resource-ownership-and-tenant-isolation.md)).
4. **Idempotente Provisionierung:** `POST` mit `Idempotency-Key`-Header; zusätzlich führt die erneute Anlage mit
   derselben externen Service-Referenz zum bestehenden Objekt statt zu einem Duplikat. Lang laufende Vorgänge
   liefern `202` und einen Job (`Location: /api/v1/jobs/{id}`).
5. **Rückmeldung:** signierte Webhooks (HMAC-SHA256, Zeitstempel, Replay-Schutz) über Job- und Service-Zustände;
   ein Service gilt erst als bereitgestellt, wenn die betroffenen Router die Revision bestätigt haben (P6).
6. Provisionierte Änderungen durchlaufen dieselbe Validierung, Commit-Pipeline, Vier-Augen-Regeln (falls
   konfiguriert) und Audit wie manuelle Änderungen.

### NetBox

7. **IPAM-Autorität pro Präfix-Pool:** Jeder Präfix-Pool hat das Attribut `authority` mit Wert `internal` oder
   `netbox`. Standard ist `internal`, wenn kein NetBox konfiguriert ist ([OQ-009](../memory/OPEN_QUESTIONS.md#oq-009)).
   - `netbox`: Zuweisungen werden in NetBox angelegt (Allokation über die NetBox-REST-API), die Plattform
     übernimmt das Ergebnis; lokale Änderungen an diesen Präfixen sind gesperrt.
   - `internal`: Die Plattform weist zu und kann optional nach NetBox **exportieren** (einseitig, gekennzeichnet).
8. Keine bidirektionale Synchronisierung desselben Objekts. Abweichungen werden als Konflikt gemeldet, nicht
   automatisch aufgelöst.
9. NetBox-Ausfall blockiert nur Neuzuweisungen aus `netbox`-Pools, nie bestehendes Routing.
10. NetBox-API-Token werden als Secret gespeichert ([ADR-0018](ADR-0018-secrets-management.md)).

## Begründung

Ein eingeschränkter API-Client ist das einfachste Modell mit klaren Sicherheitsgrenzen und ohne Kopplung an
interne Strukturen. Eindeutige Autorität pro Pool vermeidet Doppelvergaben und Synchronisationskonflikte, ohne
NetBox zur Pflicht zu machen.

## Vorteile

- Unabhängigkeit vom Panel; andere Panels oder Automatisierungen nutzen denselben Weg.
- Begrenzter Schaden bei Kompromittierung des Panels (ein Tenant, definierte Scopes).
- Nachvollziehbarkeit über externe Referenzen und Audit.

## Nachteile und Risiken

- Panel-Schnittstelle und Produktkatalog unbekannt ([OQ-018](../memory/OPEN_QUESTIONS.md#oq-018)); Produktabbildung
  kann Nacharbeit erfordern (M-7.2, M-7.3).
- Mischbetrieb von Pools unterschiedlicher Autorität erhöht die Bedienkomplexität.
- Abhängigkeit von der NetBox-API-Version (Recherchestand 2026-12, nicht verifiziert).

## Sicherheitsauswirkungen

- Kein globaler Admin für Integrationen (REQ-INT-004); Default-Deny, Tenant-Bindung, Scopes.
- Webhooks signiert, ausgehende Ziele über Allowlist, Schutz vor SSRF (keine internen Adressbereiche als Ziel
  ohne ausdrückliche Freigabe; REQ-SEC-012).
- Alle schreibenden Aufrufe werden mit Service-Account und externer Referenz auditiert (REQ-API-011).

## Auswirkungen auf Betrieb und Wartung

- Betreiber legen pro Integration einen Service-Account an und rotieren dessen Token.
- Monitoring der Integrationsjobs (Fehlerraten, hängende Jobs) und der NetBox-Erreichbarkeit.

## Revisionsbedingungen

- Die Panel-Spezifikation ([OQ-018](../memory/OPEN_QUESTIONS.md#oq-018)) erfordert Mechanismen, die die öffentliche API nicht abbildet.
- Betreiber benötigen mehrere Tenants pro Panel-Instanz.
- NetBox ändert sein API-Modell grundlegend.

## Offene Punkte

- Mandantenmodell (Hostinganbieter als Tenant, Endkunden als `customer`): [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014).

## Referenzen

- NetBox REST API: https://netboxlabs.com/docs/netbox/en/stable/integrations/rest-api/
- IETF draft-ietf-httpapi-idempotency-key-header (Recherchestand 2026-12, nicht verifiziert): https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/
- OWASP SSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
