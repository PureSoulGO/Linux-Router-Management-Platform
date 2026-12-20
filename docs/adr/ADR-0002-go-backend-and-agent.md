# ADR-0002: Go für Controller, Agent, Helper und CLI

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | `rp-controller`, `rp-agent`, `rp-helper`, `rpctl`, `rp-installer`, `rp-updater` |
| Verwandte ADRs | [ADR-0001](ADR-0001-modular-monorepo.md), [ADR-0003](ADR-0003-linux-kernel-data-plane.md), [ADR-0006](ADR-0006-netlink-network-management.md), [ADR-0010](ADR-0010-postgresql-and-sqlite.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0024](ADR-0024-licensing-and-third-party-compliance.md) |
| Anforderungen | REQ-ARCH-010, REQ-OS-003, REQ-SEC-001, REQ-SEC-017, REQ-SEC-019, REQ-SEC-020 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Die Backend-Komponenten müssen auf Debian 12/13 und Ubuntu 24.04 (REQ-OS-001) für AMD64 und ARM64
(REQ-OS-003) laufen, mit dem Kernel über Netlink sprechen ([ADR-0006](ADR-0006-netlink-network-management.md)),
gRPC/mTLS sprechen ([ADR-0009](ADR-0009-grpc-mtls.md)) und als Pakete ohne schwergewichtige
Laufzeitabhängigkeiten installierbar sein. Ein Teil davon (`rp-helper`) läuft privilegiert und muss
besonders robust gegen Speicherfehler und Injection sein (REQ-SEC-020). Die Paketweiterleitung findet
im Kernel statt ([ADR-0003](ADR-0003-linux-kernel-data-plane.md)), nicht in unserem Code.

## Problemstellung

Welche Programmiersprache wird für Controller, Agent, Helper, CLI, Installer und Updater verwendet?

Kriterien: Speichersicherheit · Ökosystem für Netlink/nftables/WireGuard/gRPC · Verteilbarkeit
(statische Binaries, Cross-Compile) · Wartbarkeit und Einarbeitung · Lizenzlage der Abhängigkeiten.

## Betrachtete Alternativen

| Alternative | Speichersicherheit | Netzwerk-Ökosystem | Verteilung / Cross-Compile | Wartbarkeit | Bewertung |
|---|---|---|---|---|---|
| **Go (Vorschlag)** | + (GC, Bounds Checks; `unsafe` nur gezielt) | ++ (siehe unten) | ++ (`CGO_ENABLED=0`, `GOARCH=arm64`) | ++ (einfache Sprache, Standard-Tooling) | **empfohlen** |
| Rust | ++ (Ownership, kein GC) | + (`rtnetlink`, `netlink-packet-*`, `nftnl`-Bindings z. T. via FFI) | + (Cross-Compile mit Zielen/Linkern aufwendiger) | o (steilere Lernkurve, längere Build-Zeiten) | starke Alternative, vorerst nicht gewählt |
| C/C++ | −− (manuelle Speicherverwaltung) | ++ (libnl, libmnl, libnftnl nativ) | o (Distributionsabhängige Bibliotheken) | − | verworfen für privilegierte Komponenten |
| Python | + (speichersicher, aber dynamisch typisiert) | + (pyroute2) | −− (Interpreter- und Paketabhängigkeiten je Distribution) | o | verworfen |

## Vorgeschlagene Entscheidung

Vorschlag: Alle Backend-Komponenten werden in **Go** geschrieben (aktuelles stabiles Release; die Toolchain wird
über die `toolchain`-Direktive in `go.mod` gepinnt).

1. **Statische Binaries, cgo vermeiden:** Standard-Build mit `CGO_ENABLED=0`. Eine cgo-Abhängigkeit erfordert eine
   begründete Ausnahme im ADR der betroffenen Komponente (z. B. SQLite-Treiber,
   [OQ-007](../memory/OPEN_QUESTIONS.md#oq-007)).
2. **Cross-Compile:** AMD64 und ARM64 werden aus derselben CI ohne native ARM64-Build-Hosts gebaut;
   Tests auf ARM64 erfolgen zusätzlich im Labor bzw. in Emulation ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).
3. **Bibliotheken (Vorschlag, Lizenzprüfung nach [LICENSING.md](../development/LICENSING.md)):**

| Zweck | Bibliothek | Lizenz (Recherchestand 2026-12, nicht verifiziert) |
|---|---|---|
| rtnetlink (Links, Adressen, Routen, Regeln, Nachbarn, tc) | `github.com/vishvananda/netlink` | Apache-2.0 |
| Netlink-Grundlage, Generic Netlink | `github.com/mdlayher/netlink`, `github.com/mdlayher/genetlink` | MIT |
| WireGuard-Konfiguration | `golang.zx2c4.com/wireguard/wgctrl` | MIT |
| nftables über Netlink | `github.com/google/nftables` | Apache-2.0 |
| gRPC / Protobuf | `google.golang.org/grpc`, `google.golang.org/protobuf` | Apache-2.0 / BSD-3-Clause |

4. `unsafe` und `reflect`-lastiger Code sind im Helper verboten, außer in geprüften Bibliotheken.
5. Qualitätswerkzeuge: `golangci-lint`, `govulncheck`, `gosec`, Go Native Fuzzing ([CODING_STANDARDS.md](../development/CODING_STANDARDS.md)).

## Begründung

- **Ökosystem:** Für alle benötigten Kernel-Schnittstellen existieren gepflegte, reine Go-Bibliotheken mit
  permissiven Lizenzen. Das ermöglicht Netlink ohne Shell-Aufrufe (REQ-SEC-019) und ohne GPL-Linking
  (siehe [ADR-0005](ADR-0005-nftables-firewall-engine.md), [ADR-0024](ADR-0024-licensing-and-third-party-compliance.md)).
- **Verteilung:** Statische Binaries hängen nicht von der glibc- oder Bibliotheksversion der Distribution ab und
  vereinfachen die Unterstützung mehrerer Distributionen ([ADR-0007](ADR-0007-platform-abstraction.md)).
- **Speichersicherheit:** Go eliminiert die häufigsten Speicherfehlerklassen von C/C++; das ist für den
  privilegierten Helper wesentlich. Rust wäre hier gleichwertig bis besser, bringt aber höheren Einarbeitungs-
  und Build-Aufwand bei geringerer Bibliotheksbreite für nftables.
- **GC-Latenz ist irrelevant:** Go läuft ausschließlich in Management und Control Plane. Pakete werden vom Kernel
  weitergeleitet; eine GC-Pause im Agent verzögert höchstens eine Konfigurationsanwendung oder eine Metrik,
  nie ein Paket. Routing-Protokolle mit Timing-Anforderungen (BGP, BFD, OSPF) laufen in FRR
  ([ADR-0004](ADR-0004-frrouting-routing-engine.md)), VRRP in keepalived ([ADR-0015](ADR-0015-keepalived-conntrackd.md)).
- gRPC, Protobuf, TLS 1.3 und Kryptografie (Ed25519, ECDSA, AES-GCM) sind in der Standardbibliothek bzw. in
  offiziellen Go-Modulen vorhanden.

## Vorteile

- Ein Sprach- und Werkzeugstack für sechs Binaries; Code-Teilung über `internal/` ([ADR-0001](ADR-0001-modular-monorepo.md)).
- Einfache Cross-Compilation, reproduzierbare Builds mit `-trimpath` und gepinnter Toolchain begünstigt (REQ-SEC-017).
- Integrierte Werkzeuge für Tests, Race Detector, Fuzzing, Profiling.

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Netlink-Bibliotheken decken neue Kernel-Features verzögert ab. | Fehlende Attribute über `mdlayher/netlink` direkt kodieren; Upstream-Beiträge; Capability Detection meldet „nicht verfügbar“. |
| Bibliotheken sind teils Ein-Personen-Projekte (Bus-Faktor). | Abhängigkeiten über Interfaces kapseln; Wartungsstatus jährlich prüfen ([TECHNOLOGY_EVALUATION.md](../architecture/TECHNOLOGY_EVALUATION.md)). |
| Binaries sind größer als C-Programme. | Für Router-Hardware unkritisch; Größe wird in CI beobachtet. |
| Ein Panic im Helper beendet den Dienst. | Systemd-Restart, Journal-basierte Wiederaufnahme im Agent ([ADR-0012](ADR-0012-commit-confirmed-and-rollback.md)), Fuzzing der Eingabe-Decoder. |

## Sicherheitsauswirkungen

- Reduziert Speicherfehler im privilegierten Pfad (TB3).
- `os/exec` mit festen argv-Vorlagen statt Shell erzwingt die Regel „nie über eine Shell“ technisch (REQ-SEC-019);
  ein Linter-Verbot für `exec.Command("sh", …)` und ähnliche Muster wird vorgeschlagen.
- Supply-Chain: `go.sum`-Prüfsummen, Go-Checksum-Datenbank, `govulncheck` in CI ([SECURITY_CHECKLIST.md](../security/SECURITY_CHECKLIST.md)).

## Auswirkungen auf Betrieb und Wartung

- Keine Laufzeitumgebung auf Zielsystemen nötig; Updates betreffen nur unsere Pakete.
- Regelmäßige Go-Toolchain-Updates (Sicherheitsfixes der Standardbibliothek) erfordern neue Releases.
- Fehlersuche über `pprof`-Endpunkte nur lokal und nur für berechtigte Benutzer.

## Revisionsbedingungen

- Eine Komponente benötigt nachweislich harte Echtzeit- oder Datenpfad-Eigenschaften (z. B. eigener Forwarding-Pfad,
  siehe [ADR-0003](ADR-0003-linux-kernel-data-plane.md)) – dann ist für diese Komponente Rust/C zu prüfen.
- Eine zentrale Netlink- oder nftables-Bibliothek wird nicht mehr gepflegt und es gibt keinen Go-Ersatz.
- Das Team gewinnt überwiegend Rust-Expertise, und der Helper soll neu geschrieben werden.

## Referenzen

- Go: https://go.dev/doc/ · Toolchains: https://go.dev/doc/toolchain · Fuzzing: https://go.dev/doc/security/fuzz/
- govulncheck: https://go.dev/doc/security/vuln/
- vishvananda/netlink: https://github.com/vishvananda/netlink · mdlayher/netlink: https://github.com/mdlayher/netlink
- wgctrl: https://pkg.go.dev/golang.zx2c4.com/wireguard/wgctrl · google/nftables: https://github.com/google/nftables
- Interne Dokumente: [TECHNOLOGY_EVALUATION.md](../architecture/TECHNOLOGY_EVALUATION.md), [CODING_STANDARDS.md](../development/CODING_STANDARDS.md)
