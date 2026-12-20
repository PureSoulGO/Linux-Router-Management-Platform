# Autorisierung

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md) (Proposed).
> **Maßgebliche Quellen:** [DECISIONS.md](../memory/DECISIONS.md) (C-012), [REQUIREMENTS.md](../REQUIREMENTS.md) (REQ-IAM-001 … REQ-IAM-004, REQ-API-003, REQ-INT-004),
> [THREAT_MODEL.md](THREAT_MODEL.md) (TM-002, TM-013, TM-060 … TM-063, TM-074, TM-120).
> **Umsetzung:** M-1.4 (Modell, Rollen, Tenant-Filter), M-6.1 (ressourcenbezogene Scopes vollständig, Vier-Augen).

## 1. Modell

Autorisierung folgt **Default-Deny**: Ohne ausdrücklich gewährte Berechtigung ist jede Aktion verboten.

```
Berechtigung = Subjekt × Rolle × Scope
Subjekt  = Benutzer | Service-Account | API-Token (eingeschränkt auf seine Scopes)
Rolle    = eine der 8 Rollen (C-012) → Menge von Aktionen je Funktionsbereich
Scope    = tenant | site | router | ha_group | customer_network | feature (hierarchisch, siehe 3)
```

Ein Subjekt kann mehrere **Rollenzuweisungen** (`role_binding`) besitzen, jeweils mit eigenem Scope. Die effektiven Rechte
für eine Ressource sind die Vereinigung aller Zuweisungen, deren Scope die Ressource umfasst. Verbote („deny"-Regeln) gibt
es bewusst nicht – sie machen das Modell schwer prüfbar; Einschränkung erfolgt über enge Scopes.

Aktionen werden als `<bereich>:<verb>` modelliert, z. B. `config:write`. Verben:

| Verb | Bedeutung |
|---|---|
| `read` (L) | Lesen, einschließlich Diffs, Status, Historie. Secrets bleiben maskiert. |
| `write` (S) | Candidate bzw. Objekt ändern, Changeset anlegen, Dry Run |
| `commit` (C) | Commit, Commit Confirmed, Confirm, Rollback, Deployment starten |
| `approve` (F) | Change Request freigeben oder ablehnen (Vier-Augen) |

## 2. Rollen und Rollenmatrix

Legende: **L** Lesen · **S** Schreiben · **C** Commit · **F** Freigeben · **–** kein Zugriff · **(e)** nur eigene Objekte bzw.
eigener Kundenbereich · **(m)** maskiert/aggregiert.

| Funktionsbereich | super_admin | network_admin | network_engineer | approver | support | monitoring | api_service | customer |
|---|---|---|---|---|---|---|---|---|
| Router-Inventar, Standorte, Gruppen | L S | L S | L | L | L | L | L | – |
| Enrollment, Agent-Revocation, PKI | L S C | L S C | L | L | – | – | – | – |
| Netzwerkkonfiguration (Interfaces, VLAN, Routing, Tunnel) | L S C F | L S C F | L S C¹ | L F | L | – | L S C² | L(e) |
| Kritische Änderungsklassen ([OQ-023](../memory/OPEN_QUESTIONS.md#oq-023)): Management-Interface, BGP-Export-Policies, Firewall-Default-Policies, HA-Gruppen | L S C F | L S C F | L S³ | L F | L | – | – | – |
| Firewall und NAT | L S C F | L S C F | L S C¹ | L F | L | – | L S C² | L S(e)⁴ |
| HA (VRRP, conntrackd), geplanter Failover | L S C F | L S C F | L S³ | L F | L | – | – | – |
| Commit Confirmed, Confirm, Rollback | C | C | C¹ | – | – | – | C² | – |
| Change Requests, Zeitpläne, Wartungsfenster | L S F | L S F | L S | L F | L | – | L S | – |
| Monitoring, Metriken, Live-Daten | L | L | L | L | L | L | L | L(e) |
| Drift, Diagnostics (lesende Werkzeuge) | L S | L S | L S | L | L S⁵ | L | – | – |
| Audit-Log | L | L(e-Tenant) | L(e) | L | L(e) | – | – | – |
| Backups (auslösen, wiederherstellen) | L S C | L S C | L | L | – | – | – | – |
| Software-Updates | L S C | L S C | L | L F | – | – | – | – |
| Benutzer, Rollenzuweisungen | L S | L S⁶ | – | – | L(m) | – | – | – |
| Eigene API-Tokens | L S | L S | L S | L S | L S | L S | – | L S(e)⁷ |
| Service-Accounts und deren Tokens | L S | L S⁶ | – | – | – | – | – | – |
| Tenants, Kunden, Ressourcenbesitz | L S | L S(e-Tenant) | L | L | L | – | L S² | L(e) |
| Integrationen (TransFibre, NetBox, Webhooks, S3) | L S | L S | L | L | – | – | – | – |
| Secrets im Klartext anzeigen | S⁸ | S⁸ | – | – | – | – | – | – |
| Sicherheitseinstellungen (2FA-Pflicht, Allowlists, Vier-Augen-Regeln) | L S | L | – | L | – | – | – | – |

Fußnoten:
1. Nur außerhalb der kritischen Änderungsklassen und nur, wenn für den Scope kein Vier-Augen-Prinzip aktiv ist.
2. Nur für Ressourcen, deren `managed_by` dem Service-Account entspricht (z. B. von TransFibre bereitgestellte Kunden-Services), und nur über die Produkt-Endpunkte ([TRANSFIBRE_INTEGRATION.md](../api/TRANSFIBRE_INTEGRATION.md)). Keine Änderung an Management-Interfaces, globalen Policies, Benutzern, PKI.
3. Darf vorbereiten (Changeset), Commit nur nach Freigabe.
4. Nur Kunden-Firewall-Regeln im eigenen `customer_network`, innerhalb der vom Betreiber vorgegebenen Grenzen; Commit über Self-Service-Endpunkt, der automatisch Commit Confirmed und Validierung erzwingt (Phase 7, Vorschlag).
5. Ausschließlich vordefinierte, lesende Diagnosewerkzeuge (Ping, Traceroute, Abfragen) – keine Shell ([PRIVILEGE_SEPARATION.md](PRIVILEGE_SEPARATION.md)).
6. Nicht für die Rolle `super_admin` und nicht über den eigenen Tenant hinaus; keine Selbst-Erhöhung.
7. Nur mit `customer`-Scopes.
8. Mit Re-Authentisierung und Audit-Ereignis ([AUTHENTICATION.md](AUTHENTICATION.md), [SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md)).

**Rollenzweck in Kürze:**

| Rolle | Zweck |
|---|---|
| `super_admin` | Plattformweite Verwaltung inkl. Benutzer, Sicherheitseinstellungen, Tenants. Wenige, persönliche Konten mit Pflicht-2FA. |
| `network_admin` | Volle Netzwerkverantwortung im zugewiesenen Scope, inkl. Freigaben und Updates. |
| `network_engineer` | Tägliche Netzwerkarbeit; kritische Änderungen nur mit Freigabe. |
| `approver` | Prüft und gibt Change Requests frei; ändert selbst nichts. |
| `support` | Lesender Zugriff zur Fehleranalyse, lesende Diagnosewerkzeuge. |
| `monitoring` | Nur Metriken und Status (z. B. für NOC-Dashboards). |
| `api_service` | Maschinenkonto für Integrationen, nur per API-Token, eng gescopt. |
| `customer` | Endkunde: sieht ausschließlich eigene Services, Netze, Statistiken. |

Die genaue Aktionsliste pro Rolle wird in M-1.4 als maschinenlesbare Policy-Tabelle im Code gepflegt (`internal/authz/`)
und aus ihr wird diese Matrix generiert bzw. gegen sie getestet.

## 3. Scopes

| Scope | Umfasst | Beispiel |
|---|---|---|
| `tenant` | Alle Ressourcen eines Mandanten | `tenant:3f2a…` |
| `site` | Alle Router und HA-Gruppen eines Standorts | `site:dc1` |
| `router` | Ein Router und seine Konfiguration | `router:7c1e…` |
| `ha_group` | Alle Mitglieder einer HA-Gruppe und deren HA-Objekte | `ha_group:edge-pair-1` |
| `customer_network` | Kundenspezifische Objekte (Präfixe, VLAN, Tunnel, Firewall-Regeln eines Kunden) | `customer_network:c-1042` |
| `feature` | Funktionsbereich innerhalb eines anderen Scopes | `feature:firewall` |

Hierarchie: `tenant ⊃ site ⊃ (ha_group, router) ⊃ customer_network`. `feature` ist orthogonal und schränkt einen anderen
Scope weiter ein (z. B. `network_engineer` auf `site:dc1` + `feature:firewall`). Jede Zuweisung liegt innerhalb **genau eines**
Tenants; tenantübergreifende Rechte haben nur `super_admin`-Zuweisungen mit Scope „global".

## 4. API-Token-Scopes

Token-Scopes begrenzen, was ein Token **höchstens** darf; die effektiven Rechte sind immer die Schnittmenge mit den Rechten
des Besitzers (TM-013). Format `<ressource>:<verb>`; zusätzlich optional eine Ressourcenbeschränkung (z. B. nur `site:dc1`).

| Token-Scope | Erlaubt |
|---|---|
| `routers:read` | Router, Status, Capabilities lesen |
| `routers:write` | Router-Metadaten ändern, Enrollment-Token erzeugen |
| `config:read` | Revisionen, Candidates, Diffs lesen (Secrets maskiert) |
| `config:write` | Candidates/Changesets bearbeiten, Validierung, Dry Run |
| `config:commit` | Commit, Confirm, Rollback, Deployments |
| `changes:read` / `changes:write` / `changes:approve` | Change Requests lesen, anlegen, freigeben |
| `metrics:read` | Metriken und Live-Daten |
| `audit:read` | Audit-Log lesen |
| `backups:read` / `backups:write` | Backups auflisten bzw. auslösen/wiederherstellen |
| `customers:read` / `customers:write` | Kunden, Services, Ressourcenbesitz |
| `ipam:read` / `ipam:write` | IPAM-Objekte |
| `webhooks:write` | Webhook-Abonnements verwalten |
| `tokens:write` | eigene Tokens rotieren |
| `users:read` / `users:write` | Benutzerverwaltung (nur für Besitzer mit entsprechender Rolle) |

Nicht per Token vergebbar (Vorschlag): Änderungen an Sicherheitseinstellungen, Vergabe von `super_admin`, Klartextanzeige von
Secrets. Der vollständige Katalog wird in der OpenAPI-Spezifikation je Endpunkt annotiert ([API_DESIGN.md](../api/API_DESIGN.md)).

## 5. Mandantentrennung und Kundensicht

Grundlage: [ADR-0023](../adr/ADR-0023-resource-ownership-and-tenant-isolation.md). Das genaue Mandantenmodell (Hoster als Tenant,
Endkunden als `customer`-Objekte oder eigene Tenants) ist offen: [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014).

Regeln:

1. Jede persistente Ressource trägt `tenant_id` (nicht null) und – sofern kundenbezogen – `customer_id`.
2. Der Tenant-Kontext stammt **ausschließlich** aus dem authentifizierten Subjekt, nie aus Request-Parametern oder Headern.
3. Fremde Ressourcen liefern `404` (nicht `403`), um ihre Existenz nicht preiszugeben.
4. **Referenzprüfung:** Eine Konfiguration darf nur Objekte desselben Tenants referenzieren; kundenbezogene Objekte nur solche
   desselben Kunden oder ausdrücklich als „geteilt" markierte Betreiberobjekte (z. B. Upstream-Policy). Der Validator meldet
   Verstöße als `config.validation.reference_forbidden` (TM-061).
5. Präfixe und ASNs in Kundenkonfigurationen müssen dem Kunden laut IPAM/Ressourcenbesitz zugeordnet sein (TM-121).
6. **Kundensicht:** Ein `customer` sieht ausschließlich seine Services, deren Status, Statistiken und erlaubte Self-Service-Objekte.
   Router-Namen, Management-Adressen, andere Kunden auf demselben Router, globale Policies und Audit-Einträge des Betreibers
   sind unsichtbar. Metriken werden serverseitig auf die Labels des Kunden gefiltert.
7. Suche, Aggregationen, Exporte, WebSocket-Abonnements und Webhooks unterliegen denselben Filtern (TM-062).

## 6. Vier-Augen-Prinzip ([OQ-023](../memory/OPEN_QUESTIONS.md#oq-023))

Optional pro Tenant/Scope aktivierbar (REQ-IAM-004). Vorschlag für Änderungsklassen, die standardmäßig eine Freigabe
erfordern: Management-Interface und -Zugang, BGP-Export-Policies, Firewall-Default-Policies, HA-Gruppen, Benutzer und Rollen.
Zusätzlich vorgeschlagen: Änderungen, die mehr als N Router gleichzeitig betreffen (TM-020), und Änderungen an
Sicherheitseinstellungen (TM-075).

Ablauf: Change Request `draft → submitted → approved | rejected → scheduled → deploying → completed | failed | cancelled`.

Regeln:

| Regel | Durchsetzung |
|---|---|
| **Niemand gibt eigene Änderungen frei.** | Der Freigebende darf weder Ersteller noch Bearbeiter irgendeines Changesets im Change Request sein. Gilt auch für `super_admin`. |
| Freigabe bezieht sich auf einen festen Inhalt | Die Freigabe speichert den Hash des Changesets; jede spätere Änderung setzt den Status auf `draft` zurück. |
| `base_revision` muss beim Deployment noch passen | Sonst Status `conflict`, erneute Freigabe nötig. |
| Freigebender braucht `approve` im Scope **aller** betroffenen Ressourcen | Prüfung serverseitig je Ressource. |
| Service-Accounts geben nicht frei | `api_service` hat kein `approve`. |
| Notfall | Ein „Emergency Change" ohne vorherige Freigabe ist nur für `super_admin` möglich, erfordert Begründung, wird hervorgehoben auditiert und muss nachträglich bestätigt werden (Vorschlag). |
| Lokaler Notfallzugang | Lokale Commits über `rpctl` umgehen den Controller-Workflow zwangsläufig; sie werden als Drift und Break-Glass-Ereignis gemeldet ([AUTHENTICATION.md](AUTHENTICATION.md)). |

## 7. Durchsetzungspunkte

| Ebene | Aufgabe | Hinweis |
|---|---|---|
| 1. API-Middleware | Authentifizierung, Token-Scope-Prüfung je Endpunkt (aus OpenAPI-Annotation), Management-IP-Allowlist, Rate Limits, CSRF | Grobe Prüfung; ein fehlender Scope-Eintrag im Endpunkt bricht den Build (Default-Deny). |
| 2. Service-Layer | Fachliche Autorisierung je Ressource und Aktion (`authz.Check(subject, action, resource)`), Tenant-Kontext, Vier-Augen-Regeln, Referenzprüfung | **Maßgebliche** Ebene. Jede Service-Methode erhält den Subjektkontext; es gibt keine Service-Methode ohne Autorisierung. |
| 3. Datenzugriff | Repository-Funktionen verlangen `tenant_id` als Pflichtparameter; Abfragen ohne Tenant-Filter sind nur in explizit gekennzeichneten Systemjobs zulässig | Statische Prüfung (Lint-Regel) in M-1.4 (Vorschlag). |
| 4. PostgreSQL Row-Level Security | Defense-in-Depth: RLS-Policies auf `tenant_id`, Tenant über `SET LOCAL` pro Transaktion | Vorschlag; im Standalone (SQLite) nicht verfügbar – dort gibt es typischerweise nur einen Tenant. |
| 5. Agent-API (TB2) | Jeder RPC nur für die Router-ID aus dem Client-Zertifikat | TM-002, [AGENT_SECURITY.md](AGENT_SECURITY.md) |
| 6. Agent lokal (TB4) | `rp-admin`-Gruppe für Schreibzugriff, lesend optional für weitere Gruppe (Vorschlag `rp-viewer`) | [PRIVILEGE_SEPARATION.md](PRIVILEGE_SEPARATION.md) |

Autorisierungsentscheidungen mit Ergebnis „verweigert" werden als Audit-Ereignis (Kategorie `authz`) erfasst, mit
Rate-Limit gegen Log-Flutung.

## 8. Tests für Autorisierung

| Test | Art | Ziel |
|---|---|---|
| Rollenmatrix-Test: für jede Rolle × jeden Endpunkt erwarteter Status (200/403/404) | API, tabellengetrieben, generiert aus der Policy-Tabelle | Matrix und Implementierung stimmen überein |
| Cross-Tenant-Test: zwei Tenants mit identischen Objekten, jeder Endpunkt mit fremden IDs | API | Kein IDOR (TM-060) |
| Cross-Customer-Referenzen in Konfigurationen | Unit (Validator) | TM-061 |
| Token-Scope-Schnittmenge: Token mit breitem Scope, Besitzer mit engen Rechten | API | TM-013 |
| Vier-Augen: Ersteller/Bearbeiter versucht Freigabe; Änderung nach Freigabe | API | „Niemand gibt eigene Änderungen frei" |
| Endpunkt ohne Scope-Annotation | Build-/Lint-Prüfung | Default-Deny |
| RLS: direkte SQL-Abfrage mit falschem Tenant-Kontext | Integration (PostgreSQL) | Defense-in-Depth wirksam |
| WebSocket-/Such-/Export-Filter | API | TM-062 |
| Agent-RPC mit fremder Router-ID | Integration (gRPC) | TM-002 |

Diese Tests sind Teil der Definition of Done für jeden neuen Endpunkt ([DEFINITION_OF_DONE.md](../development/DEFINITION_OF_DONE.md)).
