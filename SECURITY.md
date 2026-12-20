# Security Policy

> **Status:** Entwurf (Phase 0). Es existiert noch kein veröffentlichter Code und kein Release.
> Kontaktweg und Fristen werden vom Projektinhaber festgelegt.

## Schwachstellen melden

**Bitte melde Sicherheitslücken niemals über öffentliche Issues, Pull Requests, Diskussionen oder Chats.**
Öffentliche Meldungen gefährden Betreiber, bevor ein Fix verfügbar ist.

| Weg | Status |
|---|---|
| Privater Kontaktweg (z. B. dedizierte Security-Adresse mit OpenPGP-Schlüssel) | **Wird vom Projektinhaber festgelegt.** Bis dahin gibt es keine veröffentlichte Adresse. |
| GitHub Private Vulnerability Reporting („Report a vulnerability" im Reiter *Security* des Repositorys) | Option; nutzbar, sobald der Projektinhaber sie im Repository aktiviert hat. |

Eine Meldung sollte enthalten: betroffene Komponente und Version (bzw. Commit), Beschreibung, Reproduktionsschritte,
erwartete und tatsächliche Auswirkung, ggf. Proof of Concept. Bitte keine echten Zugangsdaten, keine Daten Dritter und keine
produktiven IP-Adressen beifügen; Beispiele mit Dokumentationsressourcen (z. B. `192.0.2.0/24`, `2001:db8::/32`) genügen.

## Umgang mit Meldungen (Vorschlag)

| Schritt | Vorgeschlagene Frist |
|---|---|
| Eingangsbestätigung | innerhalb von 3 Werktagen |
| Erste Bewertung (Schweregrad, betroffene Versionen) | innerhalb von 10 Werktagen |
| Fix bzw. Gegenmaßnahme für kritische Lücken | Ziel 30 Tage |
| Koordinierte Veröffentlichung (Advisory, CVE falls zutreffend) | nach Verfügbarkeit des Fixes, spätestens nach 90 Tagen in Abstimmung mit der meldenden Person |

Intern erhält jede bestätigte Schwachstelle eine ID `SF-NNN` und wird dem Threat Model zugeordnet
([THREAT_MODEL.md](docs/security/THREAT_MODEL.md)). Die meldende Person wird – auf Wunsch – im Advisory genannt.
Ein Bug-Bounty-Programm gibt es nicht.

## Unterstützte Versionen

Es gibt **noch keine Releases**. Sobald Releases existieren, wird hier eine Tabelle der Versionen mit Sicherheitsupdates
gepflegt (Grundlage: Kanäle und Kompatibilitätsfenster in [UPDATE_STRATEGY.md](docs/deployment/UPDATE_STRATEGY.md)).

| Version | Sicherheitsupdates |
|---|---|
| – | noch keine Releases |

## Sicherheitsdokumentation

| Thema | Dokument |
|---|---|
| Threat Model | [docs/security/THREAT_MODEL.md](docs/security/THREAT_MODEL.md) |
| Authentifizierung | [docs/security/AUTHENTICATION.md](docs/security/AUTHENTICATION.md) |
| Autorisierung und Mandantentrennung | [docs/security/AUTHORIZATION.md](docs/security/AUTHORIZATION.md) |
| Agent-PKI und Enrollment | [docs/security/AGENT_SECURITY.md](docs/security/AGENT_SECURITY.md) |
| Privilege Separation | [docs/security/PRIVILEGE_SEPARATION.md](docs/security/PRIVILEGE_SEPARATION.md) |
| Secrets Management | [docs/security/SECRETS_MANAGEMENT.md](docs/security/SECRETS_MANAGEMENT.md) |
| Audit Logging | [docs/security/AUDIT_LOGGING.md](docs/security/AUDIT_LOGGING.md) |
| Review-Checklisten | [docs/security/SECURITY_CHECKLIST.md](docs/security/SECURITY_CHECKLIST.md) |
| Release-Signaturen | [docs/development/RELEASE_PROCESS.md](docs/development/RELEASE_PROCESS.md) |

## Grundsätze

Keine Standardpasswörter, keine Backdoors, keine deaktivierten Sicherheitsprüfungen als Workaround, keine Secrets im Repository
(REQ-SEC-023, REQ-SEC-013 in [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)).
