# ADR-0010: PostgreSQL für den Controller, SQLite für Agent und Standalone

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `rp-controller` (inkl. Local Mode), `rp-agent`, `internal/store` (postgres, sqlite, Migrationen), Backup Engine, Installer, Updater |
| Verwandte ADRs | [ADR-0002](ADR-0002-go-backend-and-agent.md), [ADR-0008](ADR-0008-controller-agent-architecture.md), [ADR-0012](ADR-0012-commit-confirmed-and-rollback.md), [ADR-0018](ADR-0018-secrets-management.md), [ADR-0022](ADR-0022-agent-based-configuration-persistence.md), [ADR-0023](ADR-0023-resource-ownership-and-tenant-isolation.md) |
| Anforderungen | REQ-ARCH-006, REQ-ARCH-008, REQ-CFG-013, REQ-CFG-015, REQ-UPD-004, REQ-BKP-001, REQ-BKP-002, REQ-IAM-003, REQ-OS-003 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Drei Datenhaltungen mit unterschiedlichen Anforderungen:

| Ort | Inhalt | Anforderungen |
|---|---|---|
| Zentraler Controller | Benutzer, Rollen, Mandanten, Router-Inventar, Revisionen aller Router, Changesets, Jobs, Audit, Integrationen | Mehrbenutzer, Nebenläufigkeit, Mandantentrennung, Backups, spätere HA |
| Agent (jeder Router) | Revisionen, `confirmed`-Revision, Transaktionsjournal, Outbox, lokaler Audit-Speicher | Absturzsicher, kein separater Dienst, wenig Ressourcen, funktioniert ohne Netzwerk |
| Controller im Standalone Router | wie zentraler Controller, aber ein Router, wenige Benutzer | geringe Ressourcen, einfache Installation |

## Problemstellung

Welche Datenbanken werden für Controller, Agent und den Standalone-Modus eingesetzt, mit welchen Treibern, und wie
werden Migrationen und Backups gehandhabt?

## Betrachtete Alternativen

### Zentraler Controller

| Alternative | Nebenläufigkeit | Mandantentrennung (Defense in Depth) | Betrieb/HA | Bewertung |
|---|---|---|---|---|
| **PostgreSQL (Vorschlag, unterstützte Major-Versionen ≥ 16, Recherchestand 2026-12)** | ++ (MVCC) | ++ (Row-Level Security) | + (Replikation, etablierte Backups) | **empfohlen** |
| MariaDB/MySQL | + | − (keine RLS) | + | verworfen |
| SQLite auch zentral | − (ein Schreiber) | − | − (keine Replikation ohne Zusatzwerkzeuge) | verworfen für Multi-Router |
| Eingebettetes Key-Value (bbolt, Pebble) | o | −− (alles im Code) | − | verworfen |

### Agent

| Alternative | Absturzsicherheit | Ressourcen | Abfragen/Transaktionen | Bewertung |
|---|---|---|---|---|
| **SQLite im WAL-Modus (Vorschlag)** | ++ (ACID, WAL) | ++ (eingebettet) | ++ (SQL) | **empfohlen** |
| bbolt | + | ++ | o (kein SQL, eigene Indizes) | Alternative |
| Flache Dateien (JSON + fsync) | − (eigene Atomaritätslogik) | ++ | − | verworfen |

## Separate Bewertung des Standalone-Modus ([OQ-003](../memory/OPEN_QUESTIONS.md#oq-003))

Im Standalone Router laufen Controller-Funktionen (UI, REST-API, Benutzer, Historie) und Agent auf demselben Host.

| Kriterium | (a) Controller im Local Mode mit SQLite (Vorschlag) | (b) Lokales PostgreSQL | (c) Nur Agent-lokale API, kein Controller |
|---|---|---|---|
| Ressourcenbedarf | ++ (keine zusätzliche DB-Instanz) | − (zusätzlicher Dienst, Speicher, Tuning) | ++ |
| Installationskomplexität | ++ | − (Cluster-Init, Credentials, Upgrades der PG-Major-Version) | ++ |
| Funktionsgleichheit UI/API mit zentralem Controller | ++ (gleicher Code) | ++ | −− (UI/API müssten im Agent neu entstehen oder fehlen) |
| Codepfade | − (zwei SQL-Dialekte im Store) | ++ (ein Dialekt) | o (Agent-API wächst stark, vermischt Rollen) |
| Mandantentrennung | o (RLS fehlt; serverseitiger Filter im Code bleibt primär, RLS ist ohnehin nur Defense in Depth; im Standalone typischerweise ein Tenant) | ++ | n/a |
| Angriffsfläche auf dem Router | + (Datei, kein Netzwerkdienst) | − (zusätzlicher Dienst, auch wenn nur lokal gebunden) | ++ |
| Rollenwechsel Standalone → verwaltet | + (Export/Import der Historie in den zentralen Controller) | + | o (Historie liegt nur im Agent) |
| Backup | ++ (Online-Backup-API bzw. `VACUUM INTO`, eine Datei) | o (`pg_dump`) | ++ |
| Gesamtbewertung | **Vorschlag** | Fallback, falls der Dialekt-Aufwand zu groß wird | Fallback für minimale Systeme |

Ergebnis (Vorschlag): **(a)**. Der Local-Mode-Controller nutzt eine **eigene** SQLite-Datei, getrennt von der des Agents
(getrennte Prozesse und Systembenutzer, keine gemeinsame Datei). Die Entscheidung fällt nach einem Spike in M-1.2 mit
folgenden Abbruchkriterien für (a): Mehr als geringfügige Dialekt-Sonderwege in Domänenlogik nötig; nicht behebbare
Unterschiede bei Transaktionsisolation oder JSON-Funktionen; Testmatrix nicht mit vertretbarem Aufwand in CI abbildbar.

## Vorgeschlagene Entscheidung

Vorschlag:

1. **Controller zentral:** PostgreSQL (Version gemäß [CONTROLLER_DEPLOYMENT.md](../deployment/CONTROLLER_DEPLOYMENT.md)),
   Verbindung über TLS bzw. Unix-Socket. Mandantenfilter serverseitig in jeder Abfrage; PostgreSQL Row-Level Security
   zusätzlich als Defense in Depth (Vorschlag, [ADR-0023](ADR-0023-resource-ownership-and-tenant-isolation.md)).
2. **Agent:** SQLite im WAL-Modus, `synchronous=FULL` für das Journal (Vorschlag; Haltbarkeit vor Durchsatz),
   Pfad unter `/var/lib/router-platform/` (C-007).
3. **Standalone:** Controller im Local Mode mit eigener SQLite-Datei (siehe Bewertung, [OQ-003](../memory/OPEN_QUESTIONS.md#oq-003)).
4. **Store-Abstraktion:** Domänenlogik spricht Repository-Interfaces in `internal/store`; Implementierungen
   `store/postgres` und `store/sqlite`. SQL wird auf eine gemeinsame Teilmenge beschränkt, wo möglich; dialektspezifische
   Abfragen liegen ausschließlich in der jeweiligen Implementierung. Die Store-Testsuite läuft gegen beide Backends.
5. **Treiber:** PostgreSQL über `github.com/jackc/pgx` (Vorschlag). SQLite: `modernc.org/sqlite` (pure Go, kein cgo,
   Vorschlag) vs. `github.com/mattn/go-sqlite3` (cgo) – Entscheidung in [OQ-007](../memory/OPEN_QUESTIONS.md#oq-007)
   nach Kriterien Cross-Compile ARM64, Performance und Wartung ([ADR-0002](ADR-0002-go-backend-and-agent.md)).
6. **Migrationen:** versioniert, nummeriert, **nur vorwärts**, eingebettet in das Binary, ausgeführt beim Start bzw.
   durch den Updater; **Backup vor jeder Migration**. Eine Schema-Versions-Tabelle verhindert den Start eines älteren
   Binaries gegen ein neueres Schema. Rückkehr zu einer älteren Version erfolgt über Restore des Backups, nicht über
   Down-Migrationen (REQ-UPD-004, [UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)). Werkzeugwahl (eigene kleine
   Runner-Bibliothek oder etablierte Bibliothek wie goose/golang-migrate) in M-1.2.
7. **Backup:** PostgreSQL per `pg_dump` (logisch) als Basis, später physische Backups/PITR; SQLite über die
   Online-Backup-API bzw. `VACUUM INTO` in eine konsistente Kopie. Backups werden mit age verschlüsselt
   ([BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md), [ADR-0018](ADR-0018-secrets-management.md)).

## Begründung

- PostgreSQL ist für Mehrbenutzerbetrieb, Mandantentrennung (RLS) und spätere HA (Replikation, [OQ-016](../memory/OPEN_QUESTIONS.md#oq-016)) etabliert.
- SQLite ist eingebettet, ohne Netzwerkdienst, absturzsicher und für Router-Hardware angemessen; es erfüllt
  Autonomie ohne Abhängigkeit von zentralen Komponenten (REQ-ARCH-006).
- Local Mode mit SQLite hält Standalone leichtgewichtig bei voller UI/API-Funktionalität und einem einzigen Controller-Code.

## Vorteile

- Jeder Router ist datentechnisch autark.
- Standalone ohne zusätzlichen Datenbankdienst.
- Klare Backup-Wege für beide Systeme.

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Zwei SQL-Dialekte im Controller (Local Mode). | Store-Interfaces, gemeinsame Testsuite, Spike in M-1.2 mit Abbruchkriterien. |
| SQLite-Datei auf Flash-Speichern mit begrenzter Schreiblebensdauer. | WAL-Checkpoints begrenzen, Revisionen kompakt speichern, Archivierung/Retention. |
| Pure-Go-SQLite langsamer als cgo-Variante (unbelegt). | Benchmark im Spike ([OQ-007](../memory/OPEN_QUESTIONS.md#oq-007)); Journal ist nicht durchsatzkritisch. |
| PostgreSQL-Major-Upgrades beim Controller. | Dokumentierter Upgrade-Pfad, Container-Deployment mit gepinnter Version. |

## Sicherheitsauswirkungen

- Agent-DB-Datei gehört `rp-agent`, Modus `0600`; Controller-Local-Mode-Datei gehört `rp-controller`.
- Secrets in beiden Datenbanken feldweise verschlüsselt ([ADR-0018](ADR-0018-secrets-management.md)).
- Ausschließlich parametrisierte Abfragen (REQ-SEC-012); dynamische Sortierung/Filter nur über Allowlists von Feldnamen.
- PostgreSQL-Rolle des Controllers ohne Superuser-Rechte; Migrationen ggf. mit separater Rolle.

## Auswirkungen auf Betrieb und Wartung

- Zentraler Controller benötigt PostgreSQL-Betriebswissen (Backups, Monitoring, Upgrades).
- Router benötigen keinen DB-Betrieb; Diagnose über `rpctl` statt direktem DB-Zugriff.

## Revisionsbedingungen

- Der Spike zu [OQ-003](../memory/OPEN_QUESTIONS.md#oq-003) erfüllt ein Abbruchkriterium.
- Skalierungsziele ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)) übersteigen eine PostgreSQL-Instanz.
- Lizenz- oder Wartungsänderungen bei den gewählten Treibern.

## Offene Punkte

- [OQ-003](../memory/OPEN_QUESTIONS.md#oq-003) Standalone-Datenhaltung · [OQ-007](../memory/OPEN_QUESTIONS.md#oq-007) SQLite-Treiber · [OQ-016](../memory/OPEN_QUESTIONS.md#oq-016) Controller-HA.

## Referenzen

- PostgreSQL: https://www.postgresql.org/docs/ · Row Security Policies: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- SQLite WAL: https://www.sqlite.org/wal.html · Backup API: https://www.sqlite.org/backup.html
- pgx: https://github.com/jackc/pgx · modernc.org/sqlite: https://pkg.go.dev/modernc.org/sqlite
- Interne Dokumente: [DATA_MODEL.md](../architecture/DATA_MODEL.md), [BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md)
