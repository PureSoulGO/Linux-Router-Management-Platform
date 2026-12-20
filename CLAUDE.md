# CLAUDE.md

Einstieg für Claude Code. Diese Datei ist bewusst kompakt. **Die verbindlichen Arbeitsregeln für alle Agenten stehen
in [AGENTS.md](AGENTS.md).** Bei Widersprüchen gilt AGENTS.md. Bei Architekturfragen gelten die ADRs bzw.
[docs/memory/DECISIONS.md](docs/memory/DECISIONS.md).

## Bei jeder neuen Session zuerst lesen

1. [AGENTS.md](AGENTS.md): Regeln (Sicherheit, Arbeitsablauf, Tests, Doku, ADRs, Gedächtnis, Git)
2. [docs/memory/INDEX.md](docs/memory/INDEX.md): Einstieg ins Projektgedächtnis
3. [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md): aktueller Stand
4. [docs/memory/HANDOVER.md](docs/memory/HANDOVER.md): letzte Übergabe

## Projektziel

Eine eigenständige Linux-Router-Management-Plattform (Arbeitsname `router-platform`) als Alternative zu VyOS. Sie
läuft auf bestehenden Distributionen (Debian 13/12, Ubuntu 24.04; amd64/arm64) in den Rollen Standalone Router,
Router Agent und Management Controller. Überblick: [README.md](README.md).

## Aktueller Stand

**Phase 0 – Architecture & Project Foundation.** Es gibt nur Dokumentation und keinen Code. Alle ADRs sind
`Proposed`. **Mit Phase 1 (Implementierung) erst nach ausdrücklicher Freigabe durch den Projektinhaber beginnen.**
Der genaue Stand steht in [PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

## Architektur in Kürze

- Planes strikt getrennt. Die Data Plane ist der Linux-Kernel. Controller und UI sind nie im Paketpfad.
- Prozesse: `rp-controller` (unprivilegiert), `rp-agent` (unprivilegiert, je Router), `rp-helper` (einziger privilegierter Prozess, nur typisierte Operationen), `rpctl` (CLI).
- Der Agent verbindet sich ausgehend per gRPC/mTLS mit dem Controller. Router laufen autonom mit der letzten bestätigten Revision.
- Die Configuration Engine kennt die Zustände candidate, running, confirmed und archived. Commit Confirmed läuft lokal. Es gibt ein Journal mit Kompensationen und keine behauptete Atomarität.
- FRRouting für das Routing, nftables (nur eigene `rp_*`-Tabellen) für Firewall und NAT, Netlink statt Shell, keepalived und conntrackd für HA.
- Details: [SYSTEM_ARCHITECTURE.md](docs/architecture/SYSTEM_ARCHITECTURE.md) · [CONFIGURATION_ENGINE.md](docs/architecture/CONFIGURATION_ENGINE.md) · [Entscheidungsregister](docs/memory/DECISIONS.md)

## Sicherheitsregeln (Kurzfassung, vollständig in [AGENTS.md §5](AGENTS.md#5-sicherheitsregeln-nicht-verhandelbar))

Keine Shell-Aufrufe mit Benutzereingaben. Keine generische Befehlsausführung. Nichts läuft als root außer `rp-helper`.
Keine Secrets im Repo oder im Gedächtnis. Keine Standardpasswörter. Nur Dokumentationspräfixe und -ASNs in
Beispielen und Tests.

## Repository-Struktur

Dokumentation unter [docs/](docs/README.md). Das Zielbild für Code ab Phase 1 steht in
[REPOSITORY_LAYOUT.md](docs/architecture/REPOSITORY_LAYOUT.md). Lege keine abweichenden Strukturen an.

## Arbeitsablauf, Tests, Dokumentation

- Ablauf: verstehen → planen (ADR bei Architekturänderung) → umsetzen → testen → dokumentieren → übergeben ([AGENTS.md §7](AGENTS.md#7-arbeitsablauf)).
- Tests nach [TEST_STRATEGY.md](docs/development/TEST_STRATEGY.md). **Niemals Testergebnisse erfinden.** Nicht Ausgeführtes heißt „nicht getestet".
- Jede Änderung aktualisiert die betroffene Doku, [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) und [CURRENT_STATE.md](docs/memory/CURRENT_STATE.md). Am Sitzungsende kommt die Übergabe in [HANDOVER.md](docs/memory/HANDOVER.md).
- Fertig heißt fertig gemäß [DEFINITION_OF_DONE.md](docs/development/DEFINITION_OF_DONE.md).

## ADRs und Projektgedächtnis

- Neue Grundsatzentscheidung → ADR nach [Vorlage](docs/adr/ADR_TEMPLATE.md) mit Status `Proposed` und eine Zeile in [DECISIONS.md](docs/memory/DECISIONS.md), beides im selben Commit.
- Offene Punkte gehören in [OPEN_QUESTIONS.md](docs/memory/OPEN_QUESTIONS.md), Risiken in [RISKS.md](docs/memory/RISKS.md). Fakten, Annahmen und Fragen werden getrennt.
- Das Gedächtnis im Repository ist maßgeblich, nicht das interne Gedächtnis eines Tools.

## Git und Releases

- Conventional Commits auf Englisch, kleine PRs, eigener Branch ([GIT_WORKFLOW.md](docs/development/GIT_WORKFLOW.md)).
- **Kein `git push`, keine Pull Requests, keine Releases und keine öffentlichen Repositories ohne ausdrückliche Freigabe des Projektinhabers.**

## Verbot unautorisierter Produktivänderungen

Keine Änderungen an produktiven Routern, Netzen oder Diensten. Keine Installation von Systempaketen und keine
Änderung von Netzwerkkonfigurationen ohne ausdrückliche Freigabe. Laborsysteme nur isoliert und nach Freigabe.
Details: [AGENTS.md §6](AGENTS.md#6-verbot-unautorisierter-produktivänderungen).

## Hinweise speziell für Claude Code

- Für breite Recherche im Repository lohnt sich ein Explore-Subagent. Kleine, gezielte Lookups erledigst du direkt.
- Prüfe nach Dokumentationsänderungen die relativen Links (Skript in [CONTRIBUTING.md](CONTRIBUTING.md#dokumentation-prüfen)).
- Formuliere Antworten an den Projektinhaber auf Deutsch.
