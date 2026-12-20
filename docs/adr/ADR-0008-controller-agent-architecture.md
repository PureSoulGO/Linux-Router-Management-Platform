# ADR-0008: Controller-Agent-Architektur mit agent-initiierter Verbindung

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `rp-controller`, `rp-agent`, `rpctl`, Installer (Rollen), Agent-Protokoll |
| Verwandte ADRs | [ADR-0009](ADR-0009-grpc-mtls.md), [ADR-0010](ADR-0010-postgresql-and-sqlite.md), [ADR-0012](ADR-0012-commit-confirmed-and-rollback.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0022](ADR-0022-agent-based-configuration-persistence.md) |
| Anforderungen | REQ-ARCH-003, REQ-ARCH-005 bis REQ-ARCH-008, REQ-MR-001, REQ-MR-004, REQ-MR-007, REQ-MR-008, REQ-MR-010, REQ-SEC-002 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Die Plattform kennt drei Installationsrollen: Standalone Router, Router Agent und Management Controller (REQ-ARCH-008).
Ein Ausfall des Controllers, der Datenbank oder der Verbindung darf das Routing nicht unterbrechen; jeder Router arbeitet
autonom mit der letzten bestätigten Konfiguration (REQ-ARCH-006, REQ-ARCH-007). Router stehen oft hinter Firewalls oder
NAT, in Kundennetzen oder an Standorten ohne eingehende Erreichbarkeit. Nicht zugestellte Änderungen dürfen nie als
erfolgreich gemeldet werden (REQ-MR-007).

## Problemstellung

Wie werden Router zentral verwaltet, ohne dass der Controller zum Single Point of Failure für den Betrieb wird und
ohne eingehende Management-Ports auf den Routern zu öffnen – und wie fügt sich der Standalone-Betrieb ein?

## Betrachtete Alternativen

| Alternative | Autonomie bei Controller-Ausfall | Angriffsfläche Router | NAT/Firewall-Tauglichkeit | Konsistenz (ein Apply-Pfad) | Bewertung |
|---|---|---|---|---|---|
| **Agent auf jedem Router, Agent baut ausgehende Verbindung auf (Vorschlag)** | ++ (lokales Journal, lokale Revisionen) | ++ (kein eingehender Port) | ++ | ++ | **empfohlen** |
| Agentloses Management über SSH oder NETCONF (Controller verbindet sich und konfiguriert) | − (kein lokales Commit Confirmed ohne zusätzliche Logik, kein lokaler Boot-Restore) | − (eingehender SSH/NETCONF-Port, privilegierter Remote-Zugang) | − | − (Logik zentral, Zustand verteilt) | verworfen |
| Agent mit Push vom Controller (Agent lauscht auf eingehendem Port) | + | − (eingehender Port, zusätzlicher TLS-Server auf jedem Router) | − (Portfreigaben, NAT) | + | verworfen |

## Vorgeschlagene Entscheidung

Vorschlag:

1. Auf jedem Router läuft `rp-agent`. Er ist der einzige Ort, an dem Konfiguration auf dem Router angewendet wird
   (Configuration Engine, Journal, Commit Confirmed, Drift, Outbox).
2. **Agent-initiiert:** Der Agent baut die Verbindung **ausgehend** zum Controller auf (bidirektionaler gRPC-Stream über
   mTLS, Port 9443, [ADR-0009](ADR-0009-grpc-mtls.md)). Der Controller sendet Befehle (Deploy, Confirm, Abfragen)
   über diesen Stream. Router öffnen für das Controller-Management **keinen** eingehenden Port (C-008).
3. **Liveness:** Heartbeat alle 15 s; der Controller markiert den Router nach 3 verpassten Heartbeats (45 s) als
   `offline`. Wiederverbindung mit exponentiellem Backoff und Jitter; nach Wiederverbindung meldet der Agent aktuelle
   Revision, Drift und Outbox-Inhalte; der Controller gleicht ab, ohne automatisch zu überschreiben
   ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md), 6.2).
4. **Autonomie:** Der Agent hält alle für den Betrieb nötigen Daten lokal (letzte `confirmed`-Revision, Journal,
   gerenderte Boot-Artefakte; [ADR-0022](ADR-0022-agent-based-configuration-persistence.md)). Er stellt nach Neustart
   ohne Controller wieder her. Commit Confirmed läuft vollständig lokal ([ADR-0012](ADR-0012-commit-confirmed-and-rollback.md)).
5. **Ehrliche Zustände:** Der Controller meldet nur, was der Agent bestätigt hat. Deployments an Offline-Router bleiben
   in `offline_waiting`; bei Wiederverbindung werden sie nur zugestellt, wenn `base_revision` noch passt, sonst `conflict`.
6. **Standalone = Local Mode:** Im Standalone Router läuft `rp-controller` im Local Mode (SQLite,
   [ADR-0010](ADR-0010-postgresql-and-sqlite.md)) und spricht **dieselbe Agent-API** über ein lokales Unix-Socket statt
   über gRPC/mTLS-TCP. Es gibt damit nur einen Pfad für Konfigurationsänderungen.
7. **Lokaler Zugriff:** `rpctl` spricht mit dem Agent über `/run/router-platform/agent.sock` (Gruppe `rp-admin`) und
   funktioniert unabhängig vom Controller (Notfallzugang, REQ-SEC-021, [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020)).
8. **Rollenwechsel** Standalone ↔ verwalteter Agent erfolgt über Enrollment bzw. Entkopplung mit Übernahme der
   Revisionshistorie ([MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md)).

## Begründung

- Erfüllt Autonomie und Plane-Trennung (P1, P2) strukturell: Der Controller ist für den Betrieb nicht erforderlich.
- Ausgehende Verbindungen funktionieren hinter NAT und restriktiven Firewalls und reduzieren die Angriffsfläche des
  Routers auf null zusätzliche lauschende Management-Dienste.
- Ein einziger Apply-Pfad (gleiche Agent-API für Local Mode und verwaltet) halbiert Test- und Fehlerfläche.
- Agentlose Ansätze bräuchten trotzdem lokale Logik für Commit Confirmed und Boot-Wiederherstellung – also faktisch
  einen Agent, nur ohne sauberes Protokoll.

## Vorteile

- Router bleiben bei Controller-, Datenbank- oder WAN-Ausfall voll funktionsfähig.
- Skalierbar: Der Controller hält langlebige Streams, keine Verbindungsaufbauten zu hunderten Routern.
- Einheitliche Sicherheitskontrollen an TB2 (mTLS, Identität, Revocation).

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Agent ist zusätzliche Software auf jedem Router (Update-Pflicht, Fehlerquelle). | Unprivilegierter Prozess, Privilege Separation, Kompatibilitätsfenster [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021), Updates ohne Routing-Neustart (REQ-UPD-008). |
| Split-Brain zwischen Controller-Sicht und Router-Zustand nach langer Trennung. | Revisionen mit Hash, Optimistic Locking, `conflict`-Status, Drift-Abgleich ohne automatisches Überschreiben. |
| Controller-Ausfall verhindert zentrale Änderungen. | Lokaler Notfallzugang über `rpctl`; Controller-HA später ([OQ-016](../memory/OPEN_QUESTIONS.md#oq-016)). |
| Viele gleichzeitige Reconnects nach Controller-Neustart (Thundering Herd). | Backoff mit Jitter, serverseitige Begrenzung neuer Streams. |

## Sicherheitsauswirkungen

- Kein eingehender Management-Port auf Routern (TB2 nur ausgehend). Ein kompromittierter Controller kann dennoch
  Konfiguration ausrollen; Gegenmaßnahmen: signierte Bundles, Autorisierung pro Router, Audit, Vier-Augen-Prinzip
  ([AGENT_SECURITY.md](../security/AGENT_SECURITY.md), [THREAT_MODEL.md](../security/THREAT_MODEL.md)).
- Der Agent führt nur typisierte Konfigurationsoperationen aus; es gibt keine Remote-Shell und kein „Run Command“.
- Lokaler Zugriff (TB4) ist über Unix-Gruppenrechte geschützt und wird lokal auditiert.

## Auswirkungen auf Betrieb und Wartung

- Firewall-Regeln: Router benötigen nur ausgehenden Zugriff auf Controller-Port 9443 (und Metrik-Ingest).
- Monitoring der Verbindungszustände (`online`/`offline`) und Outbox-Füllstände.
- Protokolldetails: [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md).

## Revisionsbedingungen

- Anforderung, Router über Standards (NETCONF/gNMI) durch Fremdsysteme zu verwalten – dann zusätzliche Schnittstelle, nicht Ersatz.
- Skalierung über mehrere Controller-Instanzen erfordert Stream-Verteilung ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015), [OQ-016](../memory/OPEN_QUESTIONS.md#oq-016)).

## Offene Punkte

- [OQ-003](../memory/OPEN_QUESTIONS.md#oq-003) Datenhaltung im Standalone · [OQ-010](../memory/OPEN_QUESTIONS.md#oq-010) Ports · [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020) Notfallzugang · [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021) Kompatibilitätsfenster.

## Referenzen

- gRPC Bidirectional Streaming: https://grpc.io/docs/what-is-grpc/core-concepts/
- Interne Dokumente: [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md), [MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md), [COMPONENTS.md](../architecture/COMPONENTS.md)
