# Disaster Recovery

> **Status:** Entwurf (Phase 0). Basiert auf [ADR-0008](../adr/ADR-0008-controller-agent-architecture.md),
> [ADR-0009](../adr/ADR-0009-grpc-mtls.md), [ADR-0012](../adr/ADR-0012-commit-confirmed-and-rollback.md),
> [ADR-0018](../adr/ADR-0018-secrets-management.md), [ADR-0020](../adr/ADR-0020-packages-and-signed-updates.md) und
> [ADR-0022](../adr/ADR-0022-agent-based-configuration-persistence.md) (alle `Proposed`).
> Anforderungen: REQ-BKP-005, REQ-BKP-007, REQ-ARCH-006, REQ-ARCH-007, REQ-SEC-003, REQ-SEC-021.
>
> RPO/RTO-Werte sind **Zielvorschläge** und weder vereinbart noch nachgewiesen. Die Runbooks werden in M-8.3 im
> Labor geübt und erst danach als erprobt gekennzeichnet.

Backup-Arten, Formate und Restore-Verfahren: [BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md).
Bedrohungsbezug: [THREAT_MODEL.md](../security/THREAT_MODEL.md).

## 1. Grundannahme

Router arbeiten ohne Controller autonom mit der letzten `confirmed`-Revision weiter (P1, P2 in
[SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md)). Fast alle Szenarien des Management-Bereichs
betreffen deshalb **Änderungsfähigkeit und Sichtbarkeit**, nicht den Kundenverkehr. Szenarien mit Verkehrsauswirkung
sind ausdrücklich gekennzeichnet.

## 2. Szenarien und Ziele

| ID | Szenario | Verkehr betroffen? | RPO (Vorschlag) | RTO (Vorschlag) |
|---|---|---|---|---|
| DR-01 | Controller-Totalverlust (Host, Volumes) | nein | ≤ 24 h (tägliches Backup), ≤ 15 min mit WAL-Archivierung; Router-Revisionen faktisch 0 (liegen in Agents) | ≤ 4 h |
| DR-02 | Datenbank-Korruption (physisch oder logisch) | nein | wie DR-01 | ≤ 4 h |
| DR-03 | CA-Kompromittierung (Intermediate bzw. Root) | indirekt (Vertrauen in Management-Kanal) | – | Intermediate ≤ 24 h; Root ≤ 72 h |
| DR-04 | Signaturschlüssel-Kompromittierung (Release-/APT-Schlüssel, Bundle-Schlüssel, Backup-Schlüssel) | nein, solange nicht ausgenutzt | – | Sperrung ≤ 4 h, neue Schlüssel ≤ 24 h |
| DR-05 | Router-Hardwaretausch | ja (ohne HA), Peer übernimmt (mit HA) | 0 (letzte `confirmed`-Revision) | ≤ 2 h nach Eintreffen der Hardware |
| DR-06 | Kompletter Standortausfall | ja (am Standort) | 0 für Router-Konfiguration | abhängig von Standortredundanz; Management ≤ 4 h, falls Controller betroffen |
| DR-07 | Fehlerhafte Massenkonfiguration | ja, potenziell | 0 | Rücknahme ≤ 15 min ab Erkennung |
| DR-08 | Kompromittierter Controller | potenziell ja | – | Eindämmung ≤ 1 h, Neuaufbau ≤ 24 h |

## 3. Runbooks

Jedes Runbook beginnt mit: Incident eröffnen (Abschnitt 5), Zeitpunkt und Beobachtungen protokollieren, **keine**
überstürzten Änderungen an Routern.

### DR-01 Controller-Totalverlust

1. Bestätigen, dass Router weiter routen (Stichprobe per Out-of-Band, `rpctl status` lokal auf einzelnen Routern).
2. Bis zur Wiederherstellung: Änderungen nur lokal per `rpctl` im Notfall (Abschnitt 4); jede lokale Änderung dokumentieren.
3. Ersatz-Host bereitstellen (gleiche Produktversion), unter derselben Adresse bzw. demselben DNS-Namen des Agent-Endpunkts.
4. Controller-Restore nach [BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md), Abschnitt 7.3 (KEK aus getrennter Sicherung, age-Identität nur temporär).
5. Agents verbinden sich neu. Der Controller übernimmt neuere Revisionen und lokale Änderungen von den Agents (Abgleich, kein Überschreiben).
6. Kontrolle: alle Router `online`, keine `conflict`-Deployments, Audit-Lücke dokumentiert.
7. Ursachenanalyse; Backup-Frequenz bzw. Controller-HA ([OQ-016](../memory/OPEN_QUESTIONS.md#oq-016)) neu bewerten.

### DR-02 Datenbank-Korruption

1. Controller in Wartungsmodus (nur Lesen) bzw. stoppen, um weitere Schäden zu vermeiden.
2. Art bestimmen: physisch (PostgreSQL-Fehler, Prüfsummen) oder logisch (fehlerhafte Daten durch Bug/Bedienfehler).
3. Restore des letzten konsistenten Backups bzw. Point-in-Time vor dem Ereignis in eine **neue** Instanz; alte Instanz für Analyse erhalten.
4. Audit-Kette prüfen (Hash-Kette, signierte Checkpoints).
5. Abgleich mit den Agents wie DR-01, Schritt 5.
6. Freigabe des Normalbetriebs nach Prüfung durch eine zweite Person.

### DR-03 CA-Kompromittierung

**Intermediate kompromittiert, Root intakt (offline):**

1. Ausstellung über das alte Intermediate sofort stoppen.
2. Neues Intermediate mit der Offline-Root signieren und im Controller aktivieren.
3. Der Controller akzeptiert Agent-Zertifikate des alten Intermediate nur noch für **eine Not-Erneuerung**, und nur, wenn Seriennummer und Public-Key-Fingerprint mit den im Controller registrierten Werten übereinstimmen (vom Angreifer neu ausgestellte Zertifikate sind dort nicht registriert). Danach wird das alte Intermediate gesperrt.
4. Router, die nicht innerhalb der Frist erneuern, werden per Bootstrap-Token neu registriert (lokal, `rpctl agent enroll`).
5. Serverzertifikate des Controllers neu ausstellen.

**Root kompromittiert oder Root war online:**

1. Neue Root und neues Intermediate erzeugen (Root offline).
2. Da Agents die alte CA pinnen, muss der neue CA-Fingerprint auf jedem Router **lokal** oder über einen vor der Kompromittierung etablierten, vom Agent geprüften Rotationsmechanismus gesetzt werden. Bis zur Klärung gilt: lokale Neu-Registrierung pro Router (Konsole/SSH, `rpctl enroll --controller-ca-fingerprint …`).
3. Prüfen, ob in der Zwischenzeit Deployments über den kompromittierten Kanal erfolgt sind (Audit, Revisionsvergleich Agent ↔ Controller). Bundle-Signaturen beachten (DR-04).

Details zu PKI und Rotation: [AGENT_SECURITY.md](../security/AGENT_SECURITY.md).

### DR-04 Signaturschlüssel-Kompromittierung

| Schlüssel | Maßnahmen |
|---|---|
| APT-Repository-Schlüssel | Repository einfrieren; vorab verteilten Nachfolgeschlüssel aktivieren ([UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)); alle Pakete neu signieren; Keyring-Paket mit Entfernung des alten Schlüssels veröffentlichen; Sicherheitsmitteilung ([SECURITY.md](../../SECURITY.md)); auf Routern automatische Updates bis zur Rotation deaktivieren |
| cosign-/Release-Schlüssel | Signaturen widerrufen bzw. in Release Notes als ungültig kennzeichnen; neue Signaturen; Images per Digest neu pinnen |
| Bundle-Signaturschlüssel (Ed25519, Controller) | Wie DR-08 behandeln, da der Schlüssel im Controller liegt; Agents erhalten den neuen Schlüssel über einen von der CA bestätigten Rotationsvorgang; Agents lehnen danach Bundles mit altem Schlüssel ab |
| Backup-Signaturschlüssel | Neuer Schlüssel; ältere Backups vor Restore zusätzlich über externe Hash-Liste bzw. Object-Lock-Zeitstempel plausibilisieren |

Ablage und Verwahrung der Release-Schlüssel: [OQ-013](../memory/OPEN_QUESTIONS.md#oq-013), [RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md).

### DR-05 Router-Hardwaretausch

1. Mit HA: geplanten Failover bestätigen bzw. sicherstellen, dass der Peer Master ist; defekten Router in der HA-Gruppe als `maintenance` markieren.
2. Ersatz-Hardware installieren (Rolle Agent), „Replace“-Enrollment mit an die bestehende Router-ID gebundenem Token; altes Zertifikat sperren.
3. Interface-Mapping bestätigen ([BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md), Abschnitt 7.2).
4. Anwenden mit Commit Confirmed; Verifikation (Interfaces, BGP, VRRP als Backup, conntrackd-Sync).
5. Rückkehr in die HA-Rolle; ggf. Rückfall nach Preemption-Regel.

### DR-06 Kompletter Standortausfall

1. Lage klären (Strom, Glasfaser, Klima). Verkehr wird – falls vorhanden – über andere Standorte geroutet (Routing-Konvergenz, keine Aktion der Plattform nötig).
2. Alarme des Standorts sind gruppiert; keine Massenänderungen an anderen Standorten als Reaktion ohne Change-Freigabe.
3. Nach Wiederkehr: Router booten mit letzter `confirmed`-Revision (lokal, ohne Controller). Kontrolle der Boot-Persistenz (FRR, nftables, keepalived).
4. Abgleich mit dem Controller; Drift prüfen.
5. War der Controller am Standort: DR-01. Empfehlung: Controller und Off-Site-Backups in anderem Fehlerbereich ([CONTROLLER_DEPLOYMENT.md](../deployment/CONTROLLER_DEPLOYMENT.md)).

### DR-07 Fehlerhafte Massenkonfiguration

Vorbeugung: Rollout in Wellen mit Stoppkriterien, Commit Confirmed, Vier-Augen für kritische Klassen ([OQ-023](../memory/OPEN_QUESTIONS.md#oq-023)), [MULTI_ROUTER.md](../architecture/MULTI_ROUTER.md).

1. Laufendes Deployment **stoppen** (`cancel`): ausstehende Router erhalten nichts mehr.
2. Router in `pending-confirm` nicht bestätigen → automatischer lokaler Rollback nach Ablauf (Standard 5 min). Hat die Änderung den Management-Zugang unterbrochen, erfolgt dieser Rollback ohne Controller.
3. Bereits `confirmed` Router: Rollback-Deployment auf die vorherige Revision (gleiche Pipeline), in Wellen.
4. Router, die weder Controller noch Rollback erreichen: lokal per Konsole `rpctl rollback` (Notfallzugang).
5. Nachbereitung: Warum haben Validierung, Dry Run und Kanarienwelle den Fehler nicht gestoppt? Testfall ergänzen.

### DR-08 Kompromittierter Controller

1. **Eindämmen:** Agent-Endpunkt (9443) sperren oder Controller vom Netz trennen. Router laufen autonom weiter.
2. Optional lokal auf kritischen Routern: Controller-Verbindung per `rpctl` sperren (Vorschlag einer lokalen „Management-Freeze“-Funktion, die nur lokal aufgehoben werden kann).
3. Beweissicherung (Speicherabbild, Logs, Audit-Export) vor Neuaufbau.
4. Prüfen, welche Revisionen seit dem vermuteten Kompromittierungszeitpunkt deployt wurden (Agent-seitiger Audit-Speicher ist unabhängig vom Controller); verdächtige Revisionen lokal per Rollback zurücknehmen.
5. Neuaufbau aus einem Backup **vor** dem Kompromittierungszeitpunkt, neue Intermediate-CA (DR-03), neuer Bundle-Signaturschlüssel (DR-04), neuer KEK und Rotation aller Secrets (BGP-Passwörter, WireGuard-Schlüssel, API-Tokens, Webhook-Secrets, S3-Zugänge), Zurücksetzen aller Sitzungen und Passwörter.
6. Agents neu verbinden; Revisionen abgleichen; Freigabe durch Projektinhaber bzw. Sicherheitsverantwortliche.

## 4. Notfallzugang (REQ-SEC-021, [OQ-020](../memory/OPEN_QUESTIONS.md#oq-020))

| Aspekt | Vorschlag |
|---|---|
| Weg | Konsole, Out-of-Band (IPMI, serielle Konsole, Hypervisor-Konsole) oder SSH auf den Router |
| Werkzeug | `rpctl` über `/run/router-platform/agent.sock`, nur für root bzw. Gruppe `rp-admin` |
| Unabhängigkeit | funktioniert ohne Controller, Datenbank und Netzwerkverbindung zum Controller |
| Funktionen | Status, Revisionen anzeigen, `rollback`, `confirm`, Candidate bearbeiten und committen, Controller-Verbindung trennen, Enrollment neu durchführen |
| Nachvollziehbarkeit | Jede Aktion wird lokal auditiert und nach Wiederverbindung an den Controller übertragen |
| Voraussetzung | Out-of-Band-Zugang ist vom Betreiber für jeden Router dokumentiert und regelmäßig getestet; SSH-Schlüssel der Notfall-Administratoren sind außerhalb der Plattform verwaltet |
| Controller-Notfallkonto | ein lokales `super_admin`-Konto mit TOTP, Zugangsdaten versiegelt hinterlegt, jede Nutzung erzeugt einen Alarm |

Details: [AUTHENTICATION.md](../security/AUTHENTICATION.md), [CLI.md](../architecture/CLI.md).

## 5. Kommunikationsplan

| Rolle | Aufgabe |
|---|---|
| Incident Lead | Koordination, Entscheidungen, Freigaben |
| Technik | Durchführung der Runbooks (mindestens zwei Personen bei kritischen Schritten) |
| Kommunikation | interne Statusmeldungen, Kundenkommunikation, Statusseite |
| Sicherheitsverantwortliche | bei DR-03, DR-04, DR-08: Beweissicherung, Meldepflichten |

Regeln:

- Kommunikationskanal **unabhängig** von der betroffenen Infrastruktur (z. B. Telefonkette, separater Chat). Discord-Alarmierung der Plattform kann bei Controller-Ausfall selbst ausfallen.
- Statusmeldungen in festen Intervallen (Vorschlag: 30 min bei Kundenauswirkung), mit Zeitpunkt, Auswirkung, nächsten Schritten.
- Keine Secrets, internen Adressen oder Schlüsselmaterial in Tickets oder Chats.
- Meldepflichten (z. B. DSGVO, vertragliche Pflichten gegenüber Kunden) prüft der Betreiber; das Projekt liefert dafür Audit-Exporte.
- Abschluss mit Post-Incident-Review (ohne Schuldzuweisung), Maßnahmen als Aufgaben bzw. Risiken ([RISKS.md](../memory/RISKS.md)).

## 6. DR-Übungen (REQ-BKP-007)

| Übung | Häufigkeit (Vorschlag) | Umgebung | Inhalt |
|---|---|---|---|
| Tabletop | quartalsweise | Besprechung | ein Szenario aus Abschnitt 2 durchspielen, Runbook prüfen |
| Technischer Restore | quartalsweise | Labor | DR-01 bzw. DR-02 vollständig |
| Router-Tausch | halbjährlich | Labor | DR-05 mit HA-Gruppe |
| Massenkonfiguration | halbjährlich | Labor | DR-07 mit absichtlich fehlerhafter Änderung, Messung der Rollback-Zeit |
| Schlüssel-/CA-Rotation | jährlich | Labor | DR-03 (Intermediate), DR-04 (Bundle-Schlüssel) |
| Kompromittierter Controller | jährlich | Labor | DR-08 bis Neuaufbau |

Jede Übung erzeugt ein Protokoll mit Datum, Beteiligten, gemessenen RPO/RTO, Abweichungen vom Runbook und Maßnahmen.
Erst danach gilt ein Runbook als „geübt“. Übungen finden ausschließlich in isolierten Labornetzen statt
([LAB_ENVIRONMENT.md](../development/LAB_ENVIRONMENT.md)); produktive Systeme werden ohne ausdrückliche Freigabe
nicht einbezogen (REQ-DOC-008). Nachweise sind Teil der Produktionsfreigabe
([PRODUCTION_READINESS.md](PRODUCTION_READINESS.md)).
