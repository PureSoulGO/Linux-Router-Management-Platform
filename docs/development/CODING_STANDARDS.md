# Coding Standards

> **Status:** Entwurf (Phase 0), verbindlich ab Phase 1 nach Freigabe G-0. Basiert auf
> [ADR-0001](../adr/ADR-0001-modular-monorepo.md), [ADR-0002](../adr/ADR-0002-go-backend-and-agent.md),
> [ADR-0013](../adr/ADR-0013-privilege-separation.md), [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md),
> [ADR-0017](../adr/ADR-0017-api-versioning.md) und [ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md) (alle Proposed).
> Werkzeugversionen sind Vorschläge (Recherchestand 2026-12, nicht verifiziert).

Diese Regeln gelten für Menschen und Coding-Agenten gleichermaßen ([AGENTS.md](../../AGENTS.md), [CLAUDE.md](../../CLAUDE.md)).
Abweichungen im Einzelfall werden im Code begründet (`//nolint:<linter> // reason: …`) und im Review bestätigt.
Grundsätzliche Abweichungen erfordern eine Änderung dieses Dokuments per PR.

## 1. Allgemeine Regeln

| # | Regel |
|---|---|
| CS-1 | Code, Bezeichner, Code-Kommentare, Log-Meldungen, Fehlertexte und Commit-Messages sind **Englisch** (C-001 in [DECISIONS.md](../memory/DECISIONS.md)). Dokumentation unter `docs/` ist Deutsch. |
| CS-2 | Kleine, nachvollziehbare Änderungen. Große Umbauten nur mit Begründung im PR und ggf. ADR. |
| CS-3 | Keine Secrets, keine produktiven IP-Adressen oder ASNs, keine Standardpasswörter im Code, in Tests oder Fixtures (C-005, [REQ-SEC-013](../REQUIREMENTS.md), [REQ-SEC-023](../REQUIREMENTS.md)). Beispiele nutzen ausschließlich Dokumentationspräfixe und Dokumentations-/private ASNs. |
| CS-4 | Sicherheitsprüfungen (Linter, Scanner, Tests, TLS-Verifikation, Signaturprüfung) werden **nie** als Workaround deaktiviert. |
| CS-5 | Keine versteckten Debug-Endpunkte, Backdoors oder undokumentierten Feature-Flags, die Autorisierung umgehen. |
| CS-6 | Generierter Code liegt neben seiner Quelle, ist eingecheckt und wird in CI auf Aktualität geprüft ([REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md), Regel 5). Generierter Code wird nie von Hand editiert. |
| CS-7 | Jede Datei endet mit Zeilenumbruch, UTF-8, LF. Einrückung und Zeilenenden regelt `.editorconfig`. |

## 2. Go

### 2.1 Formatierung und Linting

- `gofmt` (über `gofumpt` als Vorschlag) und `goimports` mit lokalem Präfix des Moduls; die Importgruppen sind Standardbibliothek · Drittanbieter · eigenes Modul.
- Go-Toolchain in `go.mod` per `toolchain`-Direktive gepinnt (aktuelles stabiles Release).
- `golangci-lint` mit eingecheckter Konfiguration unter `tools/`. Vorgeschlagenes Profil:

| Kategorie | Linter (Vorschlag) |
|---|---|
| Korrektheit | `govet` (alle Analyzer inkl. `copylocks`, `loopclosure`), `staticcheck`, `errcheck`, `ineffassign`, `unused`, `nilerr`, `nilnil` |
| Fehlerbehandlung | `errorlint`, `wrapcheck` (an Paketgrenzen), `err113` |
| Kontext | `contextcheck`, `noctx`, `containedctx` |
| Sicherheit | `gosec`, `bodyclose`, `sqlclosecheck`, `rowserrcheck`, `forbidigo` (Verbote aus §2.8), `depguard` (Abhängigkeitsrichtung aus §2.9) |
| Stil/Wartbarkeit | `revive`, `gocritic`, `misspell`, `unconvert`, `unparam`, `gocognit` (Schwelle 30, Vorschlag), `nolintlint` (jede `nolint` braucht Begründung) |
| Tests | `thelper`, `tparallel`, `paralleltest` |

- Zusätzlich in CI: `go vet ./...`, `govulncheck ./...`, `go test -race` (siehe [TEST_STRATEGY.md](TEST_STRATEGY.md)).

### 2.2 Fehlerbehandlung

- Fehler werden **immer** behandelt oder mit Kontext weitergegeben: `fmt.Errorf("apply step %s: %w", step.ID, err)`.
- Fachlich unterscheidbare Fehler sind **typisiert** (Sentinel-Werte `var ErrRevisionConflict = errors.New(…)` oder Typen mit Feldern, z. B. `*ValidationError{Path, Code}`). Prüfung ausschließlich mit `errors.Is`/`errors.As`, nie über Stringvergleich.
- Fehler, die an die REST-API gelangen, tragen einen stabilen maschinenlesbaren `code` (C-011, z. B. `config.validation.reference_missing`) und werden zentral auf RFC 9457 `application/problem+json` abgebildet ([API_DESIGN.md](../api/API_DESIGN.md)). Interne Details (Stacktraces, SQL, Pfade) gelangen nie in die Antwort, nur `request_id` zur Korrelation.
- Fehlermeldungen beginnen klein, ohne Satzzeichen am Ende, ohne „failed to“-Ketten.
- `panic` nur für echte Programmierfehler (verletzte Invarianten) und bei Initialisierung in `main`. Jeder Goroutine-Einstieg in langlebigen Diensten hat ein `recover`, das loggt, Audit-relevante Zustände sichert und kontrolliert beendet.

### 2.3 `context.Context`

- Jede Funktion, die I/O ausführt, blockieren kann oder Netzwerk-, Datenbank-, Netlink- oder Helper-Aufrufe macht, nimmt `ctx context.Context` als **ersten** Parameter.
- Kontexte werden nicht in Structs gespeichert (`containedctx`). `context.Background()` nur in `main`, Tests und klar begründeten Hintergrundprozessen.
- Jeder externe Aufruf hat ein Timeout bzw. eine Deadline. Abbruch (`ctx.Done()`) wird in Schleifen geprüft.
- Request-Metadaten (`request_id`, Principal, Tenant) werden über typisierte Kontext-Schlüssel transportiert; Autorisierungsentscheidungen lesen den Principal nie aus ungeprüften Eingaben.

### 2.4 Zustand und Struktur

- **Keine globalen veränderlichen Zustände.** Keine paketweiten Variablen außer Konstanten, Sentinel-Fehlern und unveränderlichen Tabellen. Abhängigkeiten werden per Konstruktor injiziert (`NewService(store Store, log *slog.Logger, …)`).
- `init()` nur für Registrierungen ohne Seiteneffekte nach außen (kein I/O, keine Netzwerkzugriffe).
- Schnittstellen werden beim **Konsumenten** definiert und sind klein.
- `cmd/` enthält nur Verdrahtung, keine Fachlogik ([REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md), Regel 3).
- Zeit und Zufall werden über Schnittstellen bereitgestellt (`Clock`, `rand.Reader`), damit Tests deterministisch sind. Kryptografischer Zufall ausschließlich über `crypto/rand`.

### 2.5 Logging

- Ausschließlich `log/slog` mit `slog.JSONHandler` nach stdout/stderr (journald übernimmt, C-007, [REQ-MON-011](../REQUIREMENTS.md)).
- Schlüssel in `snake_case`, Pflichtfelder je nach Kontext: `component`, `request_id`, `router_id`, `revision`, `job_id`, `tenant_id`.
- Level: `DEBUG` (Entwicklung, standardmäßig aus), `INFO` (Zustandsübergänge), `WARN` (degradiert, aber funktionsfähig), `ERROR` (Aktion fehlgeschlagen).
- **Keine Secrets in Logs** ([REQ-SEC-013](../REQUIREMENTS.md)): Passwörter, Tokens, Schlüssel, Bootstrap-Tokens, PSKs, Session-IDs, vollständige Konfigurations-Bundles mit Secret-Feldern. Secret-Typen implementieren `slog.LogValuer` und `fmt.Formatter`/`String()` mit Rückgabe `***` ([SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md)). Tests prüfen das.
- Logs sind kein Audit-Ersatz: sicherheitsrelevante Aktionen gehen zusätzlich an die Audit Engine ([AUDIT_LOGGING.md](../security/AUDIT_LOGGING.md)).
- Keine ungefilterten Benutzereingaben als Log-Nachricht (Log-Injection); Eingaben nur als strukturierte Attribute.

### 2.6 Nebenläufigkeit

- Jede gestartete Goroutine hat einen definierten Besitzer und ein Ende (`errgroup.Group` mit Kontext bevorzugt). Keine „fire and forget“-Goroutinen.
- Geteilter Zustand wird per `sync.Mutex` oder Channels geschützt; die gewählte Strategie wird am Typ kommentiert. Kein Kopieren von Mutex-haltigen Werten.
- Kanäle werden vom Sender geschlossen. Gepufferte Kanäle nur mit begründeter Größe.
- Apply-Pipeline und Journal sind pro Router **serialisiert** ([CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md)); Parallelität innerhalb eines Apply-Laufs nur, wo die Ressourcen-Ordnung es erlaubt.
- Alle Tests laufen in CI mit `-race`.

### 2.7 Eingabevalidierung

- Validierung **am Rand**: REST-Handler (gegen OpenAPI-Schema und fachliche Regeln), gRPC-Endpunkte, CLI-Argumente, Importe (FRR-Konfiguration, Backups), Integrationen (TransFibre, NetBox, Webhooks).
- Nach der Validierung werden typisierte Werte weitergereicht (z. B. `netip.Prefix`, `netip.Addr`, eigener `InterfaceName`-Typ mit Längen- und Zeichensatzprüfung), keine rohen Strings.
- Der Helper validiert jede Operation **erneut** unabhängig vom Agent ([PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md)). Validierung im Agent ersetzt die Prüfung im Helper nie.
- Größenlimits für alle Eingaben (Request-Body, Protobuf-Nachrichten, Uploads, Listenlängen).
- Ausgehende HTTP-Aufrufe zu konfigurierbaren Zielen (Webhooks, S3, OIDC, NetBox) laufen über einen gemeinsamen Client mit SSRF-Schutz (Ziel-Allowlist bzw. Sperre privater/Link-Local-Adressen, soweit nicht ausdrücklich erlaubt; [REQ-SEC-012](../REQUIREMENTS.md)).

### 2.8 Verbote

| Verbot | Begründung / erlaubte Ausnahme | Durchsetzung |
|---|---|---|
| `os/exec` außerhalb von `internal/helper/ops/` | Externe Programme (z. B. `nft`, `frr-reload.py`, `vtysh`) nur im Helper-Operationskatalog mit absolutem Pfad und fester argv-Vorlage ([ADR-0013](../adr/ADR-0013-privilege-separation.md), [REQ-SEC-019](../REQUIREMENTS.md), [REQ-SEC-020](../REQUIREMENTS.md)). Ausnahmen: `rp-installer`/`rp-updater` für den Paketmanager der Distribution, ebenfalls über eine feste Allowlist; Entwicklerwerkzeuge unter `tools/`. | `forbidigo`, `depguard`, Review durch Security-Owner |
| `sh -c`, `bash -c` oder jede Shell als Interpreter | Kein Aufbau von Befehlen aus Strings, unabhängig von der Herkunft der Daten. | `forbidigo` (Muster auf `"sh"`, `"-c"`), Review |
| String-Konkatenation oder `fmt.Sprintf` für SQL | Ausschließlich parametrisierte Abfragen ([REQ-SEC-012](../REQUIREMENTS.md)). Dynamische Spalten/Sortierungen nur über Allowlist-Abbildung. | `gosec` G201/G202, Review |
| `unsafe`, cgo | Nur mit ADR ([ADR-0002](../adr/ADR-0002-go-backend-and-agent.md)). GPL-Bibliotheken (z. B. libnftables) werden nie per cgo gelinkt ([ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md)). | `CGO_ENABLED=0` im Build, `depguard` |
| `panic` als Kontrollfluss | Fehler werden als `error` zurückgegeben. | `revive`, Review |
| `math/rand` für sicherheitsrelevante Werte | Nur `crypto/rand`. | `gosec` G404 |
| `InsecureSkipVerify`, eigene Krypto-Primitive | TLS-Prüfung bleibt aktiv; nur Standardbibliothek bzw. `golang.org/x/crypto`. | `gosec` G402, Review |
| Dynamisches Nachladen von Code (`plugin`) | Kein Laufzeit-Plugin-System ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md), §8). | `depguard` |
| `flush ruleset`, Änderungen an Fremdtabellen | Nur eigene Tabellen mit Präfix `rp_` (C-009, [ADR-0005](../adr/ADR-0005-nftables-firewall-engine.md)). | Helper-Validierung, Tests |

### 2.9 Abhängigkeitsrichtung

Verbindlich nach [REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md), Regel 4:
`cmd → controller|agent|helper → features|config|pal|store → platform`.

- `internal/helper` importiert **nicht** `controller`, `api`, `auth` oder `store/postgres`. Der Helper hat die kleinstmögliche Abhängigkeitsmenge.
- `internal/platform` importiert keine anderen internen Pakete.
- Zyklen sind verboten. Die Richtung wird per `depguard`-Regeln in CI erzwungen.

### 2.10 Neue Abhängigkeiten

Jede neue direkte Abhängigkeit (Go-Modul, npm-Paket, Container-Basisimage, Build-Werkzeug) wird im PR begründet:

| Prüfpunkt | Anforderung |
|---|---|
| Lizenz | Auf der Allowlist in [LICENSING.md](LICENSING.md); sonst ADR. |
| Wartung | Aktive Pflege (Releases bzw. Commits der letzten 12 Monate, Reaktion auf Security-Meldungen), mehr als ein Maintainer bevorzugt. |
| Sicherheit | Keine offenen bekannten Schwachstellen (`govulncheck`, `osv-scanner`); Security-Policy vorhanden bevorzugt. |
| Umfang | Transitive Abhängigkeiten angemessen; keine Bibliothek für triviale Funktionen. |
| cgo | Keine cgo-Abhängigkeit ohne ADR. |
| Helper | Neue Abhängigkeiten in `internal/helper` erfordern zusätzliches Security-Review. |

Versionen werden über `go.sum` bzw. Lockfiles gepinnt ([RELEASE_PROCESS.md](RELEASE_PROCESS.md), §8).

### 2.11 Tests (Go)

- Tabellengetriebene Tests mit `t.Run(tc.name, …)`, `t.Parallel()` wo möglich, Hilfsfunktionen mit `t.Helper()`.
- Standardbibliothek `testing` als Basis; zusätzliche Assertion-Bibliotheken nur nach Abhängigkeitsprüfung (§2.10).
- Fuzz-Tests (`func FuzzXxx(f *testing.F)`) für Parser, Validatoren und Helper-Eingaben.
- Testnamen und Fixtures referenzieren REQ-IDs, wo sinnvoll (Traceability, [TEST_STRATEGY.md](TEST_STRATEGY.md), §6).
- Tests, die Root oder Netzwerk-Namespaces benötigen, tragen ein Build-Tag (Vorschlag: `//go:build netns`) und laufen nur auf privilegierten Runnern.

## 3. TypeScript und React (`web/`)

| Regel | Detail |
|---|---|
| Compiler | `strict: true`, zusätzlich `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitOverride`. |
| Typen | Kein `any` (ESLint `@typescript-eslint/no-explicit-any` als Fehler). Unbekannte Daten sind `unknown` und werden per Schema validiert. API-Typen werden aus der OpenAPI-Spezifikation generiert, nicht handgeschrieben. |
| Linting/Format | ESLint mit `typescript-eslint` (type-checked), `eslint-plugin-react-hooks`, `eslint-plugin-jsx-a11y`; Prettier für Formatierung. |
| XSS | Kein `dangerouslySetInnerHTML`, kein `eval`, kein `new Function`. Externe Links mit `rel="noopener noreferrer"`. Content Security Policy ohne `unsafe-inline`/`unsafe-eval` ([REQ-SEC-012](../REQUIREMENTS.md)). |
| i18n | Jeder sichtbare Text über i18next-Schlüssel (de, en; [REQ-UI-003](../REQUIREMENTS.md)). Hartkodierte UI-Texte sind ein Lint-Fehler (Vorschlag: `i18next/no-literal-string`). Neue Schlüssel werden in beiden Sprachen angelegt. |
| Barrierefreiheit | Tastaturbedienbarkeit, sichtbarer Fokus, semantische Elemente, Labels für alle Eingaben, Kontraste nach WCAG 2.2 AA ([REQ-UI-012](../REQUIREMENTS.md), [DESIGN_SYSTEM.md](../frontend/DESIGN_SYSTEM.md)). Automatisierte Prüfung (z. B. axe in Playwright) als Vorschlag. |
| Zustand | Serverzustand über TanStack Query; kein Duplizieren von Serverzustand in globalen Stores. |
| Secrets | Keine Tokens in `localStorage`/`sessionStorage`; Sessions laufen über das HttpOnly-Cookie `__Host-rp_session` ([AUTHENTICATION.md](../security/AUTHENTICATION.md)). |
| Fehler | Fehlerdialoge zeigen `code` und `request_id` kopierbar an ([REQ-UI-008](../REQUIREMENTS.md)). |
| API-Parität | Keine UI-Funktion ohne entsprechenden API-Endpunkt ([REQ-API-002](../REQUIREMENTS.md)). |

## 4. SQL und Migrationen

- Schemaänderungen ausschließlich über versionierte, vorwärtsgerichtete Migrationen unter `internal/store/` ([REQ-UPD-004](../REQUIREMENTS.md), [ADR-0010](../adr/ADR-0010-postgresql-and-sqlite.md)). Bereits veröffentlichte Migrationen werden nie verändert.
- Destruktive Änderungen (Spalte entfernen, Typ ändern) in zwei Schritten über mindestens ein Release (expand → contract), damit N-1-Kompatibilität während Updates erhalten bleibt ([UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)).
- Jede Abfrage ist parametrisiert. Dynamische Teile (Sortierung, Filterfelder) werden gegen eine feste Allowlist abgebildet.
- Mandantenfähige Tabellen haben eine nicht-nullbare Spalte `tenant_id`. Jede Abfrage filtert serverseitig danach ([ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md)); PostgreSQL Row-Level Security ergänzt als Defense-in-Depth (Vorschlag). Der Store bietet keine Methode ohne Tenant-Parameter für mandantenfähige Daten.
- Secret-Felder werden nur verschlüsselt gespeichert ([ADR-0018](../adr/ADR-0018-secrets-management.md)).
- SQL muss auf PostgreSQL und – soweit der Local Mode es braucht – auf SQLite laufen; Dialektunterschiede werden im Store gekapselt und beide Backends getestet ([OQ-003](../memory/OPEN_QUESTIONS.md#oq-003)).
- Bezeichner in `snake_case`, Tabellen im Plural, Zeitstempel als `timestamptz` in UTC.

## 5. Protobuf (`proto/`)

- Formatierung und Linting mit `buf format` / `buf lint` (Vorschlag), Breaking-Change-Prüfung mit `buf breaking` gegen den letzten Release-Tag.
- Feldnummern werden **nie** wiederverwendet. Entfernte Felder und Namen werden mit `reserved` markiert.
- Pakete versioniert (`rp.agent.v1`, `rp.helper.v1`). Inkompatible Änderungen nur in einem neuen Paket.
- Enums beginnen mit `<NAME>_UNSPECIFIED = 0`; unbekannte Werte werden vom Empfänger als Fehler behandelt, nicht als Standard.
- Die Helper-Schnittstelle bildet ausschließlich typisierte Operationen ab, keine generischen Felder wie `string command` oder `repeated string args` ([PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md)).
- Kompatibilität zwischen Controller und Agent gemäß [AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md) und [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021).

## 6. OpenAPI (`api/openapi/`)

- OpenAPI 3.1 ist die Quelle der Wahrheit für die REST-API ([ADR-0017](../adr/ADR-0017-api-versioning.md), [API_DESIGN.md](../api/API_DESIGN.md)); Server-Schnittstellen und Frontend-Typen werden daraus generiert.
- Linting in CI (Vorschlag: Spectral oder Redocly mit eigenem Regelsatz: `operationId` Pflicht, Fehlerantworten als `application/problem+json`, Pagination-Parameter einheitlich, Security-Scheme an jeder Operation).
- Breaking-Change-Prüfung gegen den letzten Release (Vorschlag: oasdiff). Breaking Changes innerhalb von `/api/v1` blockieren den Merge.
- Jede Operation dokumentiert benötigte Scopes und Rollen; jeder schreibende Endpunkt wird auditiert ([REQ-API-011](../REQUIREMENTS.md)).
- Beispiele nur mit Dokumentationsressourcen (C-005).

## 7. Shell

- Shell-Skripte **nur** für Entwicklerwerkzeuge (`tools/`) und, wo unvermeidbar, minimale Paket-Maintainer-Skripte (`packaging/deb/`), die selbst nur `rp-installer` aufrufen. Produktlogik ist nie in Shell geschrieben.
- Kopf: `#!/usr/bin/env bash` und `set -euo pipefail`; Variablen immer gequotet; `shellcheck` ohne Befund in CI.
- Keine Ausführung von Remote-Inhalten (`curl | sh`) in Skripten oder Dokumentation.

## 8. Kommentare und Code-Dokumentation

- Sprache Englisch. Jedes exportierte Symbol hat einen Doc-Kommentar, der mit dem Namen beginnt.
- Kommentare erklären das **Warum**, nicht das Was. Sicherheitsrelevante Annahmen (z. B. „input already validated by …“) werden explizit benannt und dürfen im Helper nicht als Ersatz für Validierung dienen.
- `TODO` nur mit Verweis: `// TODO(TD-012): …` bzw. `// TODO(KI-004): …` (C-004).
- Verweise auf Anforderungen und ADRs im Code: `// See ADR-0012.`, `// Implements REQ-CFG-011.`

## 9. Durchsetzung

| Ebene | Mechanismus |
|---|---|
| Lokal | `make lint` / `make test` (Vorschlag), optional pre-commit-Hooks |
| CI | Pflicht-Checks auf jedem PR: Format, Lint, Tests, Generierungs-Check, Lizenzscan, Vulnerability-Scan, OpenAPI/Protobuf-Breaking-Check ([GIT_WORKFLOW.md](GIT_WORKFLOW.md)) |
| Review | Checkliste in [DEFINITION_OF_DONE.md](DEFINITION_OF_DONE.md) und [SECURITY_CHECKLIST.md](../security/SECURITY_CHECKLIST.md) |
