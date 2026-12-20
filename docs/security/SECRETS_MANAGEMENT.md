# Secrets Management

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0018](../adr/ADR-0018-secrets-management.md) (Proposed).
> **Maßgebliche Quellen:** [DECISIONS.md](../memory/DECISIONS.md), [REQUIREMENTS.md](../REQUIREMENTS.md) (REQ-SEC-013, REQ-SEC-014, REQ-BKP-003),
> [THREAT_MODEL.md](THREAT_MODEL.md) (TM-003, TM-021, TM-076, TM-105, TM-110).
> **Umsetzung:** Grundlagen M-1.3/M-1.4 (`internal/secrets/`), Konfigurations-Secrets ab M-2.1, Backups M-6.3.

## 1. Klassifizierung

| Klasse | Beispiele | Ort der Nutzung | Schutzbedarf | Rotation (Vorschlag) |
|---|---|---|---|---|
| **K1 – Vertrauensanker** | Root-CA-Schlüssel, Intermediate-CA-Schlüssel, Bundle-Signaturschlüssel (Ed25519), Audit-Checkpoint-Schlüssel, Release-Signaturschlüssel (APT/OpenPGP, cosign) | Controller bzw. Release-Infrastruktur | sehr hoch – Kompromittierung betrifft die ganze Flotte | Intermediate 1–2 Jahre, Signaturschlüssel jährlich oder bei Verdacht; Release-Schlüssel nach [RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md) |
| **K2 – Schlüsselverschlüsselung** | Controller-KEK, Agent-KEK, DEKs | Controller, Agent | sehr hoch | KEK jährlich (Rewrap der DEKs), DEK bei KEK-Rotation nicht zwingend |
| **K3 – Netzwerk-Secrets** | BGP-MD5- und TCP-AO-Passwörter/-Schlüssel, WireGuard-Private-Keys, VRRP-Authentisierung (falls genutzt), conntrackd- und Tunnel-Schlüssel | Router (gerenderte Artefakte, Kernel) | hoch – Missbrauch erlaubt Session-Hijacking oder Tunnelzugang | bei Personalwechsel, Verdacht, Router-Diebstahl; WireGuard optional periodisch |
| **K4 – Integrations-Secrets** | OIDC-Client-Secrets, Webhook-Secrets (HMAC), S3-Zugangsdaten, NetBox-/TransFibre-Tokens, SMTP-Zugang, Discord-Webhook-URLs | Controller | hoch | 90–365 Tage bzw. nach Vorgabe des Gegenübers |
| **K5 – Infrastruktur-Secrets** | Datenbank-Passwörter, Agent-Privatschlüssel, Controller-TLS-Schlüssel | Controller, Router | hoch | DB-Passwort jährlich; Agent-Schlüssel mit jeder Zertifikatserneuerung (30 Tage) |
| **K6 – Benutzer-Credentials** | Passwort-Hashes, TOTP-Seeds, Wiederherstellungscodes, Session-IDs, API-Tokens, Bootstrap-Tokens, Setup-Code | Controller | hoch | siehe [AUTHENTICATION.md](AUTHENTICATION.md) |

K6-Werte werden überwiegend **gehasht** statt verschlüsselt gespeichert (Passwörter, Tokens, Codes). Nur TOTP-Seeds benötigen
reversible Verschlüsselung.

## 2. Speicherung und Envelope-Verschlüsselung

### 2.1 Schlüsselhierarchie

```
           ┌──────────────────────────────┐
           │ KEK (Key Encryption Key)     │  Controller: Datei/Docker-Secret, später KMS/Vault
           │                              │  Router/Standalone: systemd-creds (TPM2, falls vorhanden)
           └──────────────┬───────────────┘
                          │ wrap (AES-256-GCM bzw. KMS-Encrypt)
           ┌──────────────▼───────────────┐
           │ DEKs (Data Encryption Keys)  │  in DB gespeichert, nur gewrappt; je Tenant und Zweck (Vorschlag)
           └──────────────┬───────────────┘
                          │ AES-256-GCM, Feld für Feld
           ┌──────────────▼───────────────┐
           │ Secret-Felder in DB/SQLite   │  Ciphertext + Nonce + DEK-ID + KEK-Version + AAD
           └──────────────────────────────┘
```

| Element | Festlegung (Vorschlag) |
|---|---|
| Algorithmus Feldverschlüsselung | AES-256-GCM, 96-Bit-Nonce aus `crypto/rand`, ein DEK verschlüsselt höchstens 2^32 Werte (danach neuer DEK) |
| Associated Data (AAD) | `tenant_id`, Tabelle, Spalte, Datensatz-ID – verhindert das Umkopieren eines Ciphertexts in einen anderen Datensatz oder Tenant |
| DEK-Granularität | pro Tenant und Klasse (z. B. `tenant:K3`, `tenant:K4`); erleichtert Crypto-Shredding beim Löschen eines Tenants |
| KEK Controller (Start) | 256-Bit-Schlüssel aus Datei (`0400 rp-controller`) bzw. Docker-Secret; nie in der DB, nie in Umgebungsvariablen des Containers im Klartext-Log |
| KEK Controller (später) | Externer KMS (z. B. HashiCorp Vault Transit, Cloud-KMS) über Schnittstelle `KeyWrapper`; Auswahl in Phase 6 |
| KEK Router / Standalone | `systemd-creds encrypt` mit TPM2-Bindung, falls TPM2 erkannt wird (Capability), sonst Host-Schlüssel (`/var/lib/systemd/credential.secret`); Bereitstellung über `LoadCredentialEncrypted=` ([PRIVILEGE_SEPARATION.md](PRIVILEGE_SEPARATION.md)) |
| Speicher im Prozess | Secrets nur so kurz wie nötig im Klartext; Go bietet kein garantiertes Überschreiben – das ist ein bekanntes Restrisiko |

### 2.2 Secrets auf dem Router

Netzwerk-Secrets (K3) müssen für FRR, WireGuard und keepalived im Klartext vorliegen:

| Ziel | Wie die Plattform übergibt | Restrisiko |
|---|---|---|
| WireGuard | per Netlink (`wgctrl`) direkt an den Kernel; keine Datei | Kernel-Speicher (root kann lesen) |
| FRR (BGP-Passwörter, TCP-AO) | im gerenderten `frr.conf`, Datei `0640 root:frr` | Datei auf Datenträger; Boot-Persistenz erfordert sie |
| keepalived | `keepalived.conf` `0600 root` | wie oben |

In der Agent-SQLite liegen Secrets ausschließlich verschlüsselt (Agent-KEK). Im Konfigurations-Bundle sind K3-Secrets zusätzlich
für den Ziel-Agent verschlüsselt (Vorschlag: HPKE bzw. X25519 + AES-GCM mit einem Agent-Verschlüsselungsschlüssel, der beim
Enrollment registriert wird), damit sie nicht in Controller-Logs oder Zwischenspeichern als Klartext auftauchen.

### 2.3 Minimierung

- Jeder Router erhält nur die Secrets, die seine eigene Konfiguration benötigt (TM-003).
- Keine flottenweit identischen Secrets (z. B. kein globales BGP-Passwort für alle Peers).
- Secrets werden bevorzugt von der Plattform erzeugt (z. B. WireGuard-Schlüsselpaare), damit sie nie über Benutzerkanäle laufen.
  Ein WireGuard-Privatschlüssel kann alternativ auf dem Router erzeugt werden; dann kennt der Controller nur den Public Key
  (Vorschlag, bevorzugte Variante).

## 3. Maskierung

| Kanal | Verhalten |
|---|---|
| REST-API, Web-UI | Secret-Felder werden als `***` ausgegeben; Schreibzugriffe akzeptieren neue Werte; „unverändert" wird durch Weglassen des Feldes ausgedrückt |
| Klartextanzeige | Eigener Endpunkt, Berechtigung „Secrets im Klartext anzeigen" ([AUTHORIZATION.md](AUTHORIZATION.md)), Re-Authentisierung, Audit-Ereignis `secret.revealed` |
| Diffs | Anzeige „Secret geändert" mit Versionskennung, nie der Wert; Hash-Vergleich intern über HMAC mit eigenem Schlüssel, nicht über Klartext-Hash |
| Logs | Strukturierte Logger mit Typ `secret.Value`, dessen `String()`/`MarshalJSON()` `***` liefern; Lint-Regel gegen Logging roher Secret-Felder |
| Audit | Nur „Feld X geändert", kein Wert |
| Fehlermeldungen | Keine Echo-Ausgabe von Request-Bodies mit Secrets |
| Gerenderte Artefakte in Diffs | Secret-Zeilen werden vor der Anzeige maskiert |
| Backups | Secrets bleiben im Backup feldweise verschlüsselt **und** das Backup ist als Ganzes mit age verschlüsselt |
| Crash-Dumps / Debug-Endpunkte | `pprof` und Debug-Endpunkte standardmäßig aus und nur lokal; Core-Dumps für Plattformdienste deaktiviert (`LimitCORE=0`, Vorschlag) |

## 4. Rotation

| Secret | Ablauf (Vorschlag) |
|---|---|
| Controller-KEK | Neue KEK-Version anlegen → alle DEKs neu wrappen (online, transaktional) → alte KEK-Version nach Verifikation entfernen. Daten werden nicht neu verschlüsselt. |
| Agent-KEK | Agent erzeugt neues Credential, wrappt lokale DEKs neu; ausgelöst über `rpctl` oder Controller-Anweisung |
| DEK | Bei Verdacht: neuer DEK, Neuverschlüsselung aller betroffenen Felder als Hintergrundjob |
| BGP-Passwort / TCP-AO | Koordiniert mit dem Peer; TCP-AO erlaubt Key-Rollover mit mehreren aktiven Schlüsseln (Kernel- und FRR-Unterstützung in Phase 4 prüfen, nicht verifiziert) |
| WireGuard | Neues Schlüsselpaar, Public Key an Gegenstellen verteilen, alter Peer-Eintrag entfernen |
| Webhook-Secrets | Zwei aktive Secrets während der Überlappung; Signatur-Header enthält beide Signaturen (Vorschlag, [API_DESIGN.md](../api/API_DESIGN.md)) |
| OIDC-Client-Secret, S3, Integrations-Tokens | Neuer Wert eintragen, Verbindung testen, alten beim Anbieter widerrufen |
| DB-Passwort | Neues Passwort in PostgreSQL setzen, Controller-Konfiguration aktualisieren, Neustart des Controllers (kein Einfluss auf Router) |

Jede Rotation ist ein Audit-Ereignis. Der Controller führt für jedes Secret `created_at`, `rotated_at` und optional `expires_at`;
Monitoring warnt vor Ablauf (Vorschlag).

## 5. Backup-Verschlüsselung (age)

- Backups (Konfiguration, Datenbank, Audit-Export) werden vor dem Speichern bzw. Upload mit **age** verschlüsselt
  (X25519-Empfänger), Referenz: https://age-encryption.org/ (Spezifikation `age-encryption.org/v1`).
- **Empfängerschlüssel:** Mindestens zwei Empfänger (Vorschlag): ein betrieblicher Schlüssel und ein offline verwahrter
  Notfallschlüssel. Die **privaten** Schlüssel liegen nicht auf dem Controller, der die Backups erzeugt – sonst nützt die
  Verschlüsselung bei Controller-Kompromittierung nichts.
- **Integrität:** Ein Backup-Manifest (Inhalt, Hashes, Zeitpunkt, Version) wird mit einem Ed25519-Schlüssel des Controllers signiert
  (TM-106).
- **S3:** Zugangsdaten nur mit `PutObject` (kein `List`/`Delete`, Vorschlag); Object Lock/Versionierung empfohlen gegen Ransomware.
- Details zu Ablauf und Restore: [BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md).

## 6. Verbote

| Verbot | Durchsetzung |
|---|---|
| Keine Secrets im Repository (auch nicht in Tests, Beispielen, Lab-Automatisierung, CI-Konfiguration) | Secret-Scanning in CI und Pre-Commit-Hook (Vorschlag), Review |
| Keine Secrets in Logs, Metriken-Labels, Traces, Fehlermeldungen | `secret.Value`-Typ, Lint, Tests mit Canary-Werten |
| Keine Secrets im Projektgedächtnis (`docs/memory/`), in ADRs, Issues, Pull Requests, Chat-Verläufen mit KI-Assistenten | Regel in [CLAUDE.md](../../CLAUDE.md) und [AGENTS.md](../../AGENTS.md); Review |
| Keine Standardpasswörter oder fest eingebauten Schlüssel | REQ-SEC-023; Installer erzeugt alle Schlüssel pro Installation |
| Keine Secrets in Umgebungsvariablen, die in Prozesslisten oder Crash-Reports landen | Bevorzugt Dateien/Credentials; Umgebungsvariablen nur, wo eine Drittsoftware es zwingend verlangt |
| Keine Secrets in URLs (Query-Parameter) | API-Design-Regel; Ausnahme: externe Webhook-URLs mit eingebettetem Token (z. B. Discord) werden selbst als Secret behandelt |

Beispielwerte in Dokumentation und Tests sind offensichtliche Platzhalter (z. B. `<bgp-password>`), keine realistisch aussehenden
Werte.

## 7. Erkennung per Secret-Scanning in der CI

- **Werkzeug (Vorschlag):** gitleaks oder trufflehog im CI-Lauf jedes Pull Requests und auf dem gesamten Verlauf vor jedem Release
  (Recherchestand 2026-12, nicht verifiziert). Zusätzlich GitHub Secret Scanning mit Push Protection, falls im privaten Repository
  verfügbar.
- **Eigene Muster:** `rpt_`-API-Tokens, Bootstrap-Tokens, age-Privatschlüssel (`AGE-SECRET-KEY-1…`), PEM-Blöcke `PRIVATE KEY`,
  WireGuard-Schlüssel in Konfigurationsbeispielen.
- **Befund:** Ein Treffer bricht den Build. Ein tatsächlich veröffentlichtes Secret gilt als kompromittiert und wird **rotiert** –
  das Entfernen aus dem Git-Verlauf allein genügt nicht. Der Vorfall wird als `SF-NNN` erfasst.
- Falsch-positive Treffer werden per Allowlist mit Begründung freigegeben (Review erforderlich).

## 8. Tests (geplant)

| Test | Art |
|---|---|
| Ciphertext mit falscher AAD (anderer Tenant/Datensatz) → Entschlüsselung schlägt fehl | Unit |
| KEK-Rotation ohne Datenverlust, Abbruch in der Mitte → konsistent | Integration |
| Canary-Secret in allen Ausgabekanälen (API, Logs, Audit, Diff, Fehlermeldung) nicht auffindbar | Integration/E2E |
| Backup ohne passenden age-Schlüssel nicht lesbar; manipuliertes Manifest → Restore verweigert | Integration |
| Secret-Scanner erkennt eingeschleustes Test-Token | CI-Selbsttest |
