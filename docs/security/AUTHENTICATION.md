# Authentifizierung

> **Status:** Entwurf (Phase 0). Alle Festlegungen sind Vorschläge und `Proposed`, bis der Projektinhaber sie freigibt.
> **Maßgebliche Quellen:** [DECISIONS.md](../memory/DECISIONS.md), [REQUIREMENTS.md](../REQUIREMENTS.md) (REQ-SEC-004 … REQ-SEC-011, REQ-SEC-021, REQ-SEC-023, REQ-INS-008),
> [THREAT_MODEL.md](THREAT_MODEL.md) (TM-010 … TM-016).
> **Umsetzung:** M-1.4 (Passwort, TOTP, Sessions, Tokens, Notfallzugang), M-6.1 (Passkeys, OIDC).

Dieses Dokument beschreibt, **wer** sich wie am Controller (Web-UI, REST-API, WebSocket) und lokal am Router anmeldet.
Rechte nach der Anmeldung: [AUTHORIZATION.md](AUTHORIZATION.md). Maschinenidentitäten der Agents: [AGENT_SECURITY.md](AGENT_SECURITY.md).

## 1. Überblick der Verfahren

| Verfahren | Zweck | Phase | Anforderung |
|---|---|---|---|
| Passwort (Argon2id) + TOTP | Lokale Konten, Standardverfahren | 1 | REQ-SEC-004, REQ-SEC-005 |
| Passkeys / WebAuthn | Phishing-resistenter Faktor oder passwortlose Anmeldung | 6 | REQ-SEC-006 |
| OIDC | Anbindung eines Unternehmens-IdP | 6 | REQ-SEC-007 |
| Session-Cookie | Web-UI nach erfolgreicher Anmeldung | 1 | REQ-SEC-008 |
| API-Token (`rpt_…`) | Automatisierung, Integrationen | 1 | REQ-SEC-009 |
| Lokaler Zugang über `rpctl` | Notfall und Standalone ohne Web-UI | 1 | REQ-SEC-021 |

Grundsätze: Es gibt **keine** Standardkonten und **keine** Standardpasswörter (REQ-SEC-023). Alle Authentifizierungsereignisse
sind Audit-Ereignisse ([AUDIT_LOGGING.md](AUDIT_LOGGING.md)). Fehlermeldungen unterscheiden nicht zwischen „Benutzer unbekannt"
und „Passwort falsch".

## 2. Passwörter

### 2.1 Speicherung mit Argon2id

| Parameter | Mindestwert | Vorschlag Zielwert | Hinweis |
|---|---|---|---|
| Algorithmus | Argon2id (RFC 9106) | – | Go: `golang.org/x/crypto/argon2` |
| Speicher `m` | 19 MiB (19456 KiB) | 64 MiB, per Benchmark auf Referenzhardware zu bestätigen | OWASP Password Storage Cheat Sheet, Recherchestand 2026-12, nicht verifiziert |
| Iterationen `t` | 2 | 3 | – |
| Parallelität `p` | 1 | 1 | Parallelität kommt aus gleichzeitigen Logins, nicht aus einem Hash |
| Salt | 16 Byte aus `crypto/rand` | – | pro Hash neu |
| Ausgabelänge | 32 Byte | – | – |
| Format | PHC-String `$argon2id$v=19$m=…,t=…,p=…$salt$hash` | – | Parameter werden mit dem Hash gespeichert |

**Zielparameter per Benchmark:** Ein Hash soll auf der kleinsten unterstützten Controller-Hardware etwa 100–300 ms dauern
(Vorschlag). Der Benchmark läuft im Installer bzw. bei der Ersteinrichtung und schreibt die Parameter in die Konfiguration;
er darf die Mindestwerte nicht unterschreiten.

**Ressourcenschutz:** Gleichzeitige Argon2id-Berechnungen werden per Semaphore begrenzt (z. B. `2 × CPU-Kerne`), damit eine
Login-Flut den Speicher nicht erschöpft (TM-090). Überschreitet die Warteschlange ein Limit, antwortet der Controller mit `429`.

**Rehash-Strategie:** Nach einer erfolgreichen Anmeldung vergleicht der Controller die im PHC-String gespeicherten Parameter
mit den aktuellen Zielparametern. Sind sie schwächer, wird das (gerade verifizierte) Passwort sofort neu gehasht und
gespeichert. Ein späterer Algorithmuswechsel funktioniert genauso (Erkennung über das PHC-Präfix). Konten, die sich lange nicht
angemeldet haben, behalten alte Parameter; ein Bericht listet sie auf.

**Pepper:** Optional (Vorschlag): HMAC-SHA-256 des Passworts mit einem Pepper aus dem Secrets-Speicher vor Argon2id. Nur sinnvoll,
wenn der Pepper getrennt von der DB liegt ([SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)). Entscheidung in M-1.4.

### 2.2 Passwort-Policy nach NIST SP 800-63B

| Regel | Festlegung (Vorschlag) |
|---|---|
| Mindestlänge | 12 Zeichen bei aktivem zweiten Faktor, 15 Zeichen für Konten ohne zweiten Faktor (sofern ohne zulässig) |
| Höchstlänge | mindestens 64 Zeichen erlaubt; technische Obergrenze 1024 Byte (Schutz vor DoS) |
| Zeichensatz | Alle druckbaren Unicode-Zeichen und Leerzeichen; Normalisierung NFKC vor dem Hashen |
| Kompositionsregeln | **Keine** (keine Pflicht für Sonderzeichen/Ziffern) |
| Periodischer Wechsel | **Kein** erzwungener Wechsel; Wechsel nur bei Verdacht auf Kompromittierung |
| Sperrliste | Abgleich mit einer lokalen Liste häufiger/kompromittierter Passwörter sowie mit Kontext (Benutzername, Produktname). Ein Online-Abgleich (z. B. k-Anonymity-Dienst) ist optional und standardmäßig aus, weil Router-Umgebungen oft offline sind. |
| Hinweise | Keine Passwort-Hinweise, keine Sicherheitsfragen |
| Eingabe | Einfügen aus Passwortmanagern erlaubt; Anzeigen-Schalter im Formular |

Referenz: NIST SP 800-63B, https://pages.nist.gov/800-63-4/ (Recherchestand 2026-12, nicht verifiziert, welche Revision final gilt).

## 3. Zweiter Faktor: TOTP und Wiederherstellungscodes

- **TOTP** nach RFC 6238: SHA-1 (Kompatibilität mit gängigen Apps), 6 Ziffern, 30 s Schritt, Toleranz ±1 Schritt.
- Seed: 160 Bit aus `crypto/rand`, gespeichert als Secret (feldweise verschlüsselt). Anzeige als QR-Code nur einmal bei der Einrichtung.
- Einrichtung gilt erst als abgeschlossen, wenn ein gültiger Code eingegeben wurde.
- **Replay-Schutz:** Der zuletzt akzeptierte Zeitschritt wird pro Konto gespeichert; ein Code für denselben oder einen früheren Schritt wird abgelehnt.
- **Wiederherstellungscodes:** 10 Codes, je ≥ 50 Bit Zufall (z. B. 10 Zeichen Base32 in Gruppen), nur als Argon2id- bzw. SHA-256-Hash gespeichert (hohe Entropie erlaubt schnellen Hash), einmalig verwendbar. Neugenerierung invalidiert alle alten. Jede Nutzung erzeugt ein Audit-Ereignis und eine Benachrichtigung.
- **2FA-Pflicht:** Für die Rollen `super_admin`, `network_admin`, `approver` ist ein zweiter Faktor Pflicht (Vorschlag); global auf alle Rollen ausweitbar. Ein Konto mit Pflicht ohne eingerichteten Faktor kann sich nur zur Einrichtung anmelden.
- **Zurücksetzen** des zweiten Faktors eines anderen Kontos: nur `super_admin`, mit Re-Authentisierung, Audit und (wenn aktiviert) Vier-Augen.

## 4. Passkeys / WebAuthn (Phase 6)

| Aspekt | Festlegung (Vorschlag) |
|---|---|
| Bibliothek | `github.com/go-webauthn/webauthn` (Recherchestand 2026-12, nicht verifiziert) |
| Relying Party ID | Die konfigurierte Controller-Domain. Ohne DNS-Namen (nur IP) ist WebAuthn nicht nutzbar – das wird im Setup-Assistenten erklärt. |
| User Verification | `required` für passwortlose Anmeldung, `preferred` als zweiter Faktor |
| Attestation | `none` (Standard); optional `direct` mit Allowlist von AAGUIDs für Organisationen mit Hardware-Key-Pflicht |
| Mehrere Credentials | Ja, mit Namen; Entfernen erfordert Re-Authentisierung |
| Sign Count | Wird geprüft; ein Rückschritt wird geloggt und gemeldet (synchronisierte Passkeys liefern oft 0, daher keine harte Sperre) |
| Passwortlos | Ein Passkey mit User Verification erfüllt beide Faktoren |

## 5. OIDC (Phase 6)

### 5.1 Ablauf

Authorization Code Flow mit PKCE (S256), `state` und `nonce`. Der Controller ist ein vertraulicher Client; das Client-Secret
ist ein Secret nach [SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md). Unterstützt werden mehrere IdPs, jeweils mit Discovery-URL
(über den SSRF-geschützten HTTP-Client, TM-102). Geprüft werden Signatur (JWKS), `iss`, `aud`, `exp`, `iat`, `nonce`
und – falls konfiguriert – `acr`/`amr` für MFA-Nachweis.

### 5.2 Claim-Mapping

| Plattformattribut | Standard-Claim | Konfigurierbar |
|---|---|---|
| Externe Identität (unveränderlich) | `iss` + `sub` | nein |
| Benutzername / Anzeigename | `preferred_username`, `name` | ja |
| E-Mail | `email` (nur wenn `email_verified=true`) | ja |
| Gruppen | `groups` | ja (Claim-Name) |
| MFA-Nachweis | `amr` enthält `mfa`/`otp`/`hwk` bzw. `acr`-Wert | ja |

Die Identität wird **immer** über `iss`+`sub` verknüpft, **nie** über die E-Mail-Adresse (Schutz vor Kontoübernahme über
geänderte E-Mail beim IdP).

**Gruppen-Mapping:** Eine Tabelle pro IdP bildet IdP-Gruppen auf Rolle + Scope ab (z. B. Gruppe `net-ops-dc1` → `network_engineer`
auf `site:dc1`). Mehrere Treffer werden vereinigt. `super_admin` kann **nicht** per Gruppen-Mapping vergeben werden (Vorschlag) –
diese Rolle wird nur lokal zugewiesen.

### 5.3 JIT-Provisioning

| Regel | Festlegung (Vorschlag) |
|---|---|
| Aktivierung | pro IdP, standardmäßig aus |
| Voraussetzung | Mindestens eine Gruppe aus dem Mapping trifft zu; sonst Ablehnung („kein Zugriff") ohne Konto-Anlage |
| Tenant | Pro IdP genau ein Ziel-Tenant; kein Tenant-Wechsel über Claims |
| Rechte-Aktualisierung | Bei jeder Anmeldung werden die gemappten Rollen neu berechnet; entfernte Gruppen entziehen Rechte |
| Deprovisionierung | Konten ohne Anmeldung über N Tage (Vorschlag 90) werden deaktiviert; Sessions laufen über das Idle-/Absolut-Timeout aus. Back-Channel-Logout ist optional. |
| Konflikte | Existiert ein lokales Konto mit gleichem Namen, wird **nicht** automatisch verknüpft; Verknüpfung nur durch Admin oder durch den Benutzer nach lokaler Anmeldung |
| Lokale Faktoren | Für OIDC-Konten ohne MFA-Nachweis im Token kann ein lokaler zweiter Faktor verlangt werden |

## 6. Sessions

| Eigenschaft | Festlegung |
|---|---|
| Speicherung | Serverseitig (DB-Tabelle `sessions`); Cookie enthält nur eine 256-Bit-Zufalls-ID, DB speichert deren SHA-256-Hash |
| Cookie | `__Host-rp_session`, `Secure`, `HttpOnly`, `SameSite=Strict`, `Path=/`, ohne `Domain` |
| Idle-Timeout | 30 min (konfigurierbar, maximal 12 h) |
| Absolute Laufzeit | 12 h (konfigurierbar, maximal 7 Tage) |
| Neuausstellung | Neue Session-ID nach Login, nach Abschluss des zweiten Faktors und nach Rechteänderung (Schutz vor Session Fixation) |
| CSRF | `SameSite=Strict` **und** Synchronizer-Token (Header `X-CSRF-Token`) für alle zustandsändernden Requests mit Cookie-Session; Bearer-Token-Requests sind ausgenommen |
| Re-Authentisierung | Für kritische Aktionen (Secrets im Klartext anzeigen, Faktoren ändern, Rollen vergeben, Tokens erzeugen, Sicherheitseinstellungen): erneute Eingabe des Faktors, gültig 5 min (Vorschlag) |
| Widerruf | Benutzer sieht und beendet eigene Sessions; Admin beendet Sessions anderer; Passwort- oder Rollenänderung beendet alle anderen Sessions des Kontos |
| Bindung | Keine harte IP-Bindung (Mobilnetze); IP-/User-Agent-Wechsel wird geloggt |
| WebSocket | Authentisierung über die bestehende Session beim Upgrade, Prüfung des `Origin`-Headers; Verbindung wird beim Session-Ende geschlossen |

## 7. API-Tokens

| Eigenschaft | Festlegung |
|---|---|
| Format | `rpt_` + 256 Bit Zufall (Base62/Base32), optional mit Prüfsumme für Secret-Scanner |
| Speicherung | Nur SHA-256-Hash plus kurzer, nicht geheimer Präfix zur Identifikation in der UI |
| Anzeige | Einmalig bei Erstellung |
| Pflichtangaben | Name, Scopes ([AUTHORIZATION.md](AUTHORIZATION.md)), Ablaufdatum (Standard 90 Tage, Maximum konfigurierbar, Vorschlag 365 Tage) |
| Optionale Bindung | Quell-IP/Präfix-Allowlist pro Token |
| Besitzer | Ein Benutzerkonto oder ein Service-Account (`api_service`); effektive Rechte = Schnittmenge aus Token-Scopes und Rechten des Besitzers |
| Rotation | Neues Token erzeugen, Überlappungszeitraum (Vorschlag max. 7 Tage), altes widerrufen; API-Endpunkt für automatisierte Rotation |
| Nutzung | Header `Authorization: Bearer rpt_…`; niemals als Query-Parameter |
| Telemetrie | `last_used_at`, `last_used_ip`; Warnung bei Tokens ohne Nutzung seit 30 Tagen |
| Widerruf | Sofort wirksam (keine Caches länger als wenige Sekunden) |

## 8. Brute-Force-Schutz und Rate Limiting

Vorschlag: **progressive Verzögerung statt dauerhafter Kontosperre**. Eine harte Sperre würde es Angreifern erlauben,
Administratoren gezielt auszusperren (DoS gegen Konten).

| Ebene | Schlüssel | Verhalten (Vorschlag) |
|---|---|---|
| Pro Konto | Benutzername (auch nicht existierende, um Enumeration zu vermeiden) | Ab dem 5. Fehlversuch in 15 min: Verzögerung 2^(n−5) s, gedeckelt bei 15 min zwischen Versuchen. Erfolgreiche Anmeldung setzt zurück. |
| Pro Quell-IP | IP bzw. IPv6-/64 | 20 Fehlversuche in 15 min → Verzögerung; 100 → temporäre Blockierung der IP für 1 h |
| Zweiter Faktor | Konto | 5 Fehlversuche → Rückkehr zum ersten Faktor; gleiche Verzögerung |
| Token-Prüfung | IP | Ungültige Bearer-Tokens zählen wie Fehlversuche |
| Global | Controller | Begrenzung gleichzeitiger Argon2id-Berechnungen (Abschnitt 2.1) |

Ausnahmen per Allowlist (z. B. Monitoring-Netz) sind möglich, gelten aber nicht für Konten mit `super_admin`.
Die Verzögerung wird serverseitig durchgesetzt (Antwort `429` mit `Retry-After`), nicht nur im Client. Hinter einem Reverse
Proxy wird die Client-IP nur aus `X-Forwarded-For` gelesen, wenn der Proxy explizit als vertrauenswürdig konfiguriert ist.

## 9. Management-IP-Allowlists

- Konfigurierbar global, pro Rolle und pro Konto/Token (REQ-SEC-010). Effektiv gilt die Schnittmenge.
- Prüfung vor jeder Authentifizierung (ein nicht erlaubtes Netz erhält keine Login-Seite, sondern `403` ohne Details).
- **Lockout-Schutz:** Eine Änderung, die die eigene aktuelle Quell-IP ausschließen würde, wird abgelehnt oder erfordert
  eine ausdrückliche Bestätigung mit Rückfallfrist (analog zu Commit Confirmed). Der lokale Notfallzugang (Abschnitt 11) ist
  von der Allowlist unabhängig.
- Ergänzend wird empfohlen, Port 8443 zusätzlich in der Host- bzw. Netzwerk-Firewall zu filtern.

## 10. Ersteinrichtung: Erst-Admin ohne Standardpasswort

1. Der Installer (`rp-installer`) erzeugt einen **einmaligen Setup-Code** (≥ 128 Bit Zufall) und gibt ihn nur auf der Konsole
   bzw. im Installationsprotokoll mit Dateirechten 0600 root aus. In der DB wird nur sein Hash gespeichert.
2. Solange kein Admin existiert, zeigt die Web-UI ausschließlich den Setup-Assistenten. Der Setup-Code ist erforderlich.
3. Der Setup-Code ist an die Installation gebunden, läuft nach 24 h ab (Vorschlag) und wird nach Nutzung invalidiert.
   Ein neuer Code wird lokal mit `rpctl setup new-code` (root bzw. `rp-admin`) erzeugt.
4. Im Assistenten legt der Betreiber das erste `super_admin`-Konto mit eigenem Passwort an und richtet den zweiten Faktor ein
   (Pflicht).
5. Danach ist der Setup-Endpunkt dauerhaft deaktiviert (Statusflag in der DB, Audit-Ereignis).

Es existiert zu keinem Zeitpunkt ein vordefiniertes Konto oder Passwort (REQ-INS-008, REQ-SEC-023). Bis zum Abschluss des
Setups sollte 8443 nur aus dem Management-Netz erreichbar sein; der Installer weist darauf hin.

## 11. Lokaler Notfallzugang ([OQ-020](../memory/OPEN_QUESTIONS.md#oq-020))

Zweck: Verwaltung eines Routers, wenn Controller, Web-UI oder Netzwerk nicht verfügbar sind (REQ-SEC-021).

| Aspekt | Vorschlag |
|---|---|
| Zugang | `rpctl` auf dem Router über `/run/router-platform/agent.sock` |
| Authentifizierung | Betriebssystem: Mitgliedschaft in `rp-admin` oder root, geprüft per `SO_PEERCRED`; die Anmeldung am OS (SSH-Key, Konsole) ist der Faktor |
| Optional | Lokales Notfallkonto mit Passwort + TOTP für den Standalone-Controller, falls die Web-UI genutzt werden muss, während der IdP ausgefallen ist (Break-Glass). Standardmäßig deaktiviert. |
| Rechte | Lesen, Commit/Confirm/Rollback lokaler Revisionen, Agent-Status, erneutes Enrollment. Keine Rechte im zentralen Controller. |
| Konflikt mit Controller | Lokale Commits auf einem verwalteten Router sind Drift aus Sicht des Controllers. Sie werden markiert und nach Wiederverbindung nicht automatisch überschrieben ([MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md)). |
| Audit | Jeder Notfallzugriff ist ein lokales Audit-Ereignis (UID, Benutzername, TTY/SSH-Quelle) und wird an den Controller weitergeleitet, sobald möglich; zusätzlich Alarm „Break-Glass verwendet". |
| Abhängigkeiten | Kein Netzwerk, keine Datenbank des Controllers, kein IdP erforderlich |

Offen zur Entscheidung durch den Projektinhaber: ob das optionale lokale Notfallkonto überhaupt angeboten wird und ob lokale
Commits auf verwalteten Routern standardmäßig erlaubt sind.

## 12. Tests (Auszug, geplant)

| Test | Art |
|---|---|
| Argon2id-Parameter, Rehash bei schwächeren Parametern | Unit |
| TOTP-Replay, Zeitschritt-Toleranz, Wiederherstellungscodes einmalig | Unit |
| Session Fixation, Idle-/Absolut-Timeout, Widerruf bei Passwortwechsel | Integration/API |
| CSRF ohne Token → `403` | API |
| Brute Force: Verzögerung pro Konto und IP, keine Benutzer-Enumeration (Zeit und Antwort) | API |
| Setup-Code nur einmal nutzbar, Setup-Endpunkt nach Abschluss deaktiviert | E2E |
| OIDC: falsches `iss`/`aud`/`nonce`, Verknüpfung nur über `iss`+`sub` | Integration mit Test-IdP |
| `rpctl` ohne `rp-admin` → abgelehnt | netns/Integration |

Details: [TEST_STRATEGY.md](../development/TEST_STRATEGY.md).
