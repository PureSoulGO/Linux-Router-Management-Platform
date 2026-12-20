# ADR-0019: Monitoring, Metrikspeicher und Logs

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | Monitoring Engine (`internal/monitoring`), `rp-agent`, `rp-controller`, VictoriaMetrics, vmagent, Webinterface (Live-Daten) |
| Verwandte ADRs | [ADR-0008](ADR-0008-controller-agent-architecture.md), [ADR-0009](ADR-0009-grpc-mtls.md), [ADR-0014](ADR-0014-react-typescript-frontend.md), [ADR-0016](ADR-0016-native-router-services.md), [ADR-0023](ADR-0023-resource-ownership-and-tenant-isolation.md) |
| Anforderungen | REQ-MON-001 bis REQ-MON-012, REQ-UI-007, REQ-API-007, REQ-ARCH-006 |

## Kontext

Betreiber brauchen System-, Interface-, Routing-, Tunnel-, NAT- und VRRP-Metriken (REQ-MON-001 bis REQ-MON-005),
Langzeitspeicherung (REQ-MON-006), Kundenstatistiken (REQ-MON-008) und Live-Ansichten hoher Auflösung
(REQ-MON-010). Router sind häufig hinter NAT/Firewalls und bauen nur ausgehende Verbindungen auf
([ADR-0008](ADR-0008-controller-agent-architecture.md)); ein Pull-Modell vom Controller zu jedem Router ist daher
ungeeignet. Monitoring darf die Konfigurationsübertragung nicht beeinträchtigen. Betriebsdetails stehen in
[MONITORING.md](../operations/MONITORING.md).

## Problemstellung

Welches Metrikformat, welcher Transportweg und welcher Langzeitspeicher werden genutzt, und wie werden Logs und
Live-Daten behandelt?

## Betrachtete Alternativen

| Alternative | Bewertung |
|---|---|
| **VictoriaMetrics (Open-Source, Single-Node) + vmagent** | **Vorgeschlagen.** Prometheus-kompatibel (PromQL/MetricsQL, remote_write), ressourcenschonend, ein Binary, Apache-2.0. |
| Prometheus + Thanos oder Mimir | Prometheus selbst ist Pull-basiert; Langzeitspeicherung erfordert zusätzliche Komponenten und Objektspeicher. Mehr Betriebsaufwand. Nicht gewählt. |
| InfluxDB | Eigene Abfragesprache, Lizenz- und Versionsbrüche zwischen Majors (Recherchestand 2026-12, nicht verifiziert). Nicht gewählt. |
| TimescaleDB (PostgreSQL-Erweiterung) | Nahe an PostgreSQL, aber Teile unter Timescale License (nicht OSI); höherer Speicherbedarf für hohe Kardinalität. Nicht gewählt. |
| Nur Prometheus-Pull vom Controller | Widerspricht „keine eingehenden Ports auf Routern“ (C-008). Abgelehnt. |

## Vorgeschlagene Entscheidung

1. **Format:** Prometheus-Datenmodell und -Exposition. Plattform-Metriken tragen das Präfix `rp_` und folgen den
   Prometheus-Namenskonventionen (Einheiten im Namen, `_total` für Counter). Counter-Resets werden durch
   `rate()`/`increase()` behandelt (REQ-MON-009); der Agent liefert Rohzähler, keine vorberechneten Raten.
2. **Pfad (Push):** Der Agent sammelt Metriken (Netlink, `/proc`, `/sys`, FRR über vtysh/JSON, nft-Zähler,
   keepalived/conntrackd-Status) und sendet sie per **Prometheus remote_write** an den Metrik-Ingest des
   Controllers: **vmagent hinter Controller-TLS**, authentifiziert per **Agent-Zertifikat**. Der Ingest setzt bzw.
   überschreibt das Label `router_id` aus der Zertifikatsidentität, damit ein Router keine Serien anderer Router
   vortäuschen kann. Von dort → VictoriaMetrics.
3. **Entkopplung:** Konfigurations-Stream (gRPC, [ADR-0009](ADR-0009-grpc-mtls.md)) und Metrik-Pfad sind getrennte
   Verbindungen. Ausfall oder Überlast des Metrikspeichers beeinflusst Deployments nicht. Der Agent puffert Metriken
   begrenzt (Größenlimit, älteste zuerst verwerfen); Audit-Ereignisse haben Vorrang ([ADR-0022](ADR-0022-agent-based-configuration-persistence.md)).
4. **Speicher:** VictoriaMetrics **Open-Source-Ausgabe** (Apache-2.0), zunächst Single-Node. **Enterprise-Funktionen
   (z. B. Downsampling, mehrere Retention-Filter) werden ausdrücklich nicht vorausgesetzt.** Aggregation für lange
   Zeiträume erfolgt bei Bedarf über Recording Rules (vmalert) in eigene Serien. Aufbewahrungsfristen:
   [OQ-024](../memory/OPEN_QUESTIONS.md#oq-024).
5. **Zugriff:** Benutzer greifen **nie direkt** auf VictoriaMetrics zu. Abfragen laufen über die Controller-API,
   die Mandanten- und Kundenfilter (Label-Matcher) serverseitig erzwingt ([ADR-0023](ADR-0023-resource-ownership-and-tenant-isolation.md)).
   Die Single-Node-Ausgabe hat keine eigene Mandantentrennung; die Trennung liegt vollständig im Controller.
6. **Kardinalität:** Labels mit unbeschränktem Wertebereich (z. B. Quell-IP, Port, Präfix) sind verboten.
   Kundenstatistiken werden pro Service/Interface/Klasse erhoben, nicht pro Fluss. Ingest-Limits pro Router.
7. **Live-Daten:** Hochauflösende Werte (z. B. 1 s) werden on demand über den bestehenden gRPC-Stream angefordert,
   vom Controller aggregiert und per WebSocket `/api/v1/ws` an das UI gestreamt; sie werden nicht dauerhaft
   gespeichert und enden automatisch nach Inaktivität (REQ-UI-007, REQ-MON-010).
8. **Logs:** Strukturierte JSON-Logs aller Plattformprozesse nach journald (Felder u. a. `level`, `component`,
   `request_id`, `router_id`, `msg`), keine Secrets ([ADR-0018](ADR-0018-secrets-management.md)). Zentrale
   Log-Aggregation ist optional und nicht Teil dieses ADR.
9. **Alarmierung:** offen, [OQ-011](../memory/OPEN_QUESTIONS.md#oq-011) (Vorschlag Hybrid: Zustandsereignisse im
   Controller, Metrikregeln über vmalert; Discord und E-Mail gemäß REQ-MON-007).
10. **Standalone:** Lokale Kurzzeitmetriken im Controller Local Mode; VictoriaMetrics lokal ist optional.

## Begründung

Push per remote_write passt zum ausgehenden Verbindungsmodell und nutzt einen Standard statt eines eigenen
Protokolls. VictoriaMetrics ist für hohe Seriendichte und geringen Ressourcenbedarf bekannt und als einzelnes
Binary einfach zu betreiben (P7). Die Bindung an das Prometheus-Ökosystem hält den Speicher austauschbar.

## Vorteile

- Standardformat, kompatibel mit Grafana und bestehenden Exportern.
- Keine eingehenden Ports auf Routern; Identität aus mTLS-Zertifikat.
- Getrennte Pfade verhindern, dass Telemetrie Konfigurationsänderungen blockiert.

## Nachteile und Risiken

- vmagent hinter Controller-TLS ist eine zusätzliche Komponente im Controller-Deployment.
- Ohne Enterprise-Downsampling wachsen Langzeitdaten; Aufbewahrung muss bewusst begrenzt werden.
- Pufferverluste bei langen Controller-Ausfällen; Metriklücken sind möglich und werden als solche angezeigt.
- Lizenz- oder Funktionsverschiebungen zwischen Open-Source- und Enterprise-Ausgabe (Beobachtungspunkt).

## Sicherheitsauswirkungen

- Metrik-Ingest authentifiziert per Agent-Zertifikat, Label-Erzwingung gegen Spoofing.
- Keine direkte Exposition von VictoriaMetrics; Port nur im internen Netz des Controller-Deployments.
- Kundenmetriken nur über autorisierte API-Abfragen; Risiko von PromQL-Injection wird durch serverseitig
  erzeugte Abfragen mit festen Vorlagen statt Benutzer-PromQL für die Rolle `customer` vermieden.

## Auswirkungen auf Betrieb und Wartung

- VictoriaMetrics-Speicher, Retention und Backups sind im Controller-Betrieb zu planen.
- Grafana kann optional angebunden werden (read-only, nur für Betreiber).
- Durchsatz- und Kapazitätsangaben werden nur nach Benchmarks veröffentlicht (REQ-MON-012).

## Revisionsbedingungen

- Lizenzänderung oder Pflegeende der Open-Source-Ausgabe von VictoriaMetrics.
- Skalierungsziele ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)) übersteigen Single-Node.
- Kunden verlangen Fluss-basierte Statistiken (NetFlow/IPFIX, REQ-EXT-004), die ein anderes Speichermodell benötigen.

## Referenzen

- Prometheus Data Model und Naming: https://prometheus.io/docs/practices/naming/
- Prometheus Remote-Write-Spezifikation: https://prometheus.io/docs/specs/prw/remote_write_spec/
- VictoriaMetrics: https://docs.victoriametrics.com/ · vmagent: https://docs.victoriametrics.com/vmagent/
- systemd-journald: https://www.freedesktop.org/software/systemd/man/latest/systemd-journald.service.html
