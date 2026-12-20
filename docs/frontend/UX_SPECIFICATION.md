# UX-Spezifikation

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md) (Proposed).
> **Phase 0 liefert diese Spezifikation, keine funktionsfähige Anwendung** (REQ-UI-013). Die erste UI-Implementierung
> beginnt nach Freigabe G-0 in Phase 1 (M-1.5). Visuelle Regeln: [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md).
> API-Grundlage: [API_DESIGN.md](../api/API_DESIGN.md). Rollen und Rechte: [AUTHORIZATION.md](../security/AUTHORIZATION.md).

Abgedeckte Anforderungen: REQ-UI-001 … REQ-UI-013, REQ-OS-007, REQ-FW-010, REQ-IAM-002 … REQ-IAM-004,
REQ-MR-007, REQ-INS-001, REQ-API-002 ([REQUIREMENTS.md](../REQUIREMENTS.md)).

---

## 1. Grundregeln

1. **Jede UI-Aktion ist ein API-Aufruf** der öffentlichen REST-API (REQ-API-002); die UI hat keine Sonderrechte.
2. **Änderungen an Routern gehen immer über den Candidate** und die Commit-Leiste. Es gibt keine „Sofort anwenden"-Schalter
   in Formularen (Ausnahme: rein lesende Diagnosen).
3. **Soll, Ist und Dynamik getrennt:** In Detailansichten zeigt ein Umschalter „Konfiguration" (Soll) und „Zustand" (Ist);
   dynamische Daten (RIB, LSDB, conntrack) erscheinen nur unter „Zustand" ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md) Abschnitt 7).
4. **Erfolg erst nach Bestätigung durch den Router** (REQ-MR-007): Statusanzeigen unterscheiden „angenommen",
   „wird angewendet", „wartet auf Bestätigung", „bestätigt", „fehlgeschlagen", „zurückgerollt".
5. **Unberechtigte Aktionen** werden ausgeblendet, wenn der Benutzer den Bereich grundsätzlich nicht nutzen darf, und
   deaktiviert mit Begründung („Erfordert Rolle network_engineer für diesen Router"), wenn nur die konkrete Aktion fehlt.

## 2. Kontextmodell

| Kontext | Wann | Navigation | Kontextleiste zeigt |
|---|---|---|---|
| **Global** | Start, Flottenansichten | alle Bereiche zeigen aggregierte Listen über alle sichtbaren Router (Filter nach Site, Gruppe, Tenant) | Tenant (falls mehrere sichtbar), Suche, Verbindungsindikator, Benutzer |
| **Router-Kontext** | nach Auswahl eines Routers (`/routers/{id}/…`) | dieselben Bereiche, gefiltert auf den Router; zusätzlich Commit-Leiste | Router-Name, Status-Badge, Rolle (Standalone/Agent), laufende Revision, `pending-confirm`-Hinweis, Kontext verlassen |
| **HA-Gruppen-Kontext** | Bereich HA, Gruppe gewählt | Mitglieder, Rollen, Failover-Aktionen | Gruppenname, aktive Instanz |
| **Standalone** | Installationsrolle Standalone | Router-Kontext ist fest; Bereiche Devices/Sites werden reduziert | Router-Name, lokal |

Der Kontext ist Teil der URL (teilbare Links, Zurück-Taste funktioniert). Bereiche, die nur im Router-Kontext Sinn ergeben
(z. B. Interfaces bearbeiten), zeigen im globalen Kontext eine Flottenliste mit Sprung in den Router-Kontext.

## 3. Informationsarchitektur

Sidebar-Gruppen: **Betrieb** (Overview, Devices, Sites, Diagnostics) · **Netzwerk** (Interfaces, Routing, BGP, OSPF, RPKI,
Tunnels, Firewall, NAT, Traffic Management, HA) · **Adressen** (IPAM) · **Änderungen** (Configuration, Backups, Updates) ·
**Verwaltung** (Users & Roles, Audit, Settings).

Rechte-Spalte: Rollen gemäß C-012, jeweils eingeschränkt durch Ressourcen-Scope. „Lesen" umfasst standardmäßig
`network_admin`, `network_engineer`, `approver`, `support`, `monitoring` (im jeweiligen Scope). Phase = erste Phase, in der
der Bereich nutzbar ist ([ROADMAP.md](../../ROADMAP.md)).

| Bereich | Zweck | Hauptansichten | Wichtigste Aktionen | Rechte (schreibend) | Phase |
|---|---|---|---|---|---|
| **Overview** | Lagebild auf einen Blick | Flottenstatus (online/offline/degraded/pending), aktive Alarme, laufende Deployments, offene Change-Requests, Drift, Zertifikatsabläufe; im Router-Kontext: Router-Übersicht | Sprung zu Problemen, Alarm quittieren | `network_engineer`+ (Quittieren) | 1 (Basis), 6 (vollständig) |
| **Devices** | Inventar der Router | Liste (Status, Site, OS, Version, Revision, Capabilities-Zusammenfassung, letzte Verbindung), Router-Detail mit Tabs (Übersicht, Capabilities, Revisionen, Zustand, Agent/Zertifikat) | Router registrieren (Enrollment-Token), Zertifikat widerrufen, Wartungsmodus, Kontext öffnen | `network_admin` (Registrieren, Widerruf) | 1 |
| **Sites** | Standorte und Gruppen | Site-Liste, Site-Detail mit Routern und HA-Gruppen, Router-Gruppen | anlegen, Router zuordnen | `network_admin` | 1 (Basis), 6 |
| **Interfaces** | Physische und logische Interfaces | Tabelle (Name, Typ, Ownership `managed`/`external`, Admin/Oper-Status, MTU, Adressen, Traffic-Sparkline), Detail (Konfiguration/Zustand, Zähler, Diagramme) | Adressen/MTU/VLAN/Bond/Bridge im Candidate ändern, Interface übernehmen (`external` → `managed`, Gefahrenhinweis, erzwungen Commit Confirmed) | `network_engineer` | 3 |
| **Routing** | Statische Routen, Tabellen, PBR, VRF, ECMP | Statische Routen (Soll), Routing-Tabelle (Ist, serverseitig, Prefix-Suche/Longest-Match), ip rules, VRFs | statische Route anlegen, PBR-Regel, VRF | `network_engineer` | 3 (statisch), 4 |
| **BGP** | BGP-Sessions und Policies | Nachbarn (Zustand, Uptime, Prefixe rx/tx, Max-Prefix-Auslastung), Peer-Gruppen, Policies (Prefix-Lists, Route-Maps, Communities), RIB pro Nachbar (adj-in/out, serverseitig) | Nachbar anlegen (Assistent erzwingt Import- und Export-Policy), Session administrativ shutdown (im Candidate), Soft-Reset (Diagnose-Aktion) | `network_engineer`; Export-Policy-Änderungen ggf. Vier-Augen ([OQ-023](../memory/OPEN_QUESTIONS.md#oq-023)) | 4 |
| **OSPF** | OSPFv2/v3 | Areas, Interfaces, Nachbarn, LSDB (serverseitig) | Area/Interface konfigurieren | `network_engineer` | 4 |
| **RPKI** | Origin Validation | RTR-Cache-Server (Status, Serial, letzte Aktualisierung), ROA-Anzahl, Validierungsstatus pro Prefix (Suche) | Cache-Server konfigurieren, Policy für invalid/unknown | `network_engineer` | 4 |
| **Tunnels** | WireGuard, GRE, GREtap, IPIP, VXLAN | Tunnel-Liste (Typ, Endpunkte, Zustand, letzter Handshake, MTU), WireGuard-Peers | Tunnel/Peer anlegen, Schlüssel erzeugen (Private Key verlässt den Router nicht bzw. ist write-only) | `network_engineer` | 4 |
| **Firewall** | Zonen, Policies, Regeln, Sets | Zonen-Matrix, Regelsätze pro Richtung (input/forward/output) mit Zählern, Sets/Gruppen, fremde nftables-Tabellen (nur lesend, gekennzeichnet) | Regel anlegen/umsortieren, Default-Policy ändern (Gefahrenhinweis), Testpaket-Simulation (Phase 6, Diagnostics) | `network_engineer`; Default-Policy ggf. Vier-Augen | 3 |
| **NAT** | SNAT/DNAT/Masquerade, Pools, CGNAT | NAT-Regeln, Portweiterleitungen, Pools, CGNAT-Port-Blöcke, conntrack-Ansicht (serverseitig, gefiltert, auditiert) | Regel/Pool anlegen | `network_engineer`; conntrack-Lesen auditiert | 3 (Basis), 5 |
| **Traffic Management** | QoS, Shaping, Limits, Multi-WAN | Profile (HTB/CAKE/FQ-CoDel), Zuordnungen pro Interface/Kunde, Auslastung, Multi-WAN-Gruppen mit Health-Checks | Profil anlegen, Limit setzen | `network_engineer` | 5 |
| **IPAM** | Adressverwaltung | Pools (Autorität intern/NetBox), Präfixbaum, Adressen, Auslastung, Abgleich/Konflikte (NetBox) | Pool anlegen, Adresse zuweisen/freigeben, Konflikt auflösen | `network_engineer` (Zuweisung), `network_admin` (Pools, Autorität) | 7 |
| **HA** | HA-Gruppen | Gruppenliste, Mitglieder mit VRRP-Rolle, Tracking, conntrackd-Sync-Status, Split-Brain-Indikatoren, Ereignisverlauf | Gruppe anlegen, geplanter Failover, Wartungsmodus | `network_admin` | 5 |
| **Diagnostics** | Fehlersuche ohne Shell | ping, traceroute, Routen-Lookup, BGP-Route-Detail, Interface-Zähler-Snapshot, Paketzähler einer Regel, Capture-Zusammenfassung (später) – alle als typisierte, rate-limitierte Jobs | Diagnose starten, Ergebnis teilen | `network_engineer`, `support` (eingeschränkt) | 6 |
| **Configuration** | Candidate, Revisionen, Deployments, Change-Requests, Vorlagen | Änderungswarteschlange, Revisionshistorie (Autor, Zeit, Kommentar, Ticket), Diff, Deployments mit Zustand pro Router, Change-Requests, Vorlagen | Commit, Confirm, Rollback, Change-Request einreichen/freigeben, Vorlage anwenden | `network_engineer` (Commit), `approver` (Freigabe), `network_admin` | 2 (Basis), 6 (Change Management, Vorlagen) |
| **Backups** | Konfigurations- und DB-Backups | Liste (Typ, Zeit, Größe, Verschlüsselung, Ziel), Restore-Tests, Ziele (S3) | Backup erstellen, herunterladen (auditiert), Restore (Gefahrenbestätigung) | `network_admin` | 2 (lokal), 6 |
| **Updates** | Softwareversionen | Versionen pro Router/Controller, Kanal, verfügbare Updates, Rollouts (rollierend, HA-bewusst), Kompatibilitätsmatrix | Rollout planen/starten/pausieren, Rollback | `network_admin` | 6 |
| **Users & Roles** | Identitäten und Rechte | Benutzer, Rollenzuweisungen mit Scope, API-Tokens, Service-Accounts, Sessions, OIDC-Konfiguration | Benutzer einladen, Rolle zuweisen, Token erstellen/rotieren/widerrufen, Session beenden | `super_admin` (global), `network_admin` (im eigenen Tenant, ohne super_admin-Vergabe) | 1 (Basis), 6 (Passkeys, OIDC) |
| **Audit** | Nachvollziehbarkeit | Ereignisliste (Filter: Principal, Ressource, Aktion, Ergebnis, Zeit), Detail mit Diff-Verweis, Ketten-Verifikation, Export | Export (auditiert), Verifikation starten | nur lesen; `super_admin`/`network_admin`/`approver` | 1 |
| **Settings** | Systemeinstellungen | Allgemein, Sicherheit (Passwort-/MFA-Richtlinie, IP-Allowlists), Benachrichtigungskanäle, Webhooks, Integrationen (NetBox, TransFibre), Lizenz-/Drittlizenzinformationen, Systeminformationen | Einstellungen ändern | `super_admin`, `network_admin` (Tenant-bezogen) | 1 (Basis) – 7 |

### 3.1 Kundenportal-Sicht (Rolle `customer`)

Stark reduzierte, eigene Navigation; technisch dieselbe Anwendung mit serverseitig gefilterten Daten (REQ-IAM-003):

| Bereich | Inhalt | Aktionen |
|---|---|---|
| Meine Dienste | Services des Kunden (Produkt, Status, zugewiesene Präfixe/Adressen) | – |
| Statistiken | Traffic pro Service (bit/s, pps, Volumen), keine Router-internen Daten | Zeitraum wählen, Export (CSV) |
| BGP-Session (falls gebucht) | Session-Zustand, empfangene/gesendete Präfixanzahl | – |
| Firewall (falls gebucht) | eigener Regelsatz | Regeln im erlaubten Rahmen ändern (Phase 7+, eigener Commit-Pfad mit Limits) |
| Profil | Benutzerkonto, MFA | Passwort/MFA ändern |

Nicht sichtbar: Router-Namen und -Adressen der Infrastruktur, andere Kunden, Management-Netze, Audit anderer Principals,
globale Suche über Infrastruktur. Phase 7 (M-7.4).

## 4. Workflows

### 4.1 Globale Suche (Cmd/Ctrl+K)

- Öffnet eine Befehlspalette; durchsucht serverseitig (`GET /api/v1/search?q=`) Router, Sites, Interfaces, IP-Adressen und
  Präfixe (Longest-Match: Eingabe `192.0.2.77` findet `192.0.2.0/24` und die zugewiesene Adresse), ASNs, BGP-Nachbarn,
  Kunden/Services, Revisionen (`r42`), Jobs, Request-IDs (`req_…`).
- Ergebnisse gruppiert nach Typ, gefiltert nach Rechten, max. 8 pro Gruppe, Tastaturnavigation.
- Zusätzlich Navigationsbefehle („Gehe zu BGP", „Neuer Change-Request").
- Phase 6 (REQ-UI-005); bis dahin Filter in den Listen.

### 4.2 Änderungswarteschlange

- Jede Bearbeitung in einem Router-Kontext ändert den **Candidate** dieses Routers; die Commit-Leiste erscheint.
- Die Warteschlange (Configuration → Candidate) listet Änderungen gruppiert nach Bereich mit Autor und Zeit; einzelne
  Änderungen können verworfen werden.
- Mehrere Benutzer am selben Candidate: Vorschlag ein Candidate pro Router mit Changeset-Autoren; gleichzeitige Bearbeitung
  wird angezeigt („Auch in Bearbeitung durch …") und über ETag abgesichert (412 → Dialog „Candidate wurde geändert: Neu laden /
  Änderungen ansehen").
- Validierung läuft beim Speichern jeder Änderung (serverseitig); Fehler und Warnungen erscheinen am Feld und gesammelt in
  der Commit-Leiste.
- Rebase: Wurde die Running-Revision inzwischen geändert (z. B. lokal per `rpctl`), zeigt die UI Diff gegen die neue Basis und
  bietet „Auf neue Basis übertragen" an; Konflikte werden pro Objekt aufgelöst.

### 4.3 Diff-Ansicht

- Aufruf aus der Commit-Leiste, aus Revisionen (beliebige zwei Revisionen) und aus Change-Requests.
- Tabs: **Modell** (strukturiert, Standard) und **Gerendert** (nftables, FRR, keepalived, Netlink-Plan) – REQ-CFG-009.
- Zusammenfassung oben: „+3 / ~2 / −1 Objekte in Interfaces, Firewall"; Gefahrenmarker als eigene Liste oben.
- Secrets maskiert; Filter „nur Gefahren", „nur Bereich X".

### 4.4 Commit und Commit Confirmed

1. „Commit…" öffnet den Commit-Dialog: Kommentar (Pflicht), Ticket-Referenz (optional, Pflicht konfigurierbar),
   Modus **Commit Confirmed** (Standard vorausgewählt, Timeout 5 min, wählbar 1–60) oder **Commit** (nur wenn keine
   Gefahrenmarker vorliegen; sonst gesperrt mit Begründung), Dry-Run-Ergebnis (Plan-Schritte).
2. Nach Absenden: Commit-Leiste zeigt Fortschritt (`delivering → applying → verifying`), Schrittliste ausklappbar.
3. Bei `pending_confirm`: Commit-Leiste wechselt in den Bestätigungsmodus mit **Countdown** (mm:ss), Buttons
   „Bestätigen" (primär) und „Jetzt zurückrollen". Zusätzlich Banner auf allen Seiten im Router-Kontext und
   Eintrag in der globalen Kontextleiste („1 Router wartet auf Bestätigung").
4. Countdown basiert auf der vom Agent gemeldeten Deadline (nicht auf der Browser-Uhr allein); ist der Router nicht
   erreichbar, wird der Countdown als „unsicher" gekennzeichnet („Router nicht erreichbar – automatischer Rollback auf dem
   Router um 14:08 UTC, falls keine Bestätigung ankommt").
5. 60 s vor Ablauf: deutlicher Hinweis (Toast `warn` + `aria-live`).
6. Nach Ablauf ohne Bestätigung: Status `rolled_back`, Erklärung und Link zum Diff der verworfenen Revision.
7. Die Bestätigung ist nur nach erfolgreichem erneuten Laden der Router-Daten möglich (zeigt, dass der Management-Zugang noch funktioniert).

### 4.5 Rollback

- Aus der Revisionshistorie: „Auf diese Revision zurückrollen" → Diff (aktuell → Ziel) → Commit-Dialog (Rollback ist ein normaler Commit
  über dieselbe Pipeline, Default Commit Confirmed).
- Schnell-Rollback „Letzte bestätigte Revision" in der Commit-Leiste bei `pending_confirm` und im Router-Detail.

### 4.6 Vier-Augen-Freigabe

- Ist die Änderung freigabepflichtig (Änderungsklassen [OQ-023](../memory/OPEN_QUESTIONS.md#oq-023), Phase 6), ersetzt
  „Zur Freigabe einreichen" den Commit-Button; es entsteht ein Change-Request (`draft → submitted`).
- Approver sieht Diff, Validierung, Gefahrenmarker, Kommentar, Ticket; Aktionen „Freigeben" (mit Kommentar),
  „Ablehnen" (Kommentar Pflicht). Eigene Change-Requests können nicht selbst freigegeben werden (`authz.self_approval_forbidden`).
- Nach Freigabe: sofort ausführen oder planen (Wartungsfenster); geänderter Candidate nach Freigabe → Freigabe erlischt.

### 4.7 Gefahrenhinweise

| Auslöser | Hinweis | Erzwungene Maßnahme |
|---|---|---|
| Änderung am Management-Interface, an Adressen/Routen, über die die aktuelle Management-Verbindung läuft, oder an Firewall-Regeln, die sie blockieren könnten | „Diese Änderung kann Ihren Zugang zu Router X unterbrechen." mit betroffenen Objekten | Commit Confirmed Pflicht (REQ-FW-010); Bestätigung durch Eingabe des Router-Namens |
| BGP-Export-Policy (neu, geändert, entfernt), Nachbar ohne Export-Policy | „Ändert, welche Präfixe an AS64501 angekündigt werden." + Vorschau der betroffenen Präfixe (sofern ermittelbar) | Commit Confirmed Pflicht; Vier-Augen falls konfiguriert |
| Firewall-Default-Policy (input/forward) | „Ändert die Behandlung aller nicht explizit erlaubten Pakete." | Commit Confirmed Pflicht |
| Interface-Übernahme (`external` → `managed`) | „Die Plattform verwaltet dieses Interface künftig; bestehende Konfiguration wird gesichert." | Commit Confirmed Pflicht |
| HA-Failover, Wartungsmodus | Auswirkungen auf Verkehr und Sessions | Bestätigungsdialog |
| Restore, Zertifikatswiderruf, Löschen eines Routers | irreversible oder unterbrechende Wirkung | Eingabe des Namens |

### 4.8 Fehlerdialoge

Jeder API-Fehler, der nicht inline am Feld darstellbar ist, öffnet den Fehlerdialog ([DESIGN_SYSTEM.md](DESIGN_SYSTEM.md)
Abschnitt 5): übersetzter Titel anhand `code`, Beschreibung, Handlungsempfehlung (falls für `code` hinterlegt),
technische Details (`code`, `request_id`, HTTP-Status, Zeit UTC, `pointer`), „Details kopieren". Bei `retryable: true`
zusätzlich „Erneut versuchen" (mit gleichem `Idempotency-Key`). Bei `401` → Re-Login-Dialog ohne Verlust ungespeicherter Eingaben.

### 4.9 Große Routing-Tabellen

- Ausschließlich serverseitig (REQ-UI-009): Cursor-Pagination, Filter nach VRF, Protokoll, Next-Hop, Community, Präfixlänge.
- **Prefix-Suche** mit drei Modi: exakt, „enthalten in" (`within`), **Longest-Match** (`contains`, Eingabe einer Adresse).
- Anzeige der Gesamtzahl als Schätzung mit Quelle („ca. 1 012 000 Routen laut FRR-Zusammenfassung").
- Keine automatische Aktualisierung großer Tabellen; Button „Aktualisieren" und Zeitstempel des Abrufs.
- Abfragen haben ein Zeitlimit; bei `504 router.state_query_timeout` Hinweis, den Filter einzuschränken.

### 4.10 Live-Status über WebSocket

- Verbindungsindikator in der Kontextleiste: **Live** (verbunden), **Verbinde neu…** (mit Versuchszähler), **Offline**
  (Daten eingefroren, Zeitstempel „Stand 14:03:12"). Form + Text, nicht nur Farbe.
- Bei Wiederverbindung: Abonnements erneuern, Snapshot laden, Lücken (`seq`) ggf. per REST nachladen.
- Live-Werte zeigen Alter („vor 4 s"); veraltete Werte (> 3 Intervalle) werden ausgegraut.

### 4.11 Topologieansicht

- Phase 6, Soll-Anforderung (REQ-UI-010). Darstellung von Sites, Routern, HA-Gruppen, Tunneln und BGP-Sessions als Graph
  aus Konfigurations- und Zustandsdaten (keine automatische L2-Erkennung, solange LLDP nicht unterstützt ist, REQ-EXT-004).
- Kanten mit Status (Form + Farbe), Filter nach Ebene (Tunnel, BGP, HA); Layout automatisch, Positionen speicherbar.
- Tabellen-Alternative für Barrierefreiheit.

### 4.12 Capability-Anzeige

- Router-Detail → Tab „Capabilities": Liste (Name, verfügbar ja/nein, Version, Begründung, erkannt am).
- In Formularen: nicht verfügbare Funktionen deaktiviert mit Inline-Hinweis „Nicht verfügbar: Kernel-Modul `vrf` fehlt"
  bzw. „FRR-Version 8.4 unterstützt diese Option nicht (erforderlich ≥ …)" und Link zur Capability-Ansicht (REQ-OS-007).
- Flottenaktionen (Vorlagen, Rollouts) zeigen vorab, auf welchen Routern Funktionen fehlen.

### 4.13 Offline-Router

- Status-Badge `unknown`-Stil „Offline seit 14:02 UTC (vor 12 min)"; alle Zustandsdaten als „letzter bekannter Stand" mit Zeitstempel.
- Candidate-Bearbeitung möglich; Commit erzeugt Deployment `offline_waiting` mit klarer Anzeige („wird zugestellt, sobald
  der Router verbunden ist"); nie als erfolgreich dargestellt.
- Live-Abfragen (Zustand, Diagnostics) deaktiviert mit Begründung.

### 4.14 Ersteinrichtungsassistent

REQ-INS-001 (Installer Phase 1, Assistent vollständig Phase 6). Startet nach der Installation beim ersten Aufruf über einen
einmaligen Setup-Link mit Token, den der Installer lokal ausgibt (kein Standardpasswort, REQ-SEC-023).

| Schritt | Inhalt |
|---|---|
| 1. Willkommen & Sprache | Sprache, Zeitzone der Anzeige |
| 2. Administratorkonto | Benutzername, Passwort (Richtlinie, Stärkeanzeige), TOTP-Einrichtung (Pflicht für Admin) |
| 3. Systemprüfung | Ergebnis des Installer-Checks (OS, Kernel, Capabilities, erkannte Netzwerkmanager und Firewalls), Warnungen |
| 4. Management-Zugang | Erkanntes Management-Interface (bleibt `external`), Management-IP-Allowlist, TLS-Zertifikat (selbst signiert mit Fingerprint-Anzeige oder eigenes hochladen) |
| 5. Rolle | Standalone bestätigen oder mit zentralem Controller verbinden (Enrollment-Token eingeben) bzw. als Controller weitere Router registrieren |
| 6. Bestandsaufnahme | Gefundene Netzwerk-, FRR- und nftables-Konfiguration; Sicherung bestätigen; Übernahme ausdrücklich pro Bereich (Standard: nichts übernehmen) |
| 7. Benachrichtigungen (optional) | E-Mail/Discord |
| 8. Zusammenfassung | Übersicht, Link zur Dokumentation, Hinweis auf Commit Confirmed |

## 5. Leere Zustände, Ladezustände, Fehlerzustände

| Zustand | Darstellung |
|---|---|
| Leer (nichts angelegt) | ein Satz Erklärung + Primäraktion, falls berechtigt („Noch keine BGP-Nachbarn. Nachbar hinzufügen") |
| Leer (Filter ohne Treffer) | „Keine Treffer für diese Filter" + „Filter zurücksetzen" |
| Nicht verfügbar (Capability) | Capability-Hinweis statt leerer Tabelle |
| Laden | Skeleton in Zielgeometrie; nach 10 s Hinweis „dauert länger als üblich" mit Abbrechen |
| Teilfehler | Bereich zeigt Inline-Fehler mit `code` und „Erneut versuchen"; Rest der Seite bleibt nutzbar |
| Keine Berechtigung | Bereich ausgeblendet bzw. Hinweis mit benötigter Rolle |

## 6. Responsiveness

| Gerät | Ziel |
|---|---|
| Desktop (≥ 1280 px) | primäre Zielplattform, alle Funktionen |
| Tablet (≥ 768 px) | nutzbar: Sidebar einklappbar, Tabellen horizontal scrollbar mit fixierter erster Spalte, Dialoge vollflächig |
| Mobile (< 768 px) | Status: Overview, Alarme, Router-Status, Bestätigen einer `pending-confirm`-Revision; keine komplexe Konfigurationsbearbeitung |

## 7. Wireframes (ASCII)

### 7.1 Overview (global)

```
┌────────────┬───────────────────────────────────────────────────────────────────────────────┐
│ ◆ rp       │ Tenant: Lab ▾      [⌘K  Suchen…]                         ● Live   👤 admin ▾  │
│            ├───────────────────────────────────────────────────────────────────────────────┤
│ Betrieb    │ Overview                                                                      │
│ › Overview │ ┌─ Flotte ───────────────┐ ┌─ Alarme ──────────────┐ ┌─ Änderungen ────────┐ │
│   Devices  │ │ ✔ Online        12     │ │ ⬣ Critical  1         │ │ ⧗ Pending confirm 1 │ │
│   Sites    │ │ ▲ Degraded       1     │ │ ▲ Warning   3         │ │ ↻ Deploying       2 │ │
│   Diagn.   │ │ ◌ Offline        1     │ │                       │ │ ✎ CR zur Freigabe 1 │ │
│ Netzwerk   │ │ ≠ Drift          2     │ │ [Alle Alarme →]       │ │ [Configuration →]   │ │
│   Interf.  │ └────────────────────────┘ └───────────────────────┘ └─────────────────────┘ │
│   Routing  │ ┌─ Probleme ──────────────────────────────────────────────────────────────┐   │
│   BGP      │ │ Status       Router      Site    Ereignis                      Seit    │   │
│   …        │ │ ⬣ Critical   lab-r2      Lab-A   BGP 203.0.113.9 Idle          12 min  │   │
│ Adressen   │ │ ◌ Offline    lab-r3      Lab-B   keine Verbindung              14:02Z  │   │
│ Änderungen │ │ ≠ Drift      lab-r1      Lab-A   nft-Tabelle rp_filter geänd.  3 min   │   │
│ Verwaltung │ └─────────────────────────────────────────────────────────────────────────┘   │
│            │ ┌─ Traffic gesamt (bit/s, lokale Zeit · UTC ▢) ────────────────────────────┐ │
│            │ │  TX ▔▔╲▁▁╱▔▔▔▔╲▁   2,41 Gbit/s                                         │ │
│            │ │  RX ▁▁╱▔▔╲▁▁▁▁╱▔   1,87 Gbit/s             ┆ Zählerreset lab-r2      │ │
│            │ └─────────────────────────────────────────────────────────────────────────┘ │
└────────────┴───────────────────────────────────────────────────────────────────────────────┘
```

### 7.2 Router-Detail

```
┌────────────┬───────────────────────────────────────────────────────────────────────────────┐
│ ◆ rp       │ ← Flotte │ lab-r1  ✔ Online · Agent · Debian 13 · r42 confirmed │ ● Live      │
│            ├───────────────────────────────────────────────────────────────────────────────┤
│ Betrieb    │ [Übersicht] [Interfaces] [Routing] [BGP] [Firewall] [Capabilities] [Revis.]   │
│ Netzwerk   │ ┌─ System ───────────────┐ ┌─ Konfiguration ────────┐ ┌─ Agent ────────────┐ │
│ › Interf.  │ │ Uptime   41 d 3 h      │ │ Running   r42          │ │ Version  1.4.2     │ │
│   Routing  │ │ CPU      7 %           │ │ Confirmed r42          │ │ Zert.   2027-01-09 │ │
│   BGP      │ │ RAM      2,1 / 8 GiB   │ │ Drift     keine        │ │ Letzter HB vor 4 s │ │
│   …        │ └────────────────────────┘ └────────────────────────┘ └────────────────────┘ │
│            │ ┌─ Interfaces ────────────────────────────────────────── [Konfig | Zustand] ┐│
│            │ │ Name     Owner     Status  MTU   Adressen                 RX/TX          ││
│            │ │ eth0     external  ✔ up    1500  198.51.100.10/24         ▁▂▃ 12 Mbit/s  ││
│            │ │ eth1     managed   ✔ up    9000  192.0.2.1/24, 2001:db8:… ▃▅▆ 1,2 Gbit/s ││
│            │ │ wg0      managed   ▲ down  1420  203.0.113.1/31           –              ││
│            │ └──────────────────────────────────────────────────────────────────────────┘│
│            ├───────────────────────────────────────────────────────────────────────────────┤
│            │ ✎ 3 Änderungen · ✔ Validiert   [Diff] [Verwerfen]          [Commit…]          │
└────────────┴───────────────────────────────────────────────────────────────────────────────┘
```

### 7.3 Commit-Leiste (Zustände)

```
Bearbeitung:
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│ ✎ 3 Änderungen (Interfaces 2, Firewall 1) · ▲ 1 Warnung · ⚠ Gefahr: Management-Interface  │
│                                         [Diff ansehen] [Verwerfen]  [Commit confirmed…]   │
└───────────────────────────────────────────────────────────────────────────────────────────┘
Anwendung:
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│ ↻ r43 wird angewendet · Schritt 5/9 nftables rp_filter ersetzen      [Details ▾]          │
└───────────────────────────────────────────────────────────────────────────────────────────┘
Wartet auf Bestätigung:
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│ ⧗ r43 angewendet – Bestätigung ausstehend   Rollback in 04:12   ███████████░░░░           │
│                                        [Jetzt zurückrollen]        [Bestätigen]           │
└───────────────────────────────────────────────────────────────────────────────────────────┘
Router nicht erreichbar während pending-confirm:
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│ ◌ Verbindung zu lab-r1 verloren · Automatischer Rollback auf dem Router um 14:08 UTC,     │
│   falls keine Bestätigung ankommt (Countdown unsicher)          [Erneut verbinden…]        │
└───────────────────────────────────────────────────────────────────────────────────────────┘
```

## 8. Prüfung der Spezifikation

- Usability-Prüfung der Kernabläufe (Commit Confirmed, Rollback, Gefahrenhinweise) mit Prototyp in Phase 2, bevor sie als
  fertig gelten ([DEFINITION_OF_DONE.md](../development/DEFINITION_OF_DONE.md)).
- E2E-Tests (Playwright) für alle Workflows in Abschnitt 4, einschließlich Verbindungsabbruch während `pending_confirm`,
  Rechte-Varianten je Rolle und Kundenportal-Isolation ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).

## 9. Offene Punkte

- Chart-Bibliothek: [OQ-012](../memory/OPEN_QUESTIONS.md#oq-012).
- Vier-Augen-pflichtige Änderungsklassen: [OQ-023](../memory/OPEN_QUESTIONS.md#oq-023).
- Mandantenmodell und Sichtbarkeit im Kundenportal: [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014).
- Produktname und Logo in der Sidebar (Platzhalter „rp"): [OQ-001](../memory/OPEN_QUESTIONS.md#oq-001).
