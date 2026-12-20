# Architecture Decision Records (ADR)

> **Status:** Entwurf (Phase 0). Alle ADRs sind `Proposed`. Es gibt noch keine vom Projektinhaber
> freigegebene Architekturentscheidung.
> **Kanonisches Register:** [DECISIONS.md](../memory/DECISIONS.md) · **Vorlage:** [ADR_TEMPLATE.md](ADR_TEMPLATE.md)

## 1. Zweck

Ein ADR hält **eine** grundlegende Architektur- oder Technologieentscheidung fest: den Kontext, die betrachteten
Alternativen, die vorgeschlagene Entscheidung, ihre Begründung und ihre Folgen. ADRs sind das Gedächtnis des
Projekts für das „Warum“. Sie ermöglichen es späteren Bearbeitern (Menschen, Claude Code, Codex), eine
Entscheidung nachzuvollziehen, statt sie unbemerkt umzustoßen oder erneut zu diskutieren.

Rangfolge bei Widersprüchen: **ADR → [DECISIONS.md](../memory/DECISIONS.md) → Fachdokumente**. Ein Fachdokument,
das einem ADR widerspricht, wird korrigiert (siehe [DECISIONS.md](../memory/DECISIONS.md)).

## 2. Lebenszyklus

| Status | Bedeutung | Wer setzt ihn? |
|---|---|---|
| `Proposed` | Vorgeschlagen. Darf als Planungsgrundlage dienen, ist aber nicht freigegeben. | Autor (Mensch oder Agent) |
| `Accepted` | Vom Projektinhaber ausdrücklich freigegeben. Verbindlich für die Implementierung. | **nur der Projektinhaber** |
| `Rejected` | Geprüft und verworfen. Begründung bleibt im ADR. | Projektinhaber |
| `Deprecated` | Gilt nicht mehr, ohne direkten Nachfolger. | Projektinhaber |
| `Superseded` | Ersetzt durch einen neueren ADR. Kopf enthält „Superseded by ADR-NNNN“. | Projektinhaber |

### Übergangsregeln

```
            ┌──────────► Rejected
Proposed ───┤
            └──────────► Accepted ──┬──► Deprecated
                                    └──► Superseded (durch ADR-NNNN)
```

1. Jeder neue ADR beginnt als `Proposed`.
2. **Nur der Projektinhaber** setzt `Accepted`, `Rejected`, `Deprecated` oder `Superseded`. Agenten
   (Claude Code, Codex) dürfen diese Statuswerte nie selbst setzen.
3. Nicht freigegebene Entscheidungen **bleiben `Proposed`**, auch wenn auf ihrer Basis bereits geplant wird.
   Implementierung auf Basis eines `Proposed`-ADR ist nur im Rahmen einer vom Projektinhaber freigegebenen
   Phase (G-n, siehe [ROADMAP.md](../../ROADMAP.md)) zulässig.
4. Ein `Accepted`-ADR wird inhaltlich nicht mehr umgeschrieben. Änderungen der Entscheidung erfolgen über
   einen **neuen** ADR, der den alten ersetzt (`Superseded`). Erlaubt sind nur redaktionelle Korrekturen
   (Tippfehler, defekte Links) und das Nachtragen von Referenzen.
5. Ein `Proposed`-ADR darf bis zur Freigabe überarbeitet werden. Wesentliche Änderungen werden im Abschnitt
   „Offene Punkte“ bzw. in der Commit-Message begründet.
6. Abgelöste ADRs werden nie gelöscht und ihre Nummer wird nie wiederverwendet (C-004).

## 3. Wann braucht man einen ADR?

Ein ADR ist **erforderlich**, wenn eine Entscheidung

- eine Technologie, Bibliothek mit Architekturwirkung, ein Protokoll oder ein Datenformat festlegt oder ersetzt,
- Vertrauensgrenzen (TB1–TB4, [SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md)), Privilegien
  oder kryptografische Verfahren verändert,
- ein Leitprinzip P1–P8 aus [SYSTEM_ARCHITECTURE.md](../architecture/SYSTEM_ARCHITECTURE.md) berührt,
- die Persistenz, das Konfigurationsmodell, die Agent-API oder die öffentliche REST-API inkompatibel verändert,
- einen neuen Prozess, Dienst oder eine neue Installationsrolle einführt,
- Lizenz- oder Distributionsfragen betrifft (z. B. Einbindung einer GPL-Komponente),
- eine offene Frage aus [OPEN_QUESTIONS.md](../memory/OPEN_QUESTIONS.md) beantwortet, deren Antwort Architekturwirkung hat.

**Kein** ADR ist nötig für Implementierungsdetails innerhalb eines Pakets, Refactorings ohne Schnittstellenänderung,
Abhängigkeits-Updates ohne Lizenz- oder Architekturwirkung und reine Dokumentationsänderungen.

## 4. Nummerierung und Dateinamen

- Format: `ADR-NNNN-<kurzer-englischer-slug>.md`, vierstellige, fortlaufende Nummer, Slug in Kleinbuchstaben mit Bindestrichen.
- Die nächste freie Nummer ist die höchste vorhandene Nummer + 1 (derzeit **ADR-0025**).
- Titel im Dokument: `# ADR-NNNN: <Titel>`.
- Nummern werden nie wiederverwendet, auch nicht für `Rejected`-ADRs.

## 5. Prozess

1. ADR aus [ADR_TEMPLATE.md](ADR_TEMPLATE.md) anlegen, Status `Proposed`, alle Pflichtabschnitte ausfüllen.
2. Pull Request mit dem Label `adr` öffnen (Workflow: [GIT_WORKFLOW.md](../development/GIT_WORKFLOW.md)).
   Ein ADR-PR enthält keinen Produktivcode.
3. Review: mindestens ein technisches Review. Bei Sicherheitswirkung zusätzlich Prüfung gegen
   [THREAT_MODEL.md](../security/THREAT_MODEL.md), bei Lizenzwirkung gegen [LICENSING.md](../development/LICENSING.md).
4. **Im selben Commit** wird die Zeile in [DECISIONS.md](../memory/DECISIONS.md) angelegt bzw. aktualisiert und
   der Index unten gepflegt. Wird eine offene Frage geklärt, wird sie in
   [OPEN_QUESTIONS.md](../memory/OPEN_QUESTIONS.md) als `Geklärt` markiert und verlinkt.
5. Freigabe durch den Projektinhaber setzt `Accepted` (oder `Rejected`). Statusänderung in ADR, Index und
   [DECISIONS.md](../memory/DECISIONS.md) erfolgt in einem Commit.
6. Betroffene Fachdokumente werden angepasst; [PROJECT_STATUS.md](../PROJECT_STATUS.md) wird aktualisiert.

## 6. Index

Stand 2026-12-20. Alle Entscheider-Felder: Projektinhaber (ausstehend).

| Nr. | Titel | Status | Datei |
|---|---|---|---|
| ADR-0001 | Modulares Monorepository | Proposed | [ADR-0001-modular-monorepo.md](ADR-0001-modular-monorepo.md) |
| ADR-0002 | Go für Controller, Agent, Helper und CLI | Proposed | [ADR-0002-go-backend-and-agent.md](ADR-0002-go-backend-and-agent.md) |
| ADR-0003 | Linux-Kernel als initiale Data Plane | Proposed | [ADR-0003-linux-kernel-data-plane.md](ADR-0003-linux-kernel-data-plane.md) |
| ADR-0004 | FRRouting als Routing Engine | Proposed | [ADR-0004-frrouting-routing-engine.md](ADR-0004-frrouting-routing-engine.md) |
| ADR-0005 | nftables als Firewall- und NAT-Engine | Proposed | [ADR-0005-nftables-firewall-engine.md](ADR-0005-nftables-firewall-engine.md) |
| ADR-0006 | Netlink für die Netzwerkverwaltung | Proposed | [ADR-0006-netlink-network-management.md](ADR-0006-netlink-network-management.md) |
| ADR-0007 | Platform Abstraction Layer mit Capability-Modell | Proposed | [ADR-0007-platform-abstraction.md](ADR-0007-platform-abstraction.md) |
| ADR-0008 | Controller-Agent-Architektur mit agent-initiierter Verbindung | Proposed | [ADR-0008-controller-agent-architecture.md](ADR-0008-controller-agent-architecture.md) |
| ADR-0009 | gRPC über mTLS zwischen Agent und Controller, Unix-Socket-IPC zum Helper | Proposed | [ADR-0009-grpc-mtls.md](ADR-0009-grpc-mtls.md) |
| ADR-0010 | PostgreSQL für den Controller, SQLite für Agent und Standalone | Proposed | [ADR-0010-postgresql-and-sqlite.md](ADR-0010-postgresql-and-sqlite.md) |
| ADR-0011 | Deklaratives, typisiertes und versioniertes Konfigurationsmodell | Proposed | [ADR-0011-declarative-configuration-model.md](ADR-0011-declarative-configuration-model.md) |
| ADR-0012 | Commit Confirmed und Rollback lokal im Agent | Proposed | [ADR-0012-commit-confirmed-and-rollback.md](ADR-0012-commit-confirmed-and-rollback.md) |
| ADR-0013 | Privilege Separation zwischen Agent und Helper | Proposed | [ADR-0013-privilege-separation.md](ADR-0013-privilege-separation.md) |
| ADR-0014 | React und TypeScript für das Webinterface | Proposed | [ADR-0014-react-typescript-frontend.md](ADR-0014-react-typescript-frontend.md) |
| ADR-0015 | keepalived für VRRP und conntrackd für Zustandssynchronisierung | Proposed | [ADR-0015-keepalived-conntrackd.md](ADR-0015-keepalived-conntrackd.md) |
| ADR-0016 | Native systemd-Dienste statt privilegierter Container auf Routern | Proposed | [ADR-0016-native-router-services.md](ADR-0016-native-router-services.md) |
| ADR-0017 | Versionierung der REST-API | Proposed | [ADR-0017-api-versioning.md](ADR-0017-api-versioning.md) |
| ADR-0018 | Secrets Management | Proposed | [ADR-0018-secrets-management.md](ADR-0018-secrets-management.md) |
| ADR-0019 | Monitoring, Metrikspeicher und Logs | Proposed | [ADR-0019-monitoring-and-metrics-storage.md](ADR-0019-monitoring-and-metrics-storage.md) |
| ADR-0020 | Pakete, Repositories und signierte Updates | Proposed | [ADR-0020-packages-and-signed-updates.md](ADR-0020-packages-and-signed-updates.md) |
| ADR-0021 | Integration von TransFibre-Panel und NetBox | Proposed | [ADR-0021-transfibre-and-netbox-integration.md](ADR-0021-transfibre-and-netbox-integration.md) |
| ADR-0022 | Agentenbasierte Persistenz der Konfiguration | Proposed | [ADR-0022-agent-based-configuration-persistence.md](ADR-0022-agent-based-configuration-persistence.md) |
| ADR-0023 | Ressourcenbesitz und Mandantentrennung | Proposed | [ADR-0023-resource-ownership-and-tenant-isolation.md](ADR-0023-resource-ownership-and-tenant-isolation.md) |
| ADR-0024 | Projektlizenz und Third-Party-Compliance | Proposed | [ADR-0024-licensing-and-third-party-compliance.md](ADR-0024-licensing-and-third-party-compliance.md) |

Die Kurzfassungen der Entscheidungen stehen in [DECISIONS.md](../memory/DECISIONS.md). Die Titel entsprechen den
Überschriften der ADRs; bei Abweichung ist die Überschrift im ADR maßgeblich.
