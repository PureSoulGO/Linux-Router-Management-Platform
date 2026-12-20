# ADR-0012: Commit Confirmed und Rollback lokal im Agent

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `rp-agent` (Apply-Pipeline, Journal), `rp-helper` (Rückfallsicherung, Kompensation), `rp-controller`, `rpctl`, Web-UI |
| Verwandte ADRs | [ADR-0005](ADR-0005-nftables-firewall-engine.md), [ADR-0008](ADR-0008-controller-agent-architecture.md), [ADR-0010](ADR-0010-postgresql-and-sqlite.md), [ADR-0011](ADR-0011-declarative-configuration-model.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0022](ADR-0022-agent-based-configuration-persistence.md) |
| Anforderungen | REQ-CFG-010, REQ-CFG-011, REQ-CFG-012, REQ-CFG-015, REQ-CFG-017, REQ-CFG-018, REQ-ARCH-007, REQ-FW-010, REQ-INS-012, REQ-MR-007 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Fehlerhafte Änderungen an Routern können den Management-Zugang abschneiden (Firewall, Adressen, Routen, VRF). Commit
Confirmed muss deshalb **vollständig lokal** funktionieren, also auch dann, wenn genau die Verbindung zum Controller
durch die Änderung verloren geht (REQ-CFG-011). Eine Anwendung umfasst mehrere Dienste (Netlink, nftables, FRR,
keepalived); eine gemeinsame atomare Transaktion darüber gibt es nicht (REQ-CFG-018). Der Agent nutzt ein persistentes
Write-Ahead-Journal in SQLite ([ADR-0010](ADR-0010-postgresql-and-sqlite.md)) und die Apply-Pipeline
`validate → plan → journal → execute → verify → pending-confirm → confirmed`
([CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md)).

## Problemstellung

Wie werden Commit Confirmed und Rollback so umgesetzt, dass sie Verbindungsverlust, Agent-Absturz, Hänger und Neustart
überstehen, ohne eine nicht vorhandene Atomarität zu behaupten?

## Betrachtete Alternativen

| Alternative | Wirksam bei Controller-Verlust | Wirksam bei Agent-Absturz/-Hänger | Komplexität | Bewertung |
|---|---|---|---|---|
| **Deadline lokal im Agent-Journal + unabhängige Rückfallsicherung (Vorschlag)** | ++ | ++ (Journal bei Neustart, Rückfallsicherung bei Hänger) | o | **empfohlen** |
| Deadline nur im Controller (Controller sendet Rollback) | −− (Rollback-Befehl erreicht den Router nicht) | − | + | verworfen |
| Deadline nur im Speicher des Agents | + | −− (Absturz verliert Deadline) | ++ | verworfen |
| Snapshot/Restore von Systemdateien statt Pipeline-Rollback | o | o | − (zweiter Apply-Weg, Kernel-Zustand nicht in Dateien) | verworfen |

## Vorgeschlagene Entscheidung

Vorschlag:

1. **Commit-Arten:** *Commit* (ohne Frist): nach erfolgreichem `verify` direkt `confirmed`. *Commit Confirmed*:
   nach `verify` Zustand `pending-confirm` mit Deadline; Standard 5 min, konfigurierbar 1–60 min (C-010). Änderungen,
   die den aktuellen Management-Zugang betreffen könnten (Management-Interface, Firewall-Input-Policy, Default-Route,
   VRF-Zuordnung), erzwingen Commit Confirmed und eine Warnung (REQ-FW-010, REQ-INS-012).
2. **Lokale Deadline im Journal:** Beim Eintritt in `pending-confirm` schreibt der Agent die Deadline write-ahead ins
   Journal, bevor der Erfolg gemeldet wird. Gespeichert werden `boot_id` (`/proc/sys/kernel/random/boot_id`), Deadline
   auf `CLOCK_BOOTTIME`-Basis und zusätzlich als UTC-Zeitpunkt (Anzeige). Zur Laufzeit zählt die Boottime-Basis,
   damit Uhrsprünge (NTP) die Frist nicht verkürzen oder verlängern.
3. **Bestätigung:** über Controller oder lokal per `rpctl confirm`. Sie muss Revision und Hash nennen; eine Bestätigung
   nach Ablauf oder während eines laufenden Rollbacks wird mit Fehlercode abgelehnt (z. B.
   `config.confirm.deadline_expired`). Erst die Bestätigung setzt `confirmed` – im Journal und dann an den Controller.
4. **Agent-Absturz (gleicher Boot):** systemd startet den Agent neu; er liest das Journal. Ist eine
   `pending-confirm`-Deadline abgelaufen, folgt sofort der Rollback; sonst läuft die Restfrist weiter.
   Unterbrochene `execute`-Phasen werden **kompensiert** (Rückkehr zur letzten `confirmed`-Revision); nur ein
   unterbrochener **Rollback** wird vorwärts fortgesetzt.
5. **Neustart des Routers:** Eine nicht bestätigte Revision überlebt keinen Neustart. Der Agent wendet beim Boot die
   letzte `confirmed`-Revision an ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md), 6.3); die
   unbestätigte Revision wird als `rolled_back` archiviert. Boot-Artefakte (z. B. `frr.conf`, nftables-Ruleset) werden
   erst bei `confirmed` überschrieben, sodass auch Dienste, die vor dem Agent starten, den bestätigten Stand laden.
6. **Unabhängige Rückfallsicherung ([OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)):** Gegen einen hängenden Agent
   (läuft, bestätigt aber nicht und rollt nicht zurück) wird die Deadline zusätzlich außerhalb des Agents gehalten.
   - (a) Vorschlag: Der Agent registriert die Deadline beim `rp-helper` (`ConfirmDeadlineArm(revision, deadline)`).
     Wird sie nicht rechtzeitig per `ConfirmDeadlineDisarm` (nach Confirm oder abgeschlossenem Rollback) entschärft, löst der Helper eine eng
     begrenzte Notfallmaßnahme aus: Neustart von `rp-agent` (der dann nach Punkt 4 zurückrollt) und, falls der Agent
     nicht innerhalb einer Frist reagiert, Laden des persistierten nftables-Rulesets der letzten `confirmed`-Revision.
   - (b) Alternative: transienter systemd-Timer, der unabhängig von Agent und Helper den Agent neu startet.
   - (c) Kombination aus (a) und (b).
7. **Rollback über dieselbe Pipeline:** Ein Rollback ist eine neue Transaktion, die die letzte `confirmed`-Revision
   (bzw. bei manuellem Rollback eine gewählte frühere Revision, ggf. nach Schema-Migration) mit
   `validate → plan → journal → execute → verify` anwendet. Kein zweiter Apply-Weg, keine Datei-Snapshots.
8. **Grenzen und explizite Fehlerzustände:** Die Anwendung ist **nicht atomar über Dienste**. Atomar ist höchstens ein
   einzelner Schritt (z. B. eine nftables-Transaktion, [ADR-0005](ADR-0005-nftables-firewall-engine.md)). Jeder Schritt
   hat eine Kompensation; schlägt auch diese fehl, gibt es keinen stillen Erfolg. Journal-Zustände (Vorschlag):
   `planned`, `executing`, `verifying`, `pending_confirm`, `confirmed`, `rolling_back`, `rolled_back`, `failed`,
   `rollback_failed`. Bei `rollback_failed` friert der Agent weitere automatische Änderungen ein, meldet einen
   kritischen Alarm (lokal im Audit und an den Controller), zeigt den Zustand je Schritt in `rpctl status` und erfordert
   **manuelle Intervention** (lokal per `rpctl`, Notfallzugang [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020)). Der
   Controller zeigt das Deployment als `failed` mit Ursache `rollback_failed`, nie als erfolgreich (REQ-MR-007).
9. **Multi-Router:** Commit Confirmed gilt pro Router. Es gibt keine globale Atomarität über mehrere Router
   ([MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md)).

## Begründung

- Nur eine lokal persistierte Deadline ist bei Verbindungsverlust wirksam – gerade der Fall, den Commit Confirmed
  absichern soll.
- Ein Rollback über dieselbe Pipeline nutzt dieselbe Validierung, Planung und Verifikation und wird mit denselben Tests
  abgedeckt; ein separater Snapshot-Mechanismus wäre ungetestete Zweitlogik.
- Der konservative Umgang mit Neustarts (unbestätigt = verworfen) folgt P6 „Ehrliche Zustände“ und erfüllt REQ-ARCH-007.
- Die zusätzliche Rückfallsicherung deckt den Fall „Agent hängt“, den ein Prozess allein nicht zuverlässig an sich selbst
  erkennen kann.

## Vorteile

- Selbstheilend bei Lockout, ohne Controller und ohne Konsolenzugang.
- Nachvollziehbar: Jeder Schritt und jede Kompensation steht im Journal und im Audit.
- Ehrliche Fehlerzustände statt behaupteter Atomarität.

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Kompensation scheitert (z. B. FRR-Reload schlägt fehl) → `rollback_failed`. | Klarer Zustand, Freeze, Alarm, Runbook in [DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md); Crash-Recovery- und Rollback-Tests in [TEST_STRATEGY.md](../development/TEST_STRATEGY.md). |
| Zwischenzustände während `execute` (teilweise angewendet). | Geordnete Schritte, kurze Dauer, Verify vor `pending-confirm`. |
| Rückfallsicherung löst fälschlich aus (z. B. Confirm knapp verpasst). | Konservativ ist gewollt; UI zeigt Countdown; Confirm lokal möglich. |
| Rollback setzt Zähler und Sessions zurück (z. B. BGP bei Peer-Änderungen). | Inkrementelle Anwendung (FRR, [ADR-0004](ADR-0004-frrouting-routing-engine.md)); Diff vor Rollback anzeigen. |

## Sicherheitsauswirkungen

- Commit Confirmed ist eine Schutzfunktion für Verfügbarkeit des Management-Zugangs (Threat Model: Selbst-Aussperrung,
  böswillige Änderung mit verzögerter Wirkung).
- `ConfirmDeadlineArm`/`ConfirmDeadlineDisarm` sind typisierte Helper-Operationen ohne frei wählbare Aktionen ([ADR-0013](ADR-0013-privilege-separation.md)).
- Confirm und Rollback werden lokal und zentral auditiert; Confirm benötigt dieselbe Berechtigung wie der Commit.

## Auswirkungen auf Betrieb und Wartung

- Betreiber müssen den Confirm-Schritt einplanen; UI und `rpctl` zeigen offene Fristen prominent.
- `rollback_failed` ist ein Bereitschaftsfall mit dokumentierter Prozedur.

## Revisionsbedingungen

- Labor- oder Feldtests zeigen, dass die Rückfallsicherung zu häufig fälschlich auslöst oder nicht greift.
- FRR/nftables bieten dienstübergreifende Transaktionen (z. B. über mgmtd), die Schritte vereinfachen.

## Offene Punkte

- [OQ-006](../memory/OPEN_QUESTIONS.md#oq-006) Umsetzung der Rückfallsicherung · [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020) Notfallzugang.

## Referenzen

- `clock_gettime(2)` (`CLOCK_BOOTTIME`): https://man7.org/linux/man-pages/man2/clock_gettime.2.html
- `systemd-run(1)` (transiente Timer): https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html
- SQLite Atomic Commit: https://www.sqlite.org/atomiccommit.html
- Interne Dokumente: [CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md), [PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md)
