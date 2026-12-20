# ADR-0024: Projektlizenz und Third-Party-Compliance

| Feld | Wert |
|---|---|
| Status | Proposed – **keine Lizenzentscheidung**, nur Optionen und Compliance-Regeln |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend, [OQ-002](../memory/OPEN_QUESTIONS.md#oq-002)) |
| Betroffene Komponenten | Gesamtes Repository, Paketierung, Container-Images, CI (Lizenzscan), Dokumentation |
| Verwandte ADRs | [ADR-0002](ADR-0002-go-backend-and-agent.md), [ADR-0004](ADR-0004-frrouting-routing-engine.md), [ADR-0005](ADR-0005-nftables-firewall-engine.md), [ADR-0015](ADR-0015-keepalived-conntrackd.md), [ADR-0020](ADR-0020-packages-and-signed-updates.md) |
| Anforderungen | REQ-GEN-005, REQ-ARCH-010, REQ-SEC-017 |

## Kontext

Der Auftrag legt ausdrücklich keine öffentliche Lizenz fest; die Entscheidung trifft der Projektinhaber. Bis dahin
gilt „alle Rechte vorbehalten“. Die Plattform nutzt zahlreiche Drittkomponenten, darunter GPL-lizenzierte
Netzwerkdienste. Die Lizenzwahl beeinflusst Geschäftsmodell (z. B. Hosting-Angebote, OEM), Beiträge Dritter und
die Kombinierbarkeit mit Abhängigkeiten. Ausführliche Darstellung: [LICENSING.md](../development/LICENSING.md).
Dieser ADR ist keine Rechtsberatung; vor einer Veröffentlichung ist eine rechtliche Prüfung zu empfehlen.

## Problemstellung

Welche Lizenzoptionen stehen zur Wahl, und welche Regeln für Drittkomponenten gelten unabhängig von der
späteren Entscheidung, damit keine Option durch frühe technische Entscheidungen verbaut wird?

## Betrachtete Alternativen (Projektlizenz)

| Option | Vorteile | Nachteile |
|---|---|---|
| Proprietär / Source-available (eigene Lizenz) | Volle Kontrolle über Nutzung und Vertrieb; einfache kommerzielle Lizenzierung | Geringere Akzeptanz in der Community, kaum externe Beiträge; eigene Lizenztexte erfordern juristische Ausarbeitung |
| AGPLv3 | Starker Copyleft auch bei Netzwerknutzung (SaaS-Klausel); schützt gegen proprietäre Hosting-Forks | Manche Unternehmen meiden AGPL grundsätzlich; Pflichten bei Bereitstellung über Netzwerk müssen im Produkt umgesetzt werden (Quellcodeangebot) |
| GPLv3 | Bekanntes Copyleft, kompatibel mit Apache-2.0-Abhängigkeiten | Keine Pflicht bei reiner Netzwerknutzung; Anti-Tivoization-Regeln relevant für Appliances |
| Apache-2.0 | Hohe Akzeptanz, ausdrückliche Patentlizenz, einfache Integration bei Kunden | Erlaubt proprietäre Forks und konkurrierende Hosting-Angebote ohne Gegenleistung |
| Dual Licensing (z. B. AGPLv3 + kommerziell) | Offene Nutzung plus Einnahmen aus kommerziellen Lizenzen | Erfordert Rechteinhaberschaft an allen Beiträgen (CLA/DCO-Modell), höherer Verwaltungsaufwand |
| Business Source License (BSL 1.1) | Schutz vor Konkurrenzangeboten, automatische Umwandlung in Open Source nach Change Date | Nicht OSI-konform; Akzeptanzprobleme; Distributionen nehmen solche Software nicht auf |

## Vorgeschlagene Entscheidung

**Zur Projektlizenz wird nichts entschieden.** Unabhängig davon gelten ab sofort folgende Regeln (Vorschlag):

1. **GPL-Komponenten nur als separate Prozesse.** FRR, keepalived, conntrack-tools, nftables (`nft`) und
   ähnliche Werkzeuge werden aus Distributions- bzw. Upstream-Paketen als eigenständige Programme genutzt und über
   Konfigurationsdateien, CLI-Aufrufe mit festen argv-Vorlagen, Sockets oder Netlink angesprochen. Sie werden nicht
   gelinkt, nicht per cgo eingebunden (insbesondere **libnftables nicht**, [OQ-008](../memory/OPEN_QUESTIONS.md#oq-008))
   und nicht in eigene Binaries eingebettet. Quellcode von GPL-Komponenten wird nicht ins Repository kopiert
   (auch nicht `frr-reload.py`).
2. **Neue Abhängigkeiten** werden vor der Aufnahme auf Lizenz geprüft. Bevorzugt: MIT, BSD, ISC, Apache-2.0.
   MPL-2.0 nur nach Prüfung (dateibezogenes Copyleft). GPL/LGPL/AGPL als gelinkte Bibliothek nur mit ADR.
   Nicht-OSI-Lizenzen (z. B. BSL, SSPL) als Abhängigkeit nur mit ADR.
3. **Lizenzscan in der CI** für Go-Module, npm-Pakete und Container-Images (z. B. go-licenses, ScanCode Toolkit
   oder Auswertung der SBOM; Werkzeugwahl in M-1.1). Unbekannte oder unzulässige Lizenzen brechen den Build ab.
4. **NOTICE-Datei** und Lizenztexte aller ausgelieferten Drittkomponenten werden automatisch aus SBOM/Scan erzeugt
   und in Pakete, Images und das Web-UI („Über/Lizenzen“) aufgenommen. Go-Binaries sind statisch gelinkt; die
   Hinweispflichten von BSD/MIT/Apache-2.0 gelten daher für die Binaries selbst.
5. **Container-Images:** Basis möglichst minimal (z. B. distroless/static), damit keine GPL-Pakete mit
   Quellcodeangebotspflicht mitverteilt werden; wo doch, wird die Quellcode-Bereitstellung dokumentiert.
6. **Beitragsmodell:** DCO oder CLA hängt von der Lizenzwahl ab (Dual Licensing erfordert CLA). Vorschlag: Bis zur Entscheidung
   keine externen Codebeiträge annehmen, da Rechte an Beiträgen sonst später fehlen können ([CONTRIBUTING.md](../../CONTRIBUTING.md)).

## Drittkomponenten (Recherchestand 2026-12, vor Release per Lizenzscan zu verifizieren)

| Komponente | Lizenz (Recherchestand) | Nutzungsart |
|---|---|---|
| Linux-Kernel | GPLv2 (mit Syscall-Ausnahme) | Laufzeitumgebung, Zugriff über Syscalls/Netlink |
| FRRouting | GPLv2+ (einzelne Teile andere Lizenzen) | separater Prozess |
| nftables / libnftables | GPLv2 | `nft` als separater Prozess; Bibliothek nicht gelinkt |
| keepalived | GPLv2+ | separater Prozess |
| conntrack-tools (conntrackd) | GPLv2 | separater Prozess |
| Go (Toolchain, Standardbibliothek) | BSD-3-Clause | gelinkt |
| github.com/vishvananda/netlink | Apache-2.0 | gelinkt |
| github.com/google/nftables | Apache-2.0 | gelinkt |
| golang.zx2c4.com/wireguard/wgctrl | MIT | gelinkt |
| gRPC-Go | Apache-2.0 | gelinkt |
| PostgreSQL | PostgreSQL License | separater Dienst |
| SQLite | Public Domain | über Treiber |
| modernc.org/sqlite | BSD-3-Clause | gelinkt (falls gewählt, [OQ-007](../memory/OPEN_QUESTIONS.md#oq-007)) |
| VictoriaMetrics (Open-Source-Ausgabe) | Apache-2.0 | separater Dienst |
| React, Tailwind CSS, shadcn/ui, Radix UI | MIT | im Web-Bundle |
| age (filippo.io/age) | BSD-3-Clause | gelinkt |

Weitere Abhängigkeiten (OIDC, WebAuthn, Protobuf, Chart-Bibliothek, TanStack, i18next, Icons, Schriften) werden mit
ihrer Aufnahme ergänzt und über den Lizenzscan erfasst.

## Begründung

Die Trennung über Prozessgrenzen hält alle Lizenzoptionen offen, einschließlich proprietärer und permissiver
Modelle. Ein früh etablierter Lizenzscan verhindert, dass problematische Abhängigkeiten unbemerkt eingeführt
werden und eine spätere Entscheidung teuer wird.

## Vorteile

- Keine Lizenzoption wird durch Architektur verbaut.
- Nachvollziehbare, automatisierte Compliance (SBOM, NOTICE).
- Klare Regeln für Entwickler und Coding-Agenten.

## Nachteile und Risiken

- Die rechtliche Bewertung „separater Prozess = kein abgeleitetes Werk“ ist verbreitete Praxis, aber keine
  Garantie; enge Kopplung (z. B. gemeinsame komplexe Datenstrukturen) kann anders bewertet werden.
- Lizenzangaben im Recherchestand können veraltet oder unvollständig sein (Mehrfachlizenzen, Dateiausnahmen).
- Verzögerte Lizenzentscheidung erschwert frühe Community-Beteiligung.

## Sicherheitsauswirkungen

Indirekt: Der Lizenzscan nutzt dieselbe SBOM wie Schwachstellenscans (REQ-SEC-017). Die Regel „nicht vendoren“
erleichtert Sicherheitsupdates von Drittkomponenten über die Distribution.

## Auswirkungen auf Betrieb und Wartung

- Jede Release enthält SBOM, NOTICE und Lizenztexte ([ADR-0020](ADR-0020-packages-and-signed-updates.md)).
- Lizenzänderungen von Abhängigkeiten (z. B. Wechsel zu BSL) werden beim Update erkannt und erfordern Review.

## Revisionsbedingungen

- Entscheidung des Projektinhabers zu [OQ-002](../memory/OPEN_QUESTIONS.md#oq-002) → neuer ADR bzw. Aktualisierung
  dieses ADR auf eine konkrete Lizenz.
- Eine Kernabhängigkeit ändert ihre Lizenz.
- Ein technischer Bedarf, GPL-Code zu linken (z. B. libnftables), entsteht.

## Referenzen

- SPDX License List: https://spdx.org/licenses/
- GNU-Lizenz-FAQ (Aggregate vs. abgeleitete Werke): https://www.gnu.org/licenses/gpl-faq.html
- OSI Approved Licenses: https://opensource.org/licenses
- FRRouting: https://github.com/FRRouting/frr · nftables: https://netfilter.org/projects/nftables/
- keepalived: https://github.com/acassen/keepalived · conntrack-tools: https://netfilter.org/projects/conntrack-tools/
- go-licenses: https://github.com/google/go-licenses · ScanCode Toolkit: https://github.com/aboutcode-org/scancode-toolkit
- Business Source License: https://mariadb.com/bsl11/
