# Backup und Recovery

> **Status:** Entwurf (Phase 0). Basiert auf [ADR-0010](../adr/ADR-0010-postgresql-and-sqlite.md),
> [ADR-0018](../adr/ADR-0018-secrets-management.md) und [ADR-0022](../adr/ADR-0022-agent-based-configuration-persistence.md)
> (alle `Proposed`). Anforderungen: REQ-BKP-001 … REQ-BKP-007, REQ-SEC-013, REQ-SEC-014, REQ-MR-009, REQ-CFG-012.
>
> Umsetzung: lokal ab M-2.3 (Revisionen/Journal), zentral in M-6.3. Nichts hiervon ist umgesetzt oder getestet.
> Szenariobezogene Notfallabläufe: [DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md).

## 1. Grundsätze

1. **Konfiguration ist das wichtigste Gut.** Die Revisionen jedes Routers existieren doppelt: im Agent (SQLite) und im Controller (PostgreSQL). Beide Kopien werden zusätzlich gesichert.
2. **Getrennte Schlüssel.** Backups werden mit age verschlüsselt. Der zur Entschlüsselung nötige private Schlüssel liegt **nicht** auf dem Controller. Ein kompromittierter Controller kann neue Backups schreiben, aber alte nicht lesen.
3. **KEK nie im selben Backup wie die Daten**, die er schützt.
4. **Ein Backup ohne erfolgreichen Restore-Test gilt als nicht vorhanden** (REQ-BKP-006).
5. Dynamische Daten (RIB, LSDB, conntrack) werden nicht gesichert ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md), Abschnitt 7).

## 2. Backup-Arten

| ID | Art | Inhalt | Ort der Erzeugung | Verschlüsselt |
|---|---|---|---|---|
| B1 | Konfigurations-Revisionen lokal | Alle Revisionen, Metadaten, Journal-Status als Export (kanonisches JSON) + SQLite-Online-Backup | Agent → `/var/backups/router-platform/` | optional (lokaler Host) |
| B2 | Konfigurations-Revisionen zentral | Revisionen aller Router (Teil der Controller-DB) | Controller | ja |
| B3 | Controller-Datenbank | `pg_dump` (Custom-Format) bzw. SQLite-Online-Backup im Standalone | Controller | ja |
| B4 | PKI-Material | Intermediate-CA (Schlüssel KEK-verschlüsselt), Zertifikate, Sperrliste, Bundle-Signaturschlüssel (KEK-verschlüsselt) | Controller | ja |
| B5 | Secrets-KEK | Controller-KEK | **manuell** durch den Betreiber, getrennt | ja (eigener age-Empfänger bzw. Papier/HSM) |
| B6 | Audit | Hash-verkettete Audit-Ereignisse + signierte Checkpoints | Controller; Agent lokal | ja |
| B7 | Root-CA | Offline-Root (falls genutzt) | offline, außerhalb der Plattform | Verantwortung des Betreibers |
| B8 | Preinstall- und Uninstall-Backups | Originalkonfiguration des Hosts | Installer ([INSTALLER_DESIGN.md](INSTALLER_DESIGN.md)) | nein (lokal, 0700) |

Metriken (VictoriaMetrics) gelten standardmäßig als **rekonstruierbar bzw. verzichtbar** und werden nur optional per Snapshot gesichert ([OQ-024](../memory/OPEN_QUESTIONS.md#oq-024)).

## 3. Zeitpläne (Vorschlag)

| Art | Automatisch | Manuell |
|---|---|---|
| B1 | bei jeder neuen `confirmed`-Revision (inkrementell) + täglicher Vollexport | `rpctl backup create` |
| B2/B3 | täglich Vollbackup; vor jeder DB-Migration; vor Massen-Deployments | API `POST /api/v1/backups` (asynchroner Job) |
| B3 (PITR, optional) | kontinuierliche WAL-Archivierung | – |
| B4 | bei jeder Änderung (neues Intermediate, Sperrlisten-Update) + täglich | API |
| B5 | bei Erzeugung und jeder Rotation des KEK | Pflicht-Schritt im Assistenten und im Rotationsablauf |
| B6 | täglich + bei jedem signierten Checkpoint | API |

Zeitpläne sind pro Controller konfigurierbar; Backup-Jobs laufen mit Jitter, um Lastspitzen zu vermeiden.

## 4. Format, Verschlüsselung und Integrität

**Container-Format (Vorschlag):** `rp-backup-<type>-<scope>-<timestamp>.tar.zst.age` plus `….manifest.json` und `….manifest.sig`.

| Bestandteil | Inhalt |
|---|---|
| `manifest.json` | Backup-ID (UUID), Typ, Scope (Controller, Router-ID), Zeitstempel, Produktversion, DB-Schema-Version, Konfigurationsschema-Version, Liste der Dateien mit SHA-256, SHA-256 der verschlüsselten Datei, age-Empfänger-Fingerprints |
| Verschlüsselung | age (X25519), mehrere Empfänger möglich: (1) Betriebsschlüssel offline/HSM, (2) optional Notfall-Treuhänder. Der Controller kennt nur die **öffentlichen** Empfängerschlüssel. |
| Integrität | SHA-256 aller Dateien im Manifest; das Manifest ist Ed25519-signiert mit einem **eigenen Backup-Signaturschlüssel** (getrennt vom TLS- und vom Bundle-Signaturschlüssel, Vorschlag) |
| Maskierung | Secrets in Konfigurationsexporten bleiben feldweise verschlüsselt bzw. maskiert (`***`), nie im Klartext ([SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md)) |

age-Referenz: https://age-encryption.org/v1 (Spezifikation). Die Go-Implementierung `filippo.io/age` ist Kandidat (Recherchestand 2026-12, nicht verifiziert).

**Prüfung vor jedem Restore:** Signatur des Manifests → Hash der verschlüsselten Datei → Entschlüsselung → Hashes der Einzeldateien → Versionen kompatibel. Jede Abweichung bricht ab.

## 5. Speicherziele

| Ziel | Einsatz | Anforderungen |
|---|---|---|
| Lokal (Controller-Host bzw. Router) | erste Stufe, schneller Restore | eigenes Dateisystem bzw. Verzeichnis, 0700, Überwachung des freien Speichers |
| S3-kompatibel (REQ-BKP-004) | externe Kopie | **eigener, minimaler Zugang**: nur `PutObject` (und ggf. `ListBucket` für Prüfungen) auf einen Präfix; **kein** `DeleteObject`, kein Zugriff auf andere Buckets. Löschung über Lifecycle-Regeln des Buckets, nicht durch den Controller. |
| S3 mit Object Lock (optional) | Schutz vor Ransomware und kompromittiertem Controller | WORM-Modus „compliance“ oder „governance“ mit Aufbewahrung ≥ längste Aufbewahrungsstufe; Verfügbarkeit je Anbieter prüfen |
| SFTP/weitere | später | – |

S3-Zugangsdaten sind Secrets (feldweise verschlüsselt). TLS-Pflicht zum S3-Endpunkt. Der Endpunkt wird gegen
SSRF-Regeln validiert (keine internen Adressen ohne ausdrückliche Freigabe, REQ-SEC-012).

## 6. Aufbewahrung (Vorschlag, abhängig von [OQ-024](../memory/OPEN_QUESTIONS.md#oq-024))

| Art | Lokal | Extern |
|---|---|---|
| Konfigurations-Revisionen im Agent | alle Revisionen bis Limit (Vorschlag: 1000 Revisionen oder 365 Tage); die letzten 10 `confirmed`-Revisionen werden nie entfernt | – |
| B1-Exporte | 14 Tage | – |
| B2/B3 Vollbackups | 7 tägliche | 7 täglich, 4 wöchentlich, 12 monatlich (GFS) |
| B3 WAL (PITR) | – | 7 Tage |
| B4 PKI | 30 Tage | 12 monatlich + jede CA-Änderung dauerhaft |
| B6 Audit | – | gemäß rechtlicher Vorgabe (OQ-024) |

## 7. Wiederherstellung

### 7.1 Einzelner Router aus lokalem Journal (Standardfall)

Der Agent benötigt dafür weder Controller noch Backup-Datei: Nach Absturz oder Neustart löst er das Journal auf und
wendet die letzte `confirmed`-Revision an ([CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md)).
Ist die lokale SQLite-Datenbank beschädigt:

1. Agent startet nicht in den Apply-Modus, sondern meldet `store.corrupt` und lässt den Kernel-Zustand unverändert.
2. `rpctl store verify` → `rpctl store restore --from /var/backups/router-platform/<export>` (lokales B1) oder Abruf der Revisionen vom Controller (`rpctl store resync`).
3. Agent vergleicht die wiederhergestellte `confirmed`-Revision mit dem beobachteten Zustand (Drift) und wendet sie nur nach Bestätigung an.

### 7.2 Ersatzrouter (Hardwaretausch, REQ-BKP-005)

Physische Interface-Namen können auf neuer Hardware abweichen. Die Konfiguration referenziert Interfaces deshalb
über eine **stabile Interface-ID** im Modell, die auf ein physisches Interface abgebildet wird ([DATA_MODEL.md](../architecture/DATA_MODEL.md)).

| Mapping-Kriterium | Eignung |
|---|---|
| MAC-Adresse | eindeutig, ändert sich bei Hardwaretausch immer → nur für gleiche NIC (z. B. NIC-Umzug) |
| PCI-Pfad (`ID_PATH`, z. B. `pci-0000:03:00.0`) | stabil bei baugleicher Hardware |
| Interface-Name (predictable names, z. B. `enp3s0f0`) | stabil bei baugleicher Hardware und gleicher Distribution |
| manuelle Zuordnung | immer möglich, Pflicht bei abweichender Hardware |

Ablauf:

1. Neuer Host: Installation Rolle Agent ([INSTALLER_DESIGN.md](INSTALLER_DESIGN.md)), Enrollment mit Bootstrap-Token, das an die **bestehende** Router-ID gebunden ist („Replace“-Enrollment). Das alte Zertifikat wird gesperrt.
2. Controller schlägt ein Mapping vor (PCI-Pfad → Name → Reihenfolge) und zeigt Abweichungen (fehlende Interfaces, andere Geschwindigkeit, fehlende Capabilities).
3. Betreiber bestätigt bzw. korrigiert das Mapping. Daraus entsteht eine neue Revision (Basis: letzte `confirmed`-Revision des alten Routers).
4. Anwendung mit Commit Confirmed. Das Management-Interface bleibt `external`, bis es ausdrücklich übernommen wird.
5. HA-Gruppe: Ersatzrouter startet als Backup (VRRP-Priorität reduziert, Wartungsmodus), bis Verifikation erfolgt ist.

### 7.3 Controller-Restore

1. Neuen Controller in derselben Version installieren (nativ oder Compose), **ohne** Ersteinrichtung abzuschließen.
2. KEK aus getrennter Sicherung (B5) bereitstellen.
3. age-Identität bereitstellen (nur für den Restore-Vorgang, nicht dauerhaft speichern).
4. `rp-controller restore --manifest <…> --verify-only` → danach ohne `--verify-only`.
5. PKI-Material (B4) wiederherstellen, Sperrliste prüfen. Hostname bzw. Adresse des Agent-Endpunkts muss zum bisherigen Serverzertifikat passen, sonst neues Serverzertifikat aus demselben Intermediate ausstellen.
6. Controller starten; Agents verbinden sich mit Backoff neu. Der Controller gleicht Revisionen ab: Revisionen, die Agents seit dem Backup bestätigt haben, werden vom Agent übernommen, nicht überschrieben.
7. Audit-Kette prüfen; Lücke zwischen Backup-Zeitpunkt und Ausfall als Audit-Ereignis dokumentieren.

### 7.4 Point-in-Time-Recovery (optional)

PostgreSQL-WAL-Archivierung mit einem etablierten Werkzeug (Kandidaten: pgBackRest, WAL-G; Recherchestand 2026-12,
nicht verifiziert). Einsatz z. B. bei logischer Datenbeschädigung (fehlerhafte Massenänderung). Nicht Teil des
Minimalumfangs von M-6.3.

## 8. Automatisierte Restore-Tests (REQ-BKP-006)

| Test | Häufigkeit (Vorschlag) | Ablauf | Ergebnis |
|---|---|---|---|
| RT-1 Integrität | nach jedem Backup | Signatur, Hashes prüfen (ohne Entschlüsselung) | Metrik + Audit |
| RT-2 Controller-DB | wöchentlich | Restore in eine temporäre, isolierte PostgreSQL-Instanz; Migrationsstand prüfen; Stichprobenabfragen (Anzahl Router, letzte Revisionen, Audit-Kettenprüfung) | Bericht |
| RT-3 Router-Konfiguration | wöchentlich, Stichprobe | Revision aus Backup entpacken, validieren, im Netzwerk-Namespace rendern und Dry Run ausführen | Bericht |
| RT-4 Vollständiger Controller | quartalsweise im Labor | Abschnitt 7.3 komplett | Protokoll ([LAB_ENVIRONMENT.md](../development/LAB_ENVIRONMENT.md)) |

Problem: RT-2 und RT-3 benötigen die age-Identität. Vorschlag: eigener **Restore-Test-Empfänger** (zusätzlicher
age-Schlüssel), dessen Identität nur in einer isolierten Test-Umgebung liegt, nicht auf dem Controller. Alternativ
laufen RT-2/RT-3 auf einem separaten Restore-Test-Host. Entscheidung in M-6.3.

Metriken: `rp_backup_last_success_timestamp_seconds{type}`, `rp_backup_restore_test_last_success_timestamp_seconds{test}`
([MONITORING.md](../operations/MONITORING.md)); Alarm, wenn älter als 2 Zyklen.

## 9. Recovery-Runbooks (Kurzfassung)

| Lage | Kurzablauf | Details |
|---|---|---|
| Agent-DB beschädigt | 7.1 | [DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md) |
| Router-Hardware defekt | 7.2 | DR-Szenario „Router-Hardwaretausch“ |
| Controller verloren | 7.3 | DR-Szenario „Controller-Totalverlust“ |
| Controller-DB logisch beschädigt | Restore oder PITR in neue Instanz, Abgleich mit Agents | DR-Szenario „DB-Korruption“ |
| KEK verloren | feldweise verschlüsselte Secrets sind unwiederbringlich; Secrets neu setzen (BGP-Passwörter, WireGuard-Keys rotieren, S3-Zugänge neu) | [SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md) |

## 10. Sicherheitsaspekte

- Backup-Dateien enthalten Topologie- und Kundendaten → Zugriff nur `super_admin`, jeder Download und Restore wird auditiert.
- Restore ist eine kritische Aktion (Vier-Augen-Vorschlag, [OQ-023](../memory/OPEN_QUESTIONS.md#oq-023)).
- Wiederhergestellte Daten werden wie externe Eingaben behandelt: Schema-Validierung, Signaturprüfung, keine Ausführung von Inhalten.
- Bedrohungen (gestohlene Backups, manipulierte Backups, Lösch-Angriff): [THREAT_MODEL.md](../security/THREAT_MODEL.md).
