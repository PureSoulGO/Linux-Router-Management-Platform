# Teststrategie

> **Status:** Entwurf (Phase 0). Erfüllt [REQ-TST-001](../REQUIREMENTS.md) als Planungsdokument; es existieren noch
> **keine** Tests und **keine** Testergebnisse. Werkzeuge sind Vorschläge (Recherchestand 2026-12, nicht verifiziert).
> Maßgebliche Quellen: [REQUIREMENTS.md](../REQUIREMENTS.md), [ROADMAP.md](../../ROADMAP.md),
> [CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md), [THREAT_MODEL.md](../security/THREAT_MODEL.md),
> [LAB_ENVIRONMENT.md](LAB_ENVIRONMENT.md).

## 1. Grundsätze

| # | Grundsatz |
|---|---|
| TP-1 | **Tests sind Teil jeder Aufgabe**, nicht einer späteren Phase ([DEFINITION_OF_DONE.md](DEFINITION_OF_DONE.md)). |
| TP-2 | **Keine erfundenen Ergebnisse** ([REQ-TST-005](../REQUIREMENTS.md), C-006). Ein Test gilt erst als bestanden, wenn er tatsächlich gelaufen ist und das Ergebnis protokolliert wurde (CI-Lauf-ID, Labor-Protokoll mit Datum, Commit und Umgebung). |
| TP-3 | **Nur Dokumentationsressourcen** ([REQ-TST-004](../REQUIREMENTS.md), C-005): RFC-5737-Präfixe, `2001:db8::/32`, Dokumentations- und private ASNs; im Labor zusätzlich RFC 1918, `100.64.0.0/10` und `fd00::/8`. |
| TP-4 | **Keine Produktivsysteme.** Tests laufen nur in CI, auf Wegwerf-VMs oder im isolierten Proxmox-Labor ([REQ-DOC-008](../REQUIREMENTS.md)). |
| TP-5 | **Flakige Tests werden nicht deaktiviert** oder stillschweigend wiederholt, bis sie grün sind. Ein flakiger Test wird als bekanntes Problem `KI-<NNN>` in [CURRENT_STATE.md](../memory/CURRENT_STATE.md) erfasst, einem Verantwortlichen zugewiesen und mit Ursachenanalyse behoben. Eine Quarantäne (Test läuft weiter, blockiert aber nicht) ist nur mit KI-Eintrag und Frist zulässig. |
| TP-6 | **Determinismus.** Zeit, Zufall und Netzwerk sind in Unit-Tests injiziert ([CODING_STANDARDS.md](CODING_STANDARDS.md), §2.4). Integrationstests nutzen feste Seeds und isolierte Namespaces. |
| TP-7 | **Traceability.** Tests referenzieren die REQ-IDs, die sie belegen (§6). |
| TP-8 | **Negativtests zuerst bei Sicherheit.** Für jede Autorisierungs-, Validierungs- und Helper-Regel existiert mindestens ein Test, der die Ablehnung prüft. |

## 2. Testpyramide

```
                 ▲ wenige, langsam, teuer
        ┌────────────────────┐
        │  Proxmox-Labor     │  Szenarien: BGP-Transit, HA-Failover, Reboot,
        │  (E3)              │  Lockout, Update N-1→N, Installer je Distribution
        ├────────────────────┤
        │  E2E (API + UI)    │  Playwright gegen Controller + Agent in VMs/Namespaces
        ├────────────────────┤
        │  Topologien / netns│  Mehrere Router in Netzwerk-Namespaces, FRR,
        │  (E2)              │  nftables, Paketinjektion, Crash Recovery
        ├────────────────────┤
        │  Integration / API │  DB (PostgreSQL, SQLite), gRPC, REST, Helper-IPC
        ├────────────────────┤
        │  Unit + Fuzz       │  Modell, Validierung, Diff, Renderer, Planer,
        │  (E1)              │  AuthZ, Parser – schnell, ohne Root
        └────────────────────┘
                 ▼ viele, schnell, billig
```

Renderer und Planer werden bevorzugt als **Golden-File-Tests** (Modell → erwartetes nftables-JSON, `frr.conf`-Fragment, Netlink-Operationsliste) geprüft, damit die Mehrheit der Netzwerklogik ohne Root testbar ist. Golden Files werden nur bewusst und im Review sichtbar aktualisiert.

## 3. Testumgebungs-Stufen

| Stufe | Beschreibung | Privilegien | Typischer Einsatz | Auslöser |
|---|---|---|---|---|
| **E1 – CI ohne Root** | Standard-CI-Runner (Container oder VM), AMD64 und ARM64 | keine | Unit, Fuzz (kurz), Integration mit Containern (PostgreSQL), API, Lint, SAST | jeder Push/PR |
| **E2 – CI mit privilegierten VMs** | Wegwerf-VM pro Lauf (z. B. selbstgehosteter Runner mit KVM; Vorschlag, [OQ-013](../memory/OPEN_QUESTIONS.md#oq-013)), Debian 13 / Debian 12 / Ubuntu 24.04 | root in der VM, eigene Netzwerk-Namespaces | netns-Tests, Topologien, FRR, Firewall, Crash Recovery, Installer, Update, E2E | jeder PR auf betroffene Pfade; vollständig nightly |
| **E3 – Proxmox-Labor** | Isoliertes Labor nach [LAB_ENVIRONMENT.md](LAB_ENVIRONMENT.md) | Lab-Pool, Snapshots | Reboot Persistence, HA-Failover mit echten VMs, Szenarien, Performance, Release-Abnahme | vor Meilenstein-Abschluss, vor Releases, manuell |

E2-Runner sind keine Produktivsysteme, haben keine Zugangsdaten zu Produktivnetzen und werden nach jedem Lauf verworfen.

## 4. Testarten

### 4.1 Übersicht

Legende Umgebung: E1/E2/E3 wie §3. Phase = erste Phase, in der die Testart **verpflichtend** ist (Roadmap-Meilensteine in Klammern).

| # | Testart | Ziel | Werkzeuge (Vorschlag) | Umgebung | Häufigkeit | Pflicht ab | Abdeckungsziel |
|---|---|---|---|---|---|---|---|
| 1 | Unit | Korrektheit einzelner Funktionen und Pakete | Go `testing`, Vitest | E1 | jeder PR | 1 (M-1.1) | Zeilenabdeckung ≥ 80 % für `config/`, `authz/`, `helper/`, `pki/`, `secrets/`, `audit/`; ≥ 70 % gesamt (Richtwert, kein Selbstzweck) |
| 2 | Integration | Zusammenspiel mit PostgreSQL, SQLite, gRPC, Helper-IPC | Go `testing`, testcontainers-go o. ä. | E1 (DB), E2 (Helper-IPC mit echten UIDs) | jeder PR | 1 (M-1.2) | jede Store-Methode auf beiden Backends; jede Helper-Operation über echtes Socket |
| 3 | API | Vertragstreue der REST-API, Fehlerformat, Pagination, Idempotency | Go `httptest`, Schema-Validierung gegen OpenAPI, Schemathesis (Vorschlag) | E1 | jeder PR | 1 (M-1.5) | 100 % der Operationen mit Positiv-, Validierungs- und AuthZ-Negativtest |
| 4 | End-to-End | Benutzerabläufe über UI und API gegen echten Controller und Agent | Playwright, `rpctl` | E2, E3 | nightly, vor Release | 2 (M-2.2) | kritische Abläufe: Login+2FA, Candidate→Diff→Commit→Confirm, Rollback, Enrollment |
| 5 | Netzwerk-Namespace | Anwendung realer Kernel-Zustände ohne VM-Overhead | Go mit `netns`-Build-Tag, `vishvananda/netns`, `ip netns` nur in Testgerüst | E2 | jeder PR mit Netzwerkpfad-Änderung | 2 (M-2.3) / jede Netzwerkfunktion ab 3 | jede Feature-Operation: anwenden, verifizieren, Drift erzeugen, abbauen |
| 6 | Virtuelle Router-Topologien | Mehrere Router mit Protokollen und Verkehr | Namespace- oder VM-basierte Topologie-Beschreibungen unter `test/topologies/` (eigener Runner; Containerlab als Alternative evaluieren) | E2, E3 | nightly | 3 (M-3.5) | je Meilenstein ab Phase 3 mindestens eine Referenztopologie |
| 7 | FRRouting-Integration | Generierte FRR-Konfiguration, inkrementeller Reload, Import | FRR-Pakete der Zielversionen ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)), `vtysh -c 'show … json'` zur Verifikation | E2 | jeder PR auf `features/{bgp,ospf,bfd,rpki}`, nightly Versionsmatrix | 4 (M-4.1) | jede unterstützte FRR-Version × Distribution; Reload ohne Session-Reset bei additiven Änderungen |
| 8 | Firewall | Regeln wirken wie modelliert, Koexistenz mit Fremdtabellen | Paketinjektion zwischen Namespaces (Go-Rohsockets, Scapy als Vorschlag), Verifikation über Empfang/Nicht-Empfang, Zähler, `nft -j list` | E2 | jeder PR auf `features/{firewall,nat}` | 3 (M-3.3) | jede Regelart IPv4 und IPv6; Fremdtabelle bleibt unverändert; kein `flush ruleset`; Management-Lockout-Warnung ([REQ-FW-010](../REQUIREMENTS.md)) |
| 9 | BGP Route Leak Prevention | Ohne Export-Policy kein eBGP-Export; Policies filtern korrekt | Topologie mit `lab-upstream`/`lab-customer`-Rollen in Namespaces, Prüfung der empfangenen Präfixe beim Peer | E2, E3 | nightly, vor Release | 4 (M-4.1) | RFC-8212-Verhalten ([REQ-RT-014](../REQUIREMENTS.md)), Max-Prefix, Kunden→Upstream-Leak, Upstream→Upstream-Leak, Bogon/Default-Filter |
| 10 | HA-Failover | VRRP-Übernahme, conntrack-Sync, Split-Brain-Gegenmaßnahmen | keepalived, conntrackd in zwei Routern; Dauerverbindungen messen Unterbrechung | E2 (funktional), E3 (realistisch) | nightly, vor Release | 5 (M-5.1, M-5.2) | Ausfall Master, Link-Tracking, Sync-Link-Ausfall, geplanter Failover, Wartungsmodus; gemessene Unterbrechung protokolliert, nicht behauptet |
| 11 | Commit und Rollback | Zustandsmaschine und Pipeline korrekt | Unit (Zustandsmaschine), netns (realer Apply) | E1, E2 | jeder PR auf `config/`, `agent/` | 2 (M-2.2, M-2.3) | alle Zustandsübergänge (C-010), Optimistic-Locking-Konflikt, Timeout-Rollback, Confirm knapp vor Deadline |
| 12 | Crash Recovery | Wiederaufnahme nach Abbruch an jedem Schritt | Fault Injection (Test-Hooks im Agent, `SIGKILL` von außen) | E2 | nightly; Teilmenge pro PR | 2 (M-2.3) | Kill an **jedem** Pipeline-Schritt (validate, plan, journal, jede execute-Operation, verify, pending-confirm) und während Kompensation; Kill von Agent und Helper getrennt; Journal-Korruption |
| 13 | Reboot Persistence | Autonomer Start mit letzter confirmed-Revision ohne Controller | VM-Neustart (hart und geordnet), Prüfung des Ist-Zustands | E2 (VM), E3 | nightly (E2), vor Release (E3) | 2 (M-2.3) | Reboot mit/ohne Controller, Reboot während `pending-confirm`, FRR startet mit persistierter `frr.conf` |
| 14 | Installer | Installation auf frischen Systemen, Idempotenz, Schutz bestehender Konfiguration | Frische VM je Distribution aus Cloud-Image, `rp-installer`, Health Check | E2, E3 | nightly, vor Release | 1 (M-1.5) | je Rolle × Distribution × Architektur; **zweimaliger Lauf** ohne Änderung; Abbruch und Wiederaufnahme; Uninstall; vorhandene SSH-Verbindung bleibt bestehen ([REQ-INS-011](../REQUIREMENTS.md), [REQ-INS-012](../REQUIREMENTS.md)) |
| 15 | Update | Update von N-1 auf N ohne Routing-Unterbrechung | Installation N-1 aus Repo, Update auf Kandidat N, Dauerverkehr | E2, E3 | vor jedem Release | 1 (ab zweitem Release), vollständig 6 (M-6.4) | Controller-Update ohne Router-Neustart ([REQ-UPD-008](../REQUIREMENTS.md)), Mischbetrieb Controller N / Agent N-1 ([OQ-021](../memory/OPEN_QUESTIONS.md#oq-021)), DB-Migration, Software-Rollback |
| 16 | Backup und Restore | Backups sind vollständig und wiederherstellbar | Backup erstellen → frisches System → Restore → Vergleich | E2, E3 | nightly ab Phase 6, vor Release | 2 (lokal), 6 (M-6.3) | Agent-Backup, Controller-DB-Backup, verschlüsselt, Restore auf Ersatzrouter mit Interface-Mapping ([REQ-BKP-005](../REQUIREMENTS.md), [REQ-BKP-006](../REQUIREMENTS.md)) |
| 17 | Security | Schwachstellen und Autorisierungsfehler finden | SAST: `gosec`, `staticcheck`, CodeQL (Vorschlag); Abhängigkeiten: `govulncheck`, `osv-scanner`; Secrets: gitleaks (Vorschlag); DAST: OWASP ZAP gegen Testinstanz; Container: Trivy oder Grype | E1 (SAST), E2 (DAST) | SAST jeder PR; DAST nightly | 1 | AuthZ-Matrix 100 % (§4.3); Tenant-Isolation 100 % der mandantenfähigen Endpunkte; keine offenen High/Critical-Findings bei Release |
| 18 | Fuzzing | Robustheit von Parsern und Validatoren | Go native fuzzing (`go test -fuzz`), Korpora unter `test/fuzz/` | E1 (kurz pro PR), E2 (lang nightly) | PR: 30–60 s je Ziel (Vorschlag); nightly: länger | 1 (Helper), 2 (Konfig) | alle Ziele aus §4.4; jeder Fund wird Regressionstest im Korpus |
| 19 | Performance-Benchmarks | Reproduzierbare Leistungsdaten statt Behauptungen ([REQ-MON-012](../REQUIREMENTS.md)) | Go `testing.B` + `benchstat` (Code); iperf3, TRex oder pktgen (Data Plane, Vorschlag); k6 (API, Vorschlag) | E3 (dedizierte Hardware dokumentiert) | vor Release, bei Änderungen an Hot Paths | 3 (Basis), 8 (M-8.2) | Apply-Dauer vs. Konfigurationsgröße, Controller-Last nach [OQ-015](../memory/OPEN_QUESTIONS.md#oq-015), Durchsatz/PPS nur mit vollständiger Hardware- und Kernel-Dokumentation |

### 4.2 Firewall- und Paketinjektionstests

Aufbau je Testfall: Namespace `src` → Router-Namespace (Plattform-Regeln angewendet) → Namespace `dst`, verbunden über veth-Paare, Adressen aus `192.0.2.0/24`, `198.51.100.0/24`, `2001:db8::/32`.

1. Modell anwenden (über die echte Apply-Pipeline und den Helper).
2. Testpakete erzeugen (TCP-SYN, UDP, ICMP/ICMPv6, Fragmente, ungültige Zustände).
3. Verifikation: Empfang oder Nicht-Empfang in `dst`, Regelzähler, Log-Ereignisse (rate-limitiert), conntrack-Einträge.
4. Negativkontrolle: Eine vorher angelegte **Fremdtabelle** (`inet foreign_test`) ist nach dem Test byte-identisch.

### 4.3 AuthZ-Matrix- und Tenant-Isolation-Tests

- Die Matrix **Rolle × Scope × Operation** (C-012, [AUTHORIZATION.md](../security/AUTHORIZATION.md)) wird als maschinenlesbare Tabelle gepflegt; ein generierter Test prüft jede Zelle (erlaubt → 2xx, verboten → 403 bzw. 404 ohne Existenzoffenlegung).
- Für jeden mandantenfähigen Endpunkt existiert ein Test mit zwei Tenants (bzw. zwei `customer`-Objekten, [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014)), der Lesen, Schreiben, Auflisten, Filtern, Suchen, Export und WebSocket-Abonnements über Tenant-Grenzen ablehnt ([REQ-IAM-003](../REQUIREMENTS.md)).
- Zusätzlich direkt am Store: Abfragen ohne Tenant-Kontext schlagen fehl; Row-Level Security wird mit einem DB-Benutzer ohne Bypass geprüft (Vorschlag).

### 4.4 Fuzz-Ziele

| Ziel | Beispiele |
|---|---|
| Parser | Konfigurationsimport (JSON/YAML), FRR-Konfigurationsimport, `os-release`, Ausgaben von `nft -j` und `vtysh … json`, Backup-Container, Webhook-Payloads |
| Validatoren | Interface-Namen, Präfixe, Route-Map-Ausdrücke, Port-/Adressgruppen, Changeset-Pfade |
| Helper-Eingaben | Jede Protobuf-Operation am Helper-Socket (strukturbasiert); Ziel: kein Absturz, keine Ausführung außerhalb der Allowlist, keine Änderung fremder Objekte |
| Kanonisierung | Kanonisches JSON: identische Modelle → identischer SHA-256; Round-Trip ohne Verlust |
| Protokoll | Agent-Stream-Nachrichten am Controller (fehlerhafte, übergroße, außerhalb der Reihenfolge) |

### 4.5 Crash-Recovery-Verfahren

Der Agent erhält in Test-Builds (Build-Tag, nie in Release-Builds) benannte Fault-Injection-Punkte. Der Testtreiber iteriert über alle Punkte × {Agent-`SIGKILL`, Helper-`SIGKILL`, beide, Stromausfall-Simulation per VM-Reset (E2)} und prüft nach dem Neustart:

1. Journal ist konsistent und wird aufgelöst (vervollständigt oder kompensiert).
2. Der Ist-Zustand entspricht **genau einer** Revision (alt oder neu), nie einer Mischung ohne gemeldeten Fehlerzustand ([REQ-CFG-018](../REQUIREMENTS.md)).
3. Eine abgelaufene `pending-confirm`-Deadline führt zum Rollback, auch wenn sie während der Downtime ablief ([OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)).
4. Der Controller erhält nach Wiederverbindung den korrekten Status; nichts wird als erfolgreich gemeldet, was nicht bestätigt ist ([REQ-MR-007](../REQUIREMENTS.md)).

## 5. Testdaten und Protokollierung

- Testdaten liegen unter `test/` und enthalten ausschließlich Dokumentationsressourcen; ein CI-Check sucht nach Adressen außerhalb der erlaubten Bereiche in Fixtures (Vorschlag).
- Keine echten Zugangsdaten. Testschlüssel und -zertifikate werden zur Laufzeit erzeugt.
- Jeder Testlauf in E2/E3 erzeugt ein Protokoll: Commit-SHA, Build-Version, Umgebung (Distribution, Kernel, FRR-, keepalived-Version, Hardware bei Benchmarks), Datum, Ergebnis je Test, Artefakte (Logs, `nft`/`vtysh`-Ausgaben). Labor-Protokolle werden im Projektstatus referenziert, nicht nachträglich verändert.
- Benchmark-Ergebnisse werden nur mit vollständiger Umgebungsbeschreibung und Rohdaten veröffentlicht.

## 6. Traceability

- Jeder Test, der eine Anforderung belegt, nennt deren ID: Go per Kommentar oder Subtest-Name (`// REQ-CFG-011`), Playwright per Tag (`@REQ-UI-006`), Labor-Szenarien in ihrem Protokollkopf.
- Ein Werkzeug (Vorschlag, Phase 1) erzeugt daraus eine Matrix REQ → Tests → letzter Lauf. Eine `M`-Anforderung der aktuellen Phase ohne zugeordneten, bestandenen Test blockiert die Phasenfreigabe ([DEFINITION_OF_DONE.md](DEFINITION_OF_DONE.md), §4).
- Die Zuordnung Anforderung → Arbeitspaket steht in [ROADMAP.md](../../ROADMAP.md); diese Strategie ergänzt Anforderung → Test.

## 7. Abdeckung und Qualitätsschwellen

| Metrik | Schwelle (Vorschlag) | Wirkung |
|---|---|---|
| Zeilenabdeckung kritischer Pakete (§4.1 Nr. 1) | ≥ 80 % | PR-Check warnt bei Rückgang > 1 Prozentpunkt; Unterschreitung erfordert Begründung |
| AuthZ-Matrix | 100 % der Zellen | blockierend |
| Helper-Operationen mit Negativtest | 100 % | blockierend |
| Offene High/Critical aus SAST/Abhängigkeitsscan | 0 | blockierend für Release, Ausnahme nur dokumentiert als SF-Eintrag mit Begründung und Frist |
| Flakige Tests | jeder als KI erfasst | Phasenfreigabe nur mit dokumentiertem Umgang |

Abdeckung ist ein Indikator, kein Ziel: Tests ohne aussagekräftige Assertions zur Erhöhung der Quote sind unzulässig.

## 8. Phasenzuordnung (Kurzüberblick)

| Phase | Neu verpflichtende Testarten |
|---|---|
| 1 | Unit, Integration, API, Security (SAST, Abhängigkeiten, AuthZ, Tenant-Isolation), Fuzzing (Helper), Installer |
| 2 | Commit/Rollback, Crash Recovery, Reboot Persistence, netns, E2E (Kernabläufe), Backup lokal, Fuzzing (Konfiguration) |
| 3 | Firewall, Topologien, Labortests (M-3.5), Performance-Basis |
| 4 | FRR-Integration, BGP Route Leak Prevention |
| 5 | HA-Failover, conntrack-Sync, Split-Brain |
| 6 | Update N-1 → N vollständig, zentrale Backup-Restore-Tests, DAST erweitert |
| 7 | Integrationstests TransFibre/NetBox gegen Test-Doubles bzw. Testinstanzen ([OQ-018](../memory/OPEN_QUESTIONS.md#oq-018)) |
| 8 | Penetrationstest, Last-, Ausfall- und Recovery-Tests, DR-Übungen ([PRODUCTION_READINESS.md](../operations/PRODUCTION_READINESS.md)) |
