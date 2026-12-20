# Systemarchitektur

> **Status:** Entwurf (Phase 0). Alle zugrunde liegenden ADRs sind `Proposed`.
> **Maßgeblich bei Widersprüchen:** die ADRs in [../adr/](../adr/README.md) und das Register [DECISIONS.md](../memory/DECISIONS.md).

Dieses Dokument beschreibt die Gesamtarchitektur auf oberster Ebene. Die Details stehen in:

| Thema | Dokument |
|---|---|
| Komponenten im Einzelnen | [COMPONENTS.md](COMPONENTS.md) |
| Repository- und Code-Struktur | [REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.md) |
| Configuration Engine | [CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md) |
| Datenmodell | [DATA_MODEL.md](DATA_MODEL.md) |
| Distributionsabstraktion und Capabilities | [PLATFORM_ABSTRACTION.md](PLATFORM_ABSTRACTION.md) |
| Netzwerkfunktionsmodule und Erweiterungsschnittstellen | [NETWORK_FEATURES.md](NETWORK_FEATURES.md) |
| Hochverfügbarkeit | [HIGH_AVAILABILITY.md](HIGH_AVAILABILITY.md) |
| Multi-Router-Management | [MULTI_ROUTER.md](MULTI_ROUTER.md) |
| CLI | [CLI.md](CLI.md) |
| Technologiebewertung | [TECHNOLOGY_EVALUATION.md](TECHNOLOGY_EVALUATION.md) |
| Sicherheitsarchitektur | [../security/THREAT_MODEL.md](../security/THREAT_MODEL.md), [../security/PRIVILEGE_SEPARATION.md](../security/PRIVILEGE_SEPARATION.md) |

---

## 1. Leitprinzipien

Die folgenden Prinzipien sind verbindlich. Wer von ihnen abweichen will, braucht dafür einen ADR.

| # | Prinzip | Konsequenz |
|---|---|---|
| P1 | **Die Data Plane ist unabhängig von der Management Plane.** | Controller, Datenbank und Web-UI sind nie am Pakettransport beteiligt. Ihr Ausfall unterbricht kein Routing. |
| P2 | **Router sind autonom.** | Jeder Router arbeitet mit seiner letzten bestätigten Konfiguration ohne Controller weiter, auch nach einem Neustart. |
| P3 | **Die eigene Konfiguration ist die maßgebliche Quelle.** | Linux-, FRR-, nftables- und keepalived-Zustände werden aus dem typisierten Modell abgeleitet. Externe Änderungen werden als Drift erkannt und nicht stillschweigend übernommen. |
| P4 | **Sicherheit vor Bequemlichkeit.** | Least Privilege und Privilege Separation gelten durchgängig. Es gibt keine generische Befehlsausführung und keine Shell-Strings aus Benutzereingaben. |
| P5 | **Kein unkontrolliertes Überschreiben.** | Bestehende Netzwerk- und Firewall-Konfigurationen werden nur nach expliziter Übernahme und nach einer Sicherung verändert. |
| P6 | **Ehrliche Zustände.** | Der Controller meldet nur, was der Agent bestätigt hat. Es gibt keine optimistischen Erfolgsmeldungen und keine behauptete globale Atomarität. |
| P7 | **Einfachheit.** | Ein modulares Monorepository, wenige Prozesse, keine Microservices, keine verteilte Datenbank auf dem Router. |
| P8 | **Fähigkeiten statt Annahmen.** | Was ein System kann, wird zur Laufzeit erkannt (Capability Detection). Nicht verfügbare Funktionen werden sichtbar als solche angezeigt. |

## 2. Planes

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ MANAGEMENT PLANE                                                             │
│  Web-UI · REST-API · CLI · Controller · PostgreSQL · Audit · Backup · Updates│
│  Monitoring-Abfragen · Integrationen (TransFibre, NetBox, Webhooks)          │
└───────────────▲──────────────────────────────────────────────────────────────┘
                │ gRPC/mTLS (vom Agent ausgehend aufgebaut)
┌───────────────┴──────────────────────────────────────────────────────────────┐
│ CONTROL PLANE (auf jedem Router)                                             │
│  rp-agent (Configuration Engine, Journal, Drift, Telemetrie)                 │
│  rp-helper (privilegierte, typisierte Operationen)                           │
│  FRRouting (BGP, OSPF, BFD, RPKI) · keepalived (VRRP) · conntrackd           │
└───────────────▲──────────────────────────────────────────────────────────────┘
                │ Netlink · nftables · FIB-Programmierung
┌───────────────┴──────────────────────────────────────────────────────────────┐
│ DATA PLANE                                                                   │
│  Linux-Kernel: FIB/VRF, nftables/conntrack/NAT, tc (HTB, CAKE, FQ-CoDel),    │
│  Bonding, Bridge, VLAN, WireGuard, GRE/GREtap, IPIP, VXLAN                   │
│  (später optional: Flowtables, XDP/eBPF, VPP/DPDK)                           │
└──────────────────────────────────────────────────────────────────────────────┘
```

| Plane | Verantwortung | Ausfallverhalten |
|---|---|---|
| Management | Absicht (Intent), Benutzer, Rechte, Historie, Orchestrierung, Aggregation | Ein Ausfall verhindert neue Änderungen und die zentrale Sicht. Bestehender Verkehr ist nicht betroffen. |
| Control | Anwendung der Konfiguration, Routing-Protokolle, VRRP, lokale Persistenz | Ein Ausfall des Agents unterbricht kein Routing. FRR und keepalived laufen als eigene Dienste weiter. Ein Ausfall von FRR betrifft dynamische Routen und wird gemeldet. |
| Data | Paketweiterleitung | Hängt ausschließlich vom Kernel und den bereits programmierten Zuständen ab. |

## 3. Installationsrollen

| Rolle | Prozesse auf dem Host | Datenhaltung | Routing |
|---|---|---|---|
| **Standalone Router** | `rp-controller` (Local Mode), `rp-agent`, `rp-helper`, FRR/keepalived nach Bedarf | Controller: SQLite (Vorschlag, [OQ-003](../memory/OPEN_QUESTIONS.md#oq-003)). Agent: SQLite. | Ja |
| **Router Agent** | `rp-agent`, `rp-helper`, FRR/keepalived nach Bedarf | Agent: SQLite | Ja |
| **Management Controller** | `rp-controller` (nativ oder per Docker Compose), PostgreSQL, optional VictoriaMetrics | PostgreSQL | Nein |

```mermaid
flowchart LR
  subgraph MC[Management Controller]
    UI[Web-UI] --> API[REST-API / WebSocket]
    API --> CTRL[rp-controller]
    CTRL --> PG[(PostgreSQL)]
    CTRL --> VM[(VictoriaMetrics)]
  end
  subgraph R1[Router Agent]
    A1[rp-agent] --> H1[rp-helper]
    A1 --> S1[(SQLite)]
    H1 --> K1[Kernel / FRR / keepalived]
  end
  subgraph R2[Standalone Router]
    LC[rp-controller Local Mode] -- agent-ctrl.sock --> A2[rp-agent]
    A2 --> H2[rp-helper]
    A2 --> S2[(SQLite)]
    LC --> S3[(SQLite)]
  end
  A1 -- gRPC/mTLS ausgehend --> CTRL
```

**Konvergenzprinzip:** Der Controller spricht in allen Rollen dieselbe Agent-API. Im Standalone-Modus läuft
sie über ein lokales Unix-Socket, im verwalteten Modus über gRPC/mTLS. Damit gibt es nur einen Pfad für
Konfigurationsänderungen ([ADR-0008](../adr/ADR-0008-controller-agent-architecture.md)).

**Rollenwechsel:** Ein Standalone Router kann in einen verwalteten Router Agent überführt werden (Enrollment beim
zentralen Controller, Übernahme der Revisionshistorie). Der Weg zurück (Agent → Standalone) ist ebenfalls
vorgesehen. Beide Abläufe beschreibt [MULTI_ROUTER.md](MULTI_ROUTER.md).

## 4. Komponentenüberblick

Die zwölf geforderten Komponenten werden auf wenige Prozesse abgebildet. Die meisten Engines sind **Module** in
einem Prozess und keine eigenen Dienste.

| # | Komponente | Realisierung | Prozess | Privilegien |
|---|---|---|---|---|
| 1 | Management Controller | Go-Dienst | `rp-controller` | unprivilegiert |
| 2 | Router Agent | Go-Dienst | `rp-agent` | unprivilegiert. Liest Netlink-Zustände selbst; privilegierte Lesezugriffe (nftables-Listing, WireGuard, conntrack, FRR-`show`) laufen als Leseoperationen über `rp-helper` ([OQ-026](../memory/OPEN_QUESTIONS.md#oq-026)) |
| 3 | Privileged Network Helper | Go-Dienst, minimaler Funktionsumfang | `rp-helper` | root mit eingeschränkter Capability-Menge |
| 4 | Configuration Engine | Go-Bibliothek. Die Modell- und Validierungslogik ist geteilt, der Apply-Teil lebt im Agent. | in `rp-agent` und `rp-controller` | – |
| 5 | Webinterface | React-SPA, statisch ausgeliefert vom Controller | in `rp-controller` | – |
| 6 | REST-API | HTTP-Server im Controller | in `rp-controller` | – |
| 7 | CLI | Go-Binary | `rpctl` | Rechte des aufrufenden Benutzers |
| 8 | Installer | Go-Binary plus Paket-Maintainer-Skripte | `rp-installer` | root (nur während der Installation) |
| 9 | Updater | Go-Binary bzw. Modul. Nutzt den Paketmanager der Distribution. | `rp-updater` | root (nur während des Updates) |
| 10 | Monitoring Engine | Modul. Der Agent sammelt, der Controller aggregiert, VictoriaMetrics speichert. | in `rp-agent` und `rp-controller` | – |
| 11 | Backup Engine | Modul | in `rp-controller` und `rp-agent` | – |
| 12 | Audit Engine | Modul mit hash-verketteter Speicherung | in `rp-controller` und `rp-agent` | – |

Details: [COMPONENTS.md](COMPONENTS.md).

## 5. Vertrauensgrenzen

```
 [Browser/API-Client] ──HTTPS──▶ │TB1│ rp-controller ──SQL/TLS──▶ PostgreSQL
                                     │
                                  │TB2│ gRPC/mTLS (Agent-initiiert)
                                     ▼
                                 rp-agent ──Unix-Socket+SO_PEERCRED──▶ │TB3│ rp-helper ──▶ Kernel/FRR/keepalived
                                     ▲
 [lokaler Admin, Konsole/SSH] ──▶ rpctl ──Unix-Socket──▶ │TB4│
```

| Grenze | Zwischen | Kontrollen |
|---|---|---|
| TB1 | Benutzer bzw. Integration und Controller | TLS, Authentifizierung (Passwort+2FA, Passkeys, OIDC, API-Token), RBAC, Rate Limits, CSRF-Schutz, Eingabevalidierung |
| TB2 | Controller und Agent | mTLS mit eigener CA, Agent-Identität im Zertifikat, Revocation, Autorisierung pro Router, signierte Konfigurations-Bundles |
| TB3 | Agent und Helper | Unix-Socket mit Dateirechten, Prüfung von `SO_PEERCRED` (UID von `rp-agent`), typisierte Protobuf-Nachrichten, erneute Validierung im Helper, Allowlists |
| TB4 | Lokaler Administrator bzw. Local-Mode-Controller und Agent | `agent.sock` mit Unix-Gruppenrechten (`rp-admin`, lesend `rp-viewer`), getrenntes `agent-ctrl.sock` nur für die UID von `rp-controller`, lokale Audit-Einträge, unabhängig vom Controller |
| TB5 | HA-Knoten untereinander (VRRP, conntrackd-Sync, Statusprüfung über den Sync-Link) | dedizierter Link, nftables-Beschränkung auf Peer-Adressen, Unicast-VRRP; Protokolle sind teils unauthentifiziert. Siehe [HIGH_AVAILABILITY.md](HIGH_AVAILABILITY.md) |

Das Threat Model ergänzt weitere Grenzen für Integrationen (TB-INT), die Lieferkette (TB-SC) und physischen Zugriff (TB-PHY).

Bedrohungen und Gegenmaßnahmen stehen in [THREAT_MODEL.md](../security/THREAT_MODEL.md).

## 6. Zentrale Abläufe

### 6.1 Konfigurationsänderung (verwalteter Router)

```mermaid
sequenceDiagram
  participant U as Benutzer/API
  participant C as rp-controller
  participant A as rp-agent
  participant H as rp-helper
  U->>C: Änderungen im Candidate (Changeset)
  C->>C: Syntax-, Semantik-, Referenz-, Capability-Validierung
  U->>C: Diff ansehen / ggf. Freigabe (Vier-Augen)
  U->>C: Commit (confirmed, timeout=5m)
  C->>A: Deploy(revision, base_revision, signatur)
  A->>A: Validierung wiederholen, Plan + Journal (write-ahead)
  A->>H: geordnete, typisierte Operationen
  H-->>A: Ergebnis je Schritt
  A->>A: Verifikation (beobachteter Zustand == Soll)
  A-->>C: Status pending-confirm
  C-->>U: „Angewendet, Bestätigung ausstehend"
  U->>C: Confirm
  C->>A: Confirm(revision)
  A->>A: revision → confirmed
  A-->>C: confirmed
  Note over A: Ohne Confirm bis zur Deadline:<br/>lokaler Rollback auf letzte confirmed-Revision
```

### 6.2 Controller nicht erreichbar

1. Der Agent erkennt den Verbindungsverlust und versucht es erneut mit exponentiellem Backoff und Jitter.
2. Routing, Firewall, NAT, VRRP und Tunnel laufen unverändert weiter.
3. Lokale Ereignisse, Metriken (begrenzt) und Audit-Einträge landen in einer persistenten Outbox mit Größenlimit.
4. Nach der Wiederverbindung authentifiziert sich der Agent per mTLS und meldet seine aktuelle Revision und Drift. Der Controller gleicht ab, ohne automatisch zu überschreiben.
5. Ausstehende Deployments werden nur zugestellt, wenn ihre `base_revision` noch passt. Sonst erhalten sie den Status `conflict` und brauchen eine erneute Freigabe.

### 6.3 Neustart des Routers

1. systemd startet `rp-helper` und `rp-agent`.
2. Der Agent prüft das Journal. Unvollständige Apply-Transaktionen werden kompensiert, unterbrochene Rollback- oder Recovery-Transaktionen vorwärts abgeschlossen. **Eine Revision im Zustand `pending-confirm` überlebt keinen Neustart.** Sie wird als zurückgerollt archiviert, unabhängig davon, ob die Deadline schon abgelaufen ist ([ADR-0012](../adr/ADR-0012-commit-confirmed-and-rollback.md)).
3. Der Agent wendet die **letzte bestätigte** Revision an und verifiziert sie. Der Controller wird dafür nicht gebraucht.
4. Danach verbindet sich der Agent mit dem Controller, sofern konfiguriert.

Die Boot-Persistenz für Nicht-Plattform-Komponenten (z. B. `frr.conf`, Kernel-Module) wird zusätzlich über
gerenderte Dateien sichergestellt, damit FRR auch ohne laufenden Agent korrekt startet. Diese Dateien werden **erst beim
Übergang nach `confirmed`** geschrieben. Das bestätigte nftables-Ruleset lädt ein Oneshot-Dienst vor `network-pre.target`
(Vorschlag, [OQ-027](../memory/OPEN_QUESTIONS.md#oq-027)), damit beim Boot kein ungefiltertes Zeitfenster entsteht.
Siehe [CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md).

## 7. Zustandsarten

| Art | Beispiel | Quelle | Speicherung |
|---|---|---|---|
| **Konfigurationszustand (Soll)** | „Interface eth1 hat 192.0.2.1/24" | Benutzer bzw. API, Revisionen | Controller (PostgreSQL) und Agent (SQLite) |
| **Beobachteter Systemzustand (Ist)** | Interface-Status, gesetzte Adressen, geladene nftables-Tabellen | Agent per Netlink, nft, vtysh | flüchtig, Snapshots für Drift |
| **Dynamisch erlernte Daten** | BGP-RIB, OSPF-LSDB, ARP/ND, conntrack | Kernel und FRR | nie Teil der Konfiguration. Abfrage bei Bedarf, paginiert. |
| **Metriken** | Zähler, Raten | Agent | VictoriaMetrics |
| **Ereignisse und Audit** | Commit, Login, Failover | alle | Audit-Speicher (hash-verkettet) |

Diese Trennung gilt verbindlich für Datenmodell, API und UI. Sie verhindert, dass dynamische Daten
(z. B. 1 Mio. BGP-Routen) in Konfigurationsrevisionen oder Diffs geraten.

## 8. Erweiterbarkeit

Netzwerkfunktionen werden als **Feature-Module** mit einheitlicher Schnittstelle umgesetzt (Schema-Abschnitt,
Validator, Capability-Anforderungen, Renderer, Planer, Beobachter, Metriken). Spätere Funktionen
(DHCP, IPsec, EVPN, MPLS, FlowSpec, LLDP, SNMP, IPFIX, XDP, VPP) werden auf dieselbe Weise ergänzt.
Siehe [NETWORK_FEATURES.md](NETWORK_FEATURES.md).

Es gibt bewusst **kein Laufzeit-Plugin-System**, also kein dynamisches Laden von Fremdcode in privilegierte
Prozesse. Erweiterungen sind Teil des Monorepos und werden mit dem Produkt signiert ausgeliefert.

## 9. Nicht-Ziele (vorerst)

- Kein eigenes Betriebssystem und keine eigene Distribution.
- Kein eigener Paket-Forwarding-Pfad in Phase 1–8. XDP und VPP sind spätere Optionen ([ADR-0003](../adr/ADR-0003-linux-kernel-data-plane.md)).
- Keine globale Atomarität über mehrere Router ([MULTI_ROUTER.md](MULTI_ROUTER.md)).
- Keine generische Remote-Shell und kein „Run Command" auf Routern.
- Keine Verwaltung beliebiger Fremddienste auf dem Host.
