# Produktionsfreigabekriterien

> **Status:** Entwurf (Phase 0). Anforderungen: REQ-DOC-007, REQ-TST-005, REQ-DOC-008; Gate G-8 / Meilenstein M-8.4
> ([ROADMAP.md](../../ROADMAP.md)). Die Kriterien selbst müssen vom Projektinhaber freigegeben werden.
>
> **Aktueller Stand: Kein Kriterium ist erfüllt.** Es existiert noch keine Software. Ein Kriterium gilt erst als
> erfüllt, wenn der genannte Nachweis tatsächlich vorliegt und verlinkt ist (C-006).

## 1. Zweck und Geltung

Diese Checkliste entscheidet, ob ein Release (bzw. ein Feature) als **produktionsbereit** bezeichnet werden darf.
Sie gilt für das erste Produktions-Release (Gate G-8) und danach für jedes MAJOR- und MINOR-Release
(reduzierter Umfang bei PATCH, siehe Abschnitt 4).

**Nachweisarten:**

| Kürzel | Nachweis |
|---|---|
| TP | Testprotokoll (automatisiert oder manuell) mit Datum, Version, Umgebung, Ergebnis |
| BR | Bericht (z. B. Pen-Test, Benchmark, Review) |
| DOK | Dokument im Repository, geprüft durch Review |
| ART | Release-Artefakt (z. B. SBOM, Signatur, Provenance) |
| ENT | dokumentierte Entscheidung des Projektinhabers (ADR, Protokoll) |
| CI | grüner CI-Lauf mit verlinktem Ergebnis |

## 2. Kriterien

### 2.1 Funktion

| ID | Kriterium | Nachweis |
|---|---|---|
| PR-001 | Alle Muss-Anforderungen mit Phase ≤ 8 aus [REQUIREMENTS.md](../REQUIREMENTS.md) sind umgesetzt oder durch den Projektinhaber ausdrücklich zurückgestellt | DOK (Traceability-Matrix in [ROADMAP.md](../../ROADMAP.md)), ENT |
| PR-002 | Jedes als `stable` ausgewiesene Feature erfüllt Abschnitt 5 | DOK, TP |
| PR-003 | End-to-End-Tests für alle drei Installationsrollen bestanden (Debian 13, Debian 12, Ubuntu 24.04; amd64 und arm64) | TP |
| PR-004 | Commit, Commit Confirmed, Rollback, Drift Detection und Offline-Semantik in virtuellen Topologien getestet | TP |
| PR-005 | BGP Route Leak Prevention (RFC 8212-Verhalten, REQ-RT-014) getestet | TP |
| PR-006 | Capability Detection zeigt nicht verfügbare Funktionen korrekt an (Negativtests auf Systemen ohne Kernel-Feature) | TP |
| PR-007 | API: OpenAPI-Spezifikation vollständig, Contract-Tests bestanden, Fehlercodes dokumentiert | CI, DOK |
| PR-008 | Kompatibilitätsmatrix des Releases enthält nur tatsächlich getestete Kombinationen ([OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md)) | DOK, TP |

### 2.2 Sicherheit

| ID | Kriterium | Nachweis |
|---|---|---|
| PR-010 | Externer Penetrationstest (Web-UI, REST-API, Agent-Protokoll, Helper-Schnittstelle, Installer) durchgeführt (M-8.1) | BR |
| PR-011 | Keine offenen Findings der Schwere **kritisch** oder **hoch** (Pen-Test, Code-Audit, Scanner); mittlere Findings mit Termin und Begründung | BR, DOK (SF-IDs) |
| PR-012 | Threat Model für den Release-Stand aktualisiert und geprüft ([THREAT_MODEL.md](../security/THREAT_MODEL.md)) | DOK |
| PR-013 | Sicherheitsprüfliste vollständig abgearbeitet ([SECURITY_CHECKLIST.md](../security/SECURITY_CHECKLIST.md)) | DOK |
| PR-014 | SBOM für alle Artefakte (DEB, Images) erzeugt und veröffentlicht | ART |
| PR-015 | Alle Artefakte signiert (APT-Repository, cosign für Images und Bundles), Signaturprüfung im Installer/Updater getestet | ART, TP |
| PR-016 | Provenance (SLSA) erzeugt, soweit erreicht; Abweichung dokumentiert | ART, DOK |
| PR-017 | Dependency-Scan (govulncheck, osv-scanner) ohne offene, ausnutzbare kritische/hohe Schwachstellen | CI |
| PR-018 | Fuzzing der Parser (Konfiguration, Protobuf, API-Eingaben) mit dokumentierter Laufzeit ohne offene Abstürze | TP |
| PR-019 | Keine Standardpasswörter, keine Backdoors, keine deaktivierten Sicherheitsprüfungen (Review + automatischer Check) | BR, CI |
| PR-020 | Helper-Operationskatalog vollständig reviewt; keine generische Befehlsausführung | BR |
| PR-021 | Mandantentrennung durch negative Tests nachgewiesen (Kunde A sieht keine Daten von Kunde B, in API, WebSocket, Metriken, Exporten) | TP |
| PR-022 | Secrets erscheinen nicht in Logs, Diffs, Backups, Fehlermeldungen (automatisierte Tests mit Testgeheimnissen) | TP |
| PR-023 | Prozess für Sicherheitsmeldungen ist aktiv ([SECURITY.md](../../SECURITY.md)) | DOK |

### 2.3 Zuverlässigkeit

| ID | Kriterium | Nachweis |
|---|---|---|
| PR-030 | Routing läuft bei Controller-, DB- und Verbindungsausfall weiter (REQ-ARCH-006) | TP |
| PR-031 | Reboot-Persistenz: Router startet ohne Controller mit letzter `confirmed`-Revision (REQ-ARCH-007) | TP |
| PR-032 | Crash-Recovery: Abbruch von Agent bzw. Helper in jedem Apply-Schritt führt zu definiertem Zustand | TP |
| PR-033 | Commit-Confirmed-Rückfall funktioniert auch bei Agent-Absturz während `pending-confirm` ([OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)) | TP |
| PR-034 | HA-Failover-Tests (geplant, ungeplant, Split-Brain-Szenarien) bestanden und Unterbrechungszeiten protokolliert | TP |
| PR-035 | Rollierendes HA-Update ohne Verkehrsunterbrechung über dem dokumentierten Grenzwert | TP |
| PR-036 | Lasttest der Controller-Zielgröße ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)) bestanden | BR |

### 2.4 Leistung

| ID | Kriterium | Nachweis |
|---|---|---|
| PR-040 | Reproduzierbare Benchmarks (Hardware, Kernel, Konfiguration, Verkehrsprofil, Werkzeuge, Rohdaten) dokumentiert | BR |
| PR-041 | Veröffentlichte Leistungsangaben stammen ausschließlich aus PR-040 (REQ-MON-012) | DOK |
| PR-042 | Ressourcenverbrauch von Agent und Helper auf Referenzsystemen gemessen; Overhead der Metrikerfassung bekannt | BR |
| PR-043 | Apply-Dauer für große Konfigurationen (z. B. viele Firewall-Regeln, Peers) gemessen und innerhalb dokumentierter Grenzen | BR |

### 2.5 Betrieb

| ID | Kriterium | Nachweis |
|---|---|---|
| PR-050 | Runbooks für alle DR-Szenarien vorhanden und mindestens einmal geübt ([DISASTER_RECOVERY.md](DISASTER_RECOVERY.md)) | DOK, TP |
| PR-051 | Monitoring der Plattform aktiv, Alarme für Kernszenarien (Router offline, BGP down, Backup zu alt, Zertifikatsablauf) ausgelöst und zugestellt ([MONITORING.md](MONITORING.md)) | TP |
| PR-052 | Backups automatisch, verschlüsselt, extern; Restore-Test erfolgreich ([BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md)) | TP |
| PR-053 | Ersatzrouter-Wiederherstellung mit Interface-Mapping erprobt | TP |
| PR-054 | Installer: Idempotenz, Abbruch/Rollback, Uninstall und SSH-Schutz getestet ([INSTALLER_DESIGN.md](../deployment/INSTALLER_DESIGN.md)) | TP |
| PR-055 | Notfallzugang ohne Controller erprobt | TP |

### 2.6 Updates

| ID | Kriterium | Nachweis |
|---|---|---|
| PR-060 | Upgrade-Pfad von der vorherigen Version (bei G-8: letzte Beta) getestet, inklusive DB- und Konfigurationsschema-Migration | TP |
| PR-061 | Software-Rollback innerhalb des Expand-Fensters getestet ([UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)) | TP |
| PR-062 | Kompatibilität Controller N mit Agent N-1 getestet ([OQ-021](../memory/OPEN_QUESTIONS.md#oq-021)) | TP |
| PR-063 | Controller-Update löst keinen Routing-Neustart aus (REQ-UPD-008) | TP |

### 2.7 Dokumentation

| ID | Kriterium | Nachweis |
|---|---|---|
| PR-070 | Installations-, Betriebs-, Update- und Restore-Anleitungen für Betreiber vollständig | DOK |
| PR-071 | API-Referenz und CLI-Referenz aktuell | DOK |
| PR-072 | Release Notes mit bekannten Problemen (KI-IDs), Einschränkungen und Reifegrad je Feature | DOK |
| PR-073 | Alle ADRs des Releases `Accepted` oder bewusst `Proposed` mit Begründung; keine Widersprüche zu [DECISIONS.md](../memory/DECISIONS.md) | DOK |
| PR-074 | Projektstatus und Gedächtnis aktuell ([PROJECT_STATUS.md](../PROJECT_STATUS.md), [CURRENT_STATE.md](../memory/CURRENT_STATE.md)) | DOK |

### 2.8 Recht

| ID | Kriterium | Nachweis |
|---|---|---|
| PR-080 | Projektlizenz durch den Projektinhaber entschieden ([OQ-002](../memory/OPEN_QUESTIONS.md#oq-002), [LICENSING.md](../development/LICENSING.md)) | ENT |
| PR-081 | Lizenzen aller Drittkomponenten geprüft, Kompatibilität bestätigt, Hinweise (NOTICE/Third-Party-Liste) im Paket | BR, ART |
| PR-082 | Keine gelinkten GPL-Komponenten entgegen [ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md) | BR |
| PR-083 | Produktname und Branding entschieden ([OQ-001](../memory/OPEN_QUESTIONS.md#oq-001)); Markenprüfung durch den Projektinhaber | ENT |
| PR-084 | Datenschutzrelevante Aufbewahrungsfristen festgelegt ([OQ-024](../memory/OPEN_QUESTIONS.md#oq-024)) | ENT |

### 2.9 Support

| ID | Kriterium | Nachweis |
|---|---|---|
| PR-090 | Support-Modell (Kanäle, Reaktionszeiten, Zuständigkeiten) definiert | ENT |
| PR-091 | Support-Zeitraum je Release und je Distribution festgelegt ([OQ-022](../memory/OPEN_QUESTIONS.md#oq-022)) | ENT, DOK |
| PR-092 | Diagnosepaket (`rpctl diagnostics` bzw. Controller-Export) ohne Secrets verfügbar | TP |
| PR-093 | Prozess für Sicherheitsupdates (Fristen, Benachrichtigung der Betreiber) definiert | DOK |

## 3. Freigabeprozess (Gate G-8)

1. **Vorbereitung:** Das Team erstellt einen Freigabebericht mit allen PR-IDs, Status (`erfüllt`, `nicht erfüllt`, `zurückgestellt`) und Links zu den Nachweisen.
2. **Prüfung:** Ein zweiter Reviewer prüft Stichproben der Nachweise (insbesondere PR-010/011, PR-030 ff., PR-052).
3. **Abweichungen:** Nicht erfüllte Kriterien werden entweder behoben oder als Ausnahme mit Risiko-ID ([RISKS.md](../memory/RISKS.md)), Begründung und Frist dokumentiert. Für PR-011 (kritische/hohe Findings), PR-019 und PR-080 sind **keine** Ausnahmen zulässig.
4. **Entscheidung:** ausschließlich durch den Projektinhaber, schriftlich (ENT). Ergebnis: Freigabe, Freigabe mit Auflagen, Ablehnung.
5. **Dokumentation:** Entscheidung in [PROJECT_STATUS.md](../PROJECT_STATUS.md) und [CHANGELOG.md](../../CHANGELOG.md); Release erhält den Kanal `stable`.

Agenten (Claude Code, Codex) dürfen den Freigabebericht vorbereiten, aber nie eine Freigabe erteilen oder Kriterien als erfüllt markieren, ohne dass der Nachweis existiert ([AGENTS.md](../../AGENTS.md)).

## 4. Umfang bei Folge-Releases

| Release-Art | Pflichtkriterien |
|---|---|
| MAJOR | alle |
| MINOR | alle außer PR-010 (Pen-Test nur bei Änderungen an Angriffsfläche oder jährlich), PR-080/083 (sofern unverändert) |
| PATCH | PR-011, PR-014, PR-015, PR-017, PR-060 bis PR-063, PR-072 |

## 5. Reifegrade pro Feature

Jedes Feature-Modul ([NETWORK_FEATURES.md](../architecture/NETWORK_FEATURES.md)) trägt einen Reifegrad, der in API
(Feld `maturity`), UI und Release Notes angezeigt wird.

| Reifegrad | Bedeutung | Mindestanforderungen | Kennzeichnung |
|---|---|---|---|
| `experimental` | Funktion kann sich inkompatibel ändern oder entfallen | Unit-Tests, Feature-Flag, standardmäßig deaktiviert | UI-Hinweis „experimentell“, Aktivierung nur durch `super_admin`, nicht für Produktion |
| `beta` | Funktional vollständig, Schnittstellen weitgehend stabil | Unit-, Integrations- und netns-Tests; Labortest auf allen Zielplattformen; Dokumentation; Security-Review der Änderung | UI-Hinweis „Beta“, Nutzung auf eigenes Risiko |
| `stable` | **produktionsbereit** | alle `beta`-Anforderungen + Failover-/Crash-/Reboot-Tests soweit relevant, Monitoring-Metriken und Alarme, Runbook-Eintrag, Upgrade-Test, keine offenen kritischen/hohen Findings, mindestens ein Release-Zyklus als `beta` ohne schwerwiegende Fehler | keine Einschränkung |

Eine Hochstufung erfordert ein Review mit Nachweisen; eine Herabstufung (z. B. nach schwerwiegendem Fehler) ist
jederzeit möglich und wird in den Release Notes angekündigt. „Produktionsbereit“ ohne Feature-Bezug bedeutet: Das
Release hat Gate G-8 bestanden **und** die verwendeten Features sind `stable`. Unfertige Features werden nie als
produktionsbereit deklariert ([DEFINITION_OF_DONE.md](../development/DEFINITION_OF_DONE.md)).
