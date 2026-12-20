# Release-Prozess

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0020](../adr/ADR-0020-packages-and-signed-updates.md) und
> [ADR-0017](../adr/ADR-0017-api-versioning.md) (Proposed). CI-Plattform und Schlüsselverwahrung sind offen
> ([OQ-013](../memory/OPEN_QUESTIONS.md#oq-013)). Werkzeuge sind Vorschläge (Recherchestand 2026-12, nicht verifiziert).
> Auslieferung und Update auf Zielsystemen: [UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md).

Erfüllt planerisch [REQ-SEC-016](../REQUIREMENTS.md), [REQ-SEC-017](../REQUIREMENTS.md), [REQ-UPD-001](../REQUIREMENTS.md),
[REQ-UPD-002](../REQUIREMENTS.md) und [REQ-UPD-003](../REQUIREMENTS.md). Es existiert noch kein Release.

## 1. Versionierung

| Element | Regel |
|---|---|
| Schema | Semantic Versioning 2.0.0 (https://semver.org/): `MAJOR.MINOR.PATCH` |
| Lockstep | Alle Komponenten (`rp-controller`, `rp-agent`, `rp-helper`, `rpctl`, `rp-installer`, `rp-updater`, Web-UI, Pakete, Container-Images) tragen **dieselbe** Version aus demselben Commit. |
| MAJOR | Inkompatible Änderung an REST-API (`/api/v1` → `/api/v2`), Agent-Protokoll außerhalb des Kompatibilitätsfensters, Konfigurationsmodell ohne automatische Migration oder Entfall einer unterstützten Distribution |
| MINOR | Neue Funktionen, additive API-/Protokoll-Erweiterungen, neue Schema-Versionen mit automatischer Migration |
| PATCH | Fehler- und Sicherheitskorrekturen ohne neue Funktionen und ohne Schema-Migration (Ausnahme: zwingend nötige Sicherheitskorrektur, im Release-Text hervorgehoben) |
| Pre-Releases | `X.Y.Z-beta.N` (Kanal beta), optional `X.Y.Z-rc.N` vor einem stable-Release |
| Nightly | `X.Y.Z-nightly.<YYYYMMDD>+g<shortsha>` (Build-Metadaten nach `+`), ausschließlich im Kanal nightly; Debian-Versionsschema entsprechend abgebildet (`~` für Pre-Releases, damit die Sortierung stimmt) |
| `0.x` | Bis zur Produktionsfreigabe (M-8.4) bleibt die Major-Version 0; Kompatibilitätszusagen gelten erst ab `1.0.0` ([PRODUCTION_READINESS.md](../operations/PRODUCTION_READINESS.md)). |
| Kompatibilität | Controller unterstützt Agents der Minor-Versionen N und N-1 derselben Major-Version (Vorschlag, [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021)). Die Matrix wird je Release in den Release Notes veröffentlicht ([REQ-UPD-005](../REQUIREMENTS.md)). |

## 2. Kanäle

| Kanal | Inhalt | Quelle | Zielgruppe |
|---|---|---|---|
| `nightly` | Automatischer Build von `main` | CI, täglich bei Änderungen | Entwicklung, Labor |
| `beta` | `-beta.N`-Versionen nach Feature-Freeze | Release-Ablauf §3 | Tester, Labor, frühe Nutzer |
| `stable` | Freigegebene Versionen | Release-Ablauf §3 nach Abnahme | Produktion (erst nach M-8.4) |

Jeder Kanal ist eine eigene Suite im APT-Repository mit eigener `InRelease`-Signatur. Ein Wechsel des Kanals auf einem
System ist eine bewusste Administratoraktion ([UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)).

## 3. Release-Ablauf

| # | Schritt | Inhalt | Nachweis |
|---|---|---|---|
| 1 | Planung | Umfang aus [ROADMAP.md](../../ROADMAP.md) / Meilenstein, Release-Verantwortlicher benannt | Release-Issue |
| 2 | Feature-Freeze | Ab hier nur Fehlerkorrekturen; bei Bedarf Branch `release/vX.Y` ([GIT_WORKFLOW.md](GIT_WORKFLOW.md)) | Tag `vX.Y.0-beta.1` |
| 3 | Changelog | [CHANGELOG.md](../../CHANGELOG.md) aus Conventional Commits generieren und redaktionell prüfen; Breaking Changes, Migrationen, Deprecations, Security-Abschnitt | PR |
| 4 | Tests | Vollständige CI (E1/E2) + Labor-Szenarien (E3) gemäß [TEST_STRATEGY.md](TEST_STRATEGY.md): Installer je Distribution, Update N-1 → N, Backup/Restore, Reboot, HA (ab Phase 5) | protokollierte Läufe mit IDs; keine erfundenen Ergebnisse |
| 5 | Security-Gate | Keine offenen High/Critical-Findings (SAST, `govulncheck`, `osv-scanner`, Container-Scan); [SECURITY_CHECKLIST.md](../security/SECURITY_CHECKLIST.md) abgehakt; Threat Model aktuell | Scan-Berichte |
| 6 | Tag | Signierter, annotierter Tag `vX.Y.Z` durch den Release-Verantwortlichen | `git tag -v` |
| 7 | Build in CI | Ausschließlich in CI aus dem Tag, nie auf Entwicklerrechnern. Go mit `-trimpath`, `-buildvcs=true`, `CGO_ENABLED=0`, eingebetteter Version; `SOURCE_DATE_EPOCH` = Commit-Zeit; gepinnte Toolchain. AMD64 und ARM64. DEB via nfpm/GoReleaser; Controller-Image OCI multi-arch, non-root. | Build-Log |
| 8 | Reproduzierbarkeit | Soweit praktikabel: zweiter unabhängiger Build vergleicht Hashes der Go-Binaries; Abweichungen werden als TD erfasst, nicht ignoriert ([REQ-SEC-017](../REQUIREMENTS.md)) | Hash-Vergleich |
| 9 | SBOM | Je Artefakt und Image (SPDX oder CycloneDX, z. B. mit syft); Lizenzscan auf Basis der SBOM ([LICENSING.md](LICENSING.md)) | SBOM-Dateien |
| 10 | Signatur | APT-Repository: `InRelease`/`Release.gpg` per OpenPGP; Binärartefakte, SBOMs und Container-Images per cosign (Schlüssel oder Keyless/Sigstore, [OQ-013](../memory/OPEN_QUESTIONS.md#oq-013)); `SHA256SUMS` signiert | Signaturen |
| 11 | Provenance | SLSA-Provenance (Ziel: Build Level 3, angestrebt, nicht zugesagt) als in-toto-Attestation, an Image und Artefakte gehängt | Attestation |
| 12 | Veröffentlichung | Upload in APT-Suite des Kanals, Image-Registry, Release-Seite; erst nach erfolgreicher Signaturprüfung des veröffentlichten Ergebnisses (Verifikation „von außen“) | Verifikationslauf |
| 13 | Release Notes | Neue Funktionen, Fehlerkorrekturen, Security-Hinweise (CVE-IDs), Upgrade-Hinweise, Migrationen, Kompatibilitätsmatrix, unterstützte Distributionen und Architekturen (nur getestete als „unterstützt“, [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md)), bekannte Probleme (KI) | Release-Seite |
| 14 | Ankündigung | Kanal(e) nach Festlegung durch den Projektinhaber; bei Security-Releases zusätzlich Advisory | – |
| 15 | Nachbereitung | [PROJECT_STATUS.md](../PROJECT_STATUS.md), [CURRENT_STATE.md](../memory/CURRENT_STATE.md) aktualisieren; `CHANGELOG.md` „Unreleased“ öffnen | PR |

Ein Release gilt erst als veröffentlicht, wenn alle Schritte 1–13 nachweisbar abgeschlossen sind. Ein Schritt, der
nicht durchgeführt werden konnte, wird in den Release Notes genannt.

## 4. Verantwortlichkeiten

| Rolle | Aufgaben |
|---|---|
| Projektinhaber | Freigabe von Releases für `stable`, Verwahrung bzw. Freigabe der Signierschlüssel, Ankündigung, Entscheidung über Yank |
| Release-Verantwortlicher | Durchführung des Ablaufs §3, Tag-Signatur, Prüfung der Nachweise |
| Security-Owner | Security-Gate (§3 Schritt 5), Koordination von Security-Releases (§6) |
| CI-System | Build, SBOM, Signatur mit kurzlebigen Berechtigungen, Veröffentlichung |
| Coding-Agenten | Vorbereitung (Changelog-Entwurf, Release-Notes-Entwurf); **kein** Tag, **keine** Signatur, **keine** Veröffentlichung |

Solange nur eine Person beteiligt ist, übernimmt der Projektinhaber alle menschlichen Rollen.

## 5. Schlüsselverwaltung

Offen bis G-1 ([OQ-013](../memory/OPEN_QUESTIONS.md#oq-013)). Vorschlag:

| Schlüssel | Zweck | Verwahrung (Vorschlag) | Rotation |
|---|---|---|---|
| APT-Repository-Signaturschlüssel (OpenPGP) | `InRelease` je Kanal | Primärschlüssel offline (Hardware-Token), signierender Unterschlüssel in HSM/KMS mit CI-Zugriff nur für Release-Jobs | Unterschlüssel jährlich; Ablaufdatum gesetzt; neuer Keyring vor Ablauf per Paket verteilt (Vorschlag: `router-platform-archive-keyring`, Name provisorisch wie [OQ-001](../memory/OPEN_QUESTIONS.md#oq-001)) |
| cosign-Schlüssel bzw. Keyless-Identität | Artefakte, Images, SBOM, Provenance | KMS-gestützter Schlüssel oder Sigstore-Keyless mit OIDC-Identität des Release-Workflows | mit Release-Workflow-Änderung prüfen |
| Git-Tag-Signatur | Tags | persönlicher Schlüssel des Release-Verantwortlichen (Hardware-Token) | nach persönlicher Policy |

Regeln: Getrennte Schlüssel je Zweck; kein Signierschlüssel im Repository oder in langlebigen CI-Variablen ohne
Schutz; Zugriff nur aus geschützten Release-Workflows auf geschützten Tags; jede Nutzung ist protokolliert.
Kompromittierung: Widerruf, neuer Schlüssel, Neu-Signatur betroffener Artefakte, Security-Advisory. Diese Schlüssel sind
**getrennt** von der Laufzeit-PKI der Plattform (Controller-CA, Bundle-Signatur; [AGENT_SECURITY.md](../security/AGENT_SECURITY.md)).

## 6. Hotfix-Prozess

1. Fehler auf `main` beheben (PR mit Regressionstest).
2. Cherry-Pick auf `release/vX.Y` (Branch aus dem letzten Tag `vX.Y.Z`, falls noch nicht vorhanden).
3. Verkürzter Ablauf §3: Schritte 3–13 vollständig, Tests mindestens E1/E2 vollständig und betroffene Labor-Szenarien.
4. Veröffentlichung als `vX.Y.(Z+1)`.

Hotfixes enthalten keine neuen Funktionen und keine Schema-Migrationen außer bei zwingenden Sicherheitskorrekturen.

## 7. Security-Releases und koordinierte Offenlegung

- Meldungen gehen über den in [SECURITY.md](../../SECURITY.md) beschriebenen privaten Kanal ein, Erfassung als `SF-<NNN>`.
- Korrektur in einem privaten Fork bzw. Security Advisory; Review durch den Security-Owner; Tests ohne öffentliche CI-Logs mit Details.
- Abstimmung eines Veröffentlichungstermins mit dem Melder (Richtwert 90 Tage, kürzer bei aktiver Ausnutzung); CVE-Beantragung.
- Gleichzeitige Veröffentlichung von Patch-Releases für alle unterstützten Minor-Linien und Advisory mit betroffenen Versionen, Schweregrad (CVSS), Workaround und Upgrade-Pfad.
- Nach Offenlegung: Merge auf `main`, Threat Model und [RISKS.md](../memory/RISKS.md) aktualisieren.

## 8. Rückruf (Yank) eines Releases

Ein bereits veröffentlichtes Release wird **nie** überschrieben oder unter derselben Version neu gebaut.

| Schritt | Maßnahme |
|---|---|
| 1 | Entscheidung durch den Projektinhaber (Kriterien: Datenverlust, Sicherheitslücke, Routing-Störung, defekte Signatur) |
| 2 | Version aus den Paketlisten des Kanals entfernen (neue signierte `InRelease`), Image-Tag als zurückgezogen markieren; Artefakte bleiben zur Analyse archiviert |
| 3 | Release Notes und Advisory: Grund, betroffene Systeme, Handlungsanweisung (Update auf Folgeversion oder Software-Rollback, [UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)) |
| 4 | Folgeversion mit Korrektur veröffentlichen |
| 5 | Ursachenanalyse, Eintrag in [RISKS.md](../memory/RISKS.md) bzw. KI, Prozessanpassung |

Agents bzw. `rp-updater` verweigern Updates auf eine zurückgezogene Version (Vorschlag: signierte Sperrliste im Repository-Metadatenkanal, Details in [UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)).

## 9. Supply-Chain-Maßnahmen

| Maßnahme | Umsetzung (Vorschlag) |
|---|---|
| Dependency-Pinning | `go.mod`/`go.sum`, `package-lock.json` bzw. `pnpm-lock.yaml`, Container-Basisimages per Digest, Go-Toolchain per `toolchain` |
| Aktualisierungen | Dependabot oder Renovate mit gruppierten, regelmäßigen PRs; jede Aktualisierung durchläuft dieselben Pflicht-Checks |
| Schwachstellen | `govulncheck` (nur erreichbarer Code), `osv-scanner` über alle Lockfiles, Container-Scan der Images; täglich auf `main` und vor Release |
| Lizenzen | Automatischer Lizenzscan gegen die Allowlist in [LICENSING.md](LICENSING.md), blockierend |
| Secret-Scan | Auf jedem PR und auf der gesamten Historie periodisch |
| CI-Rechte | Minimale Token-Rechte je Workflow (`permissions:` standardmäßig `contents: read`); Schreib- und Signaturrechte nur im Release-Workflow auf geschützten Tags; keine Secrets für PRs aus Forks |
| Actions | Drittanbieter-Actions per vollständigem Commit-SHA gepinnt, nicht per Tag; Aktualisierung über Dependabot/Renovate |
| Runner | Release-Builds auf kurzlebigen Runnern ohne persistente Zustände; privilegierte Test-Runner (E2) haben keinen Zugriff auf Signaturmaterial |
| Generierter Code | Generierungs-Check in CI ([CODING_STANDARDS.md](CODING_STANDARDS.md)) |
| Verifikation beim Kunden | Installer und Updater prüfen APT-Signatur (`signed-by`-Keyring) und optional cosign-Signaturen ([INSTALLER_DESIGN.md](../deployment/INSTALLER_DESIGN.md)) |
