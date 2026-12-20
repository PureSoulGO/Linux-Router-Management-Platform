# TransFibre-Integration

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0021](../adr/ADR-0021-transfibre-and-netbox-integration.md) und
> [ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md) (beide Proposed). Umsetzung in Phase 7
> (M-7.2 TransFibre-Integration & Ressourcenbesitz, M-7.3 Produktautomatisierung, M-7.4 Kundenstatistiken & Bandbreitenlimits).
> **Wichtig:** Über die API, die Authentifizierung, das Ereignismodell und den Produktkatalog des TransFibre-Panels liegen
> **keine** Informationen vor ([OQ-018](../memory/OPEN_QUESTIONS.md#oq-018)). Alle Aussagen über das Panel sind als
> **Annahme** gekennzeichnet. Dieses Dokument beschreibt nur die Seite der Plattform.

Abgedeckte Anforderungen: REQ-GEN-003, REQ-INT-001 … REQ-INT-004, REQ-IAM-003, REQ-QOS-004, REQ-MON-008,
REQ-RT-008, REQ-RT-009, REQ-RT-014, REQ-API-004 … REQ-API-006 ([REQUIREMENTS.md](../REQUIREMENTS.md)).

---

## 1. Prinzipien

| # | Prinzip | Konsequenz |
|---|---|---|
| T1 | **Optional** (REQ-GEN-003) | Die Plattform ist ohne Panel voll funktionsfähig. Die Integration ist ein abschaltbares Modul im Controller; ohne Aktivierung existieren die Endpunkte unter `/integrations/transfibre/...` nicht (404). |
| T2 | **Entkoppelt** | Das Panel ist ein **API-Client** der öffentlichen REST-API ([API_DESIGN.md](API_DESIGN.md)). Es gibt keinen Datenbankzugriff, keinen privilegierten Seitenkanal, keine Panel-spezifische Logik im Agent. Router kennen das Panel nicht. |
| T3 | **Service-Account statt Admin** (REQ-INT-004) | Das Panel authentifiziert sich mit einem Bearer-Token eines Principals der Rolle `api_service`, gebunden an **genau einen Tenant** und auf Token-Scopes beschränkt (`integrations:provision`, `jobs:read`, `ipam:read`, `metrics:read`, eingeschränkt `state:read`). Die Rolle `super_admin` und `admin:iam` sind für diesen Principal technisch ausgeschlossen. |
| T4 | **Absicht, nicht Konfiguration** | Das Panel bestellt Produkte (Service-Absichten). Die Plattform übersetzt sie in Konfigurationsobjekte, validiert sie und rollt sie über den normalen Commit-Pfad aus. Das Panel schreibt keine Rohkonfiguration. |
| T5 | **Eindeutiger Besitz** (REQ-INT-003) | Jedes erzeugte Konfigurationsobjekt trägt einen Besitzvermerk (Abschnitt 2); die Integration darf nur Objekte ändern oder löschen, die sie selbst besitzt. |
| T6 | **Ehrliche Zustände** | Ein Service ist erst `active`, wenn alle betroffenen Router die Änderung `confirmed` haben. |

## 2. Ressourcenzuordnung

Jede durch die Integration erzeugte Ressource wird über das Tupel identifiziert
`(tenant_id, customer_ref, product_ref, service_ref, router_id)`.

| Feld | Herkunft | Eindeutigkeit |
|---|---|---|
| `tenant_id` | aus dem Token des Service-Accounts (nie aus dem Request-Body) | – |
| `customer_ref` | externe Kunden-ID des Panels | eindeutig pro Tenant; auf ein `customer`-Objekt abgebildet (`customers.external_refs`) |
| `product_ref` | externer Produkt-/Tarif-Schlüssel des Panels | eindeutig pro Tenant; verweist auf eine **Produktdefinition** der Plattform (Abschnitt 3) |
| `service_ref` | externe Service-/Vertrags-ID des Panels | eindeutig pro Tenant; Idempotenzanker des Lebenszyklus |
| `router_id` | von der Plattform gewählt (Platzierungsregel der Produktdefinition) oder vom Panel vorgegeben, wenn die Produktdefinition das erlaubt | – |

- Externe IDs werden als `(system="transfibre", kind, value)` gespeichert und sind pro Tenant eindeutig
  (Unique-Index). Ein zweiter `provision` mit gleichem `service_ref` und anderem Inhalt → `409 conflict.external_id_taken`.
- Jedes erzeugte Konfigurationsobjekt (Interface, Firewall-Regelsatz, BGP-Nachbar, tc-Klasse, IPAM-Zuweisung …) erhält
  Metadaten `owner = {service_id, integration: "transfibre"}`. Die Configuration Engine verhindert, dass ein Changeset
  eines anderen Besitzers diese Objekte ändert, außer durch Rollen mit ausdrücklichem Override-Recht (auditiert).
  Details: [DATA_MODEL.md](../architecture/DATA_MODEL.md), [ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md).
- Mandantenmodell: Vorschlag „Hostinganbieter = Tenant, Endkunden = `customer`"; abhängig von [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014).

## 3. Produktabbildung

Produktdefinitionen werden in der Plattform vom Betreiber gepflegt (Vorlage + Parametergrenzen + Platzierung) und mit
`product_ref` verknüpft. Das Panel übergibt nur die in der Definition freigegebenen Parameter.
Alle Grenzwerte unten sind **Vorschläge** als Default; der Betreiber passt sie pro Produktdefinition an.

| Produkt | Erzeugte Konfigurationsobjekte | Parameter vom Panel | Validierungen und Limits | Phase |
|---|---|---|---|---|
| **KVM VPS** (Netzanbindung) | IPAM-Zuweisung (IPv4-Adresse(n), IPv6-/64 oder /56), statische Route bzw. Host-Route zum Hypervisor-Next-Hop, optional Kunden-Firewall-Objekt, optional tc-Limit | Anzahl IPv4, IPv6-Präfixlänge, Hypervisor/Netz-Referenz, Bandbreite | Adressen nur aus Pools, die dem Tenant/Produkt zugewiesen sind; Next-Hop muss in einem dem Produkt zugeordneten Netz liegen; keine Überlappung | 7 |
| **IP-Transit** (statisch) | VLAN-Subinterface (oder Port-Zuordnung), Transfernetz (/31 bzw. /30, IPv6 /127 oder /64), statische Kundenroute(n) auf zugewiesene Präfixe, uRPF bzw. Anti-Spoofing-Filter (nftables), tc-Limit | Port/VLAN-ID, zugewiesene Kundenpräfixe, Bandbreite | VLAN-ID frei auf dem Port; Kundenpräfixe aus IPAM des Kunden; Anti-Spoofing-Filter Pflicht (nur Kundenpräfixe als Quelle) | 7 |
| **BGP-Transit** | wie IP-Transit plus BGP-Nachbar (eBGP) in Peer-Gruppe des Produkts, Import-Policy (Prefix-List aus IRR-/RPKI-Daten, Max-Prefix), Export-Policy (Full Table / Default / Partial gemäß Produkt), Communities | Kunden-ASN, AS-SET/Objekt für IRR, gewünschtes Export-Profil, optional MD5/TCP-AO-Schlüssel (write-only), Bandbreite | Kunden-ASN nicht reserviert und nicht eigenes ASN; **Import-Prefix-Filter Pflicht**, generiert aus IRR (AS-SET-Auflösung) und RPKI-ROAs, plus Max-Prefix (Default 1,5 × aktuelle Filterlänge, Minimum 10; Aktion Warnung + Session-Shutdown); RPKI-Invalid wird verworfen; **Export ohne explizite Policy = nichts** (REQ-RT-014); Bogons und eigene Infrastrukturpräfixe immer gefiltert; IRR/RPKI-Quellen konfiguriert der Betreiber | 7 |
| **GRE-Transit** | GRE-Tunnel-Interface (Kunden-Endpunkt-IP), Transfernetz im Tunnel, statische oder BGP-Route wie oben, MTU-Berechnung, Anti-Spoofing | Kunden-Tunnelendpunkt, Kundenpräfixe, optional BGP-Parameter | Endpunkt darf nicht in Management- oder Infrastrukturnetzen liegen; Tunnel-MTU nach REQ-TUN-004; Anzahl Tunnel pro Kunde begrenzt | 7 |
| **GREtap** (L2 über L3) | GREtap-Interface, Bridge-Zuordnung (VLAN-aware Bridge oder dedizierte Bridge pro Service), MTU | Kunden-Tunnelendpunkt, Ziel-VLAN/Bridge-Referenz | Bridge muss dem Produkt zugeordnet sein; keine Verbindung zu Bridges anderer Kunden; MAC-Limit (Vorschlag 64) über nftables `bridge`-Familie (Capability-abhängig) | 7 |
| **WireGuard-VPN** | WireGuard-Interface (pro Service oder geteilt mit Peer-Isolation), Peer(s), Tunneladressen aus IPAM, Routen, Firewall-Zone | Anzahl Peers, Peer-Public-Keys (Kunde erzeugt Schlüssel; Plattform erzeugt nur den Server-Schlüssel), erlaubte Netze | Public-Key-Format; AllowedIPs nur aus Kunden-Pools; Peer-Anzahl-Limit; Server-Private-Key write-only und maskiert ([SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md)) | 7 |
| **Private Networks** | VLAN bzw. VXLAN-Segment, Bridge, optional VRF pro Kunde, Gateway-Adresse aus IPAM | Netzgröße, Ziel-Router/Standorte, Gateway ja/nein | VLAN/VNI aus dem Bereich des Produkts; strikte Trennung (eigene Bridge/VRF), keine Route ins Management; VXLAN nur, wo Capability vorhanden | 7 |
| **Dedizierte Server** | Port-/VLAN-Zuordnung, Transfernetz oder geroutetes Subnetz, statische Route, Anti-Spoofing, optional Firewall, tc-Limit | Switch-/Port-Referenz bzw. VLAN, IPv4-/IPv6-Größen, Bandbreite | wie IP-Transit; Port muss dem Tenant zugeordnet sein | 7 |
| **Kunden-Firewall** | nftables-Kette pro Service in `inet rp_filter` (eigene Kette, Sprung aus der Forward-Kette nur für Kundenpräfixe), Sets | Regelsatz in eingeschränkter Syntax (Quelle/Ziel innerhalb der Kundennetze, Protokoll, Ports, Aktion accept/drop) | Regeln dürfen nur Verkehr von/zu Kundenpräfixen betreffen; keine Input-/Output-Regeln für den Router selbst; Regelanzahl-Limit (Vorschlag 200); kein Logging ohne Rate-Limit | 7 |
| **Bandbreitenlimits** | tc-Klassen (HTB oder CAKE) Egress, Ingress über IFB, pro Service; Zähler und Metriken pro Service | Rate (bit/s), optional Burst, Profil | Rate ≤ Produktmaximum und ≤ Port-Kapazität; Summenprüfung pro Interface (Überbuchungsfaktor konfigurierbar, Warnung); Capability `sch_htb`/`sch_cake`/`ifb` | 7 (M-7.4) |

Kundenspezifische Traffic-Statistiken (REQ-MON-008) entstehen aus den Zählern dieser Objekte (Labels `service_id`,
nicht Kunden-IP); das Panel ruft sie über `GET /api/v1/metrics/query_range` mit Mandantenfilter ab.

## 4. Lebenszyklus

| Aktion | Endpunkt (Vorschlag) | Wirkung | Service-Zustand danach |
|---|---|---|---|
| `provision` | `POST /api/v1/integrations/transfibre/services` | Anlage des Service (Tupel aus Abschnitt 2), Ressourcenreservierung (IPAM, VLAN), Changeset je Router, Commit (Default `confirmed` mit automatischer Bestätigung nach erfolgreicher Verifikation) | `provisioning` → `active` / `failed` |
| `modify` | `POST .../services/{service_ref}/modify` | Parameteränderung innerhalb der Produktdefinition (z. B. Bandbreite, Peers); Produktwechsel nur, wenn beide Definitionen das als kompatibel markieren | `modifying` → `active` / `failed` (vorheriger Stand bleibt aktiv) |
| `suspend` | `.../suspend` | Verkehr sperren, Konfiguration behalten: Firewall-Drop für Kundenpräfixe, BGP-Session `shutdown`, WireGuard-Peers deaktiviert; Ressourcen bleiben reserviert | `suspended` |
| `unsuspend` | `.../unsuspend` | Aufhebung der Sperre | `active` |
| `terminate` | `.../terminate` | Entfernen aller besessenen Konfigurationsobjekte; IPAM-Freigabe erst nach Karenzzeit (Vorschlag 7 Tage, verhindert sofortige Wiederverwendung von Adressen); Audit bleibt | `terminating` → `terminated` |

Lesend: `GET .../services/{service_ref}` (Zustand, Ressourcen, letzte Jobs), `GET .../services?filter[customer_ref]=…`.

- **Idempotenz:** Jede Aktion verlangt `Idempotency-Key` (Speicherdauer 7 Tage, [API_DESIGN.md](API_DESIGN.md) Abschnitt 7).
  Zusätzlich ist der Lebenszyklus zustandsbasiert idempotent: `suspend` auf einen `suspended` Service → `200` mit aktuellem
  Zustand, kein neuer Job.
- **Asynchron:** Alle Aktionen liefern `202` + Job. Ein Service mit laufendem Job nimmt keine weitere ändernde Aktion an
  (`409 conflict.operation_in_progress`).
- **Mehrere Router:** Ein Service kann mehrere Router betreffen (z. B. HA-Paar). Die Orchestrierung folgt
  [MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md): keine globale Atomarität; bei Teilfehlern wird der Service `failed`
  und die bereits angewendeten Router werden per Kompensation auf den Vorzustand gebracht oder der Zustand wird
  ausdrücklich als `partially_applied` gemeldet.
- **Offline-Router:** Deployment wartet (`offline_waiting`) bis zu einem Produkt-Timeout (Vorschlag 1 h), danach `failed`.
- **Freigabe:** Für kritische Produkte (Vorschlag: BGP-Transit mit Full-Table-Export, GREtap, Private Networks über
  mehrere Standorte) kann der Betreiber in der Produktdefinition eine Vier-Augen-Freigabe durch `approver` verlangen; der Job
  wartet dann in `waiting` mit `waiting_reason: approval_required`.

## 5. Rückmeldung an das Panel

| Weg | Beschreibung |
|---|---|
| Polling | `GET /api/v1/jobs/{id}` und `GET .../services/{service_ref}` |
| Webhooks | `service.provisioned`, `service.modified`, `service.suspended`, `service.unsuspended`, `service.terminated`, `service.failed`, `service.drift_detected`, `job.completed` – signiert nach [API_DESIGN.md](API_DESIGN.md) Abschnitt 13 |

Annahme: Das Panel kann einen HTTPS-Endpunkt für Webhooks bereitstellen und HMAC-SHA256-Signaturen prüfen. Falls nicht
(OQ-018), bleibt Polling der unterstützte Weg. Die Webhook-Ziel-URL unterliegt dem SSRF-Schutz; liegt das Panel in einem
privaten Netz, ist eine ausdrückliche Freigabe durch `super_admin` nötig.

Webhook-Payload (Beispiel, ohne Secrets):

```json
{
  "id": "evt_0193d7a1c0de...",
  "type": "service.provisioned",
  "occurred_at": "2026-12-20T15:10:42.117Z",
  "tenant_id": "0193d000-0000-7000-8000-000000000001",
  "data": {
    "service_ref": "svc-10042",
    "customer_ref": "cust-5001",
    "product_ref": "bgp-transit-1g",
    "state": "active",
    "resources": [
      { "router_id": "0193d6f2-1b7e-7a44-8c51-3f0e2a9b7d10", "kind": "bgp_neighbor", "summary": "AS64501 via 203.0.113.9" },
      { "kind": "ipam_assignment", "summary": "203.0.113.8/31, 2001:db8:200::/127" }
    ],
    "job_id": "0193d7a0-..."
  }
}
```

## 6. Fehlerbehandlung und Reconciliation

- **Fehlercodes:** Validierungsfehler liefern RFC-9457-Objekte mit `code` (z. B. `config.validation.semantic`,
  `capability.missing`, `ipam.pool_exhausted`, `integration.product_unknown`, `integration.parameter_out_of_range`);
  Präfixe gemäß Katalog in [API_DESIGN.md](API_DESIGN.md) Abschnitt 10.
- **Wiederholbarkeit:** Das Panel darf jede Aktion mit gleichem `Idempotency-Key` wiederholen. Transiente Fehler (`5xx`,
  `429`, `router.offline`) sind als wiederholbar gekennzeichnet (`retryable: true` im Problem-Objekt).
- **Reconciliation:** Vorschlag zweistufig:
  1. **Plattformintern** (laufend): Soll (Service-Absicht) gegen Revisionen und Drift-Berichte der Router; Abweichungen
     → `service.drift_detected`, keine automatische Korrektur ohne Betreiberentscheidung.
  2. **Panel ↔ Plattform** (periodisch, Vorschlag täglich und auf Anforderung): Das Panel ruft
     `GET .../services?updated_since=…` bzw. die vollständige Liste ab und vergleicht mit dem eigenen Bestand.
     Waisen auf Plattformseite (Service ohne Gegenstück) werden als `orphaned` markiert und **nie automatisch gelöscht**;
     der Betreiber entscheidet. Die Plattform ruft das Panel nicht aktiv ab (keine Abhängigkeit von der Panel-API, OQ-018).
- Manuelle Änderungen an integrationsbesessenen Objekten über UI/CLI erfordern Override-Recht und werden beim nächsten
  Abgleich als Abweichung gemeldet.

## 7. Sicherheitsgrenzen

1. **Keine Managementnetze:** Produktparameter dürfen keine Adressen, VLANs, Interfaces oder Routen berühren, die als
   Management- oder Infrastrukturressource markiert sind (Interface-Ownership `external`, Management-Präfixe, Loopbacks,
   Transfer zu Upstreams). Validierung in der Configuration Engine, nicht nur in der Integration.
2. **Quotas pro Tenant und Kunde:** maximale Services, Präfixe, BGP-Sessions, Tunnel, Firewall-Regeln, Summenbandbreite;
   Überschreitung → `422 integration.quota_exceeded`.
3. **Freigaben für kritische Produkte** (Abschnitt 4) und für jede Produktdefinition selbst: Anlage/Änderung von
   Produktdefinitionen nur durch `network_admin`, nie durch `api_service`.
4. **Keine globale Wirkung:** Integrationsaktionen dürfen keine globalen Policies (Default-Firewall-Policy, globale
   BGP-Export-Policies, HA-Gruppen, Benutzer) ändern.
5. **Rate Limits** eigener Bucket für den Service-Account; Schutz vor Massenänderungen (Vorschlag: max. Anzahl gleichzeitig
   laufender Provisionierungen pro Router).
6. **Token-Hygiene:** Ablaufdatum Pflicht (Vorschlag ≤ 365 Tage), Rotation ohne Downtime (zwei gültige Tokens), optional
   IP-Allowlist auf die Panel-Adressen (REQ-SEC-010).
7. **Audit:** Jede Aktion mit `service_ref`, `customer_ref` und Principal; Panel-Aktionen sind im Audit klar von
   Benutzeraktionen unterscheidbar.

## 8. Annahmen über das Panel (unbestätigt)

| ID | Annahme | Folge, falls falsch |
|---|---|---|
| A-TF-1 | Das Panel kann HTTP-Requests mit Bearer-Token und eigenen Headern (`Idempotency-Key`, `If-Match`) senden. | Adapter-Schicht nötig (Panel-Modul oder kleiner Adapterdienst außerhalb der Plattform). |
| A-TF-2 | Das Panel hat stabile, eindeutige IDs für Kunde, Produkt und Service. | Zuordnung über andere Schlüssel, Unique-Index anpassen. |
| A-TF-3 | Das Panel verarbeitet asynchrone Ergebnisse (Polling oder Webhooks). | Synchrone Fassade mit Timeout wäre nötig – nicht empfohlen. |
| A-TF-4 | Suspend/Unsuspend/Terminate werden vom Panel als eigene Ereignisse ausgelöst. | Abbildung auf `modify`. |

## 9. Offene Punkte

- Schnittstelle, Authentifizierung, Ereignismodell und Produktkatalog des Panels: [OQ-018](../memory/OPEN_QUESTIONS.md#oq-018).
- Mandantenmodell (Hostinganbieter als Tenant, Endkunden als `customer`): [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014).
- IPAM-Autorität für Kunden-Pools (intern oder NetBox): [OQ-009](../memory/OPEN_QUESTIONS.md#oq-009), siehe [NETBOX_INTEGRATION.md](NETBOX_INTEGRATION.md).
- Vier-Augen-pflichtige Änderungsklassen: [OQ-023](../memory/OPEN_QUESTIONS.md#oq-023).
