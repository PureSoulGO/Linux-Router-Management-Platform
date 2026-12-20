# Monitoring, Alarmierung und Logs

> **Status:** Entwurf (Phase 0). Basiert auf [ADR-0019](../adr/ADR-0019-monitoring-and-metrics-storage.md) (`Proposed`).
> Anforderungen: REQ-MON-001 … REQ-MON-012, REQ-QOS-005, REQ-TUN-005, REQ-FW-007, REQ-IAM-003.
>
> Metriknamen, Intervalle und Aufbewahrung sind Vorschläge. Keine Metrik ist implementiert. Leistungs- oder
> Kardinalitätsgrenzen sind Annahmen, bis sie in M-6.2 bzw. M-8.2 gemessen wurden.

## 1. Architektur

```
 rp-agent (Collectors) ──remote_write/mTLS──▶ rp-controller (Ingest: Identität prüfen, router_id setzen)
        │                                            │
        │ gRPC-Stream (Live, on demand)              ▼
        └────────────────────────────▶ rp-controller ──▶ vmagent ──▶ VictoriaMetrics
                                             │                            ▲
                                  WebSocket /api/v1/ws              Abfrage-Proxy im Controller
                                             ▼                      (Mandantenfilter, RBAC)
                                          Web-UI
```

- Der Agent sammelt Metriken selbst (eigene Collectors über Netlink, `/proc`, `/sys`, vtysh-JSON, keepalived-Status) und überträgt sie per Prometheus Remote-Write. Es gibt **keinen** eingehenden Scrape-Port auf dem Router (C-008).
- Konfigurations-Stream und Metrikpfad sind entkoppelt: Ein Metrik-Rückstau verzögert keine Deployments.
- Bei Controller-Ausfall puffert der Agent Metriken begrenzt (Ringpuffer, Vorschlag 30 min oder 64 MiB; ältere Daten werden verworfen und gezählt).
- Benutzer und Integrationen fragen VictoriaMetrics **nie direkt** ab, sondern über den Controller, der Mandanten- und Rechtefilter erzwingt.
- Optional für Standalone: lokale Speicherung entfällt; das Web-UI zeigt Live-Daten und kurze Historie aus einem In-Memory-Puffer des Agents (Vorschlag).

## 2. Namens- und Label-Regeln

| Regel | Festlegung |
|---|---|
| Präfix | `rp_` für alle Plattformmetriken |
| Einheiten | Basiseinheiten im Namen: `_bytes`, `_seconds`, `_celsius`, `_ratio`; Zähler enden auf `_total` (Prometheus-Konventionen: https://prometheus.io/docs/practices/naming/) |
| Typen | `counter`, `gauge`, `histogram` (Histogramme nur für Plattform-Latenzen) |
| `router_id` | wird **vom Ingest** aus der Zertifikatsidentität gesetzt; vom Agent gelieferte Werte werden überschrieben (Schutz vor Spoofing, TB2) |
| Weitere Kontext-Labels | `site_id`, `tenant_id` werden nicht an jede Serie gehängt, sondern über `rp_router_info{router_id,site_id,tenant_id,os,version}` per Join ermittelt |
| `customer_id` | nur an kundenzurechenbaren Serien (Abschnitt 6) |
| Verbotene Label-Werte | unbeschränkte Werte: IP-Adressen aus Verkehr, Präfixe, Ports, Conntrack-Tupel, Benutzer-IDs, Request-IDs, Zeitstempel, freie Texte |
| Erlaubte Bezeichner | Namen bzw. IDs aus der Konfiguration (Interface, Peer, Tunnel, Regel-ID), weil ihre Anzahl durch die Konfiguration begrenzt ist |

### Kardinalitätsregeln

1. Jede neue Metrik dokumentiert ihre erwartete Serienzahl pro Router (Formel) in diesem Katalog.
2. Serienbudget pro Router (Vorschlag): 5 000 aktive Serien Standard, konfigurierbar. Überschreitung → Agent verwirft die Serien mit niedrigster Priorität, zählt sie in `rp_agent_series_dropped_total{metric}` und meldet ein Ereignis.
3. Pro-Präfix- oder Pro-Verbindungs-Metriken sind verboten. Solche Daten sind dynamische Daten und werden bei Bedarf paginiert abgefragt ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md)).
4. VictoriaMetrics-Grenzen (`-search.maxUniqueTimeseries` u. Ä.) werden gesetzt; Werte in M-6.2 bestimmt.

## 3. Metrikkatalog

Spalte „Serien“: Schätzung pro Router. Spalte „Int.“: Erfassungsintervall (Vorschlag).

### 3.1 System (REQ-MON-001)

| Metrik | Typ | Labels | Int. | Serien |
|---|---|---|---|---|
| `rp_node_cpu_seconds_total` | counter | `cpu`, `mode` | 15 s | CPUs × 8 |
| `rp_node_load1`, `rp_node_load5`, `rp_node_load15` | gauge | – | 15 s | 3 |
| `rp_node_memory_total_bytes`, `rp_node_memory_available_bytes` | gauge | – | 15 s | 2 |
| `rp_node_filesystem_avail_bytes`, `rp_node_filesystem_size_bytes` | gauge | `mountpoint` (nur relevante) | 60 s | ≤ 10 |
| `rp_node_temperature_celsius` | gauge | `chip`, `sensor` | 60 s | Sensoren |
| `rp_node_boot_time_seconds` | gauge | – | 60 s | 1 (Uptime = `time() - rp_node_boot_time_seconds`) |
| `rp_service_active` | gauge (0/1) | `unit` (Allowlist: rp-*, frr, keepalived, conntrackd, sshd, chrony/timesyncd) | 15 s | ≤ 15 |
| `rp_service_restarts_total` | counter | `unit` | 60 s | ≤ 15 |
| `rp_frr_daemon_up` | gauge | `daemon` (zebra, bgpd, ospfd, ospf6d, bfdd, staticd) | 15 s | ≤ 8 |
| `rp_node_time_sync_ok` | gauge | – | 60 s | 1 |

### 3.2 Interfaces (REQ-MON-002, REQ-QOS-005)

| Metrik | Typ | Labels | Int. | Serien |
|---|---|---|---|---|
| `rp_interface_bytes_total` | counter | `interface`, `direction` (`rx`/`tx`) | 15 s | IF × 2 |
| `rp_interface_packets_total` | counter | `interface`, `direction` | 15 s | IF × 2 |
| `rp_interface_errors_total` | counter | `interface`, `direction` | 15 s | IF × 2 |
| `rp_interface_drops_total` | counter | `interface`, `direction` | 15 s | IF × 2 |
| `rp_interface_oper_up` | gauge | `interface` | 15 s | IF |
| `rp_interface_speed_bits_per_second` | gauge | `interface` | 60 s | IF |
| `rp_interface_mtu_bytes` | gauge | `interface` | 60 s | IF |
| `rp_interface_info` | gauge (=1) | `interface`, `kind`, `ownership`, `vrf`, `alias` | 60 s | IF |
| `rp_interface_created_timestamp_seconds` | gauge | `interface` | 60 s | IF |
| `rp_qos_class_bytes_total`, `rp_qos_class_drops_total` | counter | `interface`, `class` | 15 s | konfigurierte Klassen |
| `rp_firewall_rule_packets_total`, `rp_firewall_rule_bytes_total` | counter | `rule_id` (Konfig-ID, nur Regeln mit Zähler) | 30 s | Regeln mit `counter` (REQ-FW-007) |

PPS wird nicht als eigene Metrik erfasst, sondern als `rate(rp_interface_packets_total[1m])` berechnet.

### 3.3 Routing (REQ-MON-003)

| Metrik | Typ | Labels | Int. | Serien |
|---|---|---|---|---|
| `rp_bgp_peer_state` | gauge | `vrf`, `peer` (Konfig-Name), `peer_as` | 30 s | Peers |
| `rp_bgp_peer_up` | gauge (0/1) | `vrf`, `peer` | 30 s | Peers |
| `rp_bgp_peer_established_transitions_total` | counter | `vrf`, `peer` | 30 s | Peers |
| `rp_bgp_peer_prefixes_received`, `…_accepted`, `…_advertised` | gauge | `vrf`, `peer`, `afi_safi` | 30 s | Peers × AF × 3 |
| `rp_bgp_peer_prefix_limit` | gauge | `vrf`, `peer`, `afi_safi` | 60 s | Peers × AF |
| `rp_ospf_neighbor_full` | gauge (0/1) | `version` (`v2`/`v3`), `vrf`, `area`, `interface`, `neighbor_id` | 30 s | Nachbarn |
| `rp_ospf_neighbors` | gauge | `version`, `vrf`, `state` | 30 s | klein |
| `rp_rpki_cache_up` | gauge | `cache` (Konfig-Name) | 30 s | Caches |
| `rp_rpki_vrps` | gauge | `afi` | 60 s | 2 |
| `rp_rpki_last_update_timestamp_seconds` | gauge | `cache` | 60 s | Caches |
| `rp_bgp_prefixes_rpki` | gauge | `vrf`, `afi_safi`, `validity` (`valid`/`invalid`/`notfound`) | 60 s | ≤ 12 je VRF |
| `rp_route_table_entries` | gauge | `vrf`, `afi`, `protocol` | 60 s | klein |

`rp_bgp_peer_state`: numerische Abbildung der FSM-Zustände (1 Idle, 2 Connect, 3 Active, 4 OpenSent, 5 OpenConfirm,
6 Established; RFC 4271). Quelle: `vtysh -c '… json'` über eine typisierte Leseoperation; die Abfrage großer RIBs
ist ausgeschlossen (nur Zusammenfassungen).

### 3.4 Tunnel (REQ-MON-004, REQ-TUN-005)

| Metrik | Typ | Labels | Int. | Serien |
|---|---|---|---|---|
| `rp_wireguard_peer_last_handshake_timestamp_seconds` | gauge | `interface`, `peer` (Konfig-Name, nicht Public Key) | 30 s | WG-Peers |
| `rp_wireguard_peer_bytes_total` | counter | `interface`, `peer`, `direction` | 30 s | WG-Peers × 2 |
| `rp_tunnel_up` | gauge (0/1) | `tunnel`, `kind` (`wireguard`/`gre`/`gretap`/`ipip`/`vxlan`) | 15 s | Tunnel |
| `rp_tunnel_probe_success` | gauge (0/1) | `tunnel` | 15 s | Tunnel mit Health Probe |
| `rp_tunnel_probe_rtt_seconds` | gauge | `tunnel` | 15 s | Tunnel mit Health Probe |

„Tunnel verfügbar“ = Interface `oper_up` **und** (falls konfiguriert) Probe erfolgreich; für WireGuard zusätzlich
Handshake jünger als 180 s (Vorschlag; WireGuard erneuert Handshakes etwa alle zwei Minuten bei Verkehr).

### 3.5 NAT, Conntrack, VRRP (REQ-MON-005)

| Metrik | Typ | Labels | Int. | Serien |
|---|---|---|---|---|
| `rp_conntrack_entries` | gauge | – | 15 s | 1 |
| `rp_conntrack_entries_limit` | gauge | – | 60 s | 1 |
| `rp_conntrack_insert_failed_total`, `rp_conntrack_drop_total`, `rp_conntrack_early_drop_total` | counter | – | 15 s | 3 |
| `rp_nat_entries` | gauge | `type` (`snat`/`dnat`) | 60 s | 2 |
| `rp_nat_pool_port_blocks_used`, `rp_nat_pool_port_blocks_total` | gauge | `pool` | 60 s | Pools × 2 |
| `rp_conntrack_sync_up` | gauge | – | 15 s | 1 |
| `rp_vrrp_state` | gauge | `instance`, `vrid`, `interface` | 5 s | VRRP-Instanzen |
| `rp_vrrp_transitions_total` | counter | `instance` | 15 s | Instanzen |

Conntrack-Auslastung = `rp_conntrack_entries / rp_conntrack_entries_limit`. Die Zählung der NAT-Einträge erfordert
einen Durchlauf der Conntrack-Tabelle und kann bei CGNAT (Millionen Einträge) teuer sein; Intervall und Verfahren
(z. B. Stichprobe, Zähler in nftables) werden in M-5.3 gemessen und festgelegt. `rp_vrrp_state`: 0 Init, 1 Backup,
2 Master, 3 Fault; Quelle (keepalived-Statusdatei, D-Bus oder SNMP) wird in M-5.1 evaluiert.

### 3.6 Plattform selbst

| Metrik | Typ | Labels | Quelle |
|---|---|---|---|
| `rp_router_info` | gauge (=1) | `site_id`, `tenant_id`, `os`, `os_version`, `kernel`, `version`, `role` | Controller |
| `rp_agent_controller_connected` | gauge | – | Agent |
| `rp_agent_outbox_entries`, `rp_agent_outbox_dropped_total` | gauge/counter | – | Agent |
| `rp_agent_metrics_buffer_dropped_total`, `rp_agent_series_dropped_total` | counter | `metric` | Agent |
| `rp_agent_confirmed_revision`, `rp_agent_running_revision` | gauge | – | Agent |
| `rp_agent_pending_confirm` | gauge (0/1) | – | Agent |
| `rp_agent_drift_detected` | gauge (0/1) | `feature` | Agent |
| `rp_agent_apply_duration_seconds` | histogram | `result` | Agent |
| `rp_agent_certificate_expiry_timestamp_seconds` | gauge | – | Agent |
| `rp_helper_operations_total` | counter | `operation`, `result` | Helper (über Agent) |
| `rp_controller_http_requests_total` | counter | `route` (Template), `method`, `code` | Controller |
| `rp_controller_http_request_duration_seconds` | histogram | `route`, `method` | Controller |
| `rp_controller_agents` | gauge | `status` (`online`/`offline`/`incompatible`) | Controller |
| `rp_controller_jobs` | gauge | `type`, `state` | Controller |
| `rp_controller_login_failures_total` | counter | `method` | Controller |
| `rp_controller_db_pool_connections` | gauge | `state` | Controller |
| `rp_backup_last_success_timestamp_seconds` | gauge | `type` | Controller |
| `rp_backup_restore_test_last_success_timestamp_seconds` | gauge | `test` | Controller |
| `rp_audit_chain_verification_failures_total` | counter | `scope` | Controller, Agent |

## 4. Counter-Resets (REQ-MON-009)

- Zähler werden **roh** exportiert (Kernelwerte, 64-Bit-Statistiken `IFLA_STATS64`; keine 32-Bit-Zähler, um Überläufe zu vermeiden).
- Auswertung ausschließlich mit `rate()`, `irate()`, `increase()`; diese Funktionen behandeln einen Rückgang als Reset (Prometheus-Semantik). Rohwerte werden in der UI nie als „Gesamttraffic“ ohne Zeitbezug interpretiert.
- **Interface-Neuerstellung:** Der Agent erkennt einen Wechsel des `ifindex` bei gleichem Namen (z. B. Tunnel oder VLAN neu erstellt), setzt `rp_interface_created_timestamp_seconds` neu und erzeugt ein Ereignis. Da neue Zähler bei 0 beginnen, ist ein Reset in der Praxis als Rückgang erkennbar. Der seltene Fall, dass der neue Zähler innerhalb eines Intervalls den alten Wert übersteigt, ist über den geänderten Zeitstempel nachweisbar.
- **Agent-Neustart:** kein Reset, solange Kernelzähler bestehen; Router-Reboot ist ein regulärer Reset.
- Kundenstatistiken (Abschnitt 6) aggregieren über `increase()` je Zeitfenster und speichern Ergebnisse als eigene Aggregate, damit Abrechnungs- oder Kundenreports nicht von Resets verfälscht werden.
- Testfälle in Phase 3 (netns): Interface löschen/neu anlegen, Reboot simulieren, Agent-Neustart.

## 5. Live-Messungen (REQ-MON-010, REQ-UI-007)

- On demand: Web-UI abonniert über `/api/v1/ws` (z. B. `interface.traffic` für einen Router). Der Controller fordert über den gRPC-Stream Live-Daten beim Agent an.
- Auflösung Vorschlag 1 s; Begrenzungen: maximal 15 min pro Abonnement (verlängerbar), maximal N gleichzeitige Live-Sitzungen pro Router (Vorschlag 5), Auswahl auf max. 20 Interfaces.
- Live-Daten werden nicht in VictoriaMetrics geschrieben.
- Autorisierung wie für historische Daten (Mandantenfilter).

## 6. Speicherung, Aufbewahrung, Downsampling ([OQ-024](../memory/OPEN_QUESTIONS.md#oq-024))

| Stufe | Auflösung | Aufbewahrung (Vorschlag) |
|---|---|---|
| Roh | 15 s (je Metrik bis 60 s) | 30 Tage |
| Aggregiert | 5 min (`avg`, `max`, für Zähler `increase`) | 13 Monate |
| Kunden-Aggregate | 5 min und 1 h | gemäß Vertrag (Owner, OQ-024) |

Umsetzungsoptionen (Recherchestand 2026-12, nicht verifiziert):

| Option | Beschreibung | Bewertung |
|---|---|---|
| A | Zwei VictoriaMetrics-Instanzen (kurz/lang), vmagent schreibt roh in die kurze und per Stream-Aggregation in die lange | nur Open-Source-Komponenten; mehr Betrieb |
| B | Downsampling-Funktion von VictoriaMetrics | Laut Recherche Teil der Enterprise-Edition → Lizenzprüfung ([LICENSING.md](../development/LICENSING.md)) |
| C | Eine Instanz, einheitliche Aufbewahrung | einfach, hoher Speicherbedarf |

Vorschlag: A für den Controller, C für Labor und kleine Installationen.

## 7. Kundenspezifische Statistiken (REQ-MON-008)

- Kundenzuordnung entsteht über Ressourcenbesitz ([ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md)): Ein Interface, VLAN, Tunnel, QoS-Klasse oder NAT-Pool gehört einem Service eines Kunden.
- Nur solche Serien erhalten `customer_id` (und ggf. `service_id`), und zwar beim Ingest durch den Controller anhand der Besitzdaten, nicht durch den Agent.
- **Mandantenfilter:** Abfragen von Benutzern mit Rolle `customer` oder Mandantenscope werden im Controller um Label-Matcher ergänzt (`{tenant_id="…", customer_id="…"}`); freie PromQL/MetricsQL-Abfragen sind für diese Rollen nicht erlaubt, nur vordefinierte Abfragen (REQ-IAM-003).
- Kardinalität: Anzahl Kunden-Serien = Anzahl kundeneigener Ressourcen × Metriken; geplant ist die Begrenzung über das Serienbudget und die Aggregate aus Abschnitt 6.
- Abrechnungsrelevante Werte (z. B. 95. Perzentil) sind nicht Teil dieser Planung und benötigen bei Bedarf eine eigene Anforderung.

## 8. Alarmierung (REQ-MON-007, [OQ-011](../memory/OPEN_QUESTIONS.md#oq-011))

Vorschlag Hybrid:

| Quelle | Beispiele | Auswertung |
|---|---|---|
| Zustandsereignisse | Router offline (3 verpasste Heartbeats = 45 s), Deployment `failed`/`rolled_back`, Drift, Zertifikat läuft ab, Audit-Kette ungültig, Split-Brain-Verdacht | Controller (Alert-Engine) |
| Metrikregeln | BGP-Session down, Prefix-Limit zu 90 %, Conntrack > 85 %, Interface-Fehlerrate, Temperatur, Backup zu alt | vmalert (MetricsQL), Ergebnis an Controller oder Alertmanager |

Kanäle: Discord-Webhooks, E-Mail (SMTP mit TLS), generische Webhooks (HMAC-signiert wie die API-Webhooks,
[API_DESIGN.md](../api/API_DESIGN.md)). Webhook-URLs und SMTP-Zugänge sind Secrets.

Regelbeispiele (vmalert-Format, Entwurf, nicht getestet):

```yaml
groups:
  - name: rp-routing
    rules:
      - alert: RpBgpPeerDown
        expr: rp_bgp_peer_up == 0
        for: 2m
        labels: { severity: critical }
        annotations:
          summary: "BGP-Peer {{ $labels.peer }} auf {{ $labels.router_id }} nicht established"
      - alert: RpBgpPrefixLimitNear
        expr: rp_bgp_peer_prefixes_received / rp_bgp_peer_prefix_limit > 0.9
        for: 5m
        labels: { severity: warning }
      - alert: RpConntrackHigh
        expr: rp_conntrack_entries / rp_conntrack_entries_limit > 0.85
        for: 5m
        labels: { severity: warning }
      - alert: RpInterfaceErrors
        expr: rate(rp_interface_errors_total[5m]) > 1
        for: 10m
        labels: { severity: warning }
      - alert: RpBackupStale
        expr: time() - rp_backup_last_success_timestamp_seconds{type="controller_db"} > 2 * 86400
        labels: { severity: critical }
```

Steuerung:

- **Deduplizierung:** Fingerprint aus Alarmname + Labels; ein offener Alarm erzeugt nur eine Benachrichtigung; Wiederholung nach konfigurierbarem Intervall (Vorschlag 4 h).
- **Gruppierung:** pro Router bzw. Standort, damit ein Standortausfall nicht hunderte Einzelmeldungen erzeugt. „Router offline“ unterdrückt abhängige Alarme desselben Routers (Inhibition).
- **Wartungsfenster:** Router bzw. HA-Gruppen im Wartungsmodus oder in einem geplanten Wartungsfenster werden automatisch stummgeschaltet (Silences mit Ablauf). Stummschaltungen werden auditiert.
- **Auflösung:** Ende eines Alarms wird gemeldet (`resolved`).
- Discord-Unterstützung in Alertmanager (`discord_configs`) laut Recherchestand 2026-12 vorhanden, nicht verifiziert.

## 9. Logs (REQ-MON-011)

- Alle Plattformprozesse schreiben strukturierte JSON-Logs an journald (Go `log/slog`, Vorschlag).
- Pflichtfelder: `ts` (RFC 3339, UTC), `level`, `msg`, `component` (`controller`/`agent`/`helper`/`installer`/`updater`), `version`.
- Kontextfelder, wo vorhanden: `router_id`, `request_id`, `job_id`, `deployment_id`, `revision`, `operation`, `user_id` (ID, nicht Name), `error_code` (Fehlercode nach C-011).
- **Korrelations-IDs:** `request_id` entsteht an der REST-API (und steht in jeder Fehlerantwort, REQ-UI-008), wird über gRPC-Metadaten an den Agent und über die Helper-Nachricht an den Helper weitergereicht. Damit lässt sich eine Änderung von der UI bis zur Netlink-Operation verfolgen.
- Keine Secrets, keine Session-Cookies, keine Tokens, keine vollständigen Konfigurationsinhalte mit Secrets in Logs (REQ-SEC-013); Maskierung per Typ (Secret-Felder) und Tests.
- Rate-Limit für wiederholte Logmeldungen; Firewall-Logs (REQ-FW-007) gehen über nftables `log` mit Limit an den Kernel-Log bzw. NFLOG und nicht über den Agent.
- Zentrale Log-Sammlung: optional über Syslog (RFC 5424 über TLS) oder systemd-journal-remote; Audit-Ereignisse gehen separat über die Outbox ([AUDIT_LOGGING.md](../security/AUDIT_LOGGING.md)).

## 10. Monitoring der Plattform selbst

| Bereich | Indikator |
|---|---|
| Agent-Verbindungen | `rp_controller_agents{status}`, Alarm „Router offline“ |
| Datenfluss | Lücken in `rp_node_boot_time_seconds` je Router (keine Daten > 5 min), `rp_agent_metrics_buffer_dropped_total` |
| Controller | HTTP-Fehlerraten, Latenzen, DB-Pool, Job-Rückstau |
| Speicher | VictoriaMetrics-Selbstmetriken (Plattenplatz, Ingest-Rate, verworfene Serien) |
| Sicherheit | Login-Fehler, Zertifikatsabläufe, Audit-Kettenprüfung |
| Backups | letzte erfolgreiche Sicherung und Restore-Tests |

Ein externer, unabhängiger Check (z. B. HTTP-Probe auf `/healthz` des Controllers von außerhalb) wird empfohlen,
da ein ausgefallener Controller sich nicht selbst alarmieren kann.

## 11. Leistungsangaben

Durchsatz-, PPS- oder Latenzangaben über die Plattform oder einzelne Router werden **nur** nach reproduzierbaren
Benchmarks mit dokumentierter Hardware, Kernel-Version, Konfiguration, Verkehrsprofil und Messwerkzeug veröffentlicht
(REQ-MON-012, C-006). Das gilt auch für den Overhead der Metrikerfassung selbst. Benchmark-Methodik:
[TEST_STRATEGY.md](../development/TEST_STRATEGY.md).
