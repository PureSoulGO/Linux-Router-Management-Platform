# AGENTS.md – Gemeinsame Regeln für Coding-Agenten

Diese Datei gilt für **alle** Coding-Agenten (Claude Code, Codex und weitere) und für menschliche Mitwirkende.
Sie ist die **einzige** maßgebliche Quelle für Arbeitsregeln. [CLAUDE.md](CLAUDE.md) verweist hierher und ergänzt
nur werkzeugspezifische Hinweise. Bei Widersprüchen gilt diese Datei. Bei Architekturfragen gelten die ADRs
([docs/adr/](docs/adr/README.md)) bzw. das Register [docs/memory/DECISIONS.md](docs/memory/DECISIONS.md).

---

## 1. Projekt in einem Absatz

`router-platform` (Arbeitsname) ist eine Linux-basierte Router-Management-Plattform als Alternative zu VyOS. Sie wird
auf bestehenden Distributionen installiert (zuerst Debian 13, Debian 12, Ubuntu 24.04; amd64/arm64) und richtet
sich an Hostinganbieter, ISPs, Rechenzentren, Unternehmen und Homelabs. Sie besteht aus Controller, Agent,
privilegiertem Helper, Configuration Engine, Web-UI, REST-API, CLI, Installer, Updater, Monitoring, Backup und Audit.
Die Data Plane ist der Linux-Kernel. Routing übernimmt FRRouting, die Firewall nftables. Router arbeiten ohne
Controller autonom weiter. Details: [README.md](README.md), [SYSTEM_ARCHITECTURE.md](docs/architecture/SYSTEM_ARCHITECTURE.md).

## 2. Sitzungsbeginn (Pflicht)

Jede Sitzung beginnt mit dem Lesen von:

1. dieser Datei (bzw. [CLAUDE.md](CLAUDE.md) für Claude Code),
2. [docs/memory/INDEX.md](docs/memory/INDEX.md),
3. [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md),
4. [docs/memory/HANDOVER.md](docs/memory/HANDOVER.md) (letzte Übergabe),
5. den für die Aufgabe relevanten ADRs und Fachdokumenten.

Danach prüft der Agent: Welche Phase ist aktiv? Ist die Aufgabe durch die aktuelle Phase und eine Freigabe gedeckt?
Wenn nicht, fragt er nach, bevor er arbeitet.

## 3. Aktuelle Phase und Freigaben

- **Aktiv:** Phase 0 – Architecture & Project Foundation (siehe [PROJECT_STATUS.md](docs/PROJECT_STATUS.md)).
- **Phase 1 beginnt erst nach ausdrücklicher Freigabe (G-0) durch den Projektinhaber.** Bis dahin wird kein Produktivcode geschrieben.
- Alle ADRs sind `Proposed`. Nur der Projektinhaber setzt einen ADR auf `Accepted`.

## 4. Verbindliche Architekturprinzipien

Kurzfassung. Die Begründungen stehen in [SYSTEM_ARCHITECTURE.md §1](docs/architecture/SYSTEM_ARCHITECTURE.md#1-leitprinzipien).

1. Management, Control und Data Plane sind strikt getrennt. Controller und UI sind nie am Pakettransport beteiligt.
2. Router sind autonom. Ein Ausfall von Controller, Datenbank oder Verbindung unterbricht kein Routing. Der Boot erfolgt mit der letzten bestätigten Revision.
3. Das eigene, typisierte Konfigurationsmodell ist die maßgebliche Quelle. Systemkonfigurationen werden daraus gerendert.
4. Bestehende Netzwerk- und Firewall-Konfigurationen werden nie unkontrolliert überschrieben (Interface Ownership, eigene nftables-Tabellen `rp_*`).
5. Commit Confirmed funktioniert vollständig lokal auf dem Router.
6. Es wird keine Atomarität über mehrere Dienste oder Router behauptet. Stattdessen gibt es geordnete Schritte, ein Journal, Kompensationen und explizite Fehlerzustände.
7. Konfigurationszustand, beobachteter Zustand und dynamisch erlernte Daten bleiben getrennt.
8. Ein modulares Monorepository mit wenigen Prozessen. Keine Microservices ohne ADR.
9. Capabilities werden erkannt, nicht angenommen. Nicht verfügbare Funktionen werden sichtbar als solche angezeigt.

## 5. Sicherheitsregeln (nicht verhandelbar)

- **Kein Shell-Aufruf mit Benutzereingaben.** Kein `sh -c`, keine String-Konkatenation für Befehle oder SQL.
- **Nur `rp-helper` hat Netzwerk-Privilegien** und bietet nur typisierte, validierte Operationen an. Es gibt keine generische Befehlsausführung, kein „Run Command" und keine Remote-Shell.
- Web-UI, API und Controller laufen **nie als root**.
- **Keine Secrets** (Passwörter, Tokens, private Schlüssel, Zugangsdaten) im Repository, in Logs, Tests, Issues oder im Projektgedächtnis.
- **Keine Standardpasswörter, keine Backdoors, keine Debug-Hintertüren.** Sicherheitsprüfungen werden nicht als Workaround deaktiviert.
- **Keine hartcodierten produktiven IP-Adressen oder ASNs.** Nur Dokumentationsressourcen gemäß [DECISIONS.md C-005](docs/memory/DECISIONS.md#verbindliche-projektkonventionen-phase-0).
- Neue Angriffsflächen werden im [Threat Model](docs/security/THREAT_MODEL.md) ergänzt. Reviews folgen der [SECURITY_CHECKLIST.md](docs/security/SECURITY_CHECKLIST.md).
- Schwachstellen werden privat gemeldet ([SECURITY.md](SECURITY.md)) und nicht in öffentlichen Issues.

## 6. Verbot unautorisierter Produktivänderungen

- Agenten verändern **keine** produktiven Router, Netze, Server, DNS-Einträge, Paketquellen oder Cloud-Ressourcen.
- Agenten installieren auf dem Arbeitsrechner bzw. im Container **keine Systempakete** und ändern **keine Netzwerkkonfiguration**, außer der Projektinhaber gibt das für die konkrete Aufgabe ausdrücklich frei.
- Laborsysteme (Proxmox) werden nur nach Freigabe und nur in isolierten Netzen genutzt ([LAB_ENVIRONMENT.md](docs/development/LAB_ENVIRONMENT.md)).
- Kein `git push`, kein Erstellen öffentlicher Repositories, keine Releases ohne ausdrückliche Freigabe.

## 7. Arbeitsablauf

1. **Verstehen:** Gedächtnis, Status und relevante Dokumente lesen, offene Fragen prüfen.
2. **Planen:** Kleine, nachvollziehbare Schritte. Bei Architekturänderungen zuerst einen ADR-Entwurf (`Proposed`) schreiben.
3. **Umsetzen:** Innerhalb der Struktur aus [REPOSITORY_LAYOUT.md](docs/architecture/REPOSITORY_LAYOUT.md) und nach [CODING_STANDARDS.md](docs/development/CODING_STANDARDS.md).
4. **Prüfen:** Tests gemäß [TEST_STRATEGY.md](docs/development/TEST_STRATEGY.md) ausführen. Ergebnisse ehrlich berichten.
5. **Dokumentieren:** Betroffene Dokumente, [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) und das Gedächtnis aktualisieren.
6. **Übergeben:** [HANDOVER.md](docs/memory/HANDOVER.md) für die nächste Sitzung fortschreiben.

Große, unübersichtliche Änderungen ohne Begründung sind unzulässig. Ein PR sollte ein Thema haben.

## 8. Tests und Wahrhaftigkeit

- Ergebnisse werden **nie** als getestet, kompatibel oder performant bezeichnet, wenn sie nicht tatsächlich geprüft wurden.
- Kompatibilitätsangaben aus Recherche werden als „Recherchestand, nicht verifiziert" markiert.
- Durchsatzwerte werden nur nach reproduzierbaren Benchmarks genannt.
- Fehlschlagende oder flakige Tests werden nicht deaktiviert. Sie werden behoben oder als bekanntes Problem (`KI-NNN`) in [CURRENT_STATE.md](docs/memory/CURRENT_STATE.md) erfasst.
- Unfertige Features werden nicht als produktionsbereit deklariert (Reifegrade: experimental, beta, stable).

## 9. Dokumentationspflichten

- Doku auf Deutsch. Code, Bezeichner, Kommentare, Commit-Messages und API-Felder auf Englisch.
- Relative Links. Keine leeren Platzhalterdokumente.
- Wer etwas ändert, aktualisiert die betroffene Doku im selben PR.
- Inhalte werden nicht dupliziert. Das kanonische Dokument wird verlinkt.
- Die Definition of Done ([DEFINITION_OF_DONE.md](docs/development/DEFINITION_OF_DONE.md)) gilt für jede Aufgabe.

## 10. ADRs

- Jede grundlegende Architektur- oder Technologieentscheidung bekommt einen ADR ([Vorlage](docs/adr/ADR_TEMPLATE.md), [Prozess](docs/adr/README.md)).
- Neue ADRs starten mit dem Status `Proposed`. `Accepted` setzt nur der Projektinhaber.
- Ein ADR und [DECISIONS.md](docs/memory/DECISIONS.md) werden im selben Commit geändert.
- Entscheidungen werden nicht stillschweigend in Fachdokumenten geändert. Ein Widerspruch wird als Fehler behandelt und korrigiert.

## 11. Projektgedächtnis

Das Gedächtnis liegt im Repository unter [docs/memory/](docs/memory/INDEX.md) und ist unabhängig von einem
KI-Anbieter.

| Regel | |
|---|---|
| G1 | Jede Sitzung beginnt mit Gedächtnis-Index und Projektstatus. |
| G2 | Nach jeder wesentlichen Änderung werden [CURRENT_STATE.md](docs/memory/CURRENT_STATE.md) und [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) aktualisiert. |
| G3 | Neue grundlegende Entscheidungen erhalten einen ADR und einen Eintrag in [DECISIONS.md](docs/memory/DECISIONS.md). |
| G4 | Veraltete Informationen werden aktualisiert oder als archiviert markiert, aber nicht kommentarlos gelöscht. |
| G5 | Fakten, Annahmen und offene Fragen werden getrennt geführt ([OPEN_QUESTIONS.md](docs/memory/OPEN_QUESTIONS.md)). |
| G6 | Nichts wird als getestet markiert, wenn es nicht getestet wurde. |
| G7 | Keine Zugangsdaten, Schlüssel, Tokens oder produktiven Secrets im Gedächtnis. |
| G8 | Keine Duplizierung vorhandener Dokumentation. Es wird verlinkt. |
| G9 | Am Ende jeder Sitzung wird [HANDOVER.md](docs/memory/HANDOVER.md) aktualisiert. |

## 12. Git und Releases

- Branch-, Commit- und Review-Regeln: [GIT_WORKFLOW.md](docs/development/GIT_WORKFLOW.md) (Conventional Commits, kurzlebige Branches, geschütztes `main`).
- Agenten arbeiten auf eigenen Branches und pushen nur nach Freigabe.
- Releases nur nach [RELEASE_PROCESS.md](docs/development/RELEASE_PROCESS.md): signiert, mit SBOM und durch den Projektinhaber freigegeben.
- Generierter Code wird eingecheckt und in der CI auf Aktualität geprüft.

## 13. Zusammenarbeit mehrerer Agenten

- Vor dem Start einer Aufgabe in [HANDOVER.md](docs/memory/HANDOVER.md) und [CURRENT_STATE.md](docs/memory/CURRENT_STATE.md) prüfen, ob sie bereits in Arbeit ist.
- Eine laufende Aufgabe wird in CURRENT_STATE unter „In Arbeit" mit Agent bzw. Branch eingetragen.
- Keine parallelen, konkurrierenden Strukturen (z. B. zwei Konfigurationsmodelle oder zwei Logging-Frameworks).
- Übergaben enthalten: erledigt, nicht erledigt, Annahmen, offene Fragen, nächste Schritte, Testergebnisse (nur tatsächlich ausgeführte).
