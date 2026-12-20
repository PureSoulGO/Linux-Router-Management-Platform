# ADR-0023: Ressourcenbesitz und Mandantentrennung

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `internal/authz`, `internal/store`, REST-API, Webinterface, Monitoring-Abfragen, Audit, Integrationen |
| Verwandte ADRs | [ADR-0010](ADR-0010-postgresql-and-sqlite.md), [ADR-0011](ADR-0011-declarative-configuration-model.md), [ADR-0019](ADR-0019-monitoring-and-metrics-storage.md), [ADR-0021](ADR-0021-transfibre-and-netbox-integration.md) |
| Anforderungen | REQ-IAM-001, REQ-IAM-002, REQ-IAM-003, REQ-INT-003, REQ-INT-004, REQ-MON-008, REQ-SEC-001, REQ-API-003 |

## Kontext

Hostinganbieter und ISPs verwalten Router, auf denen Ressourcen vieler Endkunden liegen (VLANs, Tunnel,
BGP-Sessions, Präfixe, NAT-Pools, Bandbreitenlimits). Kunden dürfen nie Ressourcen anderer Kunden oder die
Management-Infrastruktur sehen (REQ-IAM-003). Automatisch bereitgestellte Ressourcen müssen eindeutig Kunde,
Produkt, Service und Router zugeordnet sein (REQ-INT-003). Rollen und Scopes beschreibt
[AUTHORIZATION.md](../security/AUTHORIZATION.md), das Datenmodell [DATA_MODEL.md](../architecture/DATA_MODEL.md).

## Problemstellung

Wie wird Besitz an Ressourcen modelliert und wie wird Mandantentrennung durchgesetzt, sodass ein einzelner
Programmierfehler nicht zur Offenlegung fremder Daten führt?

## Betrachtete Alternativen

| Alternative | Bewertung |
|---|---|
| Nur Anwendungslogik (Filter in Handlern) | **Unzureichend allein.** Ein vergessener Filter genügt für ein Datenleck. |
| Separate Datenbank bzw. separates Schema pro Tenant | Starke Isolation, aber hoher Betriebs- und Migrationsaufwand, Router werden von mehreren Kunden geteilt – Ressourcen auf einem Router lassen sich nicht sinnvoll auf Datenbanken verteilen. Nicht gewählt. |
| Getrennte Controller pro Tenant | Für große Mandanten möglich (Betriebsentscheidung), kein Standardmodell. |
| **Gemeinsame Datenbank, Ownership-Tupel, zentraler Mandantenfilter + PostgreSQL RLS als Defense-in-Depth** | **Vorgeschlagen.** |

## Vorgeschlagene Entscheidung

1. **Hierarchie (Vorschlag, [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014)):** `Tenant → Customer → Service`.
   Der Tenant ist die oberste Isolationseinheit (z. B. ein Hostinganbieter oder eine Organisation). Customers sind
   Endkunden innerhalb eines Tenants. Services sind konkrete Leistungen eines Customers aus einem Produkt.
2. **Ownership-Tupel:** Jede mandantenrelevante Ressource trägt
   `(tenant_id, customer_id, product_ref, service_ref, router_id)`; `tenant_id` ist immer gesetzt, `customer_id`,
   `product_ref`, `service_ref` sind bei Infrastruktur-Ressourcen leer, `router_id` bei routerunabhängigen
   Ressourcen. `product_ref`/`service_ref` können externe Referenzen sein ([ADR-0021](ADR-0021-transfibre-and-netbox-integration.md)).
3. **Default-Deny:** Ohne ausdrückliche Berechtigung (Rolle × Scope) ist jeder Zugriff verboten. Jede Abfrage
   läuft über eine zentrale Repository-Schicht, die den Mandanten- und Kundenfilter aus dem Auth-Kontext erzwingt;
   Datenbankzugriffe ohne Auth-Kontext sind nur für explizit gekennzeichnete Systemjobs zulässig.
4. **Row-Level Security als Defense-in-Depth:** In PostgreSQL erhalten mandantenbezogene Tabellen RLS-Policies
   (`ENABLE` und `FORCE ROW LEVEL SECURITY`), die gegen eine pro Transaktion gesetzte Variable
   (z. B. `SET LOCAL rp.tenant_id = …`) prüfen. Die Anwendungsrolle ist nicht Eigentümer der Tabellen und hat kein
   `BYPASSRLS`. Im Standalone-Modus mit SQLite ([OQ-003](../memory/OPEN_QUESTIONS.md#oq-003)) gibt es keine RLS;
   dort gilt nur die Anwendungsschicht, typischerweise mit einem einzigen Tenant.
5. **Verbot von Cross-Tenant-Referenzen:** Fremdschlüssel sind zusammengesetzt (`tenant_id`, `id`), sodass eine
   Ressource eines Tenants nicht auf Objekte eines anderen verweisen kann. Die Validierung der Configuration
   Engine prüft zusätzlich, dass Kundenressourcen nur kundeneigene Objekte referenzieren (z. B. Präfix aus dem Pool
   des Kunden, VLAN aus dem zugewiesenen Bereich).
6. **Geteilte Router:** Router und ihre Infrastruktur-Ressourcen (Management-Interface, Underlay, Upstream-BGP,
   Firewall-Basis, HA-Konfiguration) gehören dem Tenant und haben keinen Customer. Kundenressourcen auf einem
   Router werden als eigene Objekte mit Ownership-Tupel modelliert.
7. **Management-Infrastruktur nie für Kunden sichtbar:** Die Rolle `customer` erhält nur kundenspezifische
   Projektionen (Service-Status, eigene Präfixe, eigene Statistiken) – nie Router-Namen-Interna, Management-
   Adressen, andere Kunden, Audit fremder Aktionen oder Rohkonfiguration. Fremde oder unsichtbare Objekte werden
   mit `404` statt `403` beantwortet, um Enumeration zu erschweren.
8. **Querschnitt:** Dieselben Filter gelten für Metrik-Abfragen ([ADR-0019](ADR-0019-monitoring-and-metrics-storage.md)),
   WebSocket-Abonnements, Exporte, Backups (Kundenexporte), Suche und Webhooks.
9. **Tests:** Für jeden Endpunkt existieren automatisierte Cross-Tenant- und Cross-Customer-Negativtests
   ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).

## Begründung

Eine gemeinsame Datenbank mit eindeutigem Besitz bildet die Realität geteilter Router ab und bleibt betrieblich
einfach. Zentrale Filterung plus RLS bedeutet, dass zwei unabhängige Mechanismen versagen müssen, bevor Daten
fremder Mandanten preisgegeben werden.

## Vorteile

- Eindeutige Zuordnung jeder Ressource; Grundlage für Abrechnung, Statistiken und Deprovisionierung.
- Defense-in-Depth gegen Autorisierungsfehler.
- Ein Modell für UI, API, Integrationen und Metriken.

## Nachteile und Risiken

- RLS erhöht Komplexität bei Migrationen, Tests und Performance-Analyse (Policies in Abfrageplänen).
- Falsches Setzen der Tenant-Variable (z. B. Connection-Pooling ohne `SET LOCAL`) kann Filter umgehen oder
  Abfragen leer liefern; Pflicht: Setzen pro Transaktion.
- Das Detailmodell hängt von [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014) ab; Änderungen sind vor M-1.4 noch günstig.
- Standalone ohne RLS hat geringere Tiefenverteidigung.

## Sicherheitsauswirkungen

Direkte Umsetzung von REQ-IAM-003 und REQ-INT-004. Restrisiken: Seitenkanäle (z. B. Fehlermeldungen,
Zeitverhalten, Zähler), Fehlkonfiguration von Rollen. Diese werden im [THREAT_MODEL.md](../security/THREAT_MODEL.md)
geführt und im Penetrationstest (M-8.1) gezielt geprüft.

## Auswirkungen auf Betrieb und Wartung

- Betreiber verwalten Tenants, Customers und Rollen über API/UI; Integrationen legen Customers/Services an.
- Löschen eines Customers erfordert Deprovisionierung aller Services (Jobs, Audit).
- Supportzugriffe (`support`) sind lesend, scope-begrenzt und auditiert.

## Revisionsbedingungen

- Entscheidung zu [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014) verlangt verschachtelte Tenants (Reseller-Modelle).
- Regulatorische Anforderungen verlangen physische Datentrennung.
- RLS verursacht nachweislich nicht akzeptable Performance bei Zielskalierung ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)).

## Referenzen

- PostgreSQL Row Security Policies: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- OWASP Authorization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- OWASP API Security Top 10 (API1 Broken Object Level Authorization): https://owasp.org/API-Security/
