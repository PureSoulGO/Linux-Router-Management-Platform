# Controller-Deployment

> **Status:** Entwurf (Phase 0). Basiert auf [ADR-0010](../adr/ADR-0010-postgresql-and-sqlite.md),
> [ADR-0016](../adr/ADR-0016-native-router-services.md), [ADR-0019](../adr/ADR-0019-monitoring-and-metrics-storage.md)
> und [ADR-0020](../adr/ADR-0020-packages-and-signed-updates.md) (alle `Proposed`).
> Anforderungen: REQ-ARCH-005, REQ-ARCH-008, REQ-SEC-002, REQ-SEC-013, REQ-SEC-018, REQ-MON-006, REQ-BKP-002, REQ-UPD-008.
>
> Nichts in diesem Dokument ist getestet. Image-Namen, Versionen und Ressourcenwerte sind Platzhalter bzw. Annahmen.

Der Management Controller ist eine reine Management-Plane-Komponente. Er ist nie am Pakettransport beteiligt;
sein Ausfall oder Update unterbricht kein Routing ([SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md)).
Router-Komponenten laufen **immer** nativ. Nur der Controller darf optional per Docker Compose betrieben werden.

## 1. Komponenten

| Komponente | Aufgabe | Netzwerk-Exposition |
|---|---|---|
| `rp-controller` | Web-UI, REST-API (8443), Agent-Endpunkt gRPC/mTLS (9443), Metrik-Ingest-Proxy, Jobs, Audit, Backups | 8443/tcp, 9443/tcp |
| PostgreSQL | Controller-Datenbank (unterstützte Major-Versionen ≥ 16, Recherchestand 2026-12, nicht verifiziert) | nur intern |
| VictoriaMetrics (single-node) | Langzeitspeicher für Metriken | nur intern |
| vmagent | Nimmt Remote-Write vom Controller-Ingest entgegen, puffert, leitet an VictoriaMetrics weiter (optional Stream-Aggregation, siehe [MONITORING.md](../operations/MONITORING.md)) | nur intern |
| optional vmalert/Alertmanager | Metrikbasierte Alarmregeln ([OQ-011](../memory/OPEN_QUESTIONS.md#oq-011)) | nur intern |

Metrikpfad: Agent → Remote-Write über mTLS (Agent-Zertifikat) an den Controller → Controller prüft Identität,
setzt das Label `router_id` aus dem Zertifikat (Werte aus dem Agent werden überschrieben) → vmagent →
VictoriaMetrics. Der genaue Endpunkt (eigener Pfad auf 9443 oder eigener Port) ist Teil von
[OQ-010](../memory/OPEN_QUESTIONS.md#oq-010).

## 2. Variante A: Nativ (DEB, systemd)

| Aspekt | Festlegung (Vorschlag) |
|---|---|
| Paket | `router-platform-controller` aus dem signierten APT-Repository ([INSTALLER_DESIGN.md](INSTALLER_DESIGN.md)) |
| Dienst | `rp-controller.service`, Benutzer `rp-controller`, kein root (REQ-SEC-018) |
| Hardening | `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `PrivateDevices=yes`, `CapabilityBoundingSet=` (leer), `RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6`, `SystemCallFilter=@system-service`, `ReadWritePaths=/var/lib/router-platform`, `MemoryDenyWriteExecute=yes` |
| Ports < 1024 | nicht nötig (8443/9443). Falls 443 gewünscht: Reverse Proxy oder `AmbientCapabilities=CAP_NET_BIND_SERVICE` als bewusste Abweichung. |
| PostgreSQL | lokal aus der Distribution oder extern (DSN aus Datei, Passwort per systemd-creds) |
| VictoriaMetrics/vmagent | eigene systemd-Units oder separater Host; Binaries aus offiziellen Releases (Signatur-/Checksummenprüfung) |
| Secrets | KEK und DB-Passwort über `LoadCredentialEncrypted=` (systemd-creds, TPM2 falls vorhanden) |
| Logs | JSON nach journald |

## 3. Variante B: Docker Compose (Portainer-kompatibel)

### 3.1 Anforderungen an die Stack-Datei

| Anforderung | Umsetzung |
|---|---|
| Portainer-kompatibel | Eine einzelne Compose-Datei ohne `build:`-Kontext, nur vorgefertigte, signierte Images; Werte über Umgebungsvariablen des Stacks |
| Images | per Digest gepinnt (`image@sha256:…`); Signatur vor dem Deployment mit cosign prüfen ([RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md)) |
| Persistenz | ausschließlich **benannte Volumes** (keine Bind-Mounts in beliebige Host-Pfade) |
| Secrets | Docker-Secrets (`/run/secrets/<name>`), nie als Klartext-Umgebungsvariable; Images lesen `*_FILE`-Variablen |
| Healthchecks | für jeden Dienst; `depends_on` mit `condition: service_healthy` |
| Keine privilegierten Container | kein `privileged`, kein `network_mode: host`, kein Docker-Socket, `cap_drop: [ALL]` |
| non-root | `user:` mit fester UID/GID |
| read-only rootfs | `read_only: true`, beschreibbar nur Volumes und `tmpfs` |
| Ressourcenlimits | CPU- und Speicherlimits je Dienst |
| Netzwerke | `rp_frontend` (veröffentlichte Ports nur für rp-controller) und `rp_backend` (`internal: true`) |

**Hinweis zu Portainer und Secrets (zu verifizieren):** Im Nicht-Swarm-Betrieb werden Compose-Secrets mit `file:`
aus einer Host-Datei bereitgestellt. Ob und wie Portainer-Stacks diese Quelle unterstützen, ist in Phase 1 im
Labor zu prüfen. Alternative im Swarm-Modus: `external: true`-Secrets.

### 3.2 Entwurf `docker-compose.yml`

> **UNGETESTETER ENTWURF.** Dieser Codeblock dient nur der Architekturbeschreibung. Er wurde nicht ausgeführt.
> Image-Namen, Tags, UIDs, Healthcheck-Befehle und Parameter sind Platzhalter bzw. Annahmen und müssen in
> M-1.5/M-6.2 verifiziert werden. Die endgültige Datei liegt später unter `deploy/compose/`
> ([REPOSITORY_LAYOUT.md](../architecture/REPOSITORY_LAYOUT.md)).

```yaml
# ENTWURF – NICHT GETESTET – NICHT PRODUKTIV VERWENDEN
name: router-platform-controller

x-hardening: &hardening
  read_only: true
  cap_drop: [ALL]
  security_opt:
    - no-new-privileges:true
  restart: unless-stopped
  logging:
    driver: json-file
    options: { max-size: "20m", max-file: "5" }

services:
  rp-controller:
    <<: *hardening
    image: ${RP_CONTROLLER_IMAGE:?set image}   # z. B. registry.example.com/router-platform/controller:<VERSION>@sha256:<DIGEST>
    user: "10001:10001"                         # Platzhalter-UID
    environment:
      RP_DB_HOST: postgres
      RP_DB_NAME: router_platform
      RP_DB_USER: rp_controller
      RP_DB_PASSWORD_FILE: /run/secrets/rp_db_password
      RP_KEK_FILE: /run/secrets/rp_kek
      RP_METRICS_FORWARD_URL: http://vmagent:8429/api/v1/write
      RP_HTTPS_LISTEN: 0.0.0.0:8443
      RP_AGENT_LISTEN: 0.0.0.0:9443
    secrets: [rp_db_password, rp_kek]
    volumes:
      - rp_controller_data:/var/lib/router-platform   # PKI (KEK-verschlüsselt), Uploads, lokale Backup-Staging-Dateien
    tmpfs:
      - /tmp:size=64m,mode=1777
    ports:
      - "${RP_BIND_ADDR:-0.0.0.0}:8443:8443"    # Web-UI, REST, WebSocket
      - "${RP_BIND_ADDR:-0.0.0.0}:9443:9443"    # Agents (gRPC/mTLS, Metrik-Ingest)
    networks: [rp_frontend, rp_backend]
    depends_on:
      postgres: { condition: service_healthy }
      vmagent: { condition: service_healthy }
    healthcheck:
      test: ["CMD", "/usr/bin/rp-controller", "healthcheck"]   # eigenes Subkommando, kein curl im Image
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 60s
    deploy:
      resources:
        limits: { cpus: "2.0", memory: 2g }

  postgres:
    <<: *hardening
    image: ${RP_POSTGRES_IMAGE:?set image}      # z. B. postgres:<MAJOR>-<VARIANT>@sha256:<DIGEST>
    user: "${RP_POSTGRES_UID:?set uid}:${RP_POSTGRES_GID:?set gid}"   # UID des Images, zu verifizieren
    environment:
      POSTGRES_DB: router_platform
      POSTGRES_USER: rp_controller
      POSTGRES_PASSWORD_FILE: /run/secrets/rp_db_password
      PGDATA: /var/lib/postgresql/data/pgdata
    secrets: [rp_db_password]
    volumes:
      - rp_postgres_data:/var/lib/postgresql/data
    tmpfs:
      - /var/run/postgresql:size=16m
      - /tmp:size=64m
    networks: [rp_backend]
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "rp_controller", "-d", "router_platform"]
      interval: 10s
      timeout: 5s
      retries: 5
    shm_size: 256m
    deploy:
      resources:
        limits: { cpus: "2.0", memory: 4g }

  victoriametrics:
    <<: *hardening
    image: ${RP_VM_IMAGE:?set image}            # z. B. victoriametrics/victoria-metrics:<VERSION>@sha256:<DIGEST>
    user: "65534:65534"                         # zu verifizieren (Volume-Rechte)
    command:
      - -storageDataPath=/storage
      - -retentionPeriod=${RP_VM_RETENTION:-30d}   # siehe OQ-024
      - -httpListenAddr=:8428
    volumes:
      - rp_vm_data:/storage
    networks: [rp_backend]
    healthcheck:
      test: ["CMD", "wget", "-q", "-O-", "http://127.0.0.1:8428/health"]   # Vorhandensein von wget im Image prüfen
      interval: 30s
      timeout: 5s
      retries: 3
    deploy:
      resources:
        limits: { cpus: "2.0", memory: 4g }

  vmagent:
    <<: *hardening
    image: ${RP_VMAGENT_IMAGE:?set image}       # z. B. victoriametrics/vmagent:<VERSION>@sha256:<DIGEST>
    user: "65534:65534"
    command:
      - -remoteWrite.url=http://victoriametrics:8428/api/v1/write
      - -remoteWrite.tmpDataPath=/buffer
      - -httpListenAddr=:8429
    volumes:
      - rp_vmagent_buffer:/buffer
    networks: [rp_backend]
    depends_on:
      victoriametrics: { condition: service_healthy }
    healthcheck:
      test: ["CMD", "wget", "-q", "-O-", "http://127.0.0.1:8429/health"]
      interval: 30s
      timeout: 5s
      retries: 3
    deploy:
      resources:
        limits: { cpus: "1.0", memory: 1g }

networks:
  rp_frontend: {}
  rp_backend:
    internal: true

volumes:
  rp_controller_data: {}
  rp_postgres_data: {}
  rp_vm_data: {}
  rp_vmagent_buffer: {}

secrets:
  rp_db_password:
    file: ${RP_SECRETS_DIR:?set dir}/rp_db_password   # vom Betreiber erzeugt, 0400; nie im Repository
  rp_kek:
    file: ${RP_SECRETS_DIR:?set dir}/rp_kek           # 32 Byte Zufall; separat sichern (BACKUP_RECOVERY.md)
```

Erzeugung der Secrets (Beispiel, vom Betreiber auszuführen, nicht vom Installer automatisch):
`umask 077; head -c 32 /dev/urandom > rp_kek; head -c 32 /dev/urandom | base64 > rp_db_password`.
Es gibt **keine** Default-Werte für Passwörter. Fehlt ein Secret, startet der Stack nicht (`:?`-Syntax).

### 3.3 Erststart

1. Stack deployen; rp-controller führt Datenbankmigrationen aus und startet im Zustand „Ersteinrichtung ausstehend“ (keine Konten, kein Login möglich).
2. Der Setup-Code erscheint **nicht** im Container-Log (Logs werden oft zentral gesammelt). Das Log enthält nur den Hinweis, dass die Ersteinrichtung aussteht. Der Betreiber erzeugt den Code über eine Konsole: `docker exec -it <container> rp-controller setup-code generate` (Vorschlag). Ausgabe nur im TTY, gespeichert wird nur der Hash. Wer `docker exec` ausführen darf, ist ohnehin Host-Administrator ([THREAT_MODEL.md](../security/THREAT_MODEL.md)).
3. Ersteinrichtungsassistent wie in [INSTALLER_DESIGN.md](INSTALLER_DESIGN.md) beschrieben.

## 4. TLS

| Endpunkt | Option | Hinweise |
|---|---|---|
| 8443 (Web/REST) | ACME (z. B. Let's Encrypt, HTTP-01 erfordert erreichbaren Port 80 oder DNS-01) | automatische Erneuerung im Controller; Fallback auf eigene CA |
| 8443 | eigene CA / bereitgestelltes Zertifikat | für interne Netze; CA-Zertifikat in Browsern verteilen |
| 9443 (Agents) | **immer eigene Controller-CA** (mTLS) | ACME ist hier nicht vorgesehen, weil Agents die Controller-CA pinnen |

TLS 1.3 als Minimum für 9443; für 8443 TLS 1.3 bevorzugt, TLS 1.2 nur mit modernen AEAD-Suiten, falls Clients es
erfordern (Entscheidung in Phase 1). PKI-Details: [AGENT_SECURITY.md](../security/AGENT_SECURITY.md).

## 5. Reverse Proxy (optional)

- Nur für 8443 (Web/REST/WebSocket). Der Proxy muss WebSocket-Upgrades auf `/api/v1/ws` durchreichen.
- **Nicht** für 9443: mTLS muss Ende-zu-Ende zwischen Agent und Controller bestehen. TLS-Passthrough (L4) ist möglich, TLS-Terminierung nicht.
- Der Controller vertraut `X-Forwarded-For` nur von konfigurierten Proxy-Adressen (sonst wären Management-IP-Allowlists und Rate Limits umgehbar, REQ-SEC-010, REQ-SEC-011).
- Das Cookie `__Host-rp_session` verlangt HTTPS und `Path=/`; der Controller muss unter der Wurzel einer eigenen (Sub-)Domain erreichbar sein, nicht unter einem Unterpfad.

## 6. Ports

| Port | Protokoll | Richtung | Zweck |
|---|---|---|---|
| 8443/tcp | HTTPS | eingehend von Administratoren/Integrationen | Web-UI, REST-API, WebSocket |
| 9443/tcp | gRPC/mTLS (+ Metrik-Ingest) | eingehend von Routern | Agent-Verbindungen |
| 5432/tcp | PostgreSQL | nur intern | nie veröffentlichen |
| 8428, 8429/tcp | VictoriaMetrics, vmagent | nur intern | nie veröffentlichen |
| ausgehend | HTTPS | Controller → Internet/intern | ACME, Webhooks, S3-Backups, SMTP, Discord |

Alle Ports sind provisorisch ([OQ-010](../memory/OPEN_QUESTIONS.md#oq-010)). Der Zugriff auf 8443 sollte per
Management-IP-Allowlist eingeschränkt werden.

## 7. Backups der Volumes

| Volume | Methode | Hinweis |
|---|---|---|
| `rp_postgres_data` | logisches Backup mit `pg_dump` (Custom-Format) über den Controller-Backup-Job; optional WAL-Archivierung für Point-in-Time | **kein** Kopieren des Volumes im laufenden Betrieb |
| `rp_controller_data` | Datei-Backup durch den Controller (PKI-Material KEK-verschlüsselt) | KEK wird **getrennt** gesichert |
| `rp_vm_data` | VictoriaMetrics-Snapshot (`/snapshot/create`, Recherchestand 2026-12, nicht verifiziert) oder Verzicht (Metriken als rekonstruierbar betrachten) | Entscheidung mit [OQ-024](../memory/OPEN_QUESTIONS.md#oq-024) |
| `rp_vmagent_buffer` | kein Backup | flüchtiger Puffer |

Verschlüsselung, Ziele, Aufbewahrung und Restore: [BACKUP_RECOVERY.md](BACKUP_RECOVERY.md).

## 8. Updates

- Nativ: über APT und `rp-updater`; Compose: neues Image-Digest in den Stack-Variablen, cosign-Prüfung, `docker compose pull && up -d`.
- Vor jedem Update mit Schemaänderung: Datenbank-Backup (automatisch durch den Controller vor der Migration).
- Ein Controller-Update unterbricht Agents nur kurzzeitig; sie verbinden sich mit Backoff neu. Routing ist nicht betroffen (REQ-UPD-008).
- PostgreSQL-Major-Upgrades sind ein eigener, manueller Vorgang (`pg_upgrade` oder Dump/Restore) mit Backup und Wartungsfenster.
- Details: [UPDATE_STRATEGY.md](UPDATE_STRATEGY.md).

## 9. Ressourcenbedarf (Annahme, nicht gemessen)

| Größe | Router | vCPU | RAM | Speicher (SSD) |
|---|---|---|---|---|
| Labor / klein | ≤ 20 | 2 | 4 GiB | 40 GiB |
| mittel | ≤ 100 | 4 | 8 GiB | 100 GiB |
| Planungsgröße ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)) | ≤ 500 | 8 | 16–32 GiB | 250 GiB+ |

Der Speicherbedarf wird von Metrik-Serien und Aufbewahrung dominiert ([MONITORING.md](../operations/MONITORING.md)).
Werte werden durch Lasttests in M-8.2 ersetzt.

## 10. Betriebshinweise

- Controller nicht im selben Fehlerbereich (Standort, Stromkreis, Hypervisor) wie alle verwalteten Router betreiben.
- Controller-HA ist offen ([OQ-016](../memory/OPEN_QUESTIONS.md#oq-016)); bis dahin wird Ausfallsicherheit über Backups und dokumentierte Wiederherstellung erreicht ([DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md)).
- Sicherheitsprüfliste: [SECURITY_CHECKLIST.md](../security/SECURITY_CHECKLIST.md).
