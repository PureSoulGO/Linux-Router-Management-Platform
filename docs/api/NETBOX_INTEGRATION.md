# NetBox-Integration und IPAM-Autorität

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0021](../adr/ADR-0021-transfibre-and-netbox-integration.md) (Proposed).
> Umsetzung in Phase 7, Meilenstein M-7.1 (IPAM & NetBox). Die Grundsatzfrage der IPAM-Autorität ist offen
> ([OQ-009](../memory/OPEN_QUESTIONS.md#oq-009)); dieses Dokument beschreibt den **Vorschlag**.
> NetBox-API-Details (Recherchestand 2026-12, nicht verifiziert) sind gegen die eingesetzte NetBox-Version zu prüfen:
> https://netboxlabs.com/docs/netbox/ bzw. https://github.com/netbox-community/netbox.

Abgedeckte Anforderungen: REQ-INT-005, REQ-INT-006, REQ-GEN-003, REQ-ARCH-006, REQ-SEC-012, REQ-SEC-013
([REQUIREMENTS.md](../REQUIREMENTS.md)).

---

## 1. Grundsätze

| # | Grundsatz |
|---|---|
| N1 | **Interne IPAM ist der Default.** Ohne konfiguriertes NetBox ist die Plattform für alle Pools autoritativ (REQ-INT-006). NetBox ist optional. |
| N2 | **Pro Präfix-Pool genau eine Autorität** (Vorschlag zu [OQ-009](../memory/OPEN_QUESTIONS.md#oq-009)). Jeder Pool trägt `authority = internal` oder `authority = netbox`. Es gibt keine geteilte Schreibhoheit und keine Mehrmaster-Synchronisation. |
| N3 | **Konfiguration bleibt Quelle der Router-Wahrheit.** NetBox liefert Adressen und Inventardaten; was auf einem Router konfiguriert ist, bestimmt weiterhin das Konfigurationsmodell mit Revisionen ([ADR-0011](../adr/ADR-0011-declarative-configuration-model.md)). Ein Import aus NetBox ändert nie direkt einen Router. |
| N4 | **Ausfall blockiert kein Routing.** NetBox ist Management Plane; sein Ausfall betrifft nur neue Zuweisungen aus NetBox-Pools (Abschnitt 8). |
| N5 | **Minimale Rechte, nachvollziehbare Änderungen.** Das NetBox-Token hat nur die nötigen Objektrechte; jede Schreiboperation in NetBox wird in der Plattform auditiert und in NetBox mit einem erkennbaren Changelog-Kommentar bzw. Tag versehen. |

## 2. Autoritätsmodell

| Pool-Autorität | Wer vergibt Adressen? | Plattform darf | NetBox darf |
|---|---|---|---|
| `internal` | Plattform-IPAM (`POST /api/v1/ipam/pools/{id}/allocate`) | anlegen, zuweisen, freigeben; optional nach NetBox **exportieren** (spiegeln) | nur lesend gespiegelte Daten zeigen; Änderungen in NetBox an gespiegelten Objekten werden beim Abgleich als Konflikt gemeldet |
| `netbox` | NetBox (Plattform reserviert über die NetBox-API, z. B. „available-ips"/„available-prefixes" eines Präfixes) | Zuweisungen **anfordern** und importieren; keine lokale Vergabe | maßgeblich; Plattform importiert |

- Die Autorität wird pro Pool beim Anlegen festgelegt. Ein Wechsel ist eine bewusste Migrationsaktion
  (`network_admin`, Vier-Augen empfohlen, auditiert) mit vorherigem Vollabgleich; während der Migration ist der Pool gesperrt.
- Zuweisungen an Router-Interfaces, die **nicht** aus einem Pool stammen (z. B. manuell konfigurierte Transfernetze), werden
  als `unmanaged` geführt und nur exportiert, wenn der Betreiber das konfiguriert.
- Pools mit Autorität `netbox` werden durch einen Selektor definiert (z. B. NetBox-Präfix-ID oder Tag + VRF), nicht durch
  kopierte Adressbereiche.

## 3. Synchronisationsrichtungen

| Richtung | Objekte | Auslöser | Bemerkung |
|---|---|---|---|
| **Import NetBox → Plattform** | Sites, Präfixe/Pools mit Autorität `netbox`, IP-Adressen in diesen Pools, VRFs, ASNs, optional Devices (zur Vorbelegung des Inventars) | periodisch + Webhook-Hinweis (optional) + manuell | Import schreibt in die Plattform-Datenbank (IPAM, Inventar-Metadaten), **nie** in Router-Konfigurationen. Neue Router werden nicht durch Import angelegt, nur als „Vorschlag" angezeigt. |
| **Export Plattform → NetBox** | Devices (Router), Interfaces, IP-Adressen an Interfaces, Präfixe aus internen Pools, Zuordnung zu Site/VRF | nach `confirmed` einer Revision (ereignisgetrieben) + periodisch | Export spiegelt den **bestätigten** Soll-Zustand, nicht Candidates und nicht dynamische Daten (keine BGP-RIB, keine ARP/ND-Einträge). |

Konfigurierbar pro Objekttyp: `off`, `import`, `export`. Für jeden Objekttyp ist höchstens eine Richtung aktiv
(Ausnahme Sites: Import als Default, Export abschaltbar).

## 4. Objektabbildung

| Plattform | NetBox (Recherchestand 2026-12, nicht verifiziert) | Schlüssel für Zuordnung | Richtung (Default) | Hinweise |
|---|---|---|---|---|
| Site | `dcim.Site` | NetBox-ID in `external_refs` (`system="netbox"`), Fallback Slug | Import | Name/Slug, Region optional |
| Router | `dcim.Device` (Rolle konfigurierbar, z. B. „router") | NetBox-ID; bei Erstabgleich Name + Site | Export | Plattform setzt Name, Site, Platform (OS), Status, Serien-/Asset-Feld nur wenn bekannt; Custom Field `rp_router_id` (UUID) |
| Interface | `dcim.Interface` bzw. `virtualization.VMInterface` bei virtuellen Routern | (Device, Name) | Export | Typ, MTU, Beschreibung, Enabled, Parent/LAG/Bridge, VLAN-Modus; nur `managed`-Interfaces standardmäßig, `external` optional |
| Prefix / Pool | `ipam.Prefix` (+ optional `ipam.IPRange`) | NetBox-ID | Import bei `authority=netbox`, Export bei `internal` | Status, VRF, Site, Tenant-Zuordnung über Tag/Custom Field |
| IP-Adresse | `ipam.IPAddress` | NetBox-ID; Erstabgleich (VRF, Adresse/Präfixlänge) | richtet sich nach Pool-Autorität | Zuordnung zu Interface; Rolle (z. B. VIP für VRRP) |
| VRF | `ipam.VRF` | NetBox-ID; Fallback Name + RD | Import | Plattform-VRF referenziert NetBox-VRF; Route Distinguisher nur als Metadatum |
| ASN | `ipam.ASN` | NetBox-ID; Fallback ASN-Wert | Import | Für Validierung von BGP-Konfigurationen (eigene ASNs, Kunden-ASNs); nie automatisch in BGP-Konfiguration übernommen |
| Kunde/Tenant | `tenancy.Tenant` | NetBox-ID | optional Import | Abbildung auf Plattform-`customer` nur mit expliziter Zuordnung ([OQ-014](../memory/OPEN_QUESTIONS.md#oq-014)) |

Von der Plattform angelegte NetBox-Objekte erhalten einen Tag (Vorschlag `router-platform-managed`) und das Custom Field
`rp_owner`. Die Plattform ändert oder löscht in NetBox **nur** Objekte mit diesem Tag.

## 5. Konfliktbehandlung

| Konflikt | Verhalten (Vorschlag) |
|---|---|
| Adresse in einem `netbox`-Pool ist in NetBox bereits vergeben, Plattform möchte sie nutzen | Plattform fordert immer über die Verfügbarkeits-Abfrage an; Kollision bei der Reservierung (Race) → erneute Anforderung, nach 3 Versuchen `409 ipam.overlap` |
| Gespiegeltes Objekt (Export) wurde in NetBox manuell geändert | Plattform überschreibt **nicht** automatisch; Konflikt erscheint in der Abgleichsansicht mit Optionen „Plattformstand erneut exportieren" oder „Objekt aus Spiegelung lösen" |
| Importiertes Objekt (z. B. Präfix) wurde in NetBox gelöscht, ist aber in Router-Konfigurationen referenziert | Plattform markiert Zuweisungen als `orphaned`, ändert keine Router-Konfiguration und erzeugt einen Alarm; Freigabe neuer Adressen aus dem Pool wird gesperrt |
| Gleiche Adresse doppelt (verschiedene Objekte, gleicher VRF) | Abgleich meldet `ipam.overlap`; keine automatische Auflösung |
| Objekt ohne Plattform-Tag soll geändert werden | Verboten; Abgleich meldet nur |
| Schema-/Versionsunterschiede der NetBox-API | Integration prüft die NetBox-Version beim Verbindungstest gegen eine Liste getesteter Versionen (erst nach tatsächlichem Test befüllt, C-006) und meldet `integration.version_untested` als Warnung |

Konflikte werden nie still gelöst; sie erscheinen unter IPAM → Abgleich ([UX_SPECIFICATION.md](../frontend/UX_SPECIFICATION.md))
und als Ereignis `ipam.conflict_detected`.

## 6. Reconciliation-Intervalle

| Vorgang | Intervall (Vorschlag) | Bemerkung |
|---|---|---|
| Ereignisgetriebener Export | unmittelbar nach `config.confirmed` (Warteschlange, entkoppelt) | Fehlschläge mit Backoff wiederholen; blockiert nie einen Commit |
| Inkrementeller Import | alle 5 min | über `last_updated`-Filter der NetBox-API (Recherchestand, nicht verifiziert) |
| Vollabgleich (beide Richtungen, nur Vergleich + Konfliktliste) | täglich und manuell | erkennt Löschungen und manuelle Änderungen |
| Verbindungs-/Rechteprüfung | alle 15 min | prüft Erreichbarkeit und Token-Rechte, Status in UI |
| NetBox-Webhooks (optional) | ereignisgetrieben | nur als Auslöser für einen gezielten Import; Inhalte werden nicht ungeprüft übernommen; Signaturprüfung (NetBox unterstützt HMAC-signierte Webhooks, Recherchestand, nicht verifiziert) |

Rate-Limit für Aufrufe an NetBox konfigurierbar (Vorschlag 10 Requests/s), Pagination über die NetBox-API.

## 7. Rechte des NetBox-Tokens

Minimalprinzip; Vorschlag für die NetBox-Berechtigungen des Integrationsbenutzers (NetBox Object Permissions):

| Objekttyp | Rechte bei Import-only | zusätzlich bei Export |
|---|---|---|
| `dcim.site` | view | – |
| `dcim.device`, `dcim.interface` | view | add, change, delete – eingeschränkt per Constraint auf Tag `router-platform-managed` |
| `ipam.prefix` | view | add/change nur für Präfixe interner Pools (Tag-Constraint) |
| `ipam.ipaddress` | view; add (Reservierung in `netbox`-Pools) | change/delete nur mit Tag-Constraint |
| `ipam.vrf`, `ipam.asn`, `tenancy.tenant` | view | – |
| `extras.tag`, Custom Fields | view | – (Tag und Custom Fields legt der NetBox-Administrator einmalig an) |

- Kein Admin-/Superuser-Token, kein Zugriff auf Benutzer, Secrets oder Konfigurationskontexte von NetBox.
- Token in der Plattform als Secret verschlüsselt gespeichert und maskiert ([SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md)).
- Die NetBox-URL unterliegt dem SSRF-Schutz ([API_DESIGN.md](API_DESIGN.md) Abschnitt 13.4); NetBox steht typischerweise in
  einem internen Netz, daher ist die ausdrückliche Freigabe des Zielpräfixes durch `super_admin` vorgesehen. Nur HTTPS mit
  Zertifikatsprüfung (eigene CA hinterlegbar).
- Einrichtung und Änderung der Integration: Rolle `network_admin` oder `super_admin`, auditiert.

## 8. Ausfallverhalten

| Situation | Auswirkung | Nicht betroffen |
|---|---|---|
| NetBox nicht erreichbar | Neue Zuweisungen aus `netbox`-Pools schlagen fehl (`503 integration.upstream_unavailable`, `retryable: true`); Provisionierungen, die solche Zuweisungen brauchen, warten bzw. scheitern sichtbar; Export-Warteschlange staut (begrenzt, Vorschlag 10 000 Einträge, danach Vollabgleich nötig) | Routing und alle Router (NetBox ist nie im Datenpfad); Commits ohne NetBox-Zuweisungen; interne Pools; bereits zugewiesene Adressen |
| NetBox liefert inkonsistente Daten | Import validiert (Präfix-Syntax, VRF-Zuordnung, Überlappung) und verwirft ungültige Objekte mit Meldung | wie oben |
| Token widerrufen / Rechte zu gering | Integration `degraded`, Alarm | wie oben |
| Plattform-Controller nicht verfügbar | keine Synchronisation; NetBox bleibt nutzbar | Router arbeiten autonom (REQ-ARCH-006) |

Konfigurationsrevisionen speichern die konkreten Adressen, nicht nur Pool-Referenzen. Damit kann ein Router auch nach
einem NetBox-Ausfall jede Revision ohne NetBox wiederherstellen und zurückrollen.

## 9. Tests

- Integrationstests gegen eine NetBox-Testinstanz im Labor bzw. in CI (Container), mit Dokumentationspräfixen (C-005).
- Konfliktszenarien aus Abschnitt 5 als tabellengetriebene Tests; Ausfallinjektion (NetBox down, langsame Antworten, 5xx).
- Rechteprüfung: Integration scheitert sauber mit zu geringen Rechten; schreibt nie Objekte ohne Plattform-Tag.
- Getestete NetBox-Versionen werden erst nach Durchführung in [OS_COMPATIBILITY.md](../deployment/OS_COMPATIBILITY.md)
  bzw. den Release-Notes vermerkt (C-006).

## 10. Offene Punkte

- IPAM-Autorität: [OQ-009](../memory/OPEN_QUESTIONS.md#oq-009) (Vorschlag: pro Pool genau eine Autorität, Default intern).
- Abbildung NetBox-Tenant ↔ Plattform-Tenant/Customer: [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014).
- Zielskalierung (Anzahl Adressen/Objekte, Abgleichsdauer): [OQ-015](../memory/OPEN_QUESTIONS.md#oq-015).
