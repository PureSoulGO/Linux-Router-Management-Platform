# Repository-Struktur (Zielbild)

> **Status:** Proposed ([ADR-0001](../adr/ADR-0001-modular-monorepo.md)). In Phase 0 existiert **nur** die
> Dokumentation. Code-Verzeichnisse werden erst in Phase 1 nach Freigabe angelegt. Dieses Dokument legt fest,
> wo neuer Code hingehört, damit parallel arbeitende Agenten keine konkurrierenden Strukturen erzeugen.

## 1. Aktueller Stand (Phase 0)

```
.
├── CLAUDE.md               Einstieg für Claude Code
├── AGENTS.md               Gemeinsame Regeln für alle Coding-Agenten
├── README.md · ROADMAP.md · CHANGELOG.md · SECURITY.md · CONTRIBUTING.md
├── .gitignore · .editorconfig
├── .github/                Issue- und PR-Vorlagen
├── tools/docs/             Dokumentationswerkzeuge (Link-Prüfung)
└── docs/                   Gesamte Projektdokumentation (Index: docs/README.md)
```

## 2. Zielstruktur ab Phase 1

```
.
├── go.mod / go.sum              Ein Go-Modul für alle Go-Komponenten
├── cmd/                         Einstiegspunkte (nur Verdrahtung, keine Fachlogik)
│   ├── rp-controller/
│   ├── rp-agent/
│   ├── rp-helper/
│   ├── rpctl/
│   ├── rp-installer/
│   └── rp-updater/
├── internal/                    Nicht exportierte Go-Pakete
│   ├── config/                  Configuration Engine: Modell, Schema, Validierung, Diff
│   │   ├── model/               Typisiertes Konfigurationsmodell (versioniert)
│   │   ├── validate/            Syntax-, Semantik-, Referenz-, Capability-Validierung
│   │   ├── diff/                Modell-Diff
│   │   └── migrate/             Migration zwischen Schema-Versionen
│   ├── features/                Feature-Module (je Modul: schema, validate, render, plan, observe)
│   │   ├── interfaces/ · addressing/ · vlan/ · bond/ · bridge/ · routing_static/
│   │   ├── vrf/ · pbr/ · bgp/ · ospf/ · bfd/ · rpki/
│   │   ├── firewall/ · nat/ · qos/ · tunnels/ · wireguard/ · vrrp/ · conntrack_sync/
│   │   └── …                    Erweiterungen nach NETWORK_FEATURES.md
│   ├── agent/                   Agent: Apply-Pipeline, Journal, Commit Confirmed, Drift, Outbox
│   ├── helper/                  Helper: Operationskatalog, Validierung, Ausführung
│   │   └── ops/                 Je Operation ein Paket mit Allowlist und Tests
│   ├── controller/              Controller: Domänendienste, Orchestrierung, Jobs
│   ├── api/                     REST-Handler (aus OpenAPI generierte Schnittstellen + Implementierung)
│   ├── auth/                    Authentifizierung, Sessions, Tokens, MFA, OIDC, WebAuthn
│   ├── authz/                   RBAC, Ressourcen-Scopes, Mandantenfilter
│   ├── audit/                   Audit Engine (Hash-Kette)
│   ├── backup/                  Backup Engine
│   ├── monitoring/              Metrik-Erfassung und Export
│   ├── pal/                     Platform Abstraction Layer
│   │   ├── detect/              os-release, Kernel, Module, Dienste, Netzwerkmanager
│   │   ├── capabilities/        Capability-Modell
│   │   └── adapters/            debian/, ubuntu/ (später rhel/, fedora/)
│   ├── store/                   Persistenz (postgres/, sqlite/, Migrationen)
│   ├── pki/                     CA, Enrollment, Rotation, Revocation
│   ├── secrets/                 Secret-Verschlüsselung und -Maskierung
│   └── platform/                Querschnitt: Logging, Fehler, IDs, Zeit, Build-Info
├── proto/                       Protobuf-Definitionen (Agent↔Controller, Agent↔Helper)
├── api/
│   └── openapi/                 OpenAPI-3.1-Spezifikation (Quelle der Wahrheit für REST)
├── web/                         React/TypeScript-Frontend (eigenes package.json)
├── packaging/
│   ├── deb/                     nfpm-Konfiguration, Maintainer-Skripte
│   ├── systemd/                 Unit-Dateien (mit Hardening)
│   └── apparmor/ · selinux/     MAC-Profile
├── deploy/
│   └── compose/                 Docker Compose für den Controller (Portainer-kompatibel)
├── test/
│   ├── integration/             Integrationstests (DB, gRPC)
│   ├── netns/                   Netzwerk-Namespace-Tests
│   ├── topologies/              Virtuelle Router-Topologien (Beschreibungen + Runner)
│   ├── e2e/                     End-to-End (API und UI)
│   ├── fuzz/                    Fuzz-Korpora
│   └── lab/                     Proxmox-Labor-Automatisierung (ohne Zugangsdaten)
├── tools/                       Entwicklerwerkzeuge (Codegen, Linter-Konfiguration)
└── docs/                        Dokumentation
```

## 3. Regeln

1. **Ein Go-Modul.** Mehrere Module nur mit ADR (z. B. für ein später veröffentlichtes SDK).
2. **`internal/` statt `pkg/`.** Exportierte APIs entstehen erst mit einem SDK-Entscheid ([REQ-EXT-009](../REQUIREMENTS.md#spätere-erweiterungen-ext)).
3. **`cmd/` enthält keine Fachlogik.** Dort wird nur verdrahtet.
4. **Abhängigkeitsrichtung:** `cmd → controller|agent|helper → features|config|pal|store → platform`. `helper` importiert **nicht** `controller`, `api`, `auth` oder `store/postgres`. Der Helper soll klein und prüfbar bleiben ([ADR-0013](../adr/ADR-0013-privilege-separation.md)).
5. **Generierter Code** liegt neben seiner Quelle und ist eingecheckt. Ein Prüfschritt in der CI stellt sicher, dass er aktuell ist.
6. **Feature-Module** halten die Schnittstelle aus [NETWORK_FEATURES.md](NETWORK_FEATURES.md) ein.
7. **Keine Zugangsdaten** in `test/lab/`. Diese werden zur Laufzeit aus der Umgebung gelesen.
