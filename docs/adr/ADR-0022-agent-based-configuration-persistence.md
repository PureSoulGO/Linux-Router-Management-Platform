# ADR-0022: Agentenbasierte Persistenz der Konfiguration

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `rp-agent` (`internal/agent`, `internal/store/sqlite`), `rp-helper`, Audit Engine, Backup Engine |
| Verwandte ADRs | [ADR-0008](ADR-0008-controller-agent-architecture.md), [ADR-0010](ADR-0010-postgresql-and-sqlite.md), [ADR-0011](ADR-0011-declarative-configuration-model.md), [ADR-0012](ADR-0012-commit-confirmed-and-rollback.md), [ADR-0016](ADR-0016-native-router-services.md), [ADR-0018](ADR-0018-secrets-management.md) |
| Anforderungen | REQ-ARCH-006, REQ-ARCH-007, REQ-CFG-002, REQ-CFG-011, REQ-CFG-012, REQ-CFG-013, REQ-CFG-015, REQ-CFG-017, REQ-CFG-018, REQ-SEC-015, REQ-MR-007 |

## Kontext

Router müssen ohne Controller weiterarbeiten und nach einem Neustart die letzte bestätigte Konfiguration
wiederherstellen (P2). Commit Confirmed läuft vollständig lokal ([ADR-0012](ADR-0012-commit-confirmed-and-rollback.md)),
das Transaktionsjournal muss Abstürze überdauern (REQ-CFG-015, REQ-CFG-017). Der Agent benötigt daher einen
eigenen, robusten Speicher. Die Apply-Pipeline beschreibt [CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md),
das Datenmodell [DATA_MODEL.md](../architecture/DATA_MODEL.md).

## Problemstellung

Wo und wie speichert der Agent Revisionen, Bestätigungsstatus, Journal, ausgehende Ereignisse und lokale
Audit-Einträge, sodass Boot, Rollback und Wiederanmeldung ohne Controller zuverlässig funktionieren?

## Betrachtete Alternativen

| Alternative | Bewertung |
|---|---|
| Nur Distributionsdateien (z. B. `/etc/network/interfaces`, `nftables.conf`, `frr.conf`) als Persistenz | **Abgelehnt.** Keine Revisionen, kein Journal, kein Confirm-Status; Dateien verschiedener Werkzeuge sind nicht atomar gemeinsam änderbar; Konflikt mit Netzwerkmanagern. |
| Controller als einzige Quelle | **Abgelehnt.** Router könnte ohne Controller nicht booten bzw. nicht zurückrollen; widerspricht REQ-ARCH-006/007. |
| Eigenes Dateiformat (JSON-Dateien + fsync) | Möglich, aber Atomarität, Indizes und Abfragen wären selbst zu bauen. |
| Eingebettete KV-Datenbank (bbolt, BadgerDB) | Robust, aber ohne SQL/Migrationen; weniger Werkzeuge für Analyse. |
| **SQLite im WAL-Modus + gerenderte Boot-Artefakte** | **Vorgeschlagen.** |

## Vorgeschlagene Entscheidung

1. **Speicherort:** `/var/lib/router-platform/agent/agent.db` (SQLite, `journal_mode=WAL`, `synchronous=FULL` für
   Journal-relevante Transaktionen, `foreign_keys=ON`), Eigentümer `rp-agent`, Modus `0600`. Treiber:
   [OQ-007](../memory/OPEN_QUESTIONS.md#oq-007).
2. **Schema (logisch, Vorschlag):**

   | Tabelle | Inhalt |
   |---|---|
   | `schema_meta` | Schema-Version, Agent-Version, Migrationshistorie |
   | `revisions` | `revision` (monoton), `sha256`, kanonisches JSON (Secrets verschlüsselt), Autor, Kommentar, Ticket, Quelle (`controller`/`local`), Controller-Signatur des Bundles, Zeitstempel |
   | `revision_state` | Zustand je Revision: `running`, `confirmed`, `archived`; Übergang `pending-confirm` mit `confirm_deadline` |
   | `rendered_artifacts` | pro Revision die gerenderten Artefakte (nftables, FRR, keepalived, Netlink-Plan) mit eigenem SHA-256 |
   | `journal_tx`, `journal_steps` | Write-Ahead-Journal: Transaktion, geordnete Schritte, Status, Kompensationsdaten |
   | `outbox` | Ereignisse an den Controller (Status, Drift, Audit-Weiterleitung) mit Priorität, Sequenz, Zustellstatus |
   | `audit_local` | lokales, hash-verkettetes Audit (SHA-256, `prev_hash`), inkl. `rpctl`-Aktionen |
   | `secrets` | verschlüsselte DEKs/Secrets gemäß [ADR-0018](ADR-0018-secrets-management.md) |

3. **Boot ohne Controller:** Beim Start löst der Agent offene Journal-Transaktionen auf, behandelt abgelaufene
   `pending-confirm`-Deadlines mit Rollback und wendet die **letzte confirmed-Revision** an. Erst danach baut er die
   Controller-Verbindung auf.
4. **Boot-Persistenz für Drittdienste:** Für Dienste, die vor oder ohne Agent starten (FRR, keepalived,
   conntrackd, Kernel-Module, sysctl), schreibt der Helper die gerenderten Artefakte der confirmed-Revision an ihre
   Zielorte (z. B. `/etc/frr/frr.conf`). Kopien liegen unter `/var/lib/router-platform/rendered/<revision>/`.
   Bei `pending-confirm` wird auf Dauer nur die confirmed-Fassung persistiert bzw. nach Bestätigung aktualisiert,
   damit ein Reboot während der Confirm-Frist auf den bestätigten Stand zurückfällt.
5. **Integrität:** Revisions- und Artefakt-Hashes werden beim Laden geprüft; die Bundle-Signatur des Controllers
   (Ed25519) wird mitgespeichert und ist nachprüfbar. `PRAGMA quick_check` beim Start, `integrity_check`
   periodisch. Nach jeder Bestätigung wird ein konsistenter Snapshot (`VACUUM INTO`) als Last-Known-Good
   abgelegt. Bei Beschädigung: Start mit Snapshot, Alarm an Controller, keine stillen Reparaturen.
6. **Speichergrenzen und Bereinigung (Vorschlag):** mindestens die letzten 50 Revisionen und alle Revisionen der
   letzten 90 Tage bleiben erhalten; ältere werden `archived` und nach Synchronisierung mit dem Controller
   entfernt. Abgeschlossene Journal-Einträge werden nach 30 Tagen bereinigt. Die Outbox ist größenbegrenzt
   (z. B. 256 MiB); bei Überlauf werden zuerst Metrik-/Statusereignisse verworfen, **Audit-Einträge nie** – sie
   verbleiben in `audit_local`, bis der Controller sie quittiert. Grenzen sind konfigurierbar; Werte sind in
   Phase 2 durch Messungen festzulegen.
7. **Synchronisierung mit dem Controller:** Nach Wiederverbindung meldet der Agent aktuelle Revision und Hash; der
   Controller gleicht ab, überschreibt aber nichts automatisch. Lokal (z. B. per `rpctl` im Notfall) entstandene
   Revisionen werden mit Quelle `local` hochgeladen.

## Begründung

SQLite bietet atomare Transaktionen, Absturzsicherheit, Migrationen und Analysewerkzeuge in einer
eingebetteten Bibliothek ohne Serverprozess (P7). Die zusätzlichen gerenderten Artefakte sichern den Bootpfad
von Diensten, die nicht vom Agent abhängen sollen.

## Vorteile

- Autonomie und Rollback unabhängig vom Controller.
- Einheitlicher, transaktionaler Speicher für Revisionen, Journal, Outbox und Audit.
- Nachvollziehbarkeit lokaler Änderungen und Notfallzugriffe.

## Nachteile und Risiken

- Zwei Quellen (Controller und Agent) erfordern sauberen Abgleich und Konfliktbehandlung (`conflict`-Zustand).
- Flash-Speicher auf kleinen Geräten: Schreiblast durch WAL und Journal ist zu beobachten.
- Beschädigte Datenbank nach Stromausfall bei unzuverlässigem Speicher; Snapshot reduziert, beseitigt das Risiko nicht.
- Persistierte Drittdienst-Dateien können von Administratoren verändert werden (Drift-Erkennung nötig).

## Sicherheitsauswirkungen

- Datei nur für `rp-agent` lesbar; Secrets darin verschlüsselt ([ADR-0018](ADR-0018-secrets-management.md)).
- Lokales Audit hash-verkettet (REQ-SEC-015); Manipulation durch root ist nicht verhinderbar, aber nach Abgleich
  mit dem Controller erkennbar.
- Gespeicherte Bundle-Signaturen erlauben die Prüfung, dass eine Revision vom Controller stammt.

## Auswirkungen auf Betrieb und Wartung

- Backups des Agent-Speichers vor Updates und Migrationen ([BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md)).
- `rpctl` bietet Lesezugriff auf Revisionen, Journal und Speicherstatus.
- Crash-Recovery- und Reboot-Persistenz-Tests sind Pflicht ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).

## Revisionsbedingungen

- SQLite erfüllt Leistungs- oder Robustheitsanforderungen auf Zielhardware nachweislich nicht.
- Die Entscheidung zu [OQ-003](../memory/OPEN_QUESTIONS.md#oq-003) erfordert eine gemeinsame Datenbank im Standalone-Modus.

## Referenzen

- SQLite WAL: https://www.sqlite.org/wal.html · Atomic Commit: https://www.sqlite.org/atomiccommit.html
- SQLite `VACUUM INTO`: https://www.sqlite.org/lang_vacuum.html · PRAGMA: https://www.sqlite.org/pragma.html
- How To Corrupt An SQLite Database File: https://www.sqlite.org/howtocorrupt.html
