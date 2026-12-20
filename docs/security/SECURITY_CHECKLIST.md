# Security-Checkliste

> **Status:** Entwurf (Phase 0). Gilt ab Phase 1 für jede Änderung, jedes Release, jedes Deployment und jede Phasenfreigabe.
> **Maßgebliche Quellen:** [THREAT_MODEL.md](THREAT_MODEL.md), [DEFINITION_OF_DONE.md](../development/DEFINITION_OF_DONE.md),
> [CODING_STANDARDS.md](../development/CODING_STANDARDS.md), [RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md),
> [PRODUCTION_READINESS.md](../operations/PRODUCTION_READINESS.md).

Nutzung: Die passenden Abschnitte werden in Pull Request, Release-Ticket oder Phasenbericht kopiert und abgehakt. Ein Punkt,
der nicht zutrifft, wird mit „n/a" und kurzer Begründung markiert – nicht einfach gelöscht. Ein Haken bedeutet, dass die Prüfung
**durchgeführt** wurde (C-006), nicht, dass sie geplant ist.

## 1. Code-Review

### 1.1 Eingaben und Ausgaben
- [ ] Alle externen Eingaben (API, Agent-Nachrichten, Integrationsdaten, Dateien) werden typisiert und mit Wertebereichen validiert ([PRIVILEGE_SEPARATION.md](PRIVILEGE_SEPARATION.md), Abschnitt 4.3).
- [ ] Keine Shell-Aufrufe; externe Programme nur über die Allowlist mit argv-Vorlage, bereinigter Umgebung und Timeout (REQ-SEC-019).
- [ ] Freitextfelder werden für jeden Renderer (FRR, keepalived, nftables) kontextgerecht escaped; Steuerzeichen abgelehnt (TM-101).
- [ ] SQL ausschließlich parametrisiert; Filter-/Sortierfelder aus Allowlist (TM-104).
- [ ] Ausgehende HTTP-Requests nur über den SSRF-geschützten Client (TM-102).
- [ ] Web-UI: kein `dangerouslySetInnerHTML`, keine Inline-Skripte, CSP nicht aufgeweicht (TM-103).

### 1.2 Authentifizierung und Autorisierung
- [ ] Jeder neue Endpunkt hat eine Scope-Annotation in der OpenAPI-Spezifikation ([AUTHORIZATION.md](AUTHORIZATION.md)).
- [ ] Service-Methoden prüfen Autorisierung je Ressource; Tenant-Kontext stammt aus dem Subjekt, nie aus dem Request.
- [ ] Repository-Abfragen enthalten den Tenant-Filter.
- [ ] Cross-Tenant- und Rollenmatrix-Tests für neue Endpunkte vorhanden.
- [ ] Zustandsändernde Cookie-Requests sind CSRF-geschützt.
- [ ] Agent-RPCs sind auf die Router-ID aus dem Zertifikat beschränkt ([AGENT_SECURITY.md](AGENT_SECURITY.md)).

### 1.3 Secrets und Logging
- [ ] Secrets nutzen den Typ `secret.Value` bzw. das Secret-Feldkonzept; keine Secrets in Logs, Fehlern, Audit, Metrik-Labels ([SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)).
- [ ] Keine Secrets, Zugangsdaten oder produktiven IP-Adressen/ASNs im Diff; Beispiele nur mit Dokumentationsressourcen (C-005).
- [ ] Schreibende Aktionen erzeugen Audit-Ereignisse mit allen Pflichtfeldern ([AUDIT_LOGGING.md](AUDIT_LOGGING.md)).

### 1.4 Privilegien
- [ ] Keine neuen Privilegien für Controller oder Agent; neue Helper-Operation nur mit Design-Review (Abschnitt 2).
- [ ] `internal/helper` importiert keine verbotenen Pakete.
- [ ] Keine deaktivierten Sicherheitsprüfungen, kein `InsecureSkipVerify`, keine auskommentierten Validierungen (REQ-SEC-023).

### 1.5 Kryptografie und Abhängigkeiten
- [ ] Nur Primitive aus Standardbibliothek bzw. `golang.org/x/crypto`; keine Eigenimplementierungen.
- [ ] Zufall ausschließlich aus `crypto/rand`; Vergleiche von Geheimnissen in konstanter Zeit.
- [ ] Neue Abhängigkeiten begründet, Lizenz geprüft ([LICENSING.md](../development/LICENSING.md)), govulncheck/osv-scanner ohne offene relevante Befunde.

### 1.6 Robustheit
- [ ] Größen-, Zeit- und Mengenlimits für neue Eingabepfade (DoS, TM-090 … TM-096).
- [ ] Fehlerpfade lassen keinen halb angewendeten Zustand ohne Kompensation zurück ([CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md)).
- [ ] Parser und Deserialisierer haben Fuzz-Tests.

## 2. Design-Review

- [ ] Betroffene Vertrauensgrenzen (TB1–TB4, TB-INT, TB-SC, TB-PHY) identifiziert; Threat Model aktualisiert oder begründet unverändert ([THREAT_MODEL.md](THREAT_MODEL.md), Abschnitt 9).
- [ ] Neue Datenflüsse in Abschnitt 5 des Threat Models eingetragen.
- [ ] Architekturänderung als ADR dokumentiert; Abschnitt „Sicherheitsauswirkungen" verweist auf TM-IDs.
- [ ] Least Privilege: kleinste nötige Rolle, Scope, Capability, Dateirechte.
- [ ] Neue Helper-Operation: Zweck, Mechanismus, Validierungsregeln, Kompensation, Tests im Operationskatalog beschrieben ([PRIVILEGE_SEPARATION.md](PRIVILEGE_SEPARATION.md)).
- [ ] Management-Lockout, Route Leak, Blackholing und offene Firewall als Fehlermodi betrachtet (TM-030 … TM-033).
- [ ] Verhalten bei Controller-Ausfall unverändert (Router autonom, REQ-ARCH-006/007).
- [ ] Mandantentrennung: Besitz jeder neuen Ressource definiert, Referenzregeln festgelegt (ADR-0023).
- [ ] Neue Secrets klassifiziert (K1–K6), Rotation beschrieben.
- [ ] Neue externe Integration: SSRF, Authentisierung, Rechte des Service-Accounts, Replay-Schutz bewertet.
- [ ] Neue Ports oder Listener begründet ([OQ-010](../memory/OPEN_QUESTIONS.md#oq-010)).

## 3. Release

- [ ] Alle CI-Prüfungen grün: Lint, Tests, govulncheck, gosec, osv-scanner, Secret-Scanning über den gesamten Verlauf.
- [ ] Offene Schwachstellen (`SF-NNN`) bewertet; keine bekannten kritischen/hohen Befunde ohne dokumentierte Ausnahme durch den Projektinhaber.
- [ ] SBOM für jedes Artefakt und Image erzeugt und angehängt.
- [ ] Artefakte und Images mit cosign signiert; APT-Repository-Metadaten signiert; Provenance erzeugt ([RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md)).
- [ ] Build aus geschütztem Tag; CI-Actions per SHA gepinnt; Signaturschlüssel nicht im Runner-Dateisystem persistiert ([OQ-013](../memory/OPEN_QUESTIONS.md#oq-013)).
- [ ] Container-Images non-root, Referenz per Digest dokumentiert.
- [ ] Changelog nennt sicherheitsrelevante Änderungen ([CHANGELOG.md](../../CHANGELOG.md)); Security Advisory vorbereitet, falls nötig ([SECURITY.md](../../SECURITY.md)).
- [ ] Kompatibilität Agent ↔ Controller geprüft; Protokoll-Mindestversion korrekt ([UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)).
- [ ] Migrationen getestet; Backup vor Migration im Updater aktiv.
- [ ] Drittlizenzen geprüft ([LICENSING.md](../development/LICENSING.md)).

## 4. Deployment (Betreiber / Labor)

- [ ] Paketquellen mit `signed-by`-Keyring eingebunden; Signaturen verifiziert ([INSTALLER_DESIGN.md](../deployment/INSTALLER_DESIGN.md)).
- [ ] Controller nicht als root; Container mit read-only Root-FS und `no-new-privileges` ([CONTROLLER_DEPLOYMENT.md](../deployment/CONTROLLER_DEPLOYMENT.md)).
- [ ] Port 8443 nur aus Management-Netzen erreichbar; Management-IP-Allowlist gesetzt ([AUTHENTICATION.md](AUTHENTICATION.md)).
- [ ] Port 9443 nur aus Router-Netzen erreichbar.
- [ ] Erst-Admin über Setup-Code angelegt; Setup-Endpunkt deaktiviert; 2FA für Admin-Rollen aktiv.
- [ ] KEK getrennt von der Datenbank gespeichert; Backup des KEK (offline) vorhanden ([SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)).
- [ ] Backup-Empfängerschlüssel (age) nicht auf dem Controller; Restore getestet ([BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md)).
- [ ] Audit-Export an externes Syslog-Ziel aktiv und verifiziert ([AUDIT_LOGGING.md](AUDIT_LOGGING.md)).
- [ ] NTP/NTS auf Controller und Routern aktiv.
- [ ] Root-CA-Schlüssel offline verwahrt (sofern Offline-Root gewählt) ([AGENT_SECURITY.md](AGENT_SECURITY.md)).
- [ ] Auf Routern: TPM2/FDE-Status dokumentiert; Management-Interface als `external` markiert; lokaler Notfallzugang getestet.
- [ ] Im Labor: nur isolierte Netze, Dokumentationspräfixe, private ASNs (REQ-TST-004); keine produktiven Systeme berührt ([LAB_ENVIRONMENT.md](../development/LAB_ENVIRONMENT.md)).

## 5. Phasenfreigabe (G-n)

- [ ] Threat Model für die Phase reviewt; neue Bedrohungen erfasst; Status der Gegenmaßnahmen (geplant / umgesetzt / getestet) aktualisiert.
- [ ] Restrisiken neu bewertet; hohe Restrisiken in [RISKS.md](../memory/RISKS.md) übernommen und dem Projektinhaber vorgelegt.
- [ ] Sicherheitsanforderungen der Phase (REQ-SEC-…, REQ-IAM-…) mit Testnachweis belegt – keine erfundenen Ergebnisse (REQ-TST-005).
- [ ] Sicherheitsrelevante Tests der Phase laufen in CI (Autorisierungsmatrix, Cross-Tenant, Helper-Validierung, Fuzzing).
- [ ] `systemd-analyze security` für neue/geänderte Units dokumentiert.
- [ ] Offene sicherheitsrelevante Fragen ([OPEN_QUESTIONS.md](../memory/OPEN_QUESTIONS.md)) für die Phase geklärt oder bewusst vertagt.
- [ ] Projektstatus und Projektgedächtnis aktualisiert ([PROJECT_STATUS.md](../PROJECT_STATUS.md), [CURRENT_STATE.md](../memory/CURRENT_STATE.md)).
- [ ] Zusätzlich vor G-8: externes Security-Audit und Penetrationstest (M-8.1) abgeschlossen, Befunde bewertet ([PRODUCTION_READINESS.md](../operations/PRODUCTION_READINESS.md)).
