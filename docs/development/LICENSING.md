# Lizenzierung und Drittanbieter-Compliance

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md) (Proposed).
> **Keine Rechtsberatung.** Die Lizenzangaben zu Drittkomponenten sind Recherchestand 2026-12, **nicht verifiziert**; sie
> werden vor der ersten Distribution anhand der tatsächlich verwendeten Versionen und durch den Lizenzscan bestätigt.
> Die Lizenzentscheidung trifft der Projektinhaber ([OQ-002](../memory/OPEN_QUESTIONS.md#oq-002), [REQ-GEN-005](../REQUIREMENTS.md)).

## 1. Aktueller Lizenzstatus

- Es ist **keine Projektlizenz** festgelegt. Es gibt bewusst keine `LICENSE`-Datei.
- Bis zur Entscheidung gilt: **Alle Rechte vorbehalten.** Der Code darf ohne Zustimmung des Projektinhabers weder weitergegeben noch veröffentlicht werden.
- Das Repository ist privat. Coding-Agenten legen keine Lizenzdatei an und fügen keine Lizenz-Header einer konkreten Lizenz ein.
- Beiträge Dritter werden bis zur Entscheidung über ein Beitragsmodell (DCO oder CLA, abhängig von der gewählten Lizenz) nicht angenommen.
- Spätester Entscheidungszeitpunkt: G-1, vor dem ersten Paket-Release ([OQ-002](../memory/OPEN_QUESTIONS.md#oq-002)).

## 2. Lizenzoptionen (Kurzfassung)

Ausführliche Bewertung in [ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md).

| Option | Beispiele | Auswirkung auf das Geschäftsmodell | Hinweise |
|---|---|---|---|
| Proprietär / kommerziell | eigene EULA | Volle Kontrolle, Lizenzverkauf möglich; geringe Community-Beteiligung, Vertrauen in Sicherheit muss anders belegt werden | Drittlizenzen (§5) bleiben einzuhalten |
| Source-available | Business Source License 1.1, Functional Source License | Quellcode einsehbar, kommerzielle Konkurrenz eingeschränkt; nicht OSI-konform, kann Akzeptanz bei ISPs/Distributionen mindern | Zeitlich verzögerte Umwandlung in Open Source möglich |
| Permissive Open Source | Apache-2.0, MIT | Maximale Verbreitung und Integration (z. B. TransFibre, Dritte); Dritte dürfen proprietäre Ableitungen vertreiben | Apache-2.0 bietet Patentklausel |
| Starkes Copyleft | GPL-3.0, AGPL-3.0 | Schützt vor proprietären Forks; AGPL erfasst auch Betrieb als Netzwerkdienst (Controller); Dual-Licensing als Erlösmodell möglich | Dual-Licensing erfordert CLA |
| Open Core | Kern Open Source, Zusatzmodule kommerziell | Community-Basis plus Erlös aus Enterprise-Funktionen | Klare Modulgrenzen im Monorepo nötig ([ADR-0001](../adr/ADR-0001-modular-monorepo.md)) |

Unabhängig von der Wahl: Die Nutzung von GPL-Komponenten als separate Prozesse (§4) ist mit allen Optionen vereinbar.

## 3. Drittkomponenten

Lizenz = Recherchestand 2026-12, nicht verifiziert. Nutzungsart: **Prozess** = separater Prozess bzw. Systemdienst, über
Konfigurationsdateien, CLI oder Sockets angesprochen, nicht gelinkt; **Go** = in Go-Binaries statisch gelinkt; **Frontend** =
im ausgelieferten Web-Bundle enthalten; **Font** = mit dem Web-UI ausgelieferte Schrift; **Werkzeug** = nur zur Entwicklung bzw.
im Build, nicht ausgeliefert.

### 3.1 Systemkomponenten auf Router und Controller

| Komponente | Lizenz | Nutzungsart | Bezug |
|---|---|---|---|
| Linux-Kernel (inkl. WireGuard, nftables-Kernelteil, VRF, tc) | GPL-2.0 (mit Syscall-Ausnahme) | Prozess (Systemschnittstellen: Netlink, Syscalls) | Distribution |
| FRRouting (inkl. `vtysh`, `frr-reload.py`) | überwiegend GPL-2.0-or-later | Prozess | Distribution oder FRR-Repository ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)) |
| nftables (`nft`) / libnftables | GPL-2.0 | Prozess (`nft -j -f -`) oder gar nicht; **kein cgo-Linken** ([OQ-008](../memory/OPEN_QUESTIONS.md#oq-008)) | Distribution |
| keepalived | GPL-2.0-or-later | Prozess | Distribution |
| conntrack-tools (`conntrackd`) | GPL-2.0 | Prozess | Distribution |
| iproute2 | GPL-2.0 | nur Diagnose bzw. falls im Helper-Katalog erforderlich; Prozess ([ADR-0006](../adr/ADR-0006-netlink-network-management.md)) | Distribution |
| systemd (inkl. `systemd-creds`) | LGPL-2.1-or-later | Prozess | Distribution |
| PostgreSQL | PostgreSQL License | Prozess | Distribution oder offizielles Image |
| VictoriaMetrics, vmagent (Community-Edition) | Apache-2.0 | Prozess | offizielle Releases/Images |
| RPKI-Validator (Labor/Betrieb, extern) | abhängig von Wahl | Prozess, extern | nicht Teil der Plattform |

### 3.2 Go-Bibliotheken (Kandidaten, Auswahl nicht final)

| Bibliothek | Lizenz | Zweck |
|---|---|---|
| `google.golang.org/grpc` | Apache-2.0 | Agent ↔ Controller |
| `google.golang.org/protobuf` | BSD-3-Clause | Serialisierung |
| `github.com/vishvananda/netlink`, `…/netns` | Apache-2.0 | Netlink ([ADR-0006](../adr/ADR-0006-netlink-network-management.md)) |
| `github.com/mdlayher/netlink` | MIT | Netlink (Alternative/Ergänzung) |
| `github.com/google/nftables` | Apache-2.0 | nftables über Netlink ([OQ-008](../memory/OPEN_QUESTIONS.md#oq-008)) |
| `golang.zx2c4.com/wireguard/wgctrl` | MIT | WireGuard-Steuerung |
| `github.com/jackc/pgx` | MIT | PostgreSQL-Treiber |
| `modernc.org/sqlite` | BSD-3-Clause (SQLite selbst: Public Domain) | SQLite ohne cgo ([OQ-007](../memory/OPEN_QUESTIONS.md#oq-007)) |
| `golang.org/x/crypto` | BSD-3-Clause | Argon2id, Ed25519-Hilfen |
| `filippo.io/age` | BSD-3-Clause | Backup-Verschlüsselung |
| `github.com/go-webauthn/webauthn` | BSD-3-Clause | Passkeys |
| `github.com/coreos/go-oidc` | Apache-2.0 | OIDC |
| `github.com/pquerna/otp` | Apache-2.0 | TOTP |
| `github.com/prometheus/client_golang` | Apache-2.0 | Metriken |

### 3.3 Frontend (Kandidaten nach [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md))

| Bibliothek | Lizenz | Nutzungsart |
|---|---|---|
| React, React DOM | MIT | Frontend |
| TypeScript | Apache-2.0 | Werkzeug (Compiler) |
| Vite | MIT | Werkzeug |
| Tailwind CSS | MIT | Frontend (generiertes CSS) |
| shadcn/ui (kopierter Quellcode) | MIT | Frontend; Lizenzhinweis bleibt im kopierten Code erhalten |
| Radix UI Primitives | MIT | Frontend |
| TanStack Query / Table / Router | MIT | Frontend |
| i18next, react-i18next | MIT | Frontend |
| Chart-Bibliothek: ECharts / uPlot / Recharts | Apache-2.0 / MIT / MIT | Frontend ([OQ-012](../memory/OPEN_QUESTIONS.md#oq-012)) |
| Vitest, Playwright, ESLint | MIT / Apache-2.0 / MIT | Werkzeug |

### 3.4 Fonts

| Font | Lizenz | Nutzungsart |
|---|---|---|
| Schriftarten nach [DESIGN_SYSTEM.md](../frontend/DESIGN_SYSTEM.md) (z. B. Inter, JetBrains Mono – falls gewählt) | SIL Open Font License 1.1 | Font; selbst gehostet, keine externen Font-CDNs; OFL-Text wird mitgeliefert, Reserved Font Names bei Modifikation beachten |

### 3.5 Build- und Prüfwerkzeuge (nicht ausgeliefert)

| Werkzeug | Lizenz | Hinweis |
|---|---|---|
| golangci-lint | GPL-3.0 | nur Werkzeug, wird nicht ausgeliefert und nicht gelinkt |
| GoReleaser (OSS), nfpm | MIT | Paketbau |
| syft, cosign, osv-scanner | Apache-2.0 | SBOM, Signatur, Scan |
| govulncheck | BSD-3-Clause | Scan |
| buf (CLI) | Apache-2.0 | Protobuf-Linting |

## 4. Regeln

| # | Regel |
|---|---|
| L-1 | **GPL-/LGPL-/AGPL-Komponenten werden nicht gelinkt** (weder statisch noch per cgo). Sie werden ausschließlich als separate Prozesse über dokumentierte Schnittstellen genutzt ([ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md)). Beispiel: libnftables scheidet als cgo-Bindung aus. |
| L-2 | **Jede neue Abhängigkeit wird geprüft** (Lizenz, Wartung, Sicherheit; [CODING_STANDARDS.md](CODING_STANDARDS.md), §2.10) und im PR begründet. Gilt auch für transitive Abhängigkeiten, die der Lizenzscan meldet. |
| L-3 | **Lizenz-Allowlist (Vorschlag)** für gelinkte bzw. ausgelieferte Bibliotheken: MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, ISC, Zlib, 0BSD, Unlicense/Public Domain (SQLite), CC0-1.0 (nur Daten); Fonts: OFL-1.1. |
| L-4 | **Mit Einzelprüfung:** MPL-2.0 (Datei-Copyleft: Änderungen an MPL-Dateien sind offenzulegen; Prüfung im PR durch den Projektinhaber), EPL-2.0, CC-BY-4.0 (Dokumentation/Icons). |
| L-5 | **Nur nach ADR:** Copyleft-Bibliotheken (GPL, LGPL, AGPL, SSPL), Lizenzen mit Nutzungsbeschränkungen (BSL, Commons Clause, „non-commercial“), Komponenten ohne erkennbare Lizenz – letztere sind faktisch nicht nutzbar. |
| L-6 | Kopierter Code (Snippets, shadcn/ui-Komponenten, Beispiele aus Dokumentationen) behält seinen Lizenzhinweis und wird in NOTICE erfasst; Code ohne klare Lizenz wird nicht übernommen. |
| L-7 | Lizenzänderungen bei Updates (Upstream wechselt Lizenz) blockieren das Update bis zur Prüfung; der Lizenzscan vergleicht gegen den letzten Release. |
| L-8 | Marken (FRRouting, VyOS, Distributionen, TransFibre) werden nur beschreibend genannt; kein Nachbau fremder Oberflächen oder Logos ([REQ-UI-001](../REQUIREMENTS.md)). |

## 5. Pflichten bei Distribution

| Pflicht | Umsetzung (Vorschlag) |
|---|---|
| NOTICE / Third-Party-Hinweise | Generierte Datei `THIRD_PARTY_NOTICES` je Paket und Image aus SBOM und Lizenzscan; zusätzlich im Web-UI unter „Über“ abrufbar |
| Lizenztexte | Vollständige Lizenztexte aller gelinkten Go-Module, Frontend-Bibliotheken und Fonts im Paket unter `/usr/share/doc/<paket>/` (Debian: `copyright`-Datei im maschinenlesbaren DEP-5-Format) und im Container-Image |
| Apache-2.0 NOTICE | NOTICE-Dateien von Apache-2.0-Abhängigkeiten werden übernommen |
| Quellcodeangebot für GPL-Binaries | Nur relevant, **falls** die Plattform GPL-Programme selbst ausliefert (z. B. eigenes FRR-Paket oder `nft` im Controller-Image). Standard ist der Bezug aus den Distributionsquellen, wodurch die Distribution diese Pflichten erfüllt. Bei eigener Auslieferung: korrespondierender Quellcode bzw. schriftliches Angebot nach GPL, Ablage der Quellpakete zum Release ([RELEASE_PROCESS.md](RELEASE_PROCESS.md)). |
| Container-Basisimages | Lizenzen der Basisimage-Pakete sind Teil der Image-SBOM; Quellcodepflichten für enthaltene GPL-Pakete werden geprüft, bevor ein Image veröffentlicht wird |
| SBOM | Je Release-Artefakt veröffentlicht ([RELEASE_PROCESS.md](RELEASE_PROCESS.md), §3 Schritt 9) |

## 6. Automatisierter Lizenzscan

| Element | Vorschlag |
|---|---|
| Go | `go-licenses` (Google) oder Auswertung der SBOM (syft) gegen die Allowlist |
| Frontend | `license-checker` o. ä. über das Lockfile bzw. SBOM |
| Container | Lizenzangaben aus der Image-SBOM |
| Policy | Maschinenlesbare Allowlist/Denylist unter `tools/` (Regeln L-3 bis L-5); unbekannte Lizenz = Fehler |
| Ausführung | Pflicht-Check auf jedem PR mit Abhängigkeitsänderung ([GIT_WORKFLOW.md](GIT_WORKFLOW.md), §4.3) und vor jedem Release; blockierend |
| Ausnahmen | Nur dokumentiert (Komponente, Version, Lizenz, Begründung, Freigabe durch Projektinhaber, ggf. ADR) |

## 7. Offene Punkte

- Wahl der Projektlizenz und des Beitragsmodells ([OQ-002](../memory/OPEN_QUESTIONS.md#oq-002)).
- Verifizierung aller Lizenzangaben in §3 gegen die tatsächlich gewählten Versionen (Phase 1, M-1.1).
- Entscheidung, ob FRR aus Distribution oder FRR-Repository bezogen und ob es je selbst ausgeliefert wird ([OQ-005](../memory/OPEN_QUESTIONS.md#oq-005)).
