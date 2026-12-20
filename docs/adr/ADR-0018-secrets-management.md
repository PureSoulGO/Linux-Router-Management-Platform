# ADR-0018: Secrets Management

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `internal/secrets`, `rp-controller`, `rp-agent`, `rp-helper`, Backup Engine, Audit Engine, Installer, Controller-Deployment |
| Verwandte ADRs | [ADR-0010](ADR-0010-postgresql-and-sqlite.md), [ADR-0011](ADR-0011-declarative-configuration-model.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0016](ADR-0016-native-router-services.md), [ADR-0022](ADR-0022-agent-based-configuration-persistence.md) |
| Anforderungen | REQ-SEC-013, REQ-SEC-014, REQ-BKP-003, REQ-INS-008, REQ-SEC-023, REQ-DOC-003 |

## Kontext

Die Plattform verarbeitet Secrets: BGP-MD5/TCP-AO-Schlüssel, WireGuard-Private-Keys, RPKI-/NetBox-/Webhook-
Zugangsdaten, OIDC-Client-Secrets, TOTP-Seeds, SMTP-Passwörter, S3-Zugangsdaten für Backups, die
Intermediate-CA und den Bundle-Signaturschlüssel. Secrets tauchen in Konfigurationsrevisionen, Diffs, Backups,
Logs und Fehlermeldungen auf, wenn man es nicht aktiv verhindert. Details stehen in
[SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md).

## Problemstellung

Wie werden Secrets gespeichert, übertragen, angezeigt, rotiert und gesichert, sodass eine Kompromittierung von
Datenbank, Backup oder Log nicht automatisch zur Offenlegung führt und der Betrieb ohne externe
Infrastruktur möglich bleibt?

## Betrachtete Alternativen

| Alternative | Bewertung |
|---|---|
| Klartext in DB/Dateien, geschützt nur durch Dateirechte | **Abgelehnt.** DB-Dumps, Backups und Fehlkonfigurationen legen alles offen. |
| HashiCorp Vault als Pflichtkomponente | **Abgelehnt als Pflicht.** Zusätzliche, hochverfügbar zu betreibende Infrastruktur; überfordert Homelabs und kleine Installationen; Lizenz von Vault ist seit 2023 BSL (Recherchestand, nicht verifiziert). Als optionaler KMS-Anbieter später sinnvoll. |
| SOPS (verschlüsselte Dateien im Git) | **Nicht geeignet als Laufzeitspeicher.** Gut für GitOps-Konfiguration, aber nicht für API-verwaltete, mandantenbezogene Secrets. |
| **Envelope-Verschlüsselung mit austauschbarem KEK-Anbieter** | **Vorgeschlagen.** Funktioniert eigenständig, erweiterbar um KMS/Vault. |

## Vorgeschlagene Entscheidung

1. **Typisierung:** Felder des Konfigurations- und Datenmodells werden als `secret` gekennzeichnet. Der
   Typ erzwingt Verschlüsselung bei Speicherung und Maskierung bei Ausgabe; es gibt keinen Codepfad, der ein
   `secret` versehentlich als String serialisiert (eigener Go-Typ ohne Klartext in `String()`/`MarshalJSON`).
2. **Envelope-Verschlüsselung:** Jedes Secret wird feldweise mit **AES-256-GCM** und einem Data Encryption Key
   (DEK) verschlüsselt; Associated Data bindet den Ciphertext an Mandant, Objekt-ID und Feldname (verhindert
   Umkopieren). DEKs werden mit einem Key Encryption Key (KEK) gewrappt und mit Schlüssel-ID gespeichert.
3. **KEK-Anbieter (austauschbar):**

   | Umgebung | KEK-Quelle |
   |---|---|
   | Router (Agent), Standalone | `systemd-creds` (`LoadCredentialEncrypted=`), gebunden an TPM2, falls vorhanden, sonst an den Host-Schlüssel von systemd |
   | Controller nativ | Datei mit Rechten `0400 rp-controller` bzw. `systemd-creds` |
   | Controller in Docker Compose | Docker-Secret (`/run/secrets/…`) |
   | Später | externes KMS oder Vault (Transit) als Plug-in-Anbieter |

4. **Secrets in Revisionen:** Revisionen enthalten verschlüsselte Werte bzw. eine Referenz mit Versionsnummer;
   der Revisions-Hash wird über die Referenz und einen schlüsselgebundenen Fingerabdruck (HMAC) gebildet, nie über
   den Klartext. Diffs zeigen nur „geändert“/„unverändert“.
5. **Übertragung zum Agent:** innerhalb des signierten Bundles über mTLS; der Agent verschlüsselt sie lokal sofort
   mit seinem eigenen KEK. **WireGuard-Private-Keys werden bevorzugt auf dem Router erzeugt** und verlassen ihn nie;
   der Controller kennt nur den Public Key.
6. **Gerenderte Artefakte:** Wo Drittsoftware Klartext verlangt (z. B. `neighbor … password` in `frr.conf`),
   schreibt der Helper die Datei mit restriktiven Rechten (z. B. `0640 root:frr`). Solche Artefakte werden in
   Diffs und Backups maskiert bzw. ausgeschlossen.
7. **Maskierung:** API, UI, CLI, Diffs, Logs, Audit-Ereignisse und Fehlermeldungen zeigen `***`. Ein Secret kann
   nach dem Speichern nicht wieder ausgelesen werden (write-only), außer über eigens berechtigte, auditierte
   Operationen, falls ein Anwendungsfall dies zwingend erfordert.
8. **Rotation:** KEK-Rotation durch Re-Wrapping der DEKs ohne Neuverschlüsselung der Daten; DEK-Rotation
   periodisch und bei Verdacht; Rotation fachlicher Secrets (z. B. BGP-Passwörter) als normaler Konfigurations-
   Commit mit Commit Confirmed.
9. **Backups:** zusätzlich als Ganzes mit **age** (X25519) für vom Betreiber hinterlegte Empfänger verschlüsselt
   (REQ-SEC-014, [BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md)). Der KEK ist **nicht** Teil des Backups.
10. **Nie im Repository, in Logs, Diffs oder im Projektgedächtnis** (`docs/memory/`): Das gilt auch für
    Laborzugänge. CI prüft auf Secrets (z. B. gitleaks oder vergleichbar).

## Begründung

Envelope-Verschlüsselung trennt Daten (in DB/Backup) vom Schlüssel (systemd-creds, TPM2, Docker-Secret, KMS).
Damit genügt ein DB-Dump nicht zur Offenlegung. systemd-creds ist auf den Zieldistributionen ohne
Zusatzsoftware vorhanden (systemd ≥ 250; Recherchestand 2026-12, nicht verifiziert) und kann TPM2 nutzen.
Ein austauschbarer KEK-Anbieter erlaubt später KMS/Vault ohne Datenmigration.

## Vorteile

- Funktioniert ohne zusätzliche Infrastruktur, skaliert zu KMS/Vault.
- Schutz gegen Offenlegung über DB-Dumps, Backups und Logs.
- Rotation des KEK ist günstig.

## Nachteile und Risiken

- Verlust des KEK macht Secrets unwiederbringlich; Disaster Recovery muss die KEK-Sicherung abdecken
  ([DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md)).
- TPM2-gebundene Credentials sind an die Hardware gebunden; Hardwaretausch erfordert Neu-Provisionierung.
- Klartext-Artefakte für Drittsoftware bleiben auf dem Router lesbar für root und die jeweilige Dienstgruppe.
- Maskierung muss lückenlos sein; ein vergessener Logpfad genügt für ein Leck (Tests und Lint-Regeln nötig).

## Sicherheitsauswirkungen

Reduziert die Folgen von DB-, Backup- und Log-Kompromittierung. Ein kompromittierter laufender Controller kann
Secrets weiterhin entschlüsseln; das begrenzen Least Privilege, Mandantentrennung
([ADR-0023](ADR-0023-resource-ownership-and-tenant-isolation.md)) und Audit. Bedrohungen sind in
[THREAT_MODEL.md](../security/THREAT_MODEL.md) aufgeführt.

## Auswirkungen auf Betrieb und Wartung

- Installer erzeugt KEKs und legt sie über systemd-creds bzw. Docker-Secrets ab; keine Standardwerte (REQ-SEC-023).
- Betriebshandbuch beschreibt KEK-Sicherung (offline), Rotation und Wiederherstellung.
- Wiederherstellung auf Ersatzhardware erfordert erneutes Verschlüsseln mit dem neuen lokalen KEK.

## Revisionsbedingungen

- Anforderungen an zertifizierte Schlüsselverwaltung (HSM-Pflicht) durch Kunden oder Regulierung.
- systemd-creds steht auf einer Zielplattform nicht zur Verfügung.
- Krypto-Primitive gelten als nicht mehr ausreichend.

## Offene Punkte

- Verwahrung der Signierschlüssel für Releases: [OQ-013](../memory/OPEN_QUESTIONS.md#oq-013).

## Referenzen

- systemd-creds(1): https://www.freedesktop.org/software/systemd/man/latest/systemd-creds.html
- systemd Credentials: https://systemd.io/CREDENTIALS/
- NIST SP 800-38D (GCM): https://csrc.nist.gov/pubs/sp/800/38/d/final
- age: https://age-encryption.org/ · Docker Secrets: https://docs.docker.com/engine/swarm/secrets/
- OWASP Secrets Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
