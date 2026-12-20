# ADR-0005: nftables als Firewall- und NAT-Engine

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | Feature-Module `firewall`, `nat`, `qos` (Markierung), `rp-helper`, `rp-agent`, `rp-installer`, PAL |
| Verwandte ADRs | [ADR-0002](ADR-0002-go-backend-and-agent.md), [ADR-0003](ADR-0003-linux-kernel-data-plane.md), [ADR-0006](ADR-0006-netlink-network-management.md), [ADR-0012](ADR-0012-commit-confirmed-and-rollback.md), [ADR-0013](ADR-0013-privilege-separation.md), [ADR-0024](ADR-0024-licensing-and-third-party-compliance.md) |
| Anforderungen | REQ-FW-001 bis REQ-FW-010, REQ-NAT-001 bis REQ-NAT-004, REQ-OS-006, REQ-OS-008, REQ-INS-003, REQ-INS-006, REQ-MON-009 ([REQUIREMENTS.md](../REQUIREMENTS.md)) |

## Kontext

Gefordert sind zonenbasierte, stateful und stateless Firewall-Regeln für IPv4/IPv6, Gruppen (Sets), Logging,
Rate Limits, SNAT/DNAT/Masquerading, Hairpin NAT, NAT-Pools und CGNAT (REQ-FW-*, REQ-NAT-*). Die Plattform wird auf
bestehenden Systemen installiert, auf denen bereits Docker, fail2ban, firewalld, ufw oder eine eigene
`/etc/nftables.conf` aktiv sein können (REQ-OS-006, REQ-INS-003). Bestehende Konfigurationen dürfen nie unkontrolliert
überschrieben werden (REQ-OS-008). Debian und Ubuntu verwenden nftables als Kernel-Backend; `iptables` ist dort
standardmäßig `iptables-nft` (Recherchestand 2026-12, nicht verifiziert).

## Problemstellung

Mit welcher Technik und welchem Besitzmodell programmiert die Plattform Firewall und NAT, sodass Änderungen atomar
sind und fremde Regelwerke nicht zerstört werden?

## Betrachtete Alternativen

| Alternative | Funktionsumfang | Atomarität | Koexistenz | Integration (Go, Lizenz) | Bewertung |
|---|---|---|---|---|---|
| **nftables mit eigenen Tabellen (Vorschlag)** | ++ (inet-Familie, Sets, Maps, Meter, Flowtables, NAT) | ++ (Transaktionen pro Batch) | + (Tabellen sind Namensräume) | ++ (Netlink über `google/nftables` oder `nft -j`) | **empfohlen** |
| iptables-nft / ip6tables | o (getrennte v4/v6-Regelwerke, keine nativen Sets ohne ipset) | − (`iptables-restore` pro Tabelle, v4/v6 getrennt) | − (gemeinsame Ketten mit Docker/fail2ban) | − (nur Shell/Textformat) | verworfen |
| firewalld (D-Bus) | o (Zonenmodell vorhanden, aber eigenes Modell; NAT/CGNAT eingeschränkt) | o | − (firewalld beansprucht das Regelwerk weitgehend für sich) | − (zusätzlicher Dienst, nicht auf allen Zielsystemen) | verworfen |
| eBPF (TC/XDP-Programme) | o (eigene Implementierung von conntrack/NAT nötig) | + | + | −− (hoher Eigenentwicklungsaufwand) | späterer Ergänzungspfad ([ADR-0003](ADR-0003-linux-kernel-data-plane.md)) |

## Vorgeschlagene Entscheidung

Vorschlag:

1. **nftables** ist die Firewall- und NAT-Engine. Das Modell wird in nftables-Objekte gerendert.
2. **Eigene Tabellen:** Die Plattform besitzt ausschließlich Tabellen mit Präfix `rp_` (C-009), z. B. `inet rp_filter`,
   `ip rp_nat`, `ip6 rp_nat`, `inet rp_mangle`. Fremde Tabellen werden nur gelesen (Anzeige, Konfliktanalyse), nie
   verändert oder gelöscht.
3. **Niemals `flush ruleset`.** Weder Renderer noch Helper erzeugen diesen Befehl; der Helper weist Eingaben, die ihn
   enthalten, ab.
4. **Atomare Transaktionen:** Alle `rp_*`-Tabellen einer Revision werden in **einer** nftables-Transaktion ersetzt
   (Löschen und Neuaufbau der eigenen Tabellen im selben Batch). Entweder gilt das alte oder das neue Regelwerk
   vollständig.
5. **Anwendungsweg ([OQ-008](../memory/OPEN_QUESTIONS.md#oq-008)):** `github.com/google/nftables` (Netlink, pure Go,
   im Helper) oder `nft -j -f -` als separater Prozess mit JSON-Eingabe über stdin (feste argv-Vorlage in der
   Helper-Allowlist). **libnftables wird nicht per cgo gelinkt** (GPL, [ADR-0024](ADR-0024-licensing-and-third-party-compliance.md)).
6. **Koexistenz:**

| Fremdkomponente | Verhalten der Plattform (Vorschlag) |
|---|---|
| Docker (iptables-nft-Tabellen, ggf. eigenes nftables-Backend) | Erkennen; eigene Forward-Policy nur auf Interfaces/Zonen anwenden, die das Modell kennt; Docker-Bridges als `external` führen; Warnung bei Konflikt. |
| fail2ban | Erkennen; eigene Tabelle von fail2ban bleibt unberührt. |
| firewalld, ufw, eigene `/etc/nftables.conf` | Installer erkennt und warnt (REQ-INS-003, REQ-INS-006); Deaktivierung nur nach ausdrücklicher Bestätigung und Sicherung. |

   Wichtig für die Validierung: Mehrere Basisketten am selben Hook werden nacheinander (nach Priorität) ausgewertet.
   Ein `accept` in einer Tabelle beendet die Auswertung anderer Tabellen nicht, ein `drop` ist endgültig. Ein
   `policy drop` in `rp_filter` kann daher fremden Verkehr (z. B. Container) blockieren – die Konfliktanalyse muss
   das anzeigen.
7. **Persistenz und Boot:** Die Plattform schreibt nicht in `/etc/nftables.conf`. Das gerenderte Regelwerk der letzten
   `confirmed`-Revision wird unter `/var/lib/router-platform/` persistiert und beim Boot möglichst früh geladen
   (Vorschlag: vor `network-pre.target`), damit kein Zeitfenster ohne Filter entsteht. Details in
   [CONFIGURATION_ENGINE.md](../architecture/CONFIGURATION_ENGINE.md).
8. **Management-Schutz:** Änderungen, die den aktuellen Management-Zugang blockieren könnten, erzeugen eine Warnung und
   erzwingen Commit Confirmed (REQ-FW-010, [ADR-0012](ADR-0012-commit-confirmed-and-rollback.md)).

## Begründung

- nftables ist der Standard-Paketfilter der Zieldistributionen, vereint IPv4/IPv6 in der `inet`-Familie
  (REQ-FW-006) und bietet Sets/Maps für Gruppen und NAT-Pools (REQ-FW-004, REQ-NAT-003).
- Tabellen als Namensräume ermöglichen sauberes Besitzmodell und Koexistenz (REQ-FW-009).
- Batch-Transaktionen erlauben ein atomares Ersetzen auf Firewall-Ebene (REQ-CFG-018, innerhalb eines Dienstes).

## Vorteile

- Keine eigene Paketverarbeitung, Kernel-Implementierung von conntrack und NAT.
- Rollback der Firewall ist ein atomarer Ersatz durch das Regelwerk der letzten `confirmed`-Revision.
- Betreiber können mit `nft list table inet rp_filter` nachvollziehen, was aktiv ist.

## Nachteile und Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| `nftables.service` der Distribution lädt `/etc/nftables.conf`, deren Debian-Standardinhalt mit `flush ruleset` beginnt (Recherchestand); ein Restart löscht auch `rp_*`-Tabellen. | Installer erkennt und warnt; Drift Detection meldet fehlende Tabellen; Agent stellt wieder her; Empfehlung zur Anpassung im [INSTALLER_DESIGN.md](../deployment/INSTALLER_DESIGN.md). |
| Atomarer Tabellenersatz setzt Zähler, Meter-Zustände und dynamische Set-Elemente zurück. | Monitoring behandelt Counter-Resets (REQ-MON-009); dynamische Sets, wo nötig, in eigene, nicht ersetzte Tabellen auslagern (Phase 3 klären). |
| Fremde Regeln (Docker, iptables-legacy) beeinflussen unseren Verkehr. | Erkennung im PAL, Anzeige als „fremde Regeln aktiv“, Tests in Firewall-Testsuite. |
| `google/nftables` deckt nicht alle Ausdrücke ab. | Entscheidung in [OQ-008](../memory/OPEN_QUESTIONS.md#oq-008); Fallback `nft -j`. |

## Sicherheitsauswirkungen

- Nur der Helper hält `CAP_NET_ADMIN` und führt nftables-Transaktionen aus (TB3); Renderer-Ausgaben werden im Helper
  strukturell erneut validiert (nur `rp_*`-Tabellen, kein `flush ruleset`, keine fremden Tabellennamen).
- Firewall-Logging ist rate-limitiert (REQ-FW-007), um Log-Flooding zu vermeiden.
- conntrack-Helper (z. B. FTP) werden nur explizit aktiviert (REQ-FW-005).

## Auswirkungen auf Betrieb und Wartung

- Installer muss vorhandene Firewalls inventarisieren und sichern (REQ-INS-005).
- Fehlersuche mit Standardwerkzeugen (`nft`, `conntrack`) möglich; Regelzähler fließen in Metriken (Präfix `rp_`).

## Revisionsbedingungen

- Kernel oder Distributionen führen ein anderes Standard-Paketfilter-Framework ein.
- eBPF-basierte Filterung wird für Leistungsziele erforderlich ([ADR-0003](ADR-0003-linux-kernel-data-plane.md)).
- Koexistenz mit Docker erweist sich im Labor als nicht beherrschbar.

## Offene Punkte

- Anwendungsweg `google/nftables` vs. `nft -j`: [OQ-008](../memory/OPEN_QUESTIONS.md#oq-008).
- Koordination mit Netzwerkmanagern der Distribution: [OQ-017](../memory/OPEN_QUESTIONS.md#oq-017).

## Referenzen

- nftables Wiki: https://wiki.nftables.org/ · `nft(8)`: https://www.netfilter.org/projects/nftables/manpage.html
- JSON-Syntax `libnftables-json(5)`: https://www.netfilter.org/projects/nftables/
- google/nftables: https://github.com/google/nftables
- Interne Dokumente: [NETWORK_FEATURES.md](../architecture/NETWORK_FEATURES.md), [PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md)
