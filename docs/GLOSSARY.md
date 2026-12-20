# Glossar

Begriffe werden projektweit einheitlich verwendet. Englische Fachbegriffe bleiben englisch.

| Begriff | Bedeutung im Projekt |
|---|---|
| **Agent** (`rp-agent`) | Unprivilegierter Dienst auf jedem Router. Er führt die Configuration Engine lokal aus, hält Journal und Revisionen, erkennt Drift, sammelt Telemetrie und verbindet sich ausgehend mit dem Controller. |
| **Apply-Pipeline** | Geordnete Abfolge `validate → plan → journal → execute → verify → pending-confirm → confirmed` im Agent. |
| **Archived Configuration** | Historische Revision, die nicht mehr `running` oder `confirmed` ist. Sie bleibt für Rollback und Audit erhalten. |
| **Audit-Ereignis** | Unveränderlicher, hash-verketteter Eintrag über eine sicherheits- oder betriebsrelevante Aktion. |
| **base_revision** | Revision, auf der ein Changeset aufbaut. Grundlage des Optimistic Locking. |
| **Bootstrap-Token** | Einmal verwendbares, zeitlich begrenztes Geheimnis für das Agent Enrollment. |
| **Candidate Configuration** | Bearbeitbare, noch nicht angewendete Konfiguration. Sie besteht aus `base_revision` plus Changeset. |
| **Capability** | Vom Agent erkannte Fähigkeit eines Hosts, zum Beispiel „Kernel unterstützt VRF“ oder „FRR bgpd ≥ 8.4 vorhanden“. Capabilities steuern Validierung und UI. |
| **Changeset** | Sammlung zusammengehöriger Änderungen mit Autor, Kommentar und optionaler Ticket-Referenz. |
| **Commit** | Übernahme eines validierten Candidate als neue Revision und Anwendung auf den Router. |
| **Commit Confirmed** | Commit mit Bestätigungsfrist. Ohne Bestätigung rollt der Router lokal und selbstständig auf die letzte `confirmed`-Revision zurück. |
| **Compensation** | Kompensierende Operation, die einen bereits ausgeführten Schritt einer Transaktion rückgängig macht. |
| **Confirmed Configuration** | Letzte ausdrücklich (oder per Commit ohne Confirm-Frist) bestätigte Revision. Auf sie greifen Autonomie und Rollback zurück. |
| **Controller** (`rp-controller`) | Zentrale Management-Komponente (API, UI, Orchestrierung, Benutzer, Historie). Er ist nie am Pakettransport beteiligt. |
| **Customer** | Endkunde eines Tenants (z. B. eines Hostinganbieters). Er besitzt Ressourcen. Siehe [ADR-0023](adr/ADR-0023-resource-ownership-and-tenant-isolation.md). |
| **Data Plane** | Paketweiterleitung. Initial ausschließlich der Linux-Kernel. |
| **Deployment** | Zustellung einer Revision an einen oder mehrere Router als asynchroner Job mit Zustand pro Router. |
| **Drift** | Abweichung des beobachteten Zustands vom Soll, verursacht durch externe Änderungen oder Fehler. |
| **Enrollment** | Erstregistrierung eines Agents beim Controller (Bootstrap-Token, CSR, signiertes Zertifikat). |
| **Feature-Modul** | Gekapselte Netzwerkfunktion mit Schema, Validator, Renderer, Planer und Beobachter. |
| **Helper** (`rp-helper`) | Privilegierter lokaler Dienst, der ausschließlich typisierte, validierte Netzwerkoperationen ausführt. |
| **HA-Gruppe** | Gruppe von Routern, die gemeinsam Dienste hochverfügbar bereitstellen (VRRP, conntrackd, Routing-Zuständigkeit). |
| **Interface Ownership** | Kennzeichnung eines Interfaces als `managed` (die Plattform verwaltet es) oder `external` (wird nur beobachtet, z. B. vom Netzwerkmanager der Distribution verwaltet). |
| **Intent** | Vom Benutzer gewünschter Soll-Zustand (Konfigurationsmodell). |
| **Journal** | Persistentes Write-Ahead-Transaktionsprotokoll des Agents in SQLite. |
| **Local Mode** | Betriebsart des Controllers im Standalone Router: SQLite-Speicher, Verbindung zum lokalen Agent über ein Unix-Socket. |
| **Management Plane** | Verwaltung: UI, API, Controller, Datenbank, Integrationen. |
| **Control Plane** | Routing-Protokolle und Konfigurationsanwendung auf dem Router (Agent, Helper, FRR, keepalived). |
| **Observed State** | Vom Agent gelesener Ist-Zustand des Systems. |
| **Outbox** | Persistente, größenbegrenzte Warteschlange im Agent für Ereignisse, die an den Controller gehen sollen. |
| **PAL** | Platform Abstraction Layer. Er kapselt Distributionsunterschiede. |
| **pending-confirm** | Übergangszustand einer angewendeten, noch nicht bestätigten Revision. |
| **Rendered Artifact** | Aus dem Modell erzeugte Zielkonfiguration, zum Beispiel ein nftables-Ruleset, ein `frr.conf`-Abschnitt, `keepalived.conf` oder eine Netlink-Operationsliste. |
| **Revision** | Unveränderliche, nummerierte Konfigurationsversion pro Router mit Inhalts-Hash (SHA-256 über kanonisches JSON). |
| **Running Configuration** | Zeiger auf die Revision, die aktuell auf dem Router angewendet ist. Sie kann `pending-confirm` oder `confirmed` sein. Analog ist `confirmed` ein Zeiger auf die letzte bestätigte Revision. |
| **Service** | Konkrete Leistung eines Kunden aus einem Produkt (z. B. „BGP-Transit 1 Gbit/s“) mit externer Referenz (z. B. TransFibre-Service-ID). |
| **Site** | Standort (z. B. Rechenzentrum), dem Router zugeordnet sind. |
| **Standalone Router** | Installationsrolle mit lokalem Management und Routing auf einem System. |
| **Tenant** | Oberste Mandanteneinheit. Daten verschiedener Tenants sind strikt getrennt. |
| **Vier-Augen-Prinzip** | Eine Änderung braucht vor dem Commit die Freigabe einer zweiten, berechtigten Person (Rolle `approver`). |
