# Agent-Sicherheit

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md) und
> [ADR-0009](../adr/ADR-0009-grpc-mtls.md) (beide Proposed).
> **Maßgebliche Quellen:** [DECISIONS.md](../memory/DECISIONS.md), [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md) (Nachrichtenformate),
> [THREAT_MODEL.md](THREAT_MODEL.md) (TM-001 … TM-008, TM-014, TM-015, TM-022, TM-080, TM-110, TM-112).
> **Anforderungen:** REQ-SEC-002, REQ-SEC-003, REQ-MR-001, REQ-MR-010. **Umsetzung:** M-1.3.

Dieses Dokument beschreibt die Vertrauensgrenze **TB2** (Controller ↔ Agent): Identitäten, PKI, Enrollment, Rotation,
Revocation und den Schutz der Konfigurationsauslieferung. Das Nachrichtenprotokoll selbst steht in
[AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md).

## 1. Grundsätze

1. Der Agent verbindet sich **ausgehend** zum Controller (gRPC über mTLS, TLS 1.3, Port 9443). Router öffnen keinen
   eingehenden Management-Port für den Controller (C-008).
2. Die Identität eines Agents ist **ausschließlich** die Router-UUID im verifizierten Client-Zertifikat
   (URI-SAN `urn:rp:router:<router-uuid>`). Angaben im Nachrichteninhalt werden dagegen geprüft, nie stattdessen verwendet.
3. Der private Schlüssel eines Agents wird auf dem Router erzeugt und verlässt ihn nie.
4. Konfigurationen werden doppelt geschützt: durch den mTLS-Kanal **und** durch eine Ed25519-Signatur des Controllers über das
   Bundle. Ein Agent wendet nichts an, dessen Signatur, Router-ID oder Revision nicht passt.
5. Ein kompromittierter Agent kann nur Daten seines eigenen Routers lesen oder melden.

## 2. PKI

| Element | Festlegung (Vorschlag) |
|---|---|
| Root-CA | Eigene CA pro Controller-Installation. Optional offline (Schlüssel auf getrenntem Medium); alternativ online, wenn der Betreiber auf eine Offline-Root verzichtet (dokumentierter Kompromiss). Laufzeit 10 Jahre. |
| Intermediate-CA „agents" | Online im Controller, signiert Agent-Zertifikate. Laufzeit 1–2 Jahre, Rotation mit Überlappung. Schlüssel als Secret (KEK-geschützt, [SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)). |
| Controller-Serverzertifikat (9443) | Von derselben PKI ausgestellt, SAN = konfigurierte Controller-Adressen/Namen, Laufzeit 90 Tage, automatische Erneuerung. |
| Agent-Zertifikat | ECDSA P-256, Laufzeit 30 Tage, Erneuerung ab 2/3 der Laufzeit (Tag 20) über den bestehenden mTLS-Kanal. `ExtKeyUsage=clientAuth`, URI-SAN `urn:rp:router:<uuid>`, keine weiteren SANs. |
| Bundle-Signaturschlüssel | Ed25519, getrennt vom TLS-Schlüssel und von der CA; Schlüssel-ID (`kid`) in jeder Signatur; Rotation mit Überlappung (beide Schlüssel gültig, bis alle Agents den neuen kennen). |
| Web-Zertifikat (8443) | Getrennt von der Agent-PKI: vom Betreiber bereitgestellt, ACME oder selbstsigniert bei der Ersteinrichtung. |
| Algorithmen | TLS 1.3 only auf 9443, Go-Standardsuites; keine Konfigurationsoption für schwächere Versionen (TM-081). |
| Uhrzeit | Agents benötigen synchronisierte Zeit (A-04 im Threat Model); ein Zertifikat mit `NotBefore` in der Zukunft wird mit 5 min Toleranz akzeptiert. |

**Standalone:** Der lokale Controller spricht über ein Unix-Socket mit dem Agent (gleiche Agent-API); eine PKI ist dafür nicht
nötig. Sie wird beim Wechsel zur Rolle Router Agent über das Enrollment aufgebaut ([MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md)).

## 3. Enrollment

### 3.1 Voraussetzungen

- Ein berechtigter Benutzer legt im Controller den Router an (erwartete Router-UUID, Name, Site, Tenant) und erzeugt ein
  **Bootstrap-Token**: einmalig, Standard-TTL 24 h (konfigurierbar, Vorschlag max. 7 Tage), gebunden an genau diese Router-UUID,
  in der DB nur als SHA-256-Hash gespeichert, Erzeugung und Nutzung sind Audit-Ereignisse.
- Auf dem Router werden Controller-Adresse, Bootstrap-Token und der **Fingerprint der Controller-Root-CA** übergeben
  (`rp-installer` bzw. `rpctl agent enroll`). Der CA-Fingerprint verhindert, dass der erste Kontakt (Trust on First Use)
  durch einen Man-in-the-Middle abgefangen wird.

### 3.2 Ablauf

```mermaid
sequenceDiagram
  autonumber
  participant Op as Operator
  participant C as rp-controller
  participant A as rp-agent (Router)
  Op->>C: Router anlegen, Bootstrap-Token erzeugen (UUID-gebunden, TTL 24 h)
  C-->>Op: Token + CA-Fingerprint (einmalige Anzeige)
  Op->>A: rpctl agent enroll --controller … --token … --ca-fingerprint …
  A->>A: Schlüsselpaar ECDSA P-256 erzeugen (bleibt lokal, Datei 0600 rp-agent bzw. systemd-creds)
  A->>C: TLS 1.3 (Server-Auth) → CA-Kette gegen Fingerprint prüfen
  A->>C: Enroll(token, CSR[URI-SAN urn:rp:router:<uuid>], host_facts)
  C->>C: Token-Hash prüfen, Ablauf, Einmaligkeit, UUID in CSR == UUID des Tokens
  C->>C: optional: manuelle Freigabe (Fingerprint des CSR-Schlüssels anzeigen)
  C->>C: Zertifikat ausstellen (30 Tage), Seriennummer registrieren, Token invalidieren
  C-->>A: Zertifikat + CA-Kette + Bundle-Verifikationsschlüssel (Ed25519, kid)
  A->>A: Material persistieren, CA pinnen
  A->>C: mTLS-Verbindung (gRPC-Stream) mit neuem Zertifikat
  C->>C: Audit: router.enrolled
```

**Fehlerbehandlung:** Ungültiges, abgelaufenes oder bereits genutztes Token → generische Ablehnung (`enrollment.rejected`),
Audit-Ereignis, Rate-Limit pro Quell-IP. Eine zweite Enrollment-Anfrage für eine bereits aktive Router-UUID wird abgelehnt
(Wiederanmeldung siehe Abschnitt 6).

**Optionale manuelle Freigabe (Vorschlag):** Für Umgebungen mit hohem Schutzbedarf bleibt ein Enrollment im Zustand
`pending_approval`, bis ein Benutzer den angezeigten Schlüssel-Fingerprint mit der Ausgabe von `rpctl agent status` vergleicht und
bestätigt.

## 4. Rotation

| Objekt | Auslöser | Ablauf |
|---|---|---|
| Agent-Zertifikat | ab 2/3 der Laufzeit | Agent erzeugt **neues** Schlüsselpaar, sendet CSR über den bestehenden mTLS-Stream; Controller prüft, dass die UUID identisch ist und die alte Identität nicht gesperrt ist; altes Zertifikat bleibt bis zum Ablauf gültig. Scheitert die Erneuerung, wiederholt der Agent mit Backoff und meldet eine Warnung (Metrik `rp_agent_cert_expiry_seconds`). |
| Abgelaufenes Agent-Zertifikat | Router war > 30 Tage offline | Keine automatische Erneuerung möglich → Re-Enrollment mit neuem Bootstrap-Token. Routing ist davon nicht betroffen (P2). |
| Intermediate-CA | geplant vor Ablauf, oder bei Kompromittierung | Neue Intermediate ausstellen; Agents erhalten neue Kette über den Stream; Erneuerungen laufen über die neue Intermediate; alte bleibt bis zum Ablauf der letzten damit signierten Agent-Zertifikate (max. 30 Tage) gültig. |
| Bundle-Signaturschlüssel | jährlich (Vorschlag) oder bei Verdacht | Neuen Schlüssel an alle Agents verteilen (signiert mit altem Schlüssel), dann Umstellung; alter Schlüssel wird nach Bestätigung aller verbundenen Agents entfernt. Offline-Agents erhalten den neuen Schlüssel beim nächsten Verbinden. |
| Controller-Serverzertifikat | ab 2/3 der Laufzeit | automatisch; Agents prüfen gegen gepinnte CA, nicht gegen das Blatt-Zertifikat. |

## 5. Revocation

- **Sperrliste im Controller:** Gesperrte Zertifikats-Seriennummern und gesperrte Router-UUIDs. Die Prüfung erfolgt bei **jedem**
  Verbindungsaufbau und bei jeder Zertifikatserneuerung. Kein OCSP, kein CRL-Verteilpunkt – die kurze Laufzeit begrenzt die
  Gültigkeit gestohlener Zertifikate auf höchstens 30 Tage.
- **Aktive Verbindungen** eines gesperrten Agents werden sofort beendet.
- **Positivliste (Vorschlag):** Der Controller akzeptiert nur Seriennummern, die er selbst registriert hat. Ein mit gestohlenem
  Intermediate-Schlüssel ausgestelltes Zertifikat ist damit nicht nutzbar, solange die DB intakt ist (TM-022).
- Sperren ist ein Audit-Ereignis und erfordert `routers:write`-Rechte im Scope des Routers.
- **Wirkung auf den Router:** Keine. Der Router arbeitet mit der letzten confirmed-Revision weiter; er erhält nur keine neuen
  Konfigurationen mehr und kann nichts mehr melden.

## 6. Wiederanmeldung nach Verbindungsverlust

1. Verbindungsabbruch → Wiederverbindung mit exponentiellem Backoff (Start 1 s, max. 5 min, voller Jitter).
2. Neue mTLS-Verbindung mit dem vorhandenen Zertifikat; Controller prüft Sperrliste und Positivliste.
3. Der Agent sendet `Hello` mit Router-UUID, Agent-Version, Protokollversion, aktueller und zuletzt confirmed Revision samt Hash,
   Drift-Status und Outbox-Stand. Abweichungen zwischen Zertifikat-UUID und `Hello` → Abbruch + Audit.
4. **Parallele Sitzungen** derselben Identität: Die neuere Verbindung ersetzt die ältere; häufiger Wechsel (Vorschlag: > 3 in
   10 min von verschiedenen Quell-IPs) erzeugt einen Alarm „mögliche Identitätskopie" (TM-014).
5. Der Controller gleicht Revisionen ab, ohne automatisch zu überschreiben. Ausstehende Deployments werden nur mit passender
   `base_revision` zugestellt, sonst `conflict` ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md), Abschnitt 6.2).
6. Die Outbox (Audit, Ereignisse) wird in Reihenfolge übertragen; der Controller bestätigt per Sequenznummer.

## 7. Pinning

- Der Agent pinnt die **Controller-Root-CA** (Fingerprint aus dem Enrollment). System-CAs werden für 9443 nicht verwendet.
- Zusätzlich prüft der Agent den Servernamen gegen die konfigurierte Controller-Adresse.
- Ein CA-Wechsel (z. B. nach Kompromittierung) ist nur über einen vom alten Bundle-Signaturschlüssel signierten Übergang oder
  durch lokales Re-Enrollment (`rpctl`) möglich.

## 8. Signierte Konfigurations-Bundles und Replay-Schutz

### 8.1 Bundle-Inhalt (logisch)

| Feld | Zweck |
|---|---|
| `router_id` | Muss der eigenen UUID entsprechen |
| `revision` | Monotone Ganzzahl pro Router |
| `base_revision` | Grundlage (Optimistic Locking) |
| `content_hash` | SHA-256 über kanonisches JSON der Konfiguration |
| `operation` | `deploy`, `rollback`, `confirm`, `cancel` |
| `target_revision` | bei `rollback`: Ziel-Revision |
| `nonce` | 128 Bit Zufall, eindeutig pro Anweisung |
| `issued_at`, `expires_at` | Gültigkeitsfenster (Vorschlag 24 h; für Zustellung an Offline-Router erneuert der Controller die Signatur bei Zustellung) |
| `confirm_timeout` | bei Commit Confirmed |
| `kid`, `signature` | Ed25519 über die kanonische Serialisierung aller Felder |

Secrets sind im Bundle enthalten, aber zusätzlich verschlüsselt, sodass sie nur der Ziel-Agent entschlüsseln kann (Details:
[SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)).

### 8.2 Prüfungen im Agent (in dieser Reihenfolge)

1. Signatur gültig mit bekanntem `kid`.
2. `router_id` = eigene UUID.
3. Zeitfenster gültig (mit 5 min Toleranz).
4. `nonce` noch nicht gesehen (Nonce-Speicher in SQLite, Einträge werden nach `expires_at` gelöscht).
5. Bei `deploy`: `revision` > höchste bekannte Revision **und** `base_revision` = aktuelle Revision des Agents; sonst `conflict`.
6. Bei `rollback`: `target_revision` existiert lokal und ihr Hash stimmt.
7. Bei `confirm`: bezieht sich auf die aktuell `pending-confirm` befindliche Revision.
8. `content_hash` stimmt mit dem empfangenen Inhalt überein.
9. Erneute vollständige Validierung des Inhalts (Schema, Semantik, Capabilities) – der Agent vertraut der Controller-Validierung nicht blind.

Damit kann ein altes, gültig signiertes Bundle nicht erneut eingespielt werden (TM-080), auch nicht durch einen Angreifer, der
TLS umgangen hat.

## 9. Kompromittierter Agent

**Rechte des Agents im Controller:** Der Agent spricht eine eigene, minimale gRPC-Schnittstelle (nicht die REST-API). Jeder RPC
ist implizit auf die Router-UUID aus dem Zertifikat beschränkt:

| Darf | Darf nicht |
|---|---|
| eigene Revisionen, Deployments und Confirm-Anweisungen empfangen | Daten anderer Router, Kunden oder Tenants abfragen |
| eigenen Status, Drift, Capabilities, Audit, Ereignisse melden | Benutzer-, Rollen-, Token- oder PKI-Daten lesen |
| eigenes Zertifikat erneuern (gleiche UUID) | Zertifikate für andere UUIDs anfordern |
| Metriken mit eigenem Router-Label schreiben (Label wird vom Ingest erzwungen) | Metriken mit fremden Labels schreiben |

**Isolation bei Verdacht:**

1. Agent-Zertifikat und Router-UUID sperren (Abschnitt 5); aktive Verbindung wird getrennt.
2. Secrets, die der Router kannte (BGP-Passwörter, WireGuard-Keys des Routers und der Gegenstellen-Konfiguration, Webhook-/S3-Zugänge,
   falls vorhanden), werden als kompromittiert markiert; der Controller erzeugt eine Rotationsliste ([SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)).
3. Gemeldete Daten des Routers seit dem vermuteten Zeitpunkt werden als nicht vertrauenswürdig gekennzeichnet (TM-007).
4. Untersuchung, danach Neuinstallation (Abschnitt 11).

## 10. Diebstahl eines Routers

| Schritt | Maßnahme |
|---|---|
| 1 | Router-Identität im Controller sperren (Revocation). |
| 2 | Alle auf dem Router gespeicherten Secrets rotieren: BGP-Sitzungspasswörter mit Peers, WireGuard-Schlüssel (Gegenstellen entfernen den alten Public Key), ggf. TCP-AO-Schlüssel. |
| 3 | Präfixe/Announcements des Routers bei Upstreams prüfen (Missbrauch der BGP-Session mit gestohlenem Passwort). |
| 4 | Audit-Bericht: letzte Verbindung, letzte Revision, ausstehende Outbox-Daten. |
| 5 | Ersatzrouter über Backup-Restore mit Interface-Mapping (REQ-BKP-005) und **neuem** Enrollment (neue UUID oder neue Zertifikate für bestehende UUID nach Freigabe). |

Schutz der Daten auf dem gestohlenen Gerät: KEK über systemd-creds mit TPM2-Bindung, falls vorhanden; Empfehlung
Full-Disk-Encryption. Ohne TPM und ohne FDE sind Secrets und Agent-Schlüssel auslesbar (TM-110, Restrisiko).

## 11. Außerbetriebnahme, Rückgabe und Neuinstallation

**Geplante Außerbetriebnahme / Rückgabe (z. B. Leasing-Hardware, RMA):**

1. Router im Controller auf `decommissioning` setzen; letzte Konfiguration und Audit werden archiviert.
2. Identität sperren.
3. Lokal: `rpctl agent wipe` (Vorschlag) löscht Agent-Schlüssel, Zertifikate, SQLite-Datenbank, gerenderte Artefakte mit Secrets
   (FRR-, WireGuard-, keepalived-Konfigurationen der Plattform) und systemd-Credentials. Netzwerkzustand wird nur auf ausdrücklichen
   Wunsch zurückgebaut.
4. Für Datenträger mit sensiblen Daten: sicheres Löschen bzw. Vernichtung nach Betreiberrichtlinie (die Plattform kann Flash-Speicher nicht
   zuverlässig überschreiben).
5. Secrets, die nicht nachweislich nur lokal vorlagen, rotieren.

**Neuinstallation desselben Geräts:** Immer frisches Enrollment mit neuem Schlüsselpaar und neuem Bootstrap-Token. Eine alte, gesperrte
Identität wird nie wieder aktiviert (TM-112). Die bisherige Revisionshistorie kann dem neuen Router im Controller zugeordnet werden.

## 12. Tests (geplant)

| Test | Art |
|---|---|
| Enrollment mit abgelaufenem, wiederverwendetem, falsch gebundenem Token | Integration (gRPC) |
| CA-Fingerprint stimmt nicht → Abbruch vor Token-Übertragung | Integration |
| Verbindung mit gesperrtem Zertifikat, mit fremder UUID im `Hello` | Integration |
| Replay eines alten Bundles, falsche `router_id`, falsche Signatur, unbekannter `kid` | Unit + Integration |
| Zertifikatserneuerung bei 2/3 Laufzeit, Verhalten nach Ablauf | Integration (Zeitsteuerung) |
| Agent-RPCs mit Zugriffsversuch auf fremde Router-Daten | Integration (TM-002) |
| Controller-Ausfall: Routing läuft weiter, Wiederanmeldung mit Backoff | netns/E2E |
| Fuzzing der Bundle-Deserialisierung | Fuzz |

Details: [TEST_STRATEGY.md](../development/TEST_STRATEGY.md).
