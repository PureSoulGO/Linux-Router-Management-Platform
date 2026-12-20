# Multi-Router-Management

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md),
> [ADR-0011](../adr/ADR-0011-declarative-configuration-model.md), [ADR-0012](../adr/ADR-0012-commit-confirmed-and-rollback.md),
> [ADR-0022](../adr/ADR-0022-agent-based-configuration-persistence.md) (alle Proposed).
> Anforderungen: REQ-MR-001 … REQ-MR-010, REQ-CFG-021, REQ-UPD-006, REQ-UPD-007 ([REQUIREMENTS.md](../REQUIREMENTS.md)).
> Protokoll Agent ↔ Controller: [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md). Datenmodell: [DATA_MODEL.md](DATA_MODEL.md).

## 1. Grundsätze

1. Der Controller verwaltet **Absicht** und **Orchestrierung**; jeder Router wendet seine eigene Revision lokal an
   und ist dafür allein maßgeblich (P2, P6 in [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)).
2. Es gibt **keine globale Atomarität** über mehrere Router (REQ-CFG-021). Abschnitt 5 beschreibt, welche
   Garantien stattdessen gelten.
3. Ein Erfolg wird nur gemeldet, wenn der Agent ihn bestätigt hat (REQ-MR-007).

## 2. Registrierung und Identität

| Schritt | Inhalt |
|---|---|
| 1. Router anlegen | Im Controller (UI/API): Name, Site, Gruppen, erwartete Rolle. Der Controller erzeugt `router-uuid` und ein Bootstrap-Token (einmalig, Standard-TTL 24 h, nur gehasht gespeichert, an die `router-uuid` gebunden). |
| 2. Enrollment | `rp-installer`/`rpctl` auf dem Router: Token + Controller-URL + Fingerprint der Controller-CA (Pinning). Agent erzeugt Schlüssel (ECDSA P-256) lokal, sendet CSR. |
| 3. Zertifikat | Controller signiert mit Intermediate-CA, URI-SAN `urn:rp:router:<router-uuid>`, 30 Tage Laufzeit. |
| 4. Erstverbindung | Agent baut gRPC-Stream über mTLS (Port 9443) auf und meldet Facts, Capabilities, aktuelle Revision. |
| 5. Übernahme | Ist-Zustand wird als Ausgangsrevision importiert (Interfaces `external`, siehe [PLATFORM_ABSTRACTION.md](PLATFORM_ABSTRACTION.md)). |

Details: [AGENT_SECURITY.md](../security/AGENT_SECURITY.md).

## 3. Organisationsobjekte

| Objekt | Zweck | Regeln |
|---|---|---|
| **Site** (Standort) | Physischer/logischer Standort (Rechenzentrum) | Router gehört genau einer Site an; Site ist Berechtigungs-Scope |
| **Router-Gruppe** | Fachliche Gruppierung (z. B. „Edge", „Kunden-Aggregation") | Router kann mehreren Gruppen angehören; Ziel von Vorlagen, Policies und Deployments |
| **HA-Gruppe** | Router, die gemeinsam Dienste hochverfügbar bereitstellen | Router höchstens in einer HA-Gruppe; Details [HIGH_AVAILABILITY.md](HIGH_AVAILABILITY.md) |
| **Tenant / Customer** | Mandanten- und Besitzbezug | [ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md), [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014) |

## 4. Vorlagen und gemeinsame Policies

### 4.1 Vorlagen

Eine **Vorlage** ist ein parametrisierter Ausschnitt des Konfigurationsmodells (kein Textersatz in gerenderten
Artefakten). Sie ist versioniert und wird einem oder mehreren Zielen (Router, Gruppe, Site, HA-Gruppe) zugewiesen.

| Aspekt | Vorschlag |
|---|---|
| Parameter | Typisiert (z. B. `asn: uint32`, `loopback: ipv4_prefix`, `uplinks: list<interface_ref>`), mit Validierungsregeln und optionalen Defaults; Secrets nur als Referenz |
| Parameterquellen | Explizit am Ziel, aus Router-Attributen (Site, Name), aus IPAM (später, M-7.1) |
| Vererbung | Ebenen: global → Site → Gruppe → HA-Gruppe → Router. Spätere Ebene überschreibt frühere **pro Modellpfad**. |
| Überschreibung | Router-lokale Änderungen an vorlagengesteuerten Pfaden sind nur als explizite Überschreibung (`override`) erlaubt und werden im UI sichtbar markiert. Konflikte zwischen zwei Gruppen gleicher Ebene sind ein Validierungsfehler (`template.conflict`), keine implizite Reihenfolge. |
| Rendering | Der Controller rendert **pro Router** einen vollständigen Candidate (Vorlagen + lokale Teile). Ergebnis ist eine normale Revision mit Herkunftsangaben je Pfad (welche Vorlage, welche Version). |
| Capability-Prüfung | Jeder gerenderte Candidate wird gegen die Capabilities **des jeweiligen** Routers validiert (REQ-MR-004). Router, auf denen eine Vorlage nicht anwendbar ist, erscheinen im Ergebnis als `failed` mit Grund, nicht als stillschweigend übersprungen. |
| Vorlagenänderung | Erzeugt pro betroffenem Router einen Diff; Ausrollen ist ein Deployment (Abschnitt 5), nie eine automatische Sofortanwendung. |

### 4.2 Gemeinsame Policies

Policies sind wiederverwendbare, benannte Objekte (Prefix-Listen, Bogon-/RPKI-Vorlagen, Firewall-Gruppen,
QoS-Profile, Route-Map-Bausteine). Sie werden wie Vorlagen versioniert, per Referenz verwendet und beim Rendering
pro Router aufgelöst. Änderungen an einer Policy zeigen vorab alle betroffenen Router.

## 5. Orchestrierung von Deployments

### 5.1 Zustände

Zustände **pro Router** innerhalb eines Deployments:

| Zustand | Bedeutung | Endzustand |
|---|---|---|
| `queued` | Eingeplant, wartet auf Welle/Zeitfenster | nein |
| `offline_waiting` | Router nicht verbunden; Zustellung ausstehend | nein |
| `delivering` | Bundle wird übertragen (signiert, mit `base_revision`) | nein |
| `applying` | Agent führt Apply-Pipeline aus | nein |
| `pending_confirm` | Angewendet und verifiziert, Bestätigung ausstehend | nein |
| `confirmed` | Bestätigt; einziger Erfolgszustand | ja |
| `failed` | Validierung, Anwendung oder Verifikation fehlgeschlagen (Agent hat kompensiert) | ja |
| `rolled_back` | Commit Confirmed abgelaufen oder manueller Rollback | ja |
| `conflict` | `base_revision` passt nicht mehr zur Router-Revision | ja (erneute Freigabe nötig) |
| `cancelled` | Vor Zustellung abgebrochen (Benutzer, Stop-on-Failure, Wartungsfenster verpasst) | ja |

Der Deployment-Gesamtstatus ist eine Aggregation (Anzahl je Zustand), **nie** „erfolgreich", solange nicht alle
Router `confirmed` sind. Change-Request-Zustände (`draft` … `completed`) beschreibt
[AUTHORIZATION.md](../security/AUTHORIZATION.md).

### 5.2 Steuerung

| Mechanismus | Vorschlag |
|---|---|
| **Wellen** | Deployment besteht aus geordneten Wellen (explizite Routerlisten oder Regeln, z. B. „pro Site eine Welle"). Welle n+1 startet erst, wenn Welle n vollständig `confirmed` ist und die Wartezeit (Soak-Time) ohne Alarm vergangen ist. |
| **Canary** | Erste Welle mit einem Router (bzw. einem Backup-Knoten je HA-Gruppe); manuelle oder automatische Freigabe nach Health Checks. |
| **Stop-on-Failure** | Schwellwert (Standard: 1 Router `failed`/`rolled_back`/`conflict`) ⇒ alle noch nicht gestarteten Router `cancelled`; laufende werden nicht unterbrochen. |
| **Maximale Parallelität** | Pro Welle, Standard 1 für Router derselben HA-Gruppe (nie beide Knoten gleichzeitig), sonst konfigurierbar (Vorschlag Default 10). |
| **Bestätigung** | Pro Router: manuell oder automatisch durch den Controller, nachdem definierte Health Checks (BGP-Sessions established, Interfaces up, Erreichbarkeit) innerhalb des Confirm-Timeouts erfüllt sind. Fällt die Verbindung zum Controller vor dem Confirm weg, rollt der Router lokal zurück (sicherer Default). |
| **Wartungsfenster** | Objekt mit Zeitzone, Start/Ende, Zielen. Wellen starten nur innerhalb des Fensters; ein Router, der bis Fensterende nicht begonnen hat, wird `cancelled` (nicht verschoben). |
| **Geplante Änderungen** | Change Request im Zustand `scheduled`; Ausführung zum Zeitpunkt, nach erneuter Validierung gegen aktuelle Revisionen und Capabilities. |
| **Vier-Augen** | Optional pro Änderungsklasse ([OQ-023](../memory/OPEN_QUESTIONS.md#oq-023)). |

### 5.3 Garantien statt globaler Atomarität

| Garantie | Beschreibung |
|---|---|
| Atomarität pro Router (im Rahmen der Apply-Pipeline) | Jeder Router erreicht entweder die neue Revision (`confirmed`) oder die vorherige bestätigte (`failed`/`rolled_back`) – mit expliziten Fehlerzuständen, wenn eine Kompensation scheitert ([CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md)). |
| Ehrlicher Status | Jeder Router hat jederzeit einen eindeutigen, vom Agent bestätigten Zustand. |
| Begrenzter Schaden | Wellen, Canary, Stop-on-Failure und Parallelitätsgrenzen begrenzen die Anzahl gleichzeitig betroffener Router. |
| Konfliktfreiheit | Kein Router erhält eine Revision, die auf einer veralteten Basis beruht (`base_revision`). |
| Nachvollziehbarkeit | Jeder Zustandswechsel ist auditiert, mit Deployment-, Change-Request- und Revisions-ID. |
| Kein automatisches Zurückrollen anderer Router | Scheitert Router B, bleibt Router A `confirmed`. Ein gruppenweiter Rollback ist ein **neues** Deployment (Rollback-Revisionen), das der Benutzer bewusst startet. |

Abhängigkeiten zwischen Routern (z. B. „BGP-Peer auf beiden Seiten") werden über Wellenreihenfolge und
Health Checks abgebildet, nicht über verteilte Transaktionen.

## 6. Offline-Router

- Ein nicht verbundener Router erhält `offline_waiting`. Der Controller meldet **nie** Erfolg für ihn (REQ-MR-007).
- **Ablauf:** Jede Zustellung hat ein Ablaufdatum (Vorschlag: Standard 24 h, maximal Ende des Wartungsfensters).
  Danach `failed` mit Code `deployment.delivery_expired`.
- **Wiederverbindung:** Der Agent meldet Revision und Drift. Der Controller stellt ausstehende Deployments nur zu,
  wenn `base_revision` gleich der aktuellen confirmed-Revision des Routers ist; sonst `conflict` mit Diff
  (z. B. weil lokal per `rpctl` geändert oder lokal zurückgerollt wurde).
- **Lokale Änderungen während Offline-Zeit** (Notfallzugang, [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020)) erzeugen
  lokale Revisionen, die nach Wiederverbindung an den Controller übertragen werden. Sie werden nicht überschrieben;
  der Controller zeigt sie als neue Basis an.
- Bestätigung erfordert Erreichbarkeit: Ein Router, der in `pending_confirm` die Verbindung verliert, rollt nach
  Ablauf der Frist lokal zurück und meldet `rolled_back` nach Wiederverbindung.

## 7. Drift Detection zentral

| Ebene | Umsetzung |
|---|---|
| Lokal (Phase 2) | Agent vergleicht periodisch und ereignisgesteuert (Netlink-Events) Observed State mit Soll; Ergebnis ist ein strukturierter Drift-Bericht pro Modul und Objekt. |
| Zentral (Phase 6) | Controller sammelt Drift-Berichte, zeigt sie pro Router/Gruppe, alarmiert (`config.drift_detected`), filtert nach Modul. |
| Behandlung | Drei Optionen pro Befund: Soll erneut anwenden (Deployment), Ist als neue Revision übernehmen (Import, mit Audit), ignorieren (befristet, mit Begründung). Nie automatisch. |
| Revision ↔ Controller | Zusätzlich Abgleich, ob die auf dem Router bestätigte Revision der im Controller erwarteten entspricht (`revision_mismatch`). |

## 8. Rollenwechsel

| Wechsel | Ablauf (Vorschlag) |
|---|---|
| **Standalone → verwaltet** | Router im zentralen Controller anlegen, Bootstrap-Token erzeugen; lokal Enrollment; Revisionshistorie (inkl. Audit-Kette) wird übertragen und im zentralen Controller als Historie dieses Routers gespeichert; lokaler Controller (Local Mode) wird deaktiviert und nur noch als Notfallzugang über `rpctl` betrieben. Lokale Benutzerkonten werden nicht automatisch migriert. |
| **Verwaltet → Standalone** | Im Controller „Router freigeben" (Zertifikat wird widerrufen, Router aus Deployments entfernt); lokal Local-Mode-Controller aktivieren, Administratorkonto ohne Standardpasswort anlegen; letzte confirmed-Revision bleibt aktiv. |
| **Controller-Wechsel** | Wie Freigabe + Enrollment beim neuen Controller; Historie wird exportiert/importiert (signiertes Bundle). |

Kein Rollenwechsel verändert die Data Plane.

## 9. Wiederanmeldung

- Agent verbindet mit exponentiellem Backoff und Jitter; Authentifizierung ausschließlich über das bestehende
  Zertifikat (REQ-MR-010).
- Abgelaufenes Zertifikat (z. B. nach > 30 Tagen offline): keine automatische Erneuerung ohne gültiges Zertifikat;
  Re-Enrollment mit neuem Bootstrap-Token, an dieselbe `router-uuid` gebunden. Der Router arbeitet währenddessen
  autonom weiter.
- Widerrufene Identität: Verbindung wird abgelehnt und auditiert; Agent meldet lokal den Zustand.
- Nach der Anmeldung: Abgleich Revision, Drift, Outbox (Ereignisse, Audit), danach Zustellung ausstehender
  Deployments (Abschnitt 6).

## 10. Gemischte Betriebssysteme

Ein Controller verwaltet Router unterschiedlicher Distributionen und Architekturen (REQ-MR-004,
[OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md)). Das Konfigurationsmodell ist distributionsunabhängig;
Unterschiede wirken ausschließlich über Capabilities und Adapter ([PLATFORM_ABSTRACTION.md](PLATFORM_ABSTRACTION.md)).
Router-Listen sind nach OS, Version, Architektur, Kernel und Agent-Version filterbar; Update-Deployments
berücksichtigen Paketverfügbarkeit pro Distribution und die Kompatibilitätsmatrix
([OQ-021](../memory/OPEN_QUESTIONS.md#oq-021)).

## 11. Skalierungsannahmen

Vorläufige Planungsgröße: **500 Router pro Controller** ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)); Annahme,
nicht verifiziert. Daraus abgeleitete Planungswerte (Schätzung):

| Größe | Annahme | Folgerung |
|---|---|---|
| Heartbeats | 500 Router / 15 s ≈ 34 Nachrichten/s | unkritisch; gRPC-Streams dauerhaft offen (500 gleichzeitige Verbindungen) |
| Gleichzeitige Deployments | Parallelität begrenzt (Standard 10 pro Welle) | Bundles klein halten (Diff-basierte Übertragung später möglich) |
| Revisionen | z. B. 20 Revisionen/Router/Monat | ~10.000 Revisionen/Monat; Aufbewahrungsregeln ([OQ-024](../memory/OPEN_QUESTIONS.md#oq-024)) |
| Metrik-Serien | 2.000–20.000 Serien pro Router (abhängig von Interfaces, Peers, Kunden) | 1–10 Mio. aktive Serien in VictoriaMetrics; Sizing per Lasttest (M-8.2) |
| Dynamische Daten | Full-Table-BGP ≈ 1 Mio. Routen pro Router | nie zentral gespeichert; Abfrage on demand, paginiert |
| Reconnect-Sturm | Controller-Neustart ⇒ alle Agents verbinden neu | Jitter im Backoff, serverseitiges Rate Limiting für Handshakes |

Lasttests mit simulierten Agents sind Teil von M-8.2; bis dahin keine Skalierungszusagen (C-006).

## 12. Tests

| Test | Inhalt |
|---|---|
| Orchestrierung | Wellen, Canary, Stop-on-Failure, Parallelitätsgrenzen, Wartungsfenster (Zeitzonen, Fensterende) |
| Offline | Router offline während Deployment; Ablauf; Wiederverbindung mit gleicher/abweichender `base_revision` |
| Vorlagen | Vererbung, Überschreibung, Konflikterkennung, Capability-Fehler pro Router |
| Rollenwechsel | Standalone ↔ verwaltet ohne Data-Plane-Änderung (Paketverlustmessung im Labor) |
| Skalierung | Simulierte Agents (Agent-Simulator) gegen Controller, Reconnect-Sturm |

Siehe [TEST_STRATEGY.md](../development/TEST_STRATEGY.md).
