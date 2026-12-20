# Definition of Done und Definition of Ready

> **Status:** Entwurf (Phase 0), verbindlich für alle Aufgaben ab Freigabe G-0. Gilt für Menschen und
> Coding-Agenten ([AGENTS.md](../../AGENTS.md), [CLAUDE.md](../../CLAUDE.md)).
> Bezug: [REQ-DOC-006](../REQUIREMENTS.md), [REQ-TST-005](../REQUIREMENTS.md), [REQ-SEC-022](../REQUIREMENTS.md),
> [REQ-API-002](../REQUIREMENTS.md), [REQ-OS-007](../REQUIREMENTS.md), [REQ-UI-003](../REQUIREMENTS.md).

Die DoD ist kumulativ: Ein Feature erfüllt auch die DoD aller enthaltenen Aufgaben, ein Meilenstein die aller Features,
eine Phase die aller Meilensteine. Ein Punkt, der nicht zutrifft, wird im PR ausdrücklich mit „n/a – Begründung“ markiert,
nicht stillschweigend übergangen. **Nicht erfüllte Punkte werden nie als erfüllt gemeldet.**

## 1. Definition of Ready (vor Arbeitsbeginn)

Eine Aufgabe `T-<Phase>.<NN>` ist bereit, wenn:

| # | Kriterium |
|---|---|
| DoR-1 | Sie ist in [ROADMAP.md](../../ROADMAP.md) bzw. [PROJECT_STATUS.md](../PROJECT_STATUS.md) erfasst, mit Ziel, Umfang und Abgrenzung. |
| DoR-2 | Die betroffenen Anforderungen (REQ-IDs) sind benannt. |
| DoR-3 | Abnahmekriterien sind prüfbar formuliert (inkl. der nötigen Testarten aus [TEST_STRATEGY.md](TEST_STRATEGY.md)). |
| DoR-4 | Abhängigkeiten (andere Aufgaben, offene Fragen OQ, ADRs) sind geklärt oder die Aufgabe ist ausdrücklich so geschnitten, dass sie ohne Klärung umsetzbar ist. Blockierende OQs sind beantwortet. |
| DoR-5 | Eine nötige Architekturentscheidung liegt als ADR vor (mindestens `Proposed`, für Phasen ab 1 nach Freigabe der Phase). |
| DoR-6 | Sicherheitsrelevanz ist eingeschätzt (berührt TB1–TB4, Helper, AuthN/AuthZ, Secrets, Mandantentrennung?). |
| DoR-7 | Die nötige Testumgebung (E1/E2/E3) steht zur Verfügung oder ihre Bereitstellung ist Teil der Aufgabe. |
| DoR-8 | Die Phase der Aufgabe ist vom Projektinhaber freigegeben (G-<Phase−1>). |

## 2. DoD – Aufgabe (Task, typischerweise ein PR)

### 2.1 Code

- [ ] Entspricht [CODING_STANDARDS.md](CODING_STANDARDS.md); Format, Lint und Generierungs-Check grün.
- [ ] Abhängigkeitsrichtung eingehalten ([REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md)); keine neuen Abhängigkeiten ohne Lizenz- und Wartungsprüfung ([LICENSING.md](LICENSING.md)).
- [ ] Kein `os/exec` außerhalb des Helper-Operationskatalogs, keine Shell-Aufrufe, kein SQL per String-Konkatenation.
- [ ] Keine Secrets, produktiven Adressen/ASNs, Standardpasswörter; Beispiele nur mit Dokumentationsressourcen (C-005).
- [ ] Fehlerpfade behandelt, API-Fehler mit stabilem `code` (C-011).
- [ ] Review nach [GIT_WORKFLOW.md](GIT_WORKFLOW.md) abgeschlossen (sicherheitsrelevante Pfade: zusätzliches Review).

### 2.2 Tests

- [ ] Unit-Tests für neue und geänderte Logik, inklusive Negativ- und Grenzfälle.
- [ ] **Netzwerkfunktionen:** Netzwerk-Namespace-Tests, die anwenden, verifizieren, Drift erzeugen und wieder abbauen (IPv4 und IPv6, [REQ-RT-001](../REQUIREMENTS.md)).
- [ ] Helper-Operationen: Negativtests für Validierung und Allowlist; Fuzz-Ziel bei neuen Eingabeformaten.
- [ ] API-Endpunkte: Positiv-, Validierungs- und AuthZ-Negativtests; Tenant-Isolation bei mandantenfähigen Daten.
- [ ] Tests referenzieren REQ-IDs.
- [ ] Alle Pflicht-Checks tatsächlich gelaufen und grün; ausgeführte Tests und Ergebnisse im PR genannt. **Keine erfundenen Ergebnisse.**
- [ ] Kein Test deaktiviert oder abgeschwächt, um grün zu werden; flakige Tests als KI erfasst ([TEST_STRATEGY.md](TEST_STRATEGY.md), TP-5).

### 2.3 Security

- [ ] Threat-Model-Check: Berührt die Änderung eine Vertrauensgrenze oder ein Asset aus [THREAT_MODEL.md](../security/THREAT_MODEL.md)? Falls ja: Threat Model aktualisiert oder ausdrücklich bestätigt, dass bestehende Gegenmaßnahmen greifen.
- [ ] [SECURITY_CHECKLIST.md](../security/SECURITY_CHECKLIST.md) für betroffene Bereiche abgearbeitet.
- [ ] Keine neuen High/Critical-Findings aus SAST, `govulncheck`, `osv-scanner`, Secret-Scan.
- [ ] Neue schreibende Operationen erzeugen Audit-Ereignisse ([REQ-API-011](../REQUIREMENTS.md)); Secrets in Logs, Diffs, API-Antworten maskiert.
- [ ] Autorisierung serverseitig, Default-Deny.

### 2.4 Dokumentation

- [ ] Betroffene Fachdokumente unter `docs/` aktualisiert (Deutsch); Code-Kommentare Englisch.
- [ ] Nutzer- oder betriebsrelevante Änderungen in [CHANGELOG.md](../../CHANGELOG.md) („Unreleased“).
- [ ] OpenAPI bzw. Protobuf aktualisiert, falls Schnittstellen betroffen; Breaking-Change-Prüfung grün.
- [ ] Relative Links in geänderten Dokumenten funktionieren.

### 2.5 Architektur

- [ ] Grundlegende Architekturänderung? Dann ADR angelegt bzw. aktualisiert und Eintrag in [DECISIONS.md](../memory/DECISIONS.md) im selben PR.
- [ ] Keine Widersprüche zu bestehenden ADRs; falls doch, wurde der ADR zuerst geändert.

### 2.6 Projektstatus und Gedächtnis

- [ ] [PROJECT_STATUS.md](../PROJECT_STATUS.md) aktualisiert.
- [ ] [CURRENT_STATE.md](../memory/CURRENT_STATE.md) aktualisiert; bei Übergabe an eine andere Sitzung bzw. einen anderen Agenten [HANDOVER.md](../memory/HANDOVER.md).
- [ ] Neue oder geklärte offene Fragen in [OPEN_QUESTIONS.md](../memory/OPEN_QUESTIONS.md), Risiken in [RISKS.md](../memory/RISKS.md), technische Schulden als TD, bekannte Probleme als KI.

### 2.7 Produktregeln (wo zutreffend)

- [ ] **Capability-Handling:** Neue Funktionen deklarieren ihre Capability-Anforderungen; auf Systemen ohne Capability wird die Funktion bei der Validierung abgelehnt und in API/UI eindeutig als „nicht verfügbar“ mit Grund angezeigt ([REQ-OS-007](../REQUIREMENTS.md), [PLATFORM_ABSTRACTION.md](../architecture/PLATFORM_ABSTRACTION.md)).
- [ ] **i18n:** Alle sichtbaren Texte als Schlüssel in Deutsch und Englisch ([REQ-UI-003](../REQUIREMENTS.md)); Fehlercodes übersetzbar.
- [ ] **API-Parität:** Jede UI-Funktion ist über die REST-API verfügbar ([REQ-API-002](../REQUIREMENTS.md)); CLI-Abdeckung gemäß [CLI.md](../architecture/CLI.md).
- [ ] **Barrierefreiheit:** Tastaturbedienung und Kontraste für neue UI-Elemente ([REQ-UI-012](../REQUIREMENTS.md)).
- [ ] **Ehrliche Zustände:** Nichts wird als erfolgreich gemeldet, was der Agent nicht bestätigt hat ([REQ-MR-007](../REQUIREMENTS.md)).
- [ ] **Bestehende Konfiguration:** Keine unkontrollierte Überschreibung fremder Netzwerk-, Firewall- oder FRR-Konfiguration ([REQ-OS-008](../REQUIREMENTS.md)).

## 3. DoD – Feature

Ein Feature (z. B. ein Feature-Modul wie VLAN oder BGP-Policies) ist fertig, wenn zusätzlich:

- [ ] Alle zugehörigen Aufgaben die Aufgaben-DoD erfüllen.
- [ ] Die Feature-Modul-Schnittstelle vollständig umgesetzt ist: Schema, Validator, Capability-Anforderungen, Renderer, Planer, Beobachter (Drift), Metriken ([NETWORK_FEATURES.md](../architecture/NETWORK_FEATURES.md)).
- [ ] Commit, Commit Confirmed, Rollback und Crash Recovery für das Feature getestet sind ([TEST_STRATEGY.md](TEST_STRATEGY.md), Nr. 11–13).
- [ ] Das Feature über API, UI (sofern im Umfang) und CLI bedienbar ist und die Dokumentation (Fachdokument, Benutzerhinweise) vorliegt.
- [ ] Die unterstützten Distributionen bzw. Versionen der Abhängigkeiten (Kernel, FRR, keepalived) getestet und in [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md) als getestet vermerkt sind – nicht getestete als „nicht verifiziert“.
- [ ] Ein unvollständiges Feature ist nicht als produktionsbereit gekennzeichnet und standardmäßig deaktiviert.

## 4. DoD – Meilenstein (`M-<Phase>.<N>`)

- [ ] Alle Features und Aufgaben des Meilensteins erfüllen ihre DoD; offene Restpunkte sind als TD/KI mit Begründung erfasst und vom Projektinhaber akzeptiert.
- [ ] Alle `M`-Anforderungen, die laut [REQUIREMENTS.md](../REQUIREMENTS.md) und [ROADMAP.md](../../ROADMAP.md) diesem Meilenstein zugeordnet sind, haben mindestens einen zugeordneten, bestandenen Test (Traceability, [TEST_STRATEGY.md](TEST_STRATEGY.md), §6).
- [ ] Vorgesehene Labor-Szenarien ([LAB_ENVIRONMENT.md](LAB_ENVIRONMENT.md), §9) durchgeführt und protokolliert.
- [ ] Threat Model für den Meilenstein-Umfang überprüft; Security-Findings bewertet.
- [ ] Projektstatus und Gedächtnis spiegeln den Abschluss wider.

## 5. DoD – Phase (Freigabe `G-<Phase>`)

- [ ] Alle Meilensteine der Phase erfüllen ihre DoD.
- [ ] Phasenbezogene Testarten sind verpflichtend aktiv ([TEST_STRATEGY.md](TEST_STRATEGY.md), §8) und grün.
- [ ] Threat Model ([REQ-SEC-022](../REQUIREMENTS.md)), [RISKS.md](../memory/RISKS.md) und [OPEN_QUESTIONS.md](../memory/OPEN_QUESTIONS.md) überprüft; alle bis zu dieser Freigabe fälligen OQs geklärt.
- [ ] Dokumentation konsistent: keine Widersprüche zu ADRs, relative Links geprüft, keine leeren Platzhalter.
- [ ] Übergabe in [HANDOVER.md](../memory/HANDOVER.md) für die nächste Phase.
- [ ] Ausdrückliche Freigabe durch den Projektinhaber dokumentiert. **Die nächste Phase beginnt erst danach.**
- [ ] Für Phase 8 zusätzlich: Kriterien aus [PRODUCTION_READINESS.md](../operations/PRODUCTION_READINESS.md).

## 6. Nicht „Done“ ist insbesondere

- Code, der nur lokal und nicht in CI getestet wurde, wenn die Aufgabe CI-Tests verlangt.
- Netzwerkfunktionen, die nur mit Mocks, aber nie gegen einen echten Kernel bzw. echtes FRR getestet wurden.
- Behauptete Kompatibilität oder Leistung ohne protokollierten Lauf (C-006).
- Ein Workaround, der eine Sicherheitsprüfung abschaltet.
- Eine Änderung ohne aktualisierten Projektstatus.
