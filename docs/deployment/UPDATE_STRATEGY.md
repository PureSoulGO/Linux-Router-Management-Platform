# Update-Strategie

> **Status:** Entwurf (Phase 0). Basiert auf [ADR-0020](../adr/ADR-0020-packages-and-signed-updates.md),
> [ADR-0010](../adr/ADR-0010-postgresql-and-sqlite.md), [ADR-0011](../adr/ADR-0011-declarative-configuration-model.md)
> und [ADR-0015](../adr/ADR-0015-keepalived-conntrackd.md) (alle `Proposed`).
> Anforderungen: REQ-UPD-001 … REQ-UPD-008, REQ-HA-005, REQ-HA-007, REQ-MR-006, REQ-SEC-016.
>
> Umsetzung: Grundlagen ab M-1.5 (Pakete, Signaturen, Migrationen), vollständig in M-6.4. Nichts davon ist getestet.
> Build- und Signaturprozess: [RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md).

## 1. Grundsätze

1. **Ein Plattform-Update unterbricht kein Routing** (REQ-UPD-008). Agent, Helper und Controller sind nicht im Datenpfad.
2. **Fremdkomponenten mit Datenpfad-Bezug (FRR, keepalived, conntrackd, Kernel) werden nicht nebenbei aktualisiert**, sondern nur in Wartungsfenstern mit HA-Vorkehrungen.
3. **Nur signierte Artefakte** werden installiert (REQ-SEC-016).
4. **Erst Backup, dann Migration.** Migrationen sind vorwärtsgerichtet.
5. **Ehrliche Zustände:** Ein Update gilt erst als erfolgreich, wenn der Health Check danach bestanden ist.

## 2. Kanäle

| Kanal | Zweck | Herkunft | Empfehlung |
|---|---|---|---|
| `stable` | Produktion | Release-Tags nach bestandenen Release-Kriterien | Standard |
| `beta` | Vorabtest durch Betreiber | Release Candidates (`-rc.N`) | Labor, ausgewählte Router |
| `nightly` | Entwicklung | Build des Hauptzweigs | nur Labor, nie Produktion |

Der Kanal wird pro Host über die APT-Quelle (Komponente/Suite) und im Controller pro Router-Gruppe festgelegt
(REQ-UPD-002). Ein Kanalwechsel `stable → beta` ist ein normales Update; `beta → stable` kann ein Downgrade
bedeuten und unterliegt den Grenzen aus Abschnitt 9.

## 3. Versionierung

- **SemVer** `MAJOR.MINOR.PATCH` (REQ-UPD-003), Pre-Releases `-rc.N`, Nightlies `-0.nightly.<datum>.<commit>` (Format in [RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md)).
- **Lockstep:** Controller, Agent, Helper, CLI, Installer, Updater und Web-UI tragen immer dieselbe Version. Agent und Helper auf einem Host müssen **exakt** gleich versioniert sein (Paketabhängigkeit `=`), weil das Helper-Protokoll nicht versionsübergreifend garantiert wird.
- Getrennt versioniert, aber an die Produktversion gekoppelt: DB-Schema (`schema_migrations`), Konfigurationsschema (`config_schema_version`), Agent-Protokoll (`protocol_version` im gRPC-Handshake).

| Änderungsart | Versionsstufe |
|---|---|
| Inkompatible API-, Protokoll- oder Konfigurationsschema-Änderung | MAJOR |
| Neue Funktionen, additive Schema-Änderungen | MINOR |
| Fehlerbehebungen ohne Schemaänderung | PATCH |

## 4. Kompatibilitätsmatrix ([OQ-021](../memory/OPEN_QUESTIONS.md#oq-021))

Vorschlag: Der Controller unterstützt Agents der Minor-Versionen **N und N-1** derselben Major-Version (REQ-UPD-005).

| Controller | Agent N | Agent N-1 | Agent N-2 | Agent > N | Andere Major |
|---|---|---|---|---|---|
| Verhalten | voll | voll, neue Funktionen als „nicht verfügbar“ (Capability) | nur Lesen + Update anstoßen, keine Deployments | abgelehnt | abgelehnt |

- Der Agent meldet Version, Protokoll- und Konfigurationsschema-Version beim Verbindungsaufbau. Der Controller entscheidet anhand der Matrix und zeigt das Ergebnis pro Router an.
- Der Controller rendert Revisionen für einen N-1-Agent im Konfigurationsschema N-1; Funktionen, die es dort nicht gibt, werden bei der Validierung abgelehnt (Capability Validation, REQ-CFG-007).
- Die gelebte Matrix wird pro Release als Tabelle in den Release Notes veröffentlicht und **nur** mit tatsächlich getesteten Kombinationen als „getestet“ markiert.

## 5. Update-Reihenfolge

1. **Controller zuerst** (er versteht N und N-1).
2. **Agents in Wellen** (Vorschlag):

| Welle | Umfang | Abbruchkriterium |
|---|---|---|
| W0 | Laborrouter | jeder Fehler |
| W1 | Kanarienvogel: 1–2 unkritische Router bzw. ein Router pro Standort | Health Check fehlgeschlagen, Agent nicht wieder verbunden innerhalb 10 min |
| W2 | ≤ 10 % der Router, je HA-Gruppe höchstens ein Mitglied | Fehlerquote > 0 |
| W3 | Rest, je HA-Gruppe nacheinander | Fehlerquote > 0 |

Zwischen den Wellen gilt eine Beobachtungszeit (konfigurierbar). Wellen laufen als Job mit Zustand pro Router
(Deployment-Zustände wie in [MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md)); Offline-Router erhalten das Update
erst nach Wiederverbindung und nie stillschweigend.

## 6. Datenbankmigrationen (REQ-UPD-004)

| Regel | Beschreibung |
|---|---|
| Versioniert | Fortlaufend nummerierte Migrationen im Repository, Tabelle `schema_migrations` mit Prüfsumme je Migration |
| Backup davor | Der Controller erzeugt vor jeder Migration automatisch ein Backup B3 ([BACKUP_RECOVERY.md](BACKUP_RECOVERY.md)) und bricht ohne erfolgreiches Backup ab |
| Vorwärtsgerichtet | Keine Down-Migrationen im Produktbetrieb; Rückweg = Restore |
| Expand/Contract | Inkompatible Änderungen werden auf zwei Releases verteilt: **Expand** (neue Spalte/Tabelle, beide Versionen funktionieren) in Release N, **Contract** (Altes entfernen) frühestens in N+1. Dadurch kann von N auf N-1 zurückgegangen werden, solange Contract noch nicht lief. |
| Transaktional | Jede Migration in einer Transaktion, soweit PostgreSQL es erlaubt (Ausnahme: z. B. `CREATE INDEX CONCURRENTLY`, gesondert gekennzeichnet) |
| Startschutz | Ein Controller-Binary startet nicht, wenn das DB-Schema neuer ist als ihm bekannt (`store.schema_too_new`) |
| Agent-SQLite | gleiche Regeln; vor Migration Kopie der DB-Datei nach `/var/backups/router-platform/` |

## 7. Konfigurationsschema-Migration

- Jede Revision speichert ihre `config_schema_version`. Revisionen sind unveränderlich und werden **nicht** umgeschrieben.
- Migrationsfunktionen `vN → vN+1` (reine Funktionen, deterministisch, getestet mit Golden Files) liegen in `internal/config/migrate` ([REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md)).
- Bei Commit oder Rollback auf eine ältere Revision wird diese in die aktuelle Schema-Version migriert, als **neue** Revision gespeichert und normal validiert und angewendet. Der Diff zeigt Migrationsänderungen gesondert.
- Ergebnis einer Migration muss nach dem Rendern semantisch dasselbe System erzeugen; Abweichungen werden im Diff der gerenderten Artefakte sichtbar.

## 8. Updates ohne Routing-Unterbrechung

| Komponente | Neustartverhalten | Auswirkung auf Datenpfad |
|---|---|---|
| `rp-controller` | Neustart | keine; Agents verbinden sich neu |
| `rp-agent` | Neustart; beim Start **kein** Re-Apply, wenn beobachteter Zustand der `confirmed`-Revision entspricht | keine; Kernel-Zustand, FRR, keepalived unberührt |
| `rp-helper` | Neustart | keine; der Helper hält keinen Datenpfad-Zustand. Ausnahme: Commit-Confirmed-Rückfallsicherung ([OQ-006](../memory/OPEN_QUESTIONS.md#oq-006)) muss persistent sein → Update wird blockiert, solange eine Revision `pending-confirm` ist oder ein Apply läuft |
| Web-UI | Teil des Controllers | keine |
| FRR | Neustart der Daemons beendet BGP/OSPF-Sitzungen | **ja** → nur im Wartungsfenster (siehe unten) |
| keepalived | Neustart kann VRRP-Rollenwechsel auslösen | **ja** → nur nach geplantem Failover |
| conntrackd | Neustart verliert ggf. Sync-Zustand | gering, nur im Wartungsfenster |
| Kernel | Reboot | **ja** → nur mit HA-Failover |

**FRR-Updates:**

- Nur in Wartungsfenstern; bei HA-Gruppen zuerst geplanter Failover auf den Peer.
- Ohne HA: BGP Graceful Restart (RFC 4724) kann die Unterbrechung verkürzen, setzt aber die Unterstützung durch die Peers voraus und wird nur verwendet, wenn es konfiguriert und bei den Nachbarn ausgehandelt ist. Es ist kein Ersatz für HA.
- Die Plattform stößt FRR-Updates nie automatisch an. Der Installer erkennt `unattended-upgrades` und empfiehlt, `frr*`, `keepalived` und `conntrackd` dort auszuschließen (`Package-Blacklist`); er ändert diese Einstellung nur nach ausdrücklicher Bestätigung.
- Die unterstützte FRR-Versionsspanne ist offen ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)).

## 9. Rollierende HA-Updates (REQ-UPD-007, REQ-HA-007)

Für jede HA-Gruppe nacheinander, nie gleichzeitig:

| Schritt | Aktion | Prüfung |
|---|---|---|
| 1 | Vorbedingungen: Gruppe gesund, beide Peers `confirmed`, Sync-Link ok, kein Split-Brain-Verdacht | sonst Abbruch |
| 2 | Backup-Router in **Wartungsmodus** (keine VRRP-Übernahme, BGP-Announcements reduziert) | Status |
| 3 | Update des Backup-Routers (Plattform und ggf. FRR/keepalived) | Health Check |
| 4 | Wartungsmodus beenden; Sync verifizieren | conntrackd-Sync, BGP-Sessions established |
| 5 | **Geplanter Failover** Master → aktualisierter Router | VRRP-Rolle, Verkehr, Alarme |
| 6 | Alter Master in Wartungsmodus, Update | Health Check |
| 7 | Wartungsmodus beenden; Rückkehr der Rolle nur, wenn konfiguriert (Preemption) | Gruppenstatus |
| 8 | Abschluss, Audit-Eintrag | – |

Bricht ein Schritt fehl, stoppt der Ablauf; die Gruppe bleibt auf dem funktionsfähigen Peer. Details zu Wartungsmodus,
Failover und Kopplung VRRP ↔ BGP: [HIGH_AVAILABILITY.md](../architecture/HIGH_AVAILABILITY.md).

## 10. Software-Rollback (REQ-UPD-006)

| Fall | Vorgehen | Grenze |
|---|---|---|
| Agent/Helper | Downgrade auf die vorherige Paketversion (`apt-get install router-platform-agent=<vorher>`); das APT-Repository hält ältere Versionen vor | Agent-SQLite-Schema: Downgrade nur, wenn die neue Version noch keine Contract-Migration ausgeführt hat; sonst Restore der vor der Migration gesicherten DB-Datei |
| Controller | Downgrade des Pakets bzw. Image-Digests | Nur innerhalb des Expand-Fensters; nach Contract-Migration nur per Restore des Pre-Update-Backups (Datenverlust seit dem Update möglich) |
| Konfigurationsschema | Ältere Version kann eine neuere `config_schema_version` nicht lesen → Agent bleibt mit seinem Kernel-Zustand stehen, wendet nichts an und meldet `config.schema_too_new` | Rollback nur zusammen mit DB-Restore oder nach Re-Deploy einer im alten Schema darstellbaren Revision |
| FRR/keepalived | Distribution-Downgrade im Wartungsfenster | abhängig von Paketquelle |

Der Updater merkt sich vor jedem Update die installierten Versionen und bietet ein automatisches Rollback an,
wenn der Health Check fehlschlägt (Abschnitt 12).

## 11. Signaturprüfung

| Artefakt | Prüfung |
|---|---|
| DEB-Pakete | APT prüft `InRelease` gegen den per `signed-by` gebundenen Keyring; Paket-Hashes über `Packages` ([INSTALLER_DESIGN.md](INSTALLER_DESIGN.md)) |
| Container-Images | cosign-Signatur und Digest vor dem Deployment; Provenance optional geprüft |
| Offline-Bundles | cosign-Signatur des Bundles gegen einkompilierten Schlüssel |
| Updater selbst | wird als Paket wie alle anderen geprüft |

Schlüsselrotation: Der Keyring des Repositorys enthält vorab den **Nachfolgeschlüssel**, damit eine Rotation ohne
manuelle Eingriffe möglich ist. Kompromittierung eines Signaturschlüssels:
[DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md).

## 12. Automatischer und manueller Modus

| Modus | Verhalten | Standard |
|---|---|---|
| manuell | Updates werden angezeigt; Start durch Benutzer (UI/API/`rpctl`) | **Standard** für Router |
| geplant | Update in einem Wartungsfenster, Wellen wie Abschnitt 5, ggf. Vier-Augen-Freigabe | empfohlen für Flotten |
| automatisch (PATCH) | Nur PATCH-Releases im Kanal `stable`, nur Plattformkomponenten, nur im Wartungsfenster | opt-in pro Router-Gruppe |

MAJOR-Updates sind nie automatisch. FRR, keepalived, conntrackd und Kernel werden vom Updater nie automatisch aktualisiert.

## 13. Updater-Ablauf (`rp-updater`)

```mermaid
flowchart TD
  A[Preflight] --> B{Bedingungen ok?}
  B -- nein --> X[Abbruch + Bericht]
  B -- ja --> C[Backup: Agent-DB bzw. Controller-DB]
  C --> D[Download + Signaturprüfung]
  D --> E[Installation der Pakete]
  E --> F[Neustart in Reihenfolge: helper → agent bzw. controller]
  F --> G[Health Check]
  G -- ok --> H[Erfolg melden, Audit]
  G -- fehlgeschlagen --> R[Rollback auf vorherige Versionen]
  R --> G2[Health Check] --> H2[Fehler melden]
```

Preflight-Bedingungen: Kompatibilitätsmatrix erlaubt das Ziel; genug Speicherplatz; keine Revision `pending-confirm`;
kein laufender Apply oder Job; HA-Rolle erlaubt das Update (Backup oder Wartungsmodus); Uhrzeit synchron; APT-Zustand
konsistent. Der Updater läuft als root nur für die Dauer des Updates, wird vom Agent über eine typisierte
Helper-Operation bzw. eine eigene systemd-Unit gestartet (keine generische Befehlsausführung, [ADR-0013](../adr/ADR-0013-privilege-separation.md)),
und protokolliert jeden Schritt ins Journal und an den Controller.

## 14. Tests (Planung)

Upgrade-Tests N-1 → N und N-2 → N-1 → N je Zielplattform, Rollback innerhalb des Expand-Fensters, abgebrochenes
Update in jedem Schritt, Update während `pending-confirm` (muss blockiert werden), rollierendes HA-Update im Labor
mit Messung der Unterbrechung. Ergebnisse gelten erst nach Durchführung als belegt
([TEST_STRATEGY.md](../development/TEST_STRATEGY.md), [PRODUCTION_READINESS.md](../operations/PRODUCTION_READINESS.md)).
