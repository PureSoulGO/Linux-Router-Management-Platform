# Projektkontext

> **Art:** stabile Fakten aus dem Projektauftrag vom 2026-12-20. Änderungen nur bei Änderung des Auftrags.

## Ziel

Entwicklung einer eigenständigen, professionellen, Linux-basierten Router-Management-Plattform als Alternative zu
VyOS. Die Plattform setzt **kein eigenes Betriebssystem** voraus, sondern wird auf bestehenden Distributionen
installiert.

- **Arbeitsname:** `router-platform`. Name und Branding folgen später ([OQ-001](OPEN_QUESTIONS.md#oq-001)).
- **Zielgruppen:** Hostinganbieter, Internet-Service-Provider, Rechenzentren, Unternehmensnetze, professionelle Homelabs.
- **Integration:** Langfristig per API an das TransFibre-Hosting-Panel angebunden, aber **vollständig unabhängig davon funktionsfähig**.

## Rahmenbedingungen

| Thema | Festlegung aus dem Auftrag |
|---|---|
| Phase | Aktuell ausschließlich Phase 0. Phase 1 erst nach ausdrücklicher Freigabe. |
| Repository | Privates GitHub-Repository, angelegt vom Projektinhaber. Agenten erstellen kein öffentliches Repository und pushen nicht ohne Freigabe. |
| Betriebssysteme | Zuerst Debian 13, Debian 12, Ubuntu 24.04 LTS. Später weitere Ubuntu-LTS-Versionen, Rocky, Alma, Fedora und weitere. |
| Architekturen | AMD64 und ARM64 |
| Installationsrollen | Standalone Router, Router Agent, Management Controller |
| Technologie-Ausgangspunkt | Go, Netlink, systemd, gRPC/mTLS, REST/OpenAPI 3.1, WebSocket; React/TypeScript/Tailwind/shadcn/ui; PostgreSQL, SQLite; FRRouting, nftables, tc, Bonding, Bridge, WireGuard, keepalived, conntrackd; Prometheus-Format, VictoriaMetrics; systemd-Dienste, optional Docker Compose/Portainer für den Controller |
| Lizenz | Noch keine öffentliche Lizenz. Der Projektinhaber entscheidet ([OQ-002](OPEN_QUESTIONS.md#oq-002)). |
| Labor | Später eine Proxmox-Infrastruktur, nur isolierte Testnetze, Dokumentationspräfixe und private ASNs. |
| Produktivsysteme | Ohne ausdrückliche Freigabe werden keine Produktivsysteme verändert. |

## Bestätigte Kernanforderungen (Auszug)

Der vollständige Katalog steht in [REQUIREMENTS.md](../REQUIREMENTS.md). Besonders prägend sind:

- Ein Ausfall des Controllers unterbricht kein Routing. Router arbeiten autonom mit der letzten bestätigten Konfiguration (REQ-ARCH-006, -007).
- Commit Confirmed funktioniert vollständig lokal und stellt nach einem Verbindungsverlust automatisch wieder her (REQ-CFG-011).
- Bestehende Netzwerkkonfigurationen werden nie unkontrolliert überschrieben (REQ-OS-008).
- Der privilegierte Helper bietet ausschließlich definierte Operationen an. Es gibt keine Remote Command Execution (REQ-SEC-020).
- Mandantentrennung: Kunden sehen niemals fremde Ressourcen oder die Management-Infrastruktur (REQ-IAM-003).
- Der Controller meldet Offline-Router nie als erfolgreich konfiguriert (REQ-MR-007).
- Keine erfundenen Testresultate und keine ungeprüften Kompatibilitätsversprechen (REQ-TST-005).

## Stakeholder

| Rolle | Verantwortung |
|---|---|
| Projektinhaber | Freigaben (Phasen G-x, ADR `Accepted`), Lizenz, Branding, Produktprioritäten, Zugang zu Labor und Panel |
| Coding-Agenten (Claude Code, Codex, weitere) | Umsetzung nach [AGENTS.md](../../AGENTS.md), Pflege von Dokumentation und Gedächtnis |
| TransFibre-Panel (System) | späterer API-Client mit eingeschränktem Service-Account |
