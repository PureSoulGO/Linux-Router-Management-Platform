# Git-Workflow

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0001](../adr/ADR-0001-modular-monorepo.md) (Proposed).
> Ergänzt [CONTRIBUTING.md](../../CONTRIBUTING.md) und [AGENTS.md](../../AGENTS.md). Die Plattform für Hosting und CI
> ist noch nicht entschieden (Vorschlag GitHub mit GitHub Actions, [OQ-013](../memory/OPEN_QUESTIONS.md#oq-013)).

## 1. Grundmodell: Trunk-basiert

| Element | Regel |
|---|---|
| `main` | Einziger langlebiger Branch. Immer baubar, alle Pflicht-Checks grün. Geschützt: kein direkter Push, kein Force-Push, keine Löschung, lineare Historie (Squash- oder Rebase-Merge). |
| Arbeits-Branches | Kurzlebig (Ziel: Merge innerhalb weniger Tage), von aktuellem `main` abgezweigt, regelmäßig per Rebase aktualisiert. |
| Release-Branches | Nur bei Bedarf für Hotfixes eines bereits veröffentlichten Minor-Releases: `release/vX.Y` ([RELEASE_PROCESS.md](RELEASE_PROCESS.md), §5). |
| Unfertige Funktionen | Hinter einem dokumentierten, standardmäßig deaktivierten Feature-Flag oder gar nicht in `main`. Unfertiges wird nie als produktionsbereit gekennzeichnet. |

## 2. Branch-Namen

Format: `<typ>/<kurzbeschreibung>` bzw. `<typ>/<id>-<kurzbeschreibung>`, nur Kleinbuchstaben, Ziffern und `-`.

| Präfix | Zweck | Beispiel |
|---|---|---|
| `feat/` | Neue Funktion | `feat/t-2.04-commit-confirmed` |
| `fix/` | Fehlerbehebung | `fix/ki-007-journal-replay` |
| `docs/` | Nur Dokumentation | `docs/adr-0012-fallback` |
| `chore/` | Build, CI, Abhängigkeiten, Aufräumen | `chore/bump-golangci-lint` |
| `test/` | Nur Tests oder Testinfrastruktur | `test/netns-bgp-topology` |
| `security/` | Nicht-öffentliche Sicherheitskorrekturen (nur in privatem Fork/Advisory, siehe §8) | – |
| `claude/` | Von Claude Code erstellte Branches | `claude/phase-0-foundation` |
| `codex/` | Von Codex erstellte Branches | `codex/t-1.03-golangci-config` |
| `release/` | Hotfix-Linie eines Minor-Releases | `release/v1.2` |

## 3. Commits

### 3.1 Conventional Commits

Format nach https://www.conventionalcommits.org/ (Englisch, C-001):

```
<type>(<scope>): <summary in imperative, max. 72 chars>

<body: why, not what; wrap at 72>

Refs: T-2.04, REQ-CFG-011
```

| `type` | Verwendung |
|---|---|
| `feat`, `fix` | Funktion bzw. Fehlerbehebung (erscheinen im Changelog) |
| `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore` | Sonstige Änderungen |
| `security` | Sicherheitskorrektur (erscheint im Changelog unter „Security“) |

- `scope` ist die Komponente bzw. das Paket: `agent`, `helper`, `controller`, `api`, `web`, `cli`, `installer`, `updater`, `config`, `pal`, `store`, `proto`, `packaging`, `docs`, `adr`.
- Breaking Changes: `!` nach dem Typ und Footer `BREAKING CHANGE: …`.
- Footer `Refs:` mit Task-, Requirement-, ADR-, KI- oder SF-IDs (C-004) für Traceability.
- Ein Commit ist eine logische Einheit und kompiliert für sich.
- Attributionszeilen von Coding-Agenten (z. B. `Co-Authored-By:`) folgen den Vorgaben in [AGENTS.md](../../AGENTS.md).

### 3.2 Signierte Commits

Signierte Commits (SSH- oder OpenPGP-Signatur) werden **empfohlen**, für Maintainer mit Merge-Rechten auf `main` als Pflicht vorgeschlagen. Die Branch-Protection kann „Require signed commits“ aktivieren, sobald alle Beteiligten eingerichtet sind (Entscheidung des Projektinhabers).

## 4. Pull Requests

### 4.1 Größe und Zuschnitt

- Ein PR adressiert **eine** Aufgabe (`T-<Phase>.<NN>`) oder einen Teil davon.
- Richtwert: unter 400 geänderte Zeilen ohne generierten Code. Größere PRs werden begründet oder aufgeteilt (Vorbereitung, Kern, Aufräumen).
- Generierter Code und Lockfile-Änderungen werden im PR-Text getrennt ausgewiesen.

### 4.2 PR-Vorlage

Die Vorlage liegt unter `.github/` und enthält mindestens:

| Abschnitt | Inhalt |
|---|---|
| Zusammenfassung | Was und warum, verknüpfte IDs (T-, REQ-, ADR-, KI-, SF-) |
| Art der Änderung | feat / fix / docs / security / breaking |
| Tests | Welche Tests ausgeführt wurden, **mit tatsächlichem Ergebnis** (keine erfundenen Resultate, [REQ-TST-005](../REQUIREMENTS.md)); was nicht getestet wurde und warum |
| Sicherheit | Berührt die Änderung eine Vertrauensgrenze (TB1–TB4), den Helper, AuthN/AuthZ, Secrets, Krypto, Mandantentrennung? Threat-Model-Check durchgeführt? |
| Kompatibilität | API-, Protobuf-, Schema- oder Konfigurationsmodell-Änderung? Migration? |
| Dokumentation | Aktualisierte Dokumente, ADR |
| Projektstatus | [PROJECT_STATUS.md](../PROJECT_STATUS.md) und Gedächtnis ([CURRENT_STATE.md](../memory/CURRENT_STATE.md), ggf. [DECISIONS.md](../memory/DECISIONS.md), [OPEN_QUESTIONS.md](../memory/OPEN_QUESTIONS.md), [RISKS.md](../memory/RISKS.md)) aktualisiert |
| Checkliste | Verweis auf [DEFINITION_OF_DONE.md](DEFINITION_OF_DONE.md) |

### 4.3 Pflicht-Checks vor dem Merge (Vorschlag)

Format und Lint (Go, TypeScript, Shell, Protobuf, OpenAPI) · Unit- und Integrationstests · Generierungs-Check · `govulncheck` und `osv-scanner` · Lizenzscan · Secret-Scan · Breaking-Change-Prüfung für OpenAPI und Protobuf · Build aller Binaries für AMD64 und ARM64. Details: [TEST_STRATEGY.md](TEST_STRATEGY.md) und [RELEASE_PROCESS.md](RELEASE_PROCESS.md).

### 4.4 Reviews

| Regel | Detail |
|---|---|
| Mindestens 1 Review | Durch eine berechtigte Person, die nicht Autor ist. Ein Coding-Agent zählt nicht als Reviewer. |
| Sicherheitsrelevante Pfade | Zusätzliches Review durch eine als Security-Owner benannte Person (CODEOWNERS, Vorschlag). Pfade: `internal/helper/`, `internal/auth/`, `internal/authz/`, `internal/pki/`, `internal/secrets/`, `internal/audit/`, `proto/` (Helper-API), `packaging/systemd/`, `packaging/apparmor/`, `packaging/selinux/`, `packaging/deb/` (Maintainer-Skripte), `.github/workflows/`, Release- und Signatur-Konfiguration. |
| Architekturänderungen | Erfordern einen ADR, der vor oder mit dem Code gemerged wird. |
| Veraltete Freigaben | Neue Commits nach einem Approve setzen die Freigabe zurück (Branch-Protection „dismiss stale reviews“). |
| Konversationen | Alle Review-Kommentare sind aufgelöst. |

Solange das Projekt nur einen Maintainer hat, übernimmt der Projektinhaber beide Rollen; sicherheitsrelevante PRs werden dann zusätzlich mit [SECURITY_CHECKLIST.md](../security/SECURITY_CHECKLIST.md) dokumentiert geprüft.

## 5. Umgang mit Agent-Branches

Coding-Agenten (Claude Code, Codex) arbeiten nach [AGENTS.md](../../AGENTS.md) und [CLAUDE.md](../../CLAUDE.md):

1. Agenten arbeiten ausschließlich auf eigenen Branches (`claude/…`, `codex/…`), nie direkt auf `main`.
2. Agenten mergen nicht selbst, ändern keine Branch-Protection, Repository-Einstellungen oder Secrets und führen keinen Force-Push auf fremde Branches aus.
3. Ein Agent-PR enthält im Text: Auftrag/Task-ID, ausgeführte Befehle bzw. Tests mit echtem Ergebnis, bekannte Lücken, offene Fragen.
4. Parallel arbeitende Agenten stimmen sich über [HANDOVER.md](../memory/HANDOVER.md) und [CURRENT_STATE.md](../memory/CURRENT_STATE.md) ab und halten sich an [REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md), um konkurrierende Strukturen zu vermeiden.
5. Agent-Branches werden nach Merge oder Verwerfung gelöscht. Verworfene Ansätze werden kurz im PR begründet.

## 6. Phase-0-Sonderregel

In Phase 0 gilt zusätzlich ([AGENTS.md](../../AGENTS.md)):

- **Kein Push ohne ausdrückliche Freigabe des Projektinhabers.** Das private Repository wird vom Projektinhaber angelegt; Agenten erstellen keine Repositories.
- Commits sind lokal zulässig, sofern der Projektinhaber sie beauftragt hat.
- Phase 1 beginnt erst nach Freigabe G-0 ([ROADMAP.md](../../ROADMAP.md)).

## 7. Projektstatus und Gedächtnis

Jeder PR, der eine Aufgabe abschließt, aktualisiert im selben PR ([REQ-DOC-006](../REQUIREMENTS.md)):

- [PROJECT_STATUS.md](../PROJECT_STATUS.md) (Status der Aufgabe/des Meilensteins),
- [CURRENT_STATE.md](../memory/CURRENT_STATE.md) und bei Bedarf [HANDOVER.md](../memory/HANDOVER.md),
- [DECISIONS.md](../memory/DECISIONS.md) bei ADR-Änderungen (ADR und Register im selben Commit),
- [OPEN_QUESTIONS.md](../memory/OPEN_QUESTIONS.md) und [RISKS.md](../memory/RISKS.md) bei neuen oder geklärten Punkten,
- [CHANGELOG.md](../../CHANGELOG.md) bei nutzerrelevanten Änderungen (Abschnitt „Unreleased“).

## 8. Tags und Releases

- Release-Tags: `vX.Y.Z` bzw. `vX.Y.Z-beta.N`, annotiert und **signiert** (`git tag -s`), nur auf Commits von `main` oder `release/vX.Y`.
- Tags werden nie verschoben oder gelöscht. Ein fehlerhaftes Release wird zurückgezogen und durch eine neue Version ersetzt ([RELEASE_PROCESS.md](RELEASE_PROCESS.md), §7).
- Das Setzen von Release-Tags ist dem Release-Verantwortlichen vorbehalten (Tag-Protection).
- Sicherheitskorrekturen vor Offenlegung werden in einem privaten Fork bzw. über ein Security Advisory vorbereitet ([SECURITY.md](../../SECURITY.md)) und erst zum koordinierten Termin gemerged.

## 9. Verbotene Operationen

| Operation | Regel |
|---|---|
| Force-Push auf `main`, `release/*` oder Tags | Verboten, technisch per Branch-/Tag-Protection gesperrt |
| Umschreiben veröffentlichter Historie | Verboten; Ausnahme nur zur Entfernung versehentlich committeter Secrets nach Rücksprache mit dem Projektinhaber – das Secret gilt unabhängig davon als kompromittiert und wird rotiert |
| Merge mit roten Pflicht-Checks | Verboten; Checks werden nicht deaktiviert, um zu mergen |
| Commit von Secrets, `.env`, Zugangsdaten, Labor-Tokens | Verboten; Secret-Scan in CI und optional pre-commit |
