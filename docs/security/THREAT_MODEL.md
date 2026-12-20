# Threat Model

> **Status:** Entwurf (Phase 0). Basiert auf den ADRs 0008, 0009, 0013, 0018, 0020, 0021 und 0023 (alle `Proposed`).
> **Maßgebliche Quellen:** [SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md) (Vertrauensgrenzen TB1–TB4),
> [DECISIONS.md](../memory/DECISIONS.md), [REQUIREMENTS.md](../REQUIREMENTS.md) (REQ-SEC-022).
> **Pflege:** Dieses Dokument ist ein lebendes Artefakt. Es wird mit jeder Phase und bei jeder ADR-Änderung überprüft (Abschnitt 9).

Die Gegenmaßnahmen sind **geplant**, nicht implementiert. Kein Eintrag in diesem Dokument behauptet, dass eine
Maßnahme bereits wirksam oder getestet ist. Die Wirksamkeit wird ab Phase 1 durch die Tests aus
[TEST_STRATEGY.md](../development/TEST_STRATEGY.md) und in Phase 8 durch Security-Audit und Penetrationstest (M-8.1) belegt.

---

## 1. Methodik

1. **Systemzerlegung** entlang der Vertrauensgrenzen TB1–TB4 aus [SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md), ergänzt um
   die Integrations-, Lieferketten- und physische Grenze (TB-INT, TB-SC, TB-PHY), die dort nicht gezeichnet sind.
2. **STRIDE pro Vertrauensgrenze** (Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service,
   Elevation of Privilege). Jede Grenze wird gegen alle sechs Kategorien geprüft (Abschnitt 5).
3. **Szenariobasierte Analyse** der Pflichtszenarien (Abschnitt 6) – hier entstehen die meisten `TM-NNN`-Einträge.
4. **Bewertung** qualitativ mit Auswirkung × Wahrscheinlichkeit (Abschnitt 1.1). Eine quantitative Methode (z. B. CVSS
   für Findings) wird erst für konkrete Schwachstellen (`SF-NNN`) eingesetzt.
5. **Rückverfolgbarkeit:** Jede Bedrohung verweist auf Anforderungen (REQ-IDs). Gegenmaßnahmen werden in Phase 1+ zu
   Aufgaben `T-<Phase>.<NN>` und Tests.

### 1.1 Bewertungsskala

| Wert | Auswirkung (A) | Wahrscheinlichkeit (W) |
|---|---|---|
| 1 – gering | Kein Einfluss auf Verfügbarkeit des Routings, keine sensiblen Daten | Erfordert Insiderwissen **und** mehrere unabhängige Fehler |
| 2 – mittel | Einzelner Router/Kunde betroffen, Wiederherstellung ohne Datenverlust | Erfordert gezielten Angriff mit Vorbedingungen |
| 3 – hoch | Mehrere Router oder Kunden, Vertraulichkeitsverlust, Routing-Ausfall | Realistisch für motivierte Angreifer oder häufige Bedienfehler |
| 4 – kritisch | Kontrolle über die gesamte Flotte, mandantenübergreifender Datenabfluss, Internet-weite Wirkung (Route Leak) | Wiederkehrend beobachtet, automatisierbar |

Das **verbleibende Risiko** (niedrig / mittel / hoch) beschreibt die Einschätzung **nach** den geplanten Gegenmaßnahmen.
Alles, was nach Gegenmaßnahmen `hoch` bleibt, wird zusätzlich in [RISKS.md](../memory/RISKS.md) geführt.

## 2. Systemabgrenzung und Annahmen

### 2.1 Im Scope

`rp-controller` (inkl. Web-UI, REST-API, WebSocket, Integrationen), PostgreSQL/SQLite, `rp-agent`, `rp-helper`, `rpctl`,
`rp-installer`, `rp-updater`, die Agent-Controller-Kommunikation, die von der Plattform gerenderten Konfigurationen
(Netlink-Zustand, nftables-Tabellen `rp_*`, FRR, keepalived, conntrackd), Backups, Audit, Build- und Release-Kette.

### 2.2 Außerhalb des Scopes (aber als Abhängigkeit betrachtet)

Linux-Kernel, Distributionspakete (FRR, keepalived, conntrackd, nftables), Hypervisor, physische Rechenzentrumssicherheit,
der Identity Provider bei OIDC, TransFibre-Panel und NetBox als eigenständige Systeme, Netzwerke der Upstreams.

### 2.3 Annahmen

| ID | Annahme | Folge bei Verletzung |
|---|---|---|
| A-01 | Der Linux-Kernel und die Distributionspakete sind aktuell gepatcht; die Plattform übernimmt **keine** OS-Härtung außerhalb ihrer Komponenten. | Kernel-Exploits umgehen Privilege Separation vollständig. |
| A-02 | `root` auf einem Router ist vertrauenswürdig. Wer root ist, kontrolliert den Router (die Plattform kann das nicht verhindern, nur protokollieren). | Lokale Manipulationen sind möglich; Drift Detection und Audit-Weiterleitung machen sie sichtbar. |
| A-03 | Die Controller-Host-Umgebung (OS, Container-Runtime, DB-Server) wird vom Betreiber gehärtet und ist nicht öffentlich administrierbar. | Kompromittierung des Controllers (Abschnitt 6.3). |
| A-04 | Systemzeit ist per NTP/NTS halbwegs korrekt (Abweichung < 5 min). | Zertifikats-, Token- und Replay-Prüfungen schlagen fehl oder werden schwächer. Gegenmaßnahme: Revisionszähler statt Zeit als primärer Replay-Schutz. |
| A-05 | Der Betreiber hält den Management-Zugang (8443) nicht ungefiltert im Internet; Management-IP-Allowlists werden genutzt (REQ-SEC-010). | Höhere Angriffsfläche für Brute Force und Pre-Auth-Schwachstellen. |
| A-06 | Kryptografische Primitive der Go-Standardbibliothek (TLS 1.3, Ed25519, AES-GCM, SHA-256) sind korrekt implementiert. | Außerhalb unseres Einflusses; Abhängigkeits-Updates schnell einspielen. |
| A-07 | Signaturschlüssel für Releases werden offline oder in HSM/KMS verwahrt ([OQ-013](../memory/OPEN_QUESTIONS.md#oq-013)). | Supply-Chain-Kompromittierung (Abschnitt 6.6). |

## 3. Assets

| ID | Asset | Schutzziel (C/I/A) | Ort |
|---|---|---|---|
| AS-01 | **Routing- und Weiterleitungsverfügbarkeit** der verwalteten Router | A, I | Kernel, FRR, keepalived |
| AS-02 | Konfigurationsrevisionen und Candidate-Konfigurationen | I, C | PostgreSQL, Agent-SQLite |
| AS-03 | Secrets in Konfigurationen (BGP-MD5/TCP-AO, WireGuard-Private-Keys, Webhook-Secrets, S3-Zugänge) | C | verschlüsselt in DB, gerenderte Artefakte auf dem Router |
| AS-04 | Controller-CA (Intermediate), Bundle-Signaturschlüssel (Ed25519), Audit-Checkpoint-Schlüssel | C, I | Controller |
| AS-05 | Agent-Privatschlüssel und -Zertifikat | C, I | Router |
| AS-06 | Benutzerkonten, Passwort-Hashes, TOTP-Seeds, WebAuthn-Credentials, Sessions, API-Tokens | C, I | Controller-DB |
| AS-07 | Audit-Log (Controller und Router) | I, A | DB, Agent-SQLite, Syslog-Ziel |
| AS-08 | Backups (Konfiguration, Datenbank) | C, I, A | lokal, S3-Ziel |
| AS-09 | Mandantendaten (Kunden, Services, Präfixe, Traffic-Statistiken) | C | Controller, VictoriaMetrics |
| AS-10 | Release-Artefakte, APT-Repository, Container-Images, Signaturschlüssel | I | CI, Repository-Server |
| AS-11 | Management-Zugang zum Router (SSH, Konsole, Management-Interface) | A | Router |
| AS-12 | Präfix- und ASN-Reputation des Betreibers (keine Route Leaks/Hijacks) | I | extern (Internet-Routing) |

## 4. Akteure und Angreiferprofile

| ID | Akteur | Legitime Rechte | Motivation / Fähigkeit als Angreifer |
|---|---|---|---|
| AK-01 | Externer, nicht authentifizierter Angreifer | keine | Scannt 8443/9443, Credential Stuffing, Ausnutzung von Pre-Auth-Fehlern. Automatisiert, breit. |
| AK-02 | Authentifizierter Kunde (`customer`) | eigene Ressourcen lesen, begrenzte Self-Service-Aktionen | Zugriff auf fremde Kundendaten (IDOR), Eskalation zu Betreiberrechten, Manipulation eigener Ressourcen über Limits hinaus. |
| AK-03 | Interner Benutzer mit eingeschränkter Rolle (`support`, `monitoring`, `network_engineer`) | rollenabhängig | Rechteausweitung, Umgehung des Vier-Augen-Prinzips, Neugier. |
| AK-04 | Böswilliger oder kompromittierter Administrator (`super_admin`, `network_admin`) | weitreichend | Sabotage, Datenabfluss, Spurenverwischung. Stärkster interner Akteur. |
| AK-05 | Angreifer mit Kontrolle über einen Router (root oder `rp-agent`) | – | Seitwärtsbewegung zum Controller und zu anderen Routern, Datenabfluss von Secrets. |
| AK-06 | Angreifer im Netzwerkpfad Agent↔Controller (Upstream, kompromittiertes Transit-Netz) | – | MitM, Replay, Downgrade, DoS. |
| AK-07 | Kompromittierte Integration (TransFibre-Panel, NetBox, Webhook-Empfänger, IdP) | Service-Account-Rechte | Missbrauch der Automatisierungsrechte, Einschleusen manipulierter Daten. |
| AK-08 | Supply-Chain-Angreifer | – | Manipulierte Abhängigkeiten, kompromittierte CI, gestohlene Signaturschlüssel, manipulierte Images. |
| AK-09 | Physischer Angreifer (Rechenzentrum, Transport, Entsorgung) | – | Diebstahl von Router-Hardware oder Datenträgern, Konsolenzugriff. |
| AK-10 | Fehlbedienung (kein Angreifer) | legitime Rechte | Lockout, Route Leak, Blackholing, offene Firewall durch Irrtum. Statistisch die häufigste Ursache für Ausfälle. |

## 5. Datenflüsse und Vertrauensgrenzen

```
                     TB-INT                                         TB-SC
 [TransFibre] [NetBox] [IdP/OIDC] [Webhook-Ziele] [S3]      [CI / APT-Repo / Registry]
       │         │         │            ▲           ▲                  │ signierte Pakete
       ▼         ▼         ▼            │           │                  ▼
 [Browser/API] ─HTTPS─▶ │TB1│ rp-controller ──SQL/TLS──▶ PostgreSQL       rp-updater / apt
                                    │  ▲ remote_write (Metriken)
                                 │TB2│ gRPC/mTLS 9443 (vom Agent ausgehend)
                                    ▼  │
 [Konsole/SSH] ─▶ rpctl ─│TB4│─▶ rp-agent ──helper.sock (SO_PEERCRED)──▶ │TB3│ rp-helper ─▶ Kernel/FRR/keepalived
                                    │
                               SQLite (Revisionen, Journal, Audit)          │TB-PHY│ Hardware, Datenträger, Konsole
```

| Datenfluss | Grenze | Inhalt | Schutz (geplant) |
|---|---|---|---|
| DF-01 Browser → Controller | TB1 | Login, Sessions, Konfigurationsänderungen | TLS, Session-Cookie `__Host-rp_session`, CSRF-Token, RBAC |
| DF-02 API-Client/Integration → Controller | TB1 / TB-INT | REST mit Bearer-Token `rpt_…` | TLS, Token-Scopes, Rate Limits, Idempotency-Key |
| DF-03 Controller → PostgreSQL | intern | alle persistenten Daten | TLS bzw. Unix-Socket, eigener DB-Benutzer, Secrets feldweise verschlüsselt |
| DF-04 Agent ↔ Controller | TB2 | Deployments (signierte Bundles), Status, Audit, Drift | mTLS (TLS 1.3), CA-Pinning, Revocation, Bundle-Signatur Ed25519, Revisionszähler |
| DF-05 Agent → Metrik-Ingest | TB2 | Metriken `rp_*` | Controller-TLS, Client-Zertifikat des Agents |
| DF-06 Agent → Helper | TB3 | typisierte Operationen (Protobuf) | Socket 0660 root:rp-agent, SO_PEERCRED, Revalidierung, Allowlists |
| DF-07 rpctl → Agent | TB4 | lokale Verwaltung, Notfallzugang | `agent.sock`, Gruppe `rp-admin`, lokales Audit |
| DF-08 Controller → Webhook-Ziele / S3 / Syslog | TB-INT | Ereignisse, Backups, Audit-Export | HMAC-Signatur, SSRF-Schutz, age-Verschlüsselung, TLS |
| DF-09 Controller ↔ TransFibre/NetBox | TB-INT | Kunden, Services, Präfixe | eingeschränkter Service-Account, Validierung, IPAM-Autorität pro Pool |
| DF-10 APT-Repo/Registry → Hosts | TB-SC | Pakete, Images | signiertes InRelease, `signed-by`, cosign-Verifikation |

### 5.1 STRIDE-Matrix pro Vertrauensgrenze

| Grenze | S | T | R | I | D | E |
|---|---|---|---|---|---|---|
| **TB1** Benutzer/Integration ↔ Controller | TM-010, TM-011, TM-012, TM-016 | TM-104, TM-083, TM-103 | TM-070, TM-074 | TM-060, TM-061, TM-062 | TM-090, TM-091 | TM-063, TM-013, TM-102 |
| **TB2** Controller ↔ Agent | TM-001, TM-014, TM-015 | TM-080, TM-081, TM-084 | TM-007 | TM-002, TM-003 | TM-008, TM-092, TM-093 | TM-002, TM-020 |
| **TB3** Agent ↔ Helper | TM-004 | TM-100, TM-101 | – (Helper-Ergebnisse werden vom Agent auditiert) | TM-005 | TM-094 | TM-004, TM-005, TM-100 |
| **TB4** lokaler Admin ↔ Agent | TM-006 | TM-073 | TM-073 | TM-006 | TM-095 | TM-006, TM-030 |
| **TB-INT** Integrationen | TM-120, TM-132 | TM-121, TM-130, TM-106 | TM-122 | TM-102, TM-105 | TM-096 | TM-120, TM-131 |
| **TB-SC** Lieferkette | TM-042 | TM-040, TM-041, TM-043, TM-045, TM-082 | TM-044 | – | – | TM-040 |
| **TB-PHY** Hardware | TM-111 | TM-112 | – | TM-110 | TM-113 | TM-111 |

## 6. Bedrohungskatalog

Spalten: **STRIDE** (S/T/R/I/D/E), **A** = Auswirkung 1–4, **W** = Wahrscheinlichkeit 1–4, **Rest** = verbleibendes Risiko.

### 6.1 Kompromittierter Router / kompromittierter Agent

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-001 | Angreifer mit root auf Router R1 nutzt das Agent-Zertifikat, um sich als **anderer** Router auszugeben. | Controller, PKI | S | 3 | 2 | Identität ausschließlich aus URI-SAN `urn:rp:router:<uuid>` des verifizierten Client-Zertifikats; Router-ID im Payload wird ignoriert bzw. muss übereinstimmen; Autorisierung pro Router-ID ([AGENT_SECURITY.md](AGENT_SECURITY.md)). | niedrig | REQ-MR-001, REQ-SEC-002 |
| TM-002 | Kompromittierter Agent ruft Controller-RPCs auf, die Daten anderer Router oder Mandanten liefern bzw. ändern (z. B. fremde Revisionen, Secrets, Bundles). | Controller (Agent-API) | E, I | 4 | 2 | Agent-API ist eine **eigene, minimale** Schnittstelle (nicht die REST-API); jeder RPC ist auf die eigene Router-ID beschränkt; keine Listen-/Such-RPCs über Router hinweg; Tests für Cross-Router-Zugriffe. | niedrig | REQ-IAM-003, REQ-SEC-001 |
| TM-003 | Kompromittierter Router legt alle **auf ihm** verwendeten Secrets offen (BGP-Passwörter, WireGuard-Keys). | Router | I | 3 | 2 | Secrets pro Router minimal (nur was dieser Router braucht); keine flottenweiten Shared Secrets; Rotationsprozess pro Secret ([SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)); Revocation des Agents. | mittel | REQ-SEC-013 |
| TM-004 | Lokaler Prozess (nicht `rp-agent`) spricht `helper.sock` an und lässt privilegierte Operationen ausführen. | rp-helper | S, E | 4 | 2 | Socket 0660 root:rp-agent; SO_PEERCRED-Prüfung auf UID `rp-agent`; kein Fallback; Audit jeder abgelehnten Verbindung ([PRIVILEGE_SEPARATION.md](PRIVILEGE_SEPARATION.md)). | niedrig | REQ-SEC-020 |
| TM-005 | Kompromittierter `rp-agent` lässt den Helper beliebige Systemdateien lesen (z. B. `/etc/shadow`) über Operationen mit Pfadparametern. | rp-helper | I, E | 4 | 2 | Kein Operationsparameter ist ein Pfad; Zielpfade sind im Helper fest kodiert; Operationen ohne Lese-Rückgabe von Dateiinhalten. | niedrig | REQ-SEC-020 |
| TM-006 | Lokaler Benutzer ohne `rp-admin` nutzt `rpctl` bzw. `agent.sock`, um Konfigurationen zu ändern oder Secrets zu lesen. | rp-agent | S, E | 3 | 2 | `agent.sock` 0660 rp-agent:rp-admin; SO_PEERCRED; Secrets auch lokal maskiert, Klartext nur mit expliziter Rechteprüfung; lokales Audit. | niedrig | REQ-SEC-021 |
| TM-007 | Kompromittierter Agent meldet gefälschten Status („confirmed", keine Drift), um Manipulationen zu verbergen. | Controller, Monitoring | R, T | 3 | 2 | Nicht vollständig verhinderbar (A-02). Abmilderung: unabhängige externe Überwachung (Upstream-BGP-Sicht, Erreichbarkeit), Revocation bei Verdacht, Neuinstallation nach Abschnitt [AGENT_SECURITY.md](AGENT_SECURITY.md). | mittel | REQ-MR-008 |
| TM-008 | Agent eines kompromittierten Routers überflutet den Controller mit Ereignissen/Metriken (DoS, Speicherauslastung). | Controller | D | 2 | 2 | Pro-Agent-Quoten (Nachrichtenrate, Größe, Serienanzahl), gRPC-Max-Message-Size, Backpressure; Isolation des Agents durch Sperre. | niedrig | REQ-SEC-011 |

### 6.2 Gestohlene Tokens, Sessions und Zertifikate

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-010 | Credential Stuffing / Brute Force gegen Login. | Controller (Auth) | S | 3 | 4 | Argon2id; Brute-Force-Schutz pro Konto und pro IP mit progressiver Verzögerung; 2FA; Management-IP-Allowlist ([AUTHENTICATION.md](AUTHENTICATION.md)). | niedrig | REQ-SEC-004, REQ-SEC-005, REQ-SEC-011 |
| TM-011 | Gestohlenes Session-Cookie (XSS, Malware auf Admin-Client). | Controller (Sessions) | S | 3 | 2 | HttpOnly/Secure/SameSite=Strict, `__Host-`-Präfix; strikte CSP; Idle 30 min / absolut 12 h; Re-Authentisierung für kritische Aktionen; Session-Widerruf, Liste aktiver Sessions. | mittel | REQ-SEC-008, REQ-SEC-012 |
| TM-012 | Gestohlenes API-Token (z. B. aus CI-Logs eines Kunden, Repo-Commit). | Controller (Tokens) | S | 3 | 3 | Präfix `rpt_` für Secret-Scanning; nur Hash gespeichert; Scopes und Ablaufdatum Pflicht; optionale IP-Bindung; `last_used`-Anzeige; sofortiger Widerruf. | mittel | REQ-SEC-009 |
| TM-013 | Rechteausweitung über ein Token mit zu breiten Scopes. | Controller (AuthZ) | E | 3 | 2 | Token-Rechte = Schnittmenge aus Token-Scopes und aktuellen Rechten des Besitzers; kein Token darf mehr als sein Ersteller; `super_admin`-Rechte nicht per Token vergebbar (Vorschlag). | niedrig | REQ-API-003 |
| TM-014 | Gestohlenes Agent-Zertifikat samt Schlüssel wird auf einem fremden System genutzt. | PKI | S | 3 | 2 | Kurze Laufzeit (30 Tage); Revocation bei Verdacht; Controller erkennt parallele Verbindungen derselben Identität und alarmiert; optional TPM-gebundener Schlüssel (später). | mittel | REQ-SEC-003 |
| TM-015 | Abgegriffenes Bootstrap-Token ermöglicht Enrollment eines fremden Geräts. | PKI (Enrollment) | S | 3 | 2 | Einmalig, TTL 24 h, an erwartete Router-ID gebunden, nur gehasht gespeichert; Enrollment-Audit; optional manuelle Freigabe des Enrollments mit Fingerprint-Vergleich. | niedrig | REQ-SEC-003 |
| TM-016 | Kompromittierter TOTP-Seed oder Wiederherstellungscode. | Controller (Auth) | S | 3 | 1 | Seeds verschlüsselt (Secrets-Mechanismus); Wiederherstellungscodes nur gehasht, einmalig; Passkeys als stärkerer Faktor. | niedrig | REQ-SEC-005 |

### 6.3 Kompromittierter Controller

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-020 | Angreifer mit Kontrolle über `rp-controller` verteilt bösartige Konfigurationen an die gesamte Flotte. | Controller, alle Router | E, T | 4 | 1 | Nicht vollständig verhinderbar (Controller ist autoritativ). Abmilderung: Bundle-Signaturschlüssel getrennt vom TLS-Schlüssel (später HSM/KMS möglich); Helper bietet nur typisierte Operationen (keine Shell → kein Root-Code auf Routern); Commit Confirmed; Rate-Limit für flottenweite Deployments (Vorschlag: max. N Router parallel); Vier-Augen für Massenänderungen; Audit-Weiterleitung an externes Syslog. | hoch | REQ-SEC-001, REQ-SEC-020, REQ-IAM-004 |
| TM-021 | Angreifer liest alle Secrets aus der Controller-DB. | Controller, DB | I | 4 | 2 | Feldweise Verschlüsselung mit DEK/KEK; KEK nicht in der DB; Datenbank-Dump allein reicht nicht. Bei Kontrolle über den laufenden Prozess sind Secrets dennoch zugänglich (Restrisiko). | mittel | REQ-SEC-013 |
| TM-022 | Angreifer stiehlt Intermediate-CA-Schlüssel und stellt Agent-Zertifikate aus. | PKI | S, E | 4 | 1 | Root-CA offline (optional); Intermediate-Rotation; neue Zertifikate werden im Controller registriert (Seriennummernliste) – unbekannte Seriennummern werden abgelehnt; Neuaufbau der PKI nach Notfallplan ([DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md)). | mittel | REQ-SEC-003 |
| TM-023 | Kompromittierte DB (ohne Controller-Prozess) manipuliert Rollen, Revisionen oder Audit. | DB | T, E | 4 | 1 | DB nur intern erreichbar; eigener DB-Benutzer mit minimalen Rechten (kein Superuser); Audit-Hash-Kette mit signierten Checkpoints macht Manipulation erkennbar; Revisionen tragen Inhalts-Hash und werden vom Controller signiert ausgeliefert. | mittel | REQ-SEC-015 |
| TM-024 | Ausfall/Kompromittierung des Controllers führt zum Routing-Ausfall. | Architektur | D | 4 | 1 | Router autonom mit letzter confirmed-Revision (P1/P2); kein Controller-Zugriff zur Laufzeit des Forwarding nötig. | niedrig | REQ-ARCH-006, REQ-ARCH-007 |

### 6.4 Fehlerhafte Konfigurationen

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-030 | **Management-Lockout:** Änderung an Management-Interface, Adressen, Routen oder Firewall trennt den Zugang. | Configuration Engine | D | 3 | 3 | Lockout-Analyse im Validator (aktueller Management-Pfad, Quell-IP der Session); Warnung + erzwungenes Commit Confirmed; Rückfallsicherung im Helper ([OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)); Management-Interface standardmäßig `external`; lokaler Notfallzugang. | niedrig | REQ-FW-010, REQ-INS-012, REQ-CFG-011 |
| TM-031 | **Route Leak:** eBGP-Session ohne oder mit zu offener Export-Policy kündigt Fremdpräfixe an. | FRR-Renderer | T | 4 | 3 | RFC-8212-Verhalten (ohne Export-Policy nichts exportieren); Validator-Warnungen für „permit any"; Maximum-Prefix auf Import; Vier-Augen für BGP-Export-Policies ([OQ-023](../memory/OPEN_QUESTIONS.md#oq-023)); Route-Leak-Tests im Labor. | mittel | REQ-RT-014, REQ-RT-008 |
| TM-032 | **Blackholing:** fehlerhafte statische Route, Blackhole-Route oder PBR-Regel verschluckt Kundenverkehr. | Configuration Engine | D | 3 | 3 | Semantische Validierung (Überlappung mit verbundenen Netzen, Default-Route-Änderungen als kritisch markiert); Dry Run und Diff; Commit Confirmed; Post-Apply-Verifikation mit Health Checks (Vorschlag). | mittel | REQ-CFG-005, REQ-CFG-008 |
| TM-033 | **Offene Firewall:** Default-Policy `accept`, versehentlich gelöschte Zone, NAT-Regel exponiert interne Dienste. | Firewall-Renderer | I, E | 3 | 3 | Default-Deny für Input; kritische Änderungen (Default-Policy, Management-Zone) mit Gefahrenhinweis und optional Vier-Augen; Diff hebt Policy-Wechsel hervor; Firewall-Tests. | mittel | REQ-FW-003, REQ-UI-011 |
| TM-034 | Plattform überschreibt fremde Konfiguration (fremde nftables-Tabellen, netplan, frr.conf) und unterbricht Dienste. | Agent, Installer | T, D | 3 | 2 | Nur eigene `rp_*`-Tabellen, nie `flush ruleset`; Interface Ownership; FRR-Übernahme nur nach Backup/Import; Installer sichert vorab. | niedrig | REQ-OS-008, REQ-FW-009, REQ-INS-005 |
| TM-035 | HA-Fehlkonfiguration führt zu Split-Brain und doppelter Ankündigung von Präfixen. | HA | D, T | 3 | 2 | Mehrfaches Tracking, Fencing per BGP-Withdraw/Prepend, Konfigurationssync in HA-Gruppe ([HIGH_AVAILABILITY.md](../architecture/HIGH_AVAILABILITY.md)). | mittel | REQ-HA-006 |

### 6.5 Replay- und Downgrade-Angriffe

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-080 | Wiedereinspielen eines alten, gültig signierten Konfigurations-Bundles (z. B. mit damals offener Firewall). | Agent | T | 3 | 2 | Bundle enthält Router-ID, Revision (monoton), `base_revision`, Nonce, Ausstellungszeit; Agent akzeptiert nur Revision > letzter gesehener Revision bzw. explizite Rollback-Anweisung mit eigener signierter Nonce ([AGENT_SECURITY.md](AGENT_SECURITY.md)). | niedrig | REQ-SEC-002 |
| TM-081 | TLS-Downgrade auf schwächere Versionen/Cipher. | TB2, TB1 | T | 3 | 1 | Nur TLS 1.3 auf 9443; TLS 1.2 auf 8443 nur, falls für Browser nötig, mit AEAD-Suites; keine Konfigurationsoption zum Absenken unter TLS 1.2. | niedrig | REQ-SEC-002 |
| TM-082 | Software-Downgrade auf eine verwundbare Paketversion über manipulierte Repository-Metadaten. | Updater, APT | T | 3 | 2 | APT prüft `Valid-Until` im InRelease; Updater verweigert Downgrades ohne explizite Bestätigung; Protokollversion zwischen Agent und Controller mit Mindestversion. | niedrig | REQ-SEC-016, REQ-UPD-006 |
| TM-083 | Replay von Webhook-Zustellungen beim Empfänger bzw. Replay von API-Requests. | Webhooks, API | T, I | 2 | 2 | HMAC über Zeitstempel + Body, Toleranzfenster 5 min, Delivery-ID; `Idempotency-Key` für POST. | niedrig | REQ-API-004, REQ-API-006 |
| TM-084 | Protokoll-Downgrade Agent↔Controller auf eine ältere API-Version mit bekannter Schwäche. | TB2 | T | 2 | 1 | Versionsaushandlung mit Mindestversion im Controller; abgekündigte Versionen werden abgelehnt (Kompatibilitätsfenster [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021)). | niedrig | REQ-UPD-005 |

### 6.6 Supply-Chain-Angriffe

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-040 | Bösartige oder kompromittierte Go-/npm-Abhängigkeit. | Build | T, E | 4 | 2 | `go.sum`, Lockfiles; Review neuer Abhängigkeiten; govulncheck, osv-scanner; minimale Abhängigkeiten im Helper; Dependabot/Renovate mit Review (Vorschlag). | mittel | REQ-SEC-017 |
| TM-041 | Kompromittierte CI-Pipeline (z. B. über PR aus Fork, manipulierte Action) schleust Code in Release-Artefakte. | CI | T | 4 | 2 | Actions per Commit-SHA gepinnt; minimale `GITHUB_TOKEN`-Rechte; Release-Jobs nur aus geschützten Tags/Branches; keine Secrets für Fork-PRs; SLSA-Provenance; reproduzierbare Builds soweit praktikabel. | mittel | REQ-SEC-017 |
| TM-042 | Diebstahl des APT-Repository-Signaturschlüssels oder cosign-Schlüssels. | Release | S | 4 | 1 | Schlüssel offline/HSM/KMS ([OQ-013](../memory/OPEN_QUESTIONS.md#oq-013)); getrennte Schlüssel pro Zweck; Schlüsselrotation und Widerrufsprozess dokumentiert ([RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md)); Transparenz-Log (Sigstore Rekor) für cosign. | mittel | REQ-SEC-016 |
| TM-043 | Manipuliertes Controller-Container-Image in der Registry. | Deployment | T | 4 | 2 | cosign-Signatur, Verifikation vor Deployment dokumentiert; Referenz per Digest statt Tag; non-root Image; SBOM je Image. | mittel | REQ-SEC-016, REQ-SEC-018 |
| TM-044 | Unbemerkte Abweichung zwischen Quellcode und Artefakt (kein Nachweis der Herkunft). | Release | R | 3 | 2 | SBOM (SPDX/CycloneDX), Provenance-Attestierung, Release-Checkliste ([SECURITY_CHECKLIST.md](SECURITY_CHECKLIST.md)). | niedrig | REQ-SEC-017 |
| TM-045 | Manipulierte Distributionspakete (FRR, keepalived) aus Drittquellen. | PAL, Installer | T | 4 | 1 | Nur Distributions-Repos oder offizielle Upstream-Repos mit `signed-by`; Installer prüft Paketquellen (REQ-INS-004). | niedrig | REQ-INS-004 |

### 6.7 Mandantenüberschreitung

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-060 | **IDOR:** Kunde ruft `/api/v1/…/{id}` mit fremder ID auf. | API | I | 4 | 3 | Mandantenfilter in jeder Abfrage (Service-Layer), nicht nur im Handler; nicht ratbare UUIDs (keine Sicherheitsmaßnahme allein); 404 statt 403 bei fremden Ressourcen; PostgreSQL RLS als Defense-in-Depth (Vorschlag); automatisierte Cross-Tenant-Tests für jeden Endpunkt ([AUTHORIZATION.md](AUTHORIZATION.md)). | niedrig | REQ-IAM-003 |
| TM-061 | **Cross-Tenant-Referenz in Konfiguration:** Kunde A referenziert in eigener Firewall-/NAT-/Routing-Konfiguration ein Objekt (Präfix, Adressgruppe, VRF, Tunnel) von Kunde B. | Configuration Engine | I, E | 4 | 2 | Referenzvalidierung prüft Besitz (ADR-0023); Referenzen nur innerhalb desselben Tenants bzw. auf explizit freigegebene gemeinsame Objekte; Präfix-Besitz gegen IPAM geprüft. | niedrig | REQ-IAM-003, REQ-INT-003 |
| TM-062 | Kunde erhält über Fehlermeldungen, Suche, Metriken oder WebSocket-Abonnements Daten anderer Mandanten. | API, WebSocket, Monitoring | I | 3 | 2 | Gleiche Autorisierung für Suche, Aggregationen, WebSocket-Abonnements und Metrikabfragen; Metrik-Labels mit Tenant-ID, Abfragen serverseitig gefiltert; generische Fehlermeldungen. | mittel | REQ-IAM-003, REQ-MON-008 |
| TM-063 | Kunde verschafft sich Zugriff auf Management-Infrastruktur (Router-Shell, Controller-Admin). | AuthZ | E | 4 | 1 | Rolle `customer` hat keine Rechte auf Router-Objekte jenseits eigener Services; keine Rollenänderung durch Kunden. | niedrig | REQ-IAM-003 |

### 6.8 Insider- und Admin-Missbrauch

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-070 | Administrator führt eine schädliche Änderung durch und bestreitet sie. | Audit | R | 3 | 2 | Persönliche Konten (keine geteilten Admin-Konten); Audit mit Akteur, Request-ID, Quell-IP; Hash-Kette + signierte Checkpoints; Export an externes Syslog außerhalb des Admin-Zugriffs. | niedrig | REQ-SEC-015 |
| TM-074 | Approver gibt eigene Änderung frei bzw. zwei Konten derselben Person umgehen das Vier-Augen-Prinzip. | Change Management | E | 3 | 2 | Regel „niemand gibt eigene Änderungen frei" (Prüfung auf Ersteller **und** jeden Bearbeiter); Organisationsrichtlinie gegen Mehrfachkonten; Audit. | mittel | REQ-IAM-004 |
| TM-075 | `super_admin` deaktiviert Audit, Vier-Augen oder 2FA-Pflicht, um Spuren zu vermeiden. | Controller | T, R | 3 | 2 | Sicherheitsrelevante Einstellungsänderungen sind selbst Audit-Ereignisse und optional Vier-Augen-pflichtig; Audit-Engine lässt sich nicht abschalten. | mittel | REQ-SEC-015, REQ-SEC-023 |
| TM-076 | Admin exportiert Secrets im Klartext. | Secrets | I | 3 | 2 | Klartextanzeige nur mit eigener Berechtigung, Re-Authentisierung und Audit; Standard maskiert. | mittel | REQ-SEC-013 |

### 6.9 Manipulation des Audit-Logs

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-071 | Löschen oder Ändern von Audit-Einträgen in der DB. | Audit Engine | T, R | 3 | 2 | Hash-Kette (SHA-256, `prev_hash`), signierte Checkpoints (Ed25519), DB-Benutzer ohne UPDATE/DELETE auf Audit-Tabelle; `rpctl audit verify` ([AUDIT_LOGGING.md](AUDIT_LOGGING.md)). | niedrig | REQ-SEC-015 |
| TM-072 | Abgeschnittenes Log („Truncation") – die letzten Einträge fehlen, Kette bleibt in sich konsistent. | Audit Engine | T | 3 | 2 | Signierte Checkpoints mit Sequenznummer und externer Ablage (Syslog-Export); Lücken zwischen exportiertem und lokalem Stand werden erkannt. | mittel | REQ-SEC-015 |
| TM-073 | root auf Router manipuliert lokales Audit vor Weiterleitung. | Agent | T, R | 2 | 2 | Gemäß A-02 nicht verhinderbar; zeitnahe Weiterleitung via Outbox; Kettenbruch wird beim Controller erkannt. | mittel | REQ-SEC-015 |

### 6.10 Denial of Service

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-090 | Request-Flut auf 8443 (Login, teure Abfragen, große Uploads). | Controller | D | 2 | 3 | Rate Limits pro IP/Token; Request-Größenlimits; Timeouts; Pagination-Limits; Argon2id-Parallelität begrenzt (Semaphore), damit Login-Flut nicht den Speicher erschöpft. | niedrig | REQ-SEC-011 |
| TM-091 | WebSocket-Abonnements erschöpfen Ressourcen. | Controller | D | 2 | 2 | Max. Verbindungen pro Session, max. Abonnements, Server-seitige Drosselung. | niedrig | REQ-API-007 |
| TM-092 | Verbindungsflut auf 9443 ohne gültiges Zertifikat. | Controller | D | 2 | 3 | TLS-Handshake-Rate-Limit; frühe Ablehnung; Port nur aus Router-Netzen erreichbar (Betreiber-Firewall). | niedrig | REQ-SEC-011 |
| TM-093 | Controller überlastet einen Agent (zu große Bundles, zu viele Live-Abfragen). | Agent | D | 2 | 1 | Größenlimits für Bundles; Live-Abfragen begrenzt und mit niedriger Priorität; Agent-Ressourcenlimits (systemd `MemoryMax`, `CPUQuota`). Routing bleibt unberührt (Kernel). | niedrig | REQ-ARCH-006 |
| TM-094 | Agent überflutet Helper mit Operationen. | rp-helper | D | 2 | 1 | Serialisierte Verarbeitung, Warteschlangenlimit, Timeouts pro Operation. | niedrig | REQ-SEC-020 |
| TM-095 | Lokale Outbox/SQLite füllt den Datenträger bei längerem Controller-Ausfall. | Agent | D | 2 | 2 | Größenlimit der Outbox mit definierter Verwerfungsstrategie (Metriken zuerst, Audit zuletzt, mit Lückenmarker). | niedrig | REQ-MR-007 |
| TM-096 | Integration (Panel/NetBox) sendet Massenänderungen und blockiert Jobs. | Controller | D | 2 | 2 | Quoten pro Service-Account, Job-Warteschlange mit Fairness. | niedrig | REQ-INT-004 |

### 6.11 SSRF und Command Injection

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-102 | **SSRF:** Webhook-URL, S3-Endpunkt, NetBox-/TransFibre-URL, OIDC-Discovery oder RPKI-Validator zeigt auf interne Adressen (Metadaten-Dienst, DB, Loopback, Router-Management). | Controller | I, E | 3 | 3 | Ausgehende Verbindungen über einen zentralen HTTP-Client mit Ziel-Prüfung **nach** DNS-Auflösung (Blockliste Loopback, Link-Local, RFC 1918/ULA standardmäßig, konfigurierbare Allowlist); keine Redirects auf andere Hosts; nur `https`; Antworten nicht an Benutzer zurückgespiegelt; Timeouts und Größenlimits. | niedrig | REQ-SEC-012 |
| TM-100 | **Command Injection über Interface-Namen:** Name wie `eth0; rm -rf /` oder `-o` gelangt in einen Programmaufruf. | Helper, Renderer | T, E | 4 | 2 | Netlink statt Shell (ADR-0006); Interface-Namen-Regex `^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,14}$` (max. 15 Byte, IFNAMSIZ) im Modell **und** erneut im Helper; externe Programme nur via argv ohne Shell; `--` vor Argumenten wo unterstützt ([PRIVILEGE_SEPARATION.md](PRIVILEGE_SEPARATION.md)). | niedrig | REQ-SEC-019 |
| TM-101 | **Injection über Beschreibungen/Freitext** (Interface-Alias, BGP-Neighbor-Description, Firewall-Kommentare) in frr.conf, keepalived.conf oder nftables-Rulesets (Zeilenumbruch erzeugt neue Direktive). | Renderer | T, E | 4 | 2 | Freitextfelder: druckbare UTF-8 ohne Steuerzeichen, kein `\n`/`\r`/`\0`, Längenlimit; kontextspezifisches Escaping/Quoting pro Renderer; nftables bevorzugt über JSON/Netlink statt Textsyntax; Fuzzing der Renderer. | niedrig | REQ-SEC-012, REQ-SEC-019 |
| TM-103 | XSS über gespeicherte Freitexte in der Web-UI. | Web-UI | T, I | 3 | 2 | React-Escaping, kein `dangerouslySetInnerHTML`; strikte CSP ohne `unsafe-inline`; Trusted Types (Vorschlag). | niedrig | REQ-SEC-012 |
| TM-104 | SQL Injection über Filter-/Sortierparameter. | API | T, I | 4 | 1 | Parametrisierte Abfragen; Filter- und Sortierfelder nur aus Allowlist pro Ressource. | niedrig | REQ-SEC-012 |

### 6.12 Backup-Diebstahl und physischer Zugriff

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-105 | Diebstahl von Backups aus S3/lokalem Speicher legt Konfigurationen und Secrets offen. | Backup Engine | I | 4 | 2 | age-Verschlüsselung (X25519) vor Upload; Secrets im Backup zusätzlich feldweise verschlüsselt; Empfängerschlüssel getrennt vom Controller; S3-Zugang nur mit Schreibrecht (kein List/Delete, Vorschlag) ([SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)). | niedrig | REQ-SEC-014, REQ-BKP-003 |
| TM-106 | Manipuliertes Backup wird zurückgespielt. | Backup Engine | T | 3 | 1 | Signatur/MAC über Backup-Manifest; Restore validiert Schema und Signatur; Restore ist Audit-Ereignis. | niedrig | REQ-BKP-006 |
| TM-110 | Physischer Zugriff auf Router: Auslesen der Datenträger (Agent-Key, Secrets, SQLite). | Router | I | 3 | 2 | KEK über systemd-creds, an TPM2 gebunden falls vorhanden; Full-Disk-Encryption als Betreiberempfehlung; Revocation nach Diebstahl ([AGENT_SECURITY.md](AGENT_SECURITY.md)). Ohne TPM liegt der Schlüssel auf der Platte (Restrisiko). | mittel | REQ-SEC-013 |
| TM-111 | Konsolenzugriff (Single-User-Modus, Boot-Manipulation) ergibt root. | Router | S, E | 4 | 1 | Außerhalb des Plattform-Scopes (A-02); Betreiberempfehlungen: Secure Boot, BIOS/Bootloader-Passwort, abgeschlossene Racks. | mittel | – |
| TM-112 | Manipulierter Router wird zurück ins Netz gebracht (Hardware-Implantat). | Router | T | 4 | 1 | Neuinstallation und Neu-Enrollment nach Rückgabe; alte Identität bleibt gesperrt. | mittel | REQ-SEC-003 |
| TM-113 | Diebstahl/Abschalten des Routers verursacht Ausfall. | Router | D | 3 | 1 | HA-Gruppen; Alarmierung bei Offline. | niedrig | REQ-HA-001 |

### 6.13 Kompromittiertes TransFibre-Panel

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-120 | Angreifer mit Panel-Kontrolle nutzt den Service-Account für flottenweite Änderungen. | Controller | S, E | 4 | 2 | Service-Account mit Rolle `api_service`, nur produktbezogene Scopes, nur eigene `managed_by`-Ressourcen änderbar; keine Rechte auf Benutzer, Rollen, PKI, globale Policies, Management-Interfaces ([TRANSFIBRE_INTEGRATION.md](../api/TRANSFIBRE_INTEGRATION.md)). | mittel | REQ-INT-004 |
| TM-121 | Panel provisioniert Präfixe/ASNs, die dem Kunden nicht gehören (Hijack, Route Leak). | Configuration Engine | T | 4 | 2 | Präfix-Besitz-Validierung gegen IPAM/Ressourcenbesitz; RPKI-/IRR-Prüfung als Validator-Hinweis (Vorschlag); Export-Policies bleiben betreiberseitig. | mittel | REQ-RT-014, REQ-INT-003 |
| TM-122 | Panel-Aktionen sind nicht dem auslösenden Panel-Benutzer zuordenbar. | Audit | R | 2 | 2 | Audit speichert Service-Account **und** übermittelte externe Akteur-Referenz (als nicht verifizierte Angabe markiert). | niedrig | REQ-API-011 |

### 6.14 Kompromittiertes NetBox

| ID | Bedrohung | Komponente | STRIDE | A | W | Gegenmaßnahmen | Rest | REQ |
|---|---|---|---|---|---|---|---|---|
| TM-130 | Manipulierte NetBox-Daten (Präfixe, IPs, Zuordnungen) werden in Konfigurationen übernommen. | IPAM-Sync | T | 3 | 2 | NetBox-Daten erzeugen nur **Candidates**, nie direkte Commits; Diff und Freigabe erforderlich; Plausibilitätsprüfung (Präfix-Pool-Grenzen); eindeutige IPAM-Autorität pro Pool ([OQ-009](../memory/OPEN_QUESTIONS.md#oq-009)). | mittel | REQ-INT-005 |
| TM-131 | NetBox-Token im Controller hat Schreibrechte und wird zum Angriff auf NetBox missbraucht. | Integration | E | 2 | 2 | Getrennte Tokens für Lesen/Schreiben, minimale Rechte, Verschlüsselung als Secret. | niedrig | REQ-SEC-013 |
| TM-132 | NetBox-Webhooks werden gefälscht. | Integration | S | 2 | 2 | HMAC-Prüfung; Webhook löst nur Neuabgleich aus (Pull), keine Übernahme des Payloads. | niedrig | REQ-INT-005 |

## 7. Wichtigste Restrisiken (Zusammenfassung)

| Rang | Restrisiko | Bezug | Weiteres Vorgehen |
|---|---|---|---|
| 1 | Ein vollständig kompromittierter Controller kann schädliche (aber typisierte) Konfigurationen an alle Router verteilen. | TM-020 | Evaluierung in Phase 6: Rate-Limits für flottenweite Deployments, Vier-Augen für Massenänderungen, Signaturschlüssel im KMS/HSM, optional zweite Signatur für kritische Änderungsklassen. |
| 2 | Route Leaks durch Bedienfehler bleiben trotz RFC-8212-Verhalten möglich, wenn die Export-Policy zu weit ist. | TM-031 | Validator-Heuristiken, Laborpflichttests (M-4.1), Vier-Augen ([OQ-023](../memory/OPEN_QUESTIONS.md#oq-023)). |
| 3 | Lieferkette (Abhängigkeiten, CI, Signaturschlüssel). | TM-040 – TM-043 | Klärung [OQ-013](../memory/OPEN_QUESTIONS.md#oq-013) bis G-1; Härtung der CI in M-1.1. |
| 4 | Router ohne TPM: Secrets und Agent-Schlüssel bei physischem Zugriff lesbar. | TM-110 | Betreiberempfehlung FDE; Revocation-Prozess. |
| 5 | Admin-Missbrauch ist nur nachweisbar, nicht verhinderbar. | TM-070 – TM-076 | Externer Audit-Export, Vier-Augen für Sicherheitseinstellungen. |

## 8. Bezug zu anderen Dokumenten

| Thema | Dokument |
|---|---|
| Authentifizierung | [AUTHENTICATION.md](AUTHENTICATION.md) |
| Autorisierung, Mandanten, Vier-Augen | [AUTHORIZATION.md](AUTHORIZATION.md) |
| Agent-PKI, Enrollment, Replay-Schutz | [AGENT_SECURITY.md](AGENT_SECURITY.md) |
| Helper, Prozessmodell, systemd-Hardening | [PRIVILEGE_SEPARATION.md](PRIVILEGE_SEPARATION.md) |
| Secrets, Backups | [SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md) |
| Audit | [AUDIT_LOGGING.md](AUDIT_LOGGING.md) |
| Prüflisten | [SECURITY_CHECKLIST.md](SECURITY_CHECKLIST.md) |
| Risikoregister des Projekts | [RISKS.md](../memory/RISKS.md) |

## 9. Pflegeprozess

| Auslöser | Aktion | Verantwortlich |
|---|---|---|
| Neuer oder geänderter ADR | Betroffene Vertrauensgrenzen und Szenarien prüfen; neue `TM`-Einträge anlegen; STRIDE-Matrix aktualisieren. Der ADR-Abschnitt „Sicherheitsauswirkungen" verweist auf die TM-IDs. | Autor des ADR |
| Abschluss jeder Phase (vor G-n) | Vollständiges Review: neue Komponenten/Datenflüsse, Status der Gegenmaßnahmen (geplant → umgesetzt → getestet), Neubewertung der Restrisiken. Ergebnis im Phasenbericht. | Projektteam, Freigabe durch Projektinhaber |
| Neue externe Integration oder neuer Port | Datenfluss in Abschnitt 5 ergänzen; SSRF-/AuthZ-Bewertung. | Autor der Änderung |
| Sicherheitsvorfall oder gemeldete Schwachstelle (`SF-NNN`) | Ursache auf fehlende/unwirksame Bedrohung prüfen; Eintrag ergänzen. | Security-Verantwortlicher |
| Penetrationstest (M-8.1) | Findings den TM-IDs zuordnen; Restrisiken anpassen. | Projektteam |

**Regeln:** TM-IDs werden nie wiederverwendet (C-004). Erledigte oder entfallene Bedrohungen bleiben mit Vermerk stehen.
Eine Gegenmaßnahme gilt erst als wirksam, wenn ein Test sie belegt (C-006); bis dahin heißt sie „geplant".
Neue IDs werden als nächste freie Nummer vergeben; die Nummer selbst trägt keine Bedeutung (die Zuordnung zum Szenario ergibt sich aus dem Abschnitt).

## 10. Offene Punkte

- Detaillierung des Mandantenmodells beeinflusst TM-060 – TM-063: [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014).
- Umsetzung der Commit-Confirmed-Rückfallsicherung (TM-030): [OQ-006](../memory/OPEN_QUESTIONS.md#oq-006).
- Verwahrung der Signaturschlüssel (TM-042): [OQ-013](../memory/OPEN_QUESTIONS.md#oq-013).
- Schnittstelle des TransFibre-Panels (TM-120 – TM-122): [OQ-018](../memory/OPEN_QUESTIONS.md#oq-018).
- Lokaler Notfallzugang (TM-006, TM-030): [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020).
