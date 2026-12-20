# ADR-0001: Modulares Monorepository

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | alle (Controller, Agent, Helper, CLI, Installer, Updater, Web-UI, Protokolle, Paketierung, Doku) |
| Verwandte ADRs | [ADR-0002](ADR-0002-go-backend-and-agent.md), [ADR-0008](ADR-0008-controller-agent-architecture.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0014](ADR-0014-react-typescript-frontend.md), [ADR-0020](ADR-0020-packages-and-signed-updates.md) |
| Anforderungen | REQ-ARCH-001, REQ-ARCH-002, REQ-ARCH-009, REQ-SEC-017, REQ-UPD-003 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Die Plattform besteht aus zwölf geforderten Komponenten (REQ-ARCH-002), die laut
[SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md) auf wenige Prozesse abgebildet werden:
`rp-controller`, `rp-agent`, `rp-helper`, `rpctl`, `rp-installer`, `rp-updater` sowie eine Web-UI.
Controller und Agent teilen sich das Konfigurationsmodell, die Validierung und die Protobuf-Definitionen.
Releases erfolgen nach SemVer im Lockstep für alle Komponenten ([ADR-0020](ADR-0020-packages-and-signed-updates.md)).
Das Team ist klein; mehrere Coding-Agenten (Claude Code, Codex) arbeiten parallel am selben Code.
Der Auftrag fordert ausdrücklich ein modulares Monorepository ohne unnötige Microservices (REQ-ARCH-001).

## Problemstellung

Wie wird der Quellcode organisiert, damit geteilte Modelle und Protokolle konsistent bleiben, atomare
Änderungen über Komponenten hinweg möglich sind und die Komplexität von Build, Release und Betrieb gering bleibt?

## Betrachtete Alternativen

| Alternative | Konsistenz geteilter Typen | Release-Aufwand | Betriebskomplexität | Isolation | Bewertung |
|---|---|---|---|---|---|
| **A: Modulares Monorepo, ein Go-Modul, wenige Prozesse (Vorschlag)** | ++ (ein Commit ändert Modell, Agent, Controller, UI) | ++ (ein Versionsstand) | ++ | o (über `internal/`-Grenzen und Linter) | **empfohlen** |
| B: Polyrepo (je Komponente ein Repository) | −− (Versionskopplung über Modulversionen) | − (Matrix aus Versionen) | o | + | verworfen |
| C: Microservices (Auth, Config, Inventory, Metrics … als eigene Dienste) | − | −− | −− (Service Discovery, verteilte Transaktionen, mehr Angriffsfläche) | ++ | verworfen |
| D: Monorepo mit mehreren Go-Modulen (je Binary ein Modul) | o | − (`replace`-Direktiven, Workspaces) | ++ | + | vorerst verworfen |

## Vorgeschlagene Entscheidung

Vorschlag:

1. Ein einziges Repository enthält Go-Code, Protobuf-Definitionen (`proto/`), OpenAPI-Spezifikation
   (`api/openapi/`), Web-Frontend (`web/`), Paketierung (`packaging/`), Deployment-Vorlagen (`deploy/`),
   Tests (`test/`) und Dokumentation (`docs/`).
2. **Ein Go-Modul** (`go.mod` im Root) für alle Go-Komponenten. Einstiegspunkte unter `cmd/<binary>/`
   enthalten nur Verdrahtung, Fachlogik liegt in `internal/`.
3. Das Web-Frontend liegt in `web/` mit eigenem `package.json` und eigener Toolchain; die gebauten statischen
   Assets werden in das Controller-Paket aufgenommen.
4. Keine Microservices: Engines (Configuration, Monitoring, Backup, Audit) sind Module innerhalb von
   `rp-controller` bzw. `rp-agent`, nicht eigene Dienste. Eigene Prozesse gibt es nur, wo eine Sicherheits-
   oder Rollengrenze es erfordert (Helper, CLI, Installer, Updater).
5. Die verbindliche Verzeichnisstruktur und die Abhängigkeitsregeln stehen in
   [REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md). Weitere Go-Module erfordern einen neuen ADR
   (z. B. für ein späteres SDK, REQ-EXT-009).

## Begründung

- Controller und Agent müssen dasselbe Konfigurationsmodell und dieselbe Validierung verwenden
  ([ADR-0011](ADR-0011-declarative-configuration-model.md)); ein Repository verhindert Versionsdrift dieser Typen.
- Protokolländerungen (Protobuf) und deren Implementierung auf beiden Seiten erfolgen in einem Commit und
  werden in einer CI-Pipeline gemeinsam getestet.
- Lockstep-Versionierung (REQ-UPD-003) ist im Monorepo trivial.
- Leitprinzip P7 (Einfachheit) aus [SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md):
  Microservices würden verteilte Fehlerfälle erzeugen, die für die erwartete Skalierung
  ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)) nicht nötig sind.
- Ein Go-Modul vermeidet `replace`-Direktiven und Workspaces und vereinfacht Dependency Scanning und SBOM
  (REQ-SEC-017): ein `go.sum`, ein Abhängigkeitsgraph.

## Vorteile

- Atomare, komponentenübergreifende Änderungen und Reviews.
- Eine CI, ein Lint-Regelwerk, ein SBOM-Lauf pro Release.
- Gemeinsame Testinfrastruktur (Netzwerk-Namespace-Tests, Topologien) für alle Komponenten.
- Klare Orientierung für Coding-Agenten: eine Struktur, ein Ort pro Belang.

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Der Helper zieht über Importe versehentlich große Teile der Codebasis (Controller, DB) ein und wächst in seiner Angriffsfläche. | Import-Verbote per Linter-Regel (z. B. `depguard` in golangci-lint) gemäß Abhängigkeitsrichtung in [REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md); CI prüft Binary-Größe und Importgraph von `rp-helper`. |
| Ein Go-Modul bedeutet einen gemeinsamen Abhängigkeitsgraphen; eine verwundbare Bibliothek des Controllers erscheint im SBOM des Agent-Pakets. | `govulncheck` analysiert erreichbaren Code pro Binary; SBOM pro Paket aus dem tatsächlich gelinkten Binary erzeugen. |
| CI-Laufzeit wächst mit dem Repository. | Pfadbasierte Jobs, Test-Caching; schwere Topologie-Tests nur bei relevanten Pfaden und nightly. |
| Frontend- und Go-Toolchain im selben Repo. | Getrennte Jobs; `web/` ist build-seitig unabhängig, Artefakt-Übergabe nur über gebaute Assets. |

## Sicherheitsauswirkungen

- Positiv: ein zentraler Ort für Dependency Scanning, Secret Scanning und Signatur-Pipeline.
- Risiko: Ungewollte Kopplung erhöht die Angriffsfläche des privilegierten Helpers (TB3). Gegenmaßnahme siehe
  oben und [ADR-0013](ADR-0013-privilege-separation.md).
- Kein Laufzeit-Plugin-System: Erweiterungen sind Teil des signierten Monorepos
  ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md), Abschnitt 8).

## Auswirkungen auf Betrieb und Wartung

- Ein Release-Tag erzeugt alle Pakete und Images in einer Version ([RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md)).
- Pakete werden trotz eines Repositorys getrennt ausgeliefert (`router-platform-agent`,
  `router-platform-controller`, `router-platform-standalone`), sodass auf Routern kein Controller-Code installiert wird.
- Branch- und Review-Regeln gelten einheitlich ([GIT_WORKFLOW.md](../development/GIT_WORKFLOW.md)).

## Revisionsbedingungen

- Ein öffentliches Go- oder TypeScript-SDK wird mit eigener Versionierung veröffentlicht (REQ-EXT-009).
- Komponenten benötigen nachweislich unabhängige Release-Zyklen (z. B. Agent-Hotfixes ohne Controller-Release).
- Die Repository-Größe oder CI-Laufzeit behindert die Entwicklung messbar trotz Caching.
- Skalierungsanforderungen ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)) erzwingen eine horizontale Aufteilung des Controllers.

## Referenzen

- Go Modules Reference: https://go.dev/ref/mod
- Go-Projektstruktur (`internal/`): https://go.dev/doc/modules/layout
- golangci-lint `depguard`: https://golangci-lint.run/
- Interne Dokumente: [REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md), [COMPONENTS.md](../architecture/COMPONENTS.md)
