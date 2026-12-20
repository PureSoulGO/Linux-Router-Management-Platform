# ADR-0009: gRPC über mTLS zwischen Agent und Controller, Unix-Socket-IPC zum Helper

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `rp-controller` (Agent-Endpunkt, PKI), `rp-agent`, `rp-helper`, `rpctl`, `proto/`, `internal/pki` |
| Verwandte ADRs | [ADR-0008](ADR-0008-controller-agent-architecture.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0018](ADR-0018-secrets-management.md), [ADR-0019](ADR-0019-monitoring-and-metrics-storage.md) |
| Anforderungen | REQ-SEC-002, REQ-SEC-003, REQ-SEC-020, REQ-MR-001, REQ-MR-010, REQ-SEC-013 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Der Agent verbindet sich ausgehend mit dem Controller ([ADR-0008](ADR-0008-controller-agent-architecture.md)); über
dieselbe Verbindung müssen Befehle vom Controller zum Agent (Deploy, Confirm, Abfragen) und Ereignisse vom Agent zum
Controller (Status, Drift, Audit, Outbox) fließen. Alle Management-Verbindungen müssen TLS-gesichert sein, zwischen
Controller und Agent gegenseitig authentifiziert (REQ-SEC-002). Gefordert sind Enrollment, Zertifikatsrotation und
Revocation (REQ-SEC-003) sowie sichere Wiederanmeldung (REQ-MR-010). Lokal kommuniziert der unprivilegierte Agent mit
dem privilegierten Helper über eine Vertrauensgrenze (TB3).

## Problemstellung

Welches Protokoll und welches Authentifizierungsverfahren werden für die Agent-Controller-Kommunikation (TB2) und für
die lokale Agent-Helper-IPC (TB3) verwendet?

## Betrachtete Alternativen

| Alternative | Bidirektional über ausgehende Verbindung | Typisierung/Schema-Evolution | Gegenseitige Authentifizierung | Zusätzliche Infrastruktur | Bewertung |
|---|---|---|---|---|---|
| **gRPC (HTTP/2) + Protobuf über mTLS (Vorschlag)** | ++ (bidirektionaler Stream) | ++ (Protobuf, Feldnummern) | ++ (mTLS mit eigener CA) | ++ (keine) | **empfohlen** |
| REST + WebSocket | + (WebSocket bidirektional) | o (JSON-Schema, eigene Nachrichtenrahmen) | + (mTLS möglich) | ++ | verworfen |
| Message Broker (NATS, MQTT) | ++ | o (Payload-Schema separat) | + (Broker-Auth, Mandantentrennung im Broker) | −− (Broker betreiben, absichern, hochverfügbar halten) | verworfen |
| SSH (Tunnel oder Subsystem) | + | − | + (Schlüssel) | o | verworfen (Shell-nahe Semantik, schlechtere Typisierung) |

## Vorgeschlagene Entscheidung

Vorschlag:

1. **Transport TB2:** gRPC mit Protobuf über **TLS 1.3** (keine älteren Versionen), Controller-Port 9443 (C-008,
   [OQ-010](../memory/OPEN_QUESTIONS.md#oq-010)). Ein langlebiger bidirektionaler Stream pro Agent für Steuerung und
   Ereignisse; große Datenmengen (z. B. paginierte RIB-Abfragen) als eigene RPCs bzw. Teilstreams. Schemas in
   `proto/` mit Rückwärtskompatibilitätsregeln (Feldnummern nie wiederverwenden; Linting mit einem Protobuf-Linter).
2. **PKI:** eigene Controller-CA. Root-CA offline bzw. optional, Intermediate-CA online im Controller.
   - Agent-Zertifikate: **ECDSA P-256**, Laufzeit **30 Tage**, Erneuerung ab 2/3 der Laufzeit über den bestehenden
     mTLS-Kanal (neuer Schlüssel, neuer CSR).
   - Identität als **URI-SAN** `urn:rp:router:<router-uuid>`; der Controller autorisiert jede Nachricht gegen diese ID.
   - Der Agent **pinnt die Controller-CA** (kein System-Trust-Store) und prüft das Server-Zertifikat gegen den
     konfigurierten Controller-Namen.
3. **Enrollment:** Bootstrap-Token (einmalig, Standard-TTL 24 h, an die erwartete Router-ID gebunden, im Controller nur
   gehasht gespeichert) plus CSR. Der private Schlüssel wird auf dem Router erzeugt und verlässt ihn nie.
4. **Revocation:** Sperrliste im Controller, Prüfung bei jedem Verbindungsaufbau; bestehende Streams eines gesperrten
   Agents werden sofort beendet. Kurze Laufzeiten ersetzen OCSP/CRL-Verteilung.
5. **Signierte Konfigurations-Bundles:** Zusätzlich zu mTLS signiert der Controller jedes Bundle mit **Ed25519**
   (Signaturschlüssel getrennt vom TLS-Schlüssel); der Agent prüft die Signatur vor jeder Anwendung.
6. **Lokale IPC TB3 (Agent → Helper):** Unix-Socket `/run/router-platform/helper.sock`, Modus `0660 root:rp-agent`.
   Der Helper prüft per `SO_PEERCRED`, dass die UID die von `rp-agent` ist, und lehnt andere ab. Nachrichten sind
   Protobuf (gleiche Toolchain wie TB2, Transport Vorschlag: gRPC über Unix-Socket oder längenpräfixierte Frames, in
   Phase 1 festzulegen). Der Helper validiert jede Operation erneut ([ADR-0013](ADR-0013-privilege-separation.md)).
7. **Lokale IPC TB4 (rpctl/Local-Mode-Controller → Agent):** `/run/router-platform/agent.sock` (Gruppe `rp-admin`) für
   rpctl und das getrennte `/run/router-platform/agent-ctrl.sock` (nur UID `rp-controller`) für den Local-Mode-Controller;
   gleiche Agent-API wie über TB2.

## Begründung

- gRPC-Streams lösen „Controller sendet an Agent über eine vom Agent aufgebaute Verbindung“ ohne Broker oder eigenes
  Framing.
- Protobuf bietet geprüfte Schema-Evolution, wichtig für das Kompatibilitätsfenster N/N-1 ([OQ-021](../memory/OPEN_QUESTIONS.md#oq-021)).
- Eigene CA mit kurzen Laufzeiten vermeidet die Komplexität von OCSP und erlaubt Identität im Zertifikat.
- P-256 ist breit unterstützt und in Go-Standardbibliothek konstantzeitlich implementiert; Ed25519 für Bundle-Signaturen
  ist einfach und deterministisch.
- `SO_PEERCRED` bindet TB3 an Kernel-geprüfte Identität statt an Geheimnisse.

## Vorteile

- Ein Protokoll-Stack (Protobuf) für TB2, TB3 und TB4.
- Keine zusätzliche Infrastruktur (kein Broker).
- Defense in Depth: mTLS + Autorisierung pro Router + Bundle-Signatur.

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Betrieb einer eigenen PKI (Schlüsselschutz der Intermediate-CA, Root-Handling). | Dokumentierte Prozeduren in [AGENT_SECURITY.md](../security/AGENT_SECURITY.md); Intermediate-Schlüssel als Secret ([ADR-0018](ADR-0018-secrets-management.md)); spätere HSM/KMS-Option. |
| Router lange offline → Zertifikat abgelaufen. | Re-Enrollment-Prozess mit neuem Bootstrap-Token; Router arbeitet währenddessen autonom weiter; Alarm vor Ablauf. |
| Zeitabweichungen auf Routern stören Zertifikatsprüfung. | NTP-Prüfung im Health Check, Warnung bei Abweichung; kleine Toleranz. |
| HTTP/2 durch Middleboxes/Proxies gestört. | Direkte Verbindung empfohlen; Dokumentation der Anforderungen. |

## Sicherheitsauswirkungen

- TB2: gegenseitige Authentifizierung, Identität kryptografisch gebunden, Revocation wirksam beim nächsten Verbindungsaufbau
  bzw. sofort für bestehende Streams. Bootstrap-Token sind einmalig und nur gehasht gespeichert.
- TB3: Zugriff nur für UID `rp-agent`; kein Netzwerkzugang zum Helper.
- Bedrohungen (gestohlenes Agent-Zertifikat, kompromittierte Intermediate-CA, Replay alter Bundles) und Gegenmaßnahmen
  (Revision/Hash im signierten Bundle, Monotonie-Prüfung) in [THREAT_MODEL.md](../security/THREAT_MODEL.md).

## Auswirkungen auf Betrieb und Wartung

- Automatische Rotation ohne Eingriff; Monitoring von Zertifikatslaufzeiten.
- Metrik-Ingest (remote_write) authentifiziert ebenfalls per Agent-Zertifikat ([ADR-0019](ADR-0019-monitoring-and-metrics-storage.md)).
- Protokollreferenz: [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md).

## Revisionsbedingungen

- Post-Quanten-Anforderungen (hybride Schlüsselvereinbarung, Signaturen) werden für Kunden relevant.
- Skalierung erfordert einen Broker (z. B. sehr viele Controller-Instanzen).
- grpc-go ändert Wartungsstatus oder Lizenz.

## Offene Punkte

- [OQ-010](../memory/OPEN_QUESTIONS.md#oq-010) Ports und Bind-Adressen · [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021) Kompatibilitätsfenster.

## Referenzen

- gRPC: https://grpc.io/docs/ · Authentifizierung: https://grpc.io/docs/guides/auth/
- RFC 8446 (TLS 1.3), RFC 5280 (X.509-Profil), RFC 8032 (Ed25519), RFC 3986 (URI)
- `unix(7)` (`SO_PEERCRED`): https://man7.org/linux/man-pages/man7/unix.7.html
- Interne Dokumente: [AGENT_SECURITY.md](../security/AGENT_SECURITY.md), [PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md)
