# Datenmodell

> **Status:** Entwurf (Phase 0). Basiert auf ADR-0010, ADR-0011, ADR-0018, ADR-0022 und ADR-0023 (alle `Proposed`).
> **Maßgeblich bei Widersprüchen:** die ADRs und [DECISIONS.md](../memory/DECISIONS.md).
> **Offene Punkte:** Schema-Quelle [OQ-004](../memory/OPEN_QUESTIONS.md#oq-004), Standalone-Datenbank
> [OQ-003](../memory/OPEN_QUESTIONS.md#oq-003), SQLite-Treiber [OQ-007](../memory/OPEN_QUESTIONS.md#oq-007),
> Mandantenmodell [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014), Zielskalierung [OQ-015](../memory/OPEN_QUESTIONS.md#oq-015).

Dieses Dokument beschreibt (a) das Konfigurationsmodell eines Routers, (b) die Controller-Datenbank,
(c) die Agent-Datenbank, (d) was nie persistiert wird, und (e) Versionierung und Migrationen. Das Verhalten
(Zustände, Pipeline, Journal) beschreibt [CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md). Spaltenlisten sind
**Kernspalten**; die vollständigen Schemata entstehen in Phase 1 (M-1.2) und Phase 2 (M-2.1).

## (a) Konfigurationsmodell

### a.1 Top-Level-Struktur

Ein Konfigurationsdokument beschreibt genau einen Router vollständig (deklarativ, REQ-CFG-001).

| Schlüssel | Inhalt | Phase |
|---|---|---|
| `schema_version` | Ganzzahl, Version des Schemas ([CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md), Abschnitt 19) | 2 |
| `system` | Hostname, Zeitzone, NTP, DNS-Resolver, Management-Zugang (Interface, Allowlist), Forwarding, Kernel-Parameter (nur freigegebene Schlüssel) | 2–3 |
| `interfaces` | Map Name → Interface: `ethernet`, `loopback`, `dummy`, `bond`, `bridge`, `vlan`, `qinq`; Ownership, MTU, Adressen, VRF-Zuordnung, Beschreibung | 3 |
| `vrfs` | Map Name → VRF mit Routing-Tabelle | 4 |
| `routing.static` | Statische Routen (je VRF), Blackhole, Distanz, Next-Hop-Interface | 3 |
| `routing.rules` | Policy-Based Routing (ip rules) | 4 |
| `routing.policy` | `prefix_lists`, `route_maps`, `as_path_lists`, `community_lists` (inkl. Large Communities) | 4 |
| `protocols.bgp` | Instanzen je VRF, Nachbarn, Peer-Gruppen, Adressfamilien, Policies, `max_prefix`, Route Reflector, Redistribution | 4 |
| `protocols.ospf`, `protocols.ospf6` | Areas, Interfaces, Kosten, Passive, Redistribution | 4 |
| `protocols.bfd` | Profile, Peers | 4 |
| `rpki` | RTR-Cache-Server, Präferenz, Origin-Validation-Verhalten | 4 |
| `firewall` | `zones`, `groups` (Adressen, Netze, Ports), `policies` (Zonenpaare inkl. `local`), `rules` (geordnet) | 3 |
| `nat` | `source`, `destination` (Portweiterleitung, Hairpin), später `pools`, `cgnat` | 3, 5 |
| `qos` | Shaper-Policies (HTB, CAKE, FQ-CoDel), Klassen, DSCP, Ingress über IFB, Zuordnung zu Interfaces | 5 |
| `tunnels` | GRE, GREtap, IPIP, VXLAN (statisch) | 4 |
| `wireguard` | Interfaces, Schlüssel (Secret), Peers, Allowed IPs | 4 |
| `ha` | HA-Gruppe, VRRP-Instanzen, Tracking, conntrackd-Sync, Kopplung an BGP | 5 |
| `services` | reserviert für spätere Dienste (DHCP, DNS-Forwarding, LLDP, SNMP; REQ-EXT-001, REQ-EXT-004); in Phase 2–7 leer | 8+ |

Funktionale Details der einzelnen Abschnitte stehen in [NETWORK_FEATURES.md](NETWORK_FEATURES.md) und
[HIGH_AVAILABILITY.md](HIGH_AVAILABILITY.md).

### a.2 Beispiel (gekürzt)

Das Beispiel verwendet ausschließlich Dokumentationsressourcen (C-005): lokales AS 64500, Upstream AS 64496,
Kunde AS 65020 (privat). Interface-Namen und MAC-Adressen (lokal administriert) sind fiktiv.

```yaml
schema_version: 1

system:
  hostname: edge-r1
  timezone: Europe/Berlin
  ntp:
    servers: [192.0.2.123, "2001:db8::123"]
  dns:
    resolvers: [192.0.2.53, "2001:db8::53"]
  management:
    interface: eth0                     # bleibt 'external' (Distribution verwaltet es)
    allowed_sources: [198.51.100.0/27, "2001:db8:ffff::/48"]
  forwarding: { ipv4: true, ipv6: true }

interfaces:
  eth0:
    id: 0193a0c2-0000-7000-8000-000000000001
    type: ethernet
    ownership: external
    description: Management
  lo:
    type: loopback
    ownership: managed
    addresses: [192.0.2.1/32, "2001:db8::1/128"]
  eth1:
    id: 0193a0c2-0000-7000-8000-000000000002
    type: ethernet
    ownership: managed
    match: { mac: "02:00:00:00:01:01" } # Hardware-Bindung für Ersatzrouter (Interface-Mapping)
    description: Upstream A
    mtu: 1500
    addresses: [203.0.113.0/31, "2001:db8:ffff:1::/127"]
  bond0:
    type: bond
    ownership: managed
    bond: { mode: 802.3ad, members: [eth2, eth3], lacp_rate: fast }
    mtu: 9000
  bond0.100:
    type: vlan
    ownership: managed
    vlan: { parent: bond0, id: 100 }
    vrf: cust-a
    addresses: [192.0.2.64/31, "2001:db8:100::/127"]
    meta:
      owner: { customer: cust-0042, product: ip-transit, service: svc-7f3a, external_ref: "transfibre:svc-7f3a" }

vrfs:
  cust-a:
    table: 1100
    meta:
      owner: { customer: cust-0042, service: svc-7f3a }

routing:
  static:
    - prefix: 198.51.100.0/24           # Aggregat, für BGP-Announcement verankert
      blackhole: true
    - prefix: 203.0.113.128/25
      vrf: cust-a
      next_hop: 192.0.2.65
      meta:
        owner: { customer: cust-0042, service: svc-7f3a }
  policy:
    prefix_lists:
      pl-own-v4:
        family: ipv4
        entries:
          - { seq: 10, action: permit, prefix: 198.51.100.0/24 }
      pl-cust-a-v4:
        family: ipv4
        entries:
          - { seq: 10, action: permit, prefix: 203.0.113.128/25, le: 28 }
    community_lists:
      cl-blackhole:
        entries: [{ action: permit, community: "65535:666" }]   # BLACKHOLE (RFC 7999)
    as_path_lists:
      apl-cust-a:
        entries: [{ action: permit, regex: "^65020(_65020)*$" }]
    route_maps:
      rm-upstream-a-out:
        entries:
          - seq: 10
            action: permit
            match: { prefix_list: pl-own-v4 }
            set: { large_community_add: ["64500:1:100"] }
          - seq: 20
            action: permit
            match: { prefix_list: pl-cust-a-v4 }
          # implizit: alles andere deny
      rm-upstream-a-in:
        entries:
          - { seq: 10, action: deny, match: { prefix_list: pl-own-v4 } }
          - { seq: 20, action: permit, set: { local_preference: 100 } }
      rm-cust-a-in:
        entries:
          - { seq: 10, action: permit, match: { prefix_list: pl-cust-a-v4, as_path_list: apl-cust-a } }

protocols:
  bgp:
    instances:
      default:
        local_as: 64500
        router_id: 192.0.2.1
        neighbors:
          upstream-a:
            address: 203.0.113.1
            remote_as: 64496
            description: Upstream A
            password: "***"                # Secret-Feld, in Ausgaben maskiert
            bfd: { profile: default }
            address_families:
              ipv4_unicast:
                import_policy: rm-upstream-a-in   # RFC 8212: ohne Policy kein Import/Export
                export_policy: rm-upstream-a-out
                max_prefix: { limit: 1100000, action: warn_only }
      cust-a:
        vrf: cust-a
        local_as: 64500
        neighbors:
          cust-a-v4:
            address: 192.0.2.65
            remote_as: 65020
            address_families:
              ipv4_unicast:
                import_policy: rm-cust-a-in
                export_policy: rm-default-only   # Definition im Beispiel ausgelassen
                max_prefix: { limit: 50, action: shutdown, restart_after: 30m }
            meta:
              owner: { customer: cust-0042, service: svc-7f3a }
  ospf:
    router_id: 192.0.2.1
    areas:
      0.0.0.0:
        interfaces:
          lo: { passive: true }
  bfd:
    profiles:
      default: { detect_multiplier: 3, receive_interval: 300ms, transmit_interval: 300ms }

rpki:
  caches:
    - { address: 192.0.2.10, port: 3323, preference: 1 }
  origin_validation: { invalid: reject }

firewall:
  zones:
    wan:   { interfaces: [eth1] }
    cust:  { interfaces: [bond0.100] }
    mgmt:  { interfaces: [eth0] }        # Zone darf ein 'external'-Interface referenzieren
  groups:
    networks:
      mgmt-sources: [198.51.100.0/27, "2001:db8:ffff::/48"]
    ports:
      bgp: [179]
  policies:
    - { from: wan,  to: local, default: drop }
    - { from: mgmt, to: local, default: drop }
    - { from: cust, to: wan,   default: accept }
  rules:
    - name: allow-mgmt-ssh
      policy: { from: mgmt, to: local }
      match: { source_group: mgmt-sources, protocol: tcp, destination_port: 22 }
      action: accept
      log: { rate: 5/minute }
    - name: allow-bgp-upstream
      policy: { from: wan, to: local }
      match: { source: [203.0.113.1], protocol: tcp, destination_port_group: bgp }
      action: accept

nat:
  source:
    - name: snat-lab
      outbound_interface: eth1
      source: 192.0.2.128/26
      translation: { address: 203.0.113.0 }

qos: {}
tunnels: {}
wireguard:
  wg0:
    listen_port: 51820
    private_key: "***"
    addresses: ["198.51.100.254/32"]
    peers:
      site-b:
        public_key: "<base64-public-key>"
        allowed_ips: [198.51.100.240/29]
        endpoint: 203.0.113.50:51820
ha: {}
services: {}
```

### a.3 Identitäten und Referenzen

| Aspekt | Festlegung (Vorschlag) |
|---|---|
| Sammlungen | Benannte Objekte stehen in **Maps** (Name → Objekt). Der Name ist innerhalb der Sammlung eindeutig und ist der Pfadschlüssel (`/interfaces/bond0.100/mtu`). Reihenfolgeabhängige Einträge (Firewall-Regeln, Route-Map-Einträge, Prefix-List-Einträge) sind **Listen** mit Name bzw. `seq`. |
| Stabile ID | Jedes adressierbare Objekt hat ein Feld `id` (UUIDv7). Die Engine vergibt es bei der Erzeugung, wenn es fehlt; es ist unveränderlich. Diffs ordnen Objekte über die ID zu; dadurch ist eine Umbenennung von Löschen + Neuanlegen unterscheidbar. In Beispielen und Exporten darf `id` weggelassen werden; beim Import werden IDs per Name zugeordnet. |
| Referenzen | Im Dokument über **Namen** (lesbar, wie in FRR und nftables). Die Engine löst sie in der Validierungsstufe 3 auf IDs auf. Umbenennung nur über die Changeset-Operation `rename`, die alle Referenzen mitändert. |
| Namen | Plattformobjekte: `[a-z0-9][a-z0-9_.-]{0,62}` (Vorschlag). Interface-Namen zusätzlich nach Kernel-Regeln (max. 15 Zeichen, IFNAMSIZ). |
| Hardware-Bindung | Physische Interfaces können über `match` (MAC-Adresse, PCI-Pfad) gebunden werden; Grundlage für die Wiederherstellung auf Ersatzroutern mit Interface-Mapping (REQ-BKP-005). |
| Pfade | JSON Pointer (RFC 6901) auf dem Dokument; `/` und `~` in Namen werden nach RFC 6901 maskiert. Fehler- und Diff-Pfade verwenden dieses Format. |

### a.4 Secret-Felder

- Im Schema als Typ `secret` gekennzeichnet; derzeit u. a. `protocols.bgp.…neighbors.*.password`,
  `wireguard.*.private_key`, `wireguard.*.peers.*.preshared_key`, Zugangsdaten externer Dienste.
- **Speicherung:** feldweise verschlüsselt (AES-256-GCM mit DEK, gewrappt durch KEK), in Controller und Agent
  ([SECRETS_MANAGEMENT.md](../security/SECRETS_MANAGEMENT.md)). Gespeichert wird ein Umschlag
  `{ "enc": "<Algorithmus>", "kid": "<DEK-ID>", "ct": "<Base64>", "fp": "<HMAC-Fingerabdruck>" }`.
- **Ausgabe:** In API, CLI, Diff, Logs und Backups immer `***`. Der Fingerabdruck `fp` (HMAC-SHA256 mit
  routerspezifischem Schlüssel) dient Diff und Revisions-Hash, ohne ein Orakel für schwache Secrets zu bieten.
- **Eingabe:** Klartext nur in schreibenden Aufrufen (bzw. über stdin/Prompt in der CLI). Enthält ein vollständig
  ersetztes Dokument an einer Secret-Stelle den Platzhalter `***`, bleibt der bisherige Wert erhalten; existiert
  dort noch kein Wert, ist das ein Validierungsfehler (`config.validation.secret_placeholder_without_value`).
- WireGuard-Public-Keys sind keine Secrets.

### a.5 Metadaten und Ownership-Tupel

Jedes Objekt kann einen Block `meta` tragen:

| Feld | Bedeutung |
|---|---|
| `meta.owner` | Ownership-Tupel für mandantenbezogene Objekte: `customer`, `product`, `service`, `external_ref` (z. B. TransFibre-Service-ID). `tenant` und `router` ergeben sich aus dem Router, dem das Dokument gehört. Objekte ohne `owner` gehören der Infrastruktur des Tenants. |
| `meta.labels` | Freie Schlüssel-Wert-Paare (Filter, Vorlagen) |
| `meta.template` | Herkunft aus einer Vorlage (Vorlagen-ID, Version), Phase 6 |

Das Tupel wird bei Validierung (Policy-Stufe) und Autorisierung ausgewertet und im Controller zusätzlich in
`resource_ownership` indiziert (ADR-0023, [AUTHORIZATION.md](../security/AUTHORIZATION.md)). REQ-INT-003.

## (b) Controller-Datenbank (PostgreSQL)

### b.1 Grundregeln

- Primärschlüssel `id uuid` (UUIDv7, zeitlich sortierbar). Zeitstempel `timestamptz` in UTC.
- **Mandantenspalte überall:** Jede Tabelle außer `tenants` hat `tenant_id uuid NOT NULL` mit Fremdschlüssel.
  Plattformweite Objekte (z. B. eingebaute Rollen, globale Einstellungen) gehören dem Betreiber-Tenant
  (Vorschlag, abhängig von [OQ-014](../memory/OPEN_QUESTIONS.md#oq-014)).
- Kundenbezogene Ressourcen tragen zusätzlich `customer_id uuid NULL`.
- Fremdschlüssel innerhalb eines Tenants werden zusammengesetzt (`(tenant_id, x_id)`), damit Verweise über
  Tenant-Grenzen hinweg auf Datenbankebene unmöglich sind (Vorschlag).
- Secrets nur verschlüsselt (`bytea`-Umschlag), Tokens und Bootstrap-Tokens nur als Hash.
- Weiche Löschung (`deleted_at`) nur, wo Audit oder Referenzen das verlangen (Benutzer, Router); sonst echte
  Löschung mit Audit-Ereignis.
- Optimistic Locking auf veränderlichen Entitäten über `version integer` (→ `ETag`).

### b.2 Entitäten und Tabellen

**Identität und Zugriff**

| Tabelle | Kernspalten | Beziehungen / Bemerkungen |
|---|---|---|
| `tenants` | `id`, `name`, `slug`, `status`, `created_at` | Wurzel der Mandantentrennung |
| `customers` | `id`, `tenant_id`, `name`, `external_ref`, `status` | Endkunde eines Tenants ([OQ-014](../memory/OPEN_QUESTIONS.md#oq-014)) |
| `users` | `id`, `tenant_id`, `username`, `email`, `display_name`, `status`, `customer_id` (nur Rolle `customer`), `last_login_at`, `deleted_at` | 1:n `credentials`, `sessions`, `role_bindings` |
| `credentials` | `id`, `tenant_id`, `user_id`, `type` (`password`, `totp`, `webauthn`, `oidc`), `secret_enc` bzw. `password_hash` (PHC-String Argon2id), `webauthn_credential_id`, `public_key`, `sign_count`, `oidc_issuer`, `oidc_subject`, `created_at`, `last_used_at` | [AUTHENTICATION.md](../security/AUTHENTICATION.md) |
| `sessions` | `id`, `tenant_id`, `user_id`, `token_hash`, `csrf_token_hash`, `created_at`, `last_seen_at`, `idle_expires_at`, `absolute_expires_at`, `ip`, `user_agent`, `revoked_at` | serverseitig; Idle 30 min, absolut 12 h |
| `api_tokens` | `id`, `tenant_id`, `principal_user_id`, `name`, `prefix` (`rpt_` + Kennung), `token_hash` (SHA-256), `scopes text[]`, `expires_at`, `last_used_at`, `rotated_from_id`, `revoked_at` | einmalige Anzeige |
| `roles` | `id`, `tenant_id`, `key` (C-012), `builtin`, `permissions jsonb` | eingebaute Rollen im Betreiber-Tenant |
| `role_bindings` | `id`, `tenant_id`, `principal_type` (`user`, `api_token`), `principal_id`, `role_id`, `scope_type` (`tenant`, `site`, `router`, `ha_group`, `customer_network`, `feature`), `scope_id`, `feature`, `expires_at` | Rechte = Rolle × Scope, Default-Deny ([AUTHORIZATION.md](../security/AUTHORIZATION.md)) |

**Inventar, Agent-Identität und PKI**

| Tabelle | Kernspalten | Beziehungen / Bemerkungen |
|---|---|---|
| `sites` | `id`, `tenant_id`, `name`, `location`, `timezone` | 1:n `routers` |
| `routers` | `id` (= Router-UUID im Zertifikat), `tenant_id`, `site_id`, `name`, `role` (`agent`, `standalone`), `status` (`pending_enrollment`, `online`, `offline`, `decommissioned`), `engine_state`, `running_revision`, `confirmed_revision`, `agent_version`, `os_id`, `os_version`, `arch`, `last_heartbeat_at`, `version` | Kern-Entität |
| `router_groups` | `id`, `tenant_id`, `name`, `description` | n:m über `router_group_members(router_id, group_id)` |
| `ha_groups` | `id`, `tenant_id`, `site_id`, `name`, `mode`, `sync_link`, `maintenance_mode` | n:m `ha_group_members(router_id, ha_group_id, priority)` ([HIGH_AVAILABILITY.md](HIGH_AVAILABILITY.md)) |
| `agent_identities` | `id`, `tenant_id`, `router_id`, `cert_serial`, `spki_sha256`, `status` (`active`, `revoked`), `enrolled_at`, `revoked_at`, `revocation_reason` | Grundlage der Sperrliste |
| `certificates` | `id`, `tenant_id`, `kind` (`ca_root`, `ca_intermediate`, `agent`, `server`, `bundle_signing`), `serial`, `subject`, `san`, `not_before`, `not_after`, `fingerprint_sha256`, `pem`, `private_key_enc` (nur Intermediate/Server; Root offline) | [AGENT_SECURITY.md](../security/AGENT_SECURITY.md) |
| `bootstrap_tokens` | `id`, `tenant_id`, `router_id`, `token_hash`, `expires_at` (Standard 24 h), `used_at`, `created_by` | einmalig, an erwartete Router-ID gebunden |
| `capabilities_snapshots` | `id`, `tenant_id`, `router_id`, `collected_at`, `hash`, `data jsonb` | neuester Snapshot je Router; Historie begrenzt |

**Konfiguration, Änderungen und Ausführung**

| Tabelle | Kernspalten | Beziehungen / Bemerkungen |
|---|---|---|
| `config_revisions` | `id`, `tenant_id`, `router_id`, `number`, `hash`, `parent_number`, `schema_version`, `document_enc jsonb` (Secrets feldweise verschlüsselt), `source`, `author_id`, `comment`, `ticket_ref`, `rollback_of`, `status`, `outcome`, `created_at`, `confirmed_at`, `bundle_signature` | Spiegel der vom Agent gemeldeten Revisionen; `UNIQUE (router_id, number)` |
| `changesets` | `id`, `tenant_id`, `router_id`, `owner_user_id`, `base_revision`, `operations jsonb`, `state` (`open`, `submitted`, `committed`, `discarded`, `expired`), `comment`, `ticket_ref`, `source`, `updated_at`, `version` | Candidate-Sessions des Controllers |
| `change_requests` | `id`, `tenant_id`, `title`, `state` (`draft`, `submitted`, `approved`, `rejected`, `scheduled`, `deploying`, `completed`, `failed`, `cancelled`), `requested_by`, `scheduled_for`, `maintenance_window`, `risk_class`, `version` | n:m `changesets` über `change_request_items` |
| `approvals` | `id`, `tenant_id`, `change_request_id`, `approver_id`, `decision` (`approved`, `rejected`), `comment`, `decided_at` | Vier-Augen: `approver_id ≠ requested_by` (Constraint) |
| `deployments` | `id`, `tenant_id`, `change_request_id`, `kind` (`config`, `rollback`, `update`), `strategy jsonb` (Wellen, Abbruchkriterien), `confirm_timeout`, `created_by`, `state` | [MULTI_ROUTER.md](MULTI_ROUTER.md) |
| `deployment_targets` | `id`, `tenant_id`, `deployment_id`, `router_id`, `changeset_id`, `base_revision`, `resulting_revision`, `state` (`queued`, `offline_waiting`, `delivering`, `applying`, `pending_confirm`, `confirmed`, `failed`, `rolled_back`, `conflict`, `cancelled`), `error_code`, `updated_at` | Zustand pro Router |
| `jobs` | `id`, `tenant_id`, `type`, `state` (`queued`, `running`, `succeeded`, `failed`, `cancelled`), `progress`, `result jsonb`, `error jsonb`, `run_after`, `attempts`, `locked_by`, `locked_until`, `created_by` | asynchrone API-Jobs (`/api/v1/jobs/{id}`) |
| `templates` | `id`, `tenant_id`, `name`, `version`, `schema_version`, `body jsonb`, `parameters_schema jsonb` | Phase 6 |
| `policies` | `id`, `tenant_id`, `name`, `kind` (`config_policy`, `approval_policy`), `definition jsonb`, `scope_type`, `scope_id` | gemeinsame Policies (REQ-MR-003), Vier-Augen-Klassen ([OQ-023](../memory/OPEN_QUESTIONS.md#oq-023)) |
| `resource_ownership` | `id`, `tenant_id`, `customer_id`, `product`, `service_ref`, `external_ref`, `router_id`, `object_path`, `object_id`, `created_by_integration` | Index über `meta.owner` aller Revisionen; ADR-0023 |

**IPAM, Integrationen, Betrieb**

| Tabelle | Kernspalten | Beziehungen / Bemerkungen |
|---|---|---|
| `ipam_prefixes` | `id`, `tenant_id`, `vrf_name`, `prefix cidr`, `parent_id`, `authority` (`internal`, `netbox`), `status`, `customer_id`, `description` | eindeutige Autorität je Pool ([OQ-009](../memory/OPEN_QUESTIONS.md#oq-009)) |
| `ipam_addresses` | `id`, `tenant_id`, `prefix_id`, `address inet`, `status`, `router_id`, `object_path`, `customer_id` | |
| `integrations` | `id`, `tenant_id`, `kind` (`transfibre`, `netbox`), `config jsonb`, `credentials_enc`, `service_principal_id`, `status` | [TRANSFIBRE_INTEGRATION.md](../api/TRANSFIBRE_INTEGRATION.md), [NETBOX_INTEGRATION.md](../api/NETBOX_INTEGRATION.md) |
| `webhooks` | `id`, `tenant_id`, `url`, `events text[]`, `secret_enc`, `active` | HMAC-SHA256-signiert |
| `webhook_deliveries` | `id`, `tenant_id`, `webhook_id`, `event_id`, `state` (`pending`, `delivered`, `failed`, `dead`), `attempts`, `next_attempt_at`, `response_status`, `created_at` | |
| `alerts` | `id`, `tenant_id`, `router_id`, `source` (`state`, `metric`), `rule`, `severity`, `state` (`firing`, `acknowledged`, `resolved`), `fingerprint`, `started_at`, `resolved_at`, `acknowledged_by` | [MONITORING.md](../operations/MONITORING.md) |
| `backups` | `id`, `tenant_id`, `kind` (`router_config`, `controller_db`), `router_id`, `target` (`local`, `s3`), `location`, `size`, `sha256`, `age_recipient_fp`, `state`, `created_at`, `verified_at`, `restore_tested_at` | [BACKUP_RECOVERY.md](../deployment/BACKUP_RECOVERY.md) |
| `audit_events` | `id`, `tenant_id`, `seq bigint`, `occurred_at`, `actor_type`, `actor_id`, `actor_ip`, `action`, `target_type`, `target_id`, `router_id`, `outcome`, `request_id`, `details jsonb` (ohne Secrets), `prev_hash`, `hash` | hash-verkettet, nur INSERT ([AUDIT_LOGGING.md](../security/AUDIT_LOGGING.md)) |
| `audit_checkpoints` | `id`, `tenant_id`, `up_to_seq`, `head_hash`, `signature` (Ed25519), `key_id`, `created_at` | periodisch |
| `idempotency_keys` | `id`, `tenant_id`, `principal_id`, `key`, `request_hash`, `response_status`, `response_body`, `created_at`, `expires_at` | `UNIQUE (tenant_id, principal_id, key)` |

Die Hash-Kette in `audit_events` läuft pro Tenant (Vorschlag), damit Mandanten-Exporte einzeln verifizierbar sind;
eine Kette über alle Tenants würde Exporte nur mit fremden Einträgen prüfbar machen.

### b.3 ER-Diagramme

```mermaid
erDiagram
  tenants ||--o{ customers : hat
  tenants ||--o{ users : hat
  users ||--o{ credentials : besitzt
  users ||--o{ sessions : hat
  users ||--o{ api_tokens : besitzt
  roles ||--o{ role_bindings : gewaehrt
  users ||--o{ role_bindings : erhaelt
  api_tokens ||--o{ role_bindings : erhaelt
  customers ||--o{ users : "Kundenbenutzer"
```

```mermaid
erDiagram
  tenants ||--o{ sites : hat
  sites ||--o{ routers : enthaelt
  routers }o--o{ router_groups : "Mitglied"
  routers }o--o{ ha_groups : "Mitglied"
  routers ||--o{ agent_identities : hat
  agent_identities ||--|| certificates : nutzt
  routers ||--o{ bootstrap_tokens : "Enrollment"
  routers ||--o{ capabilities_snapshots : meldet
  routers ||--o{ config_revisions : hat
  routers ||--o{ changesets : "Candidate"
  change_requests ||--o{ changesets : buendelt
  change_requests ||--o{ approvals : erhaelt
  change_requests ||--o{ deployments : erzeugt
  deployments ||--o{ deployment_targets : umfasst
  deployment_targets }o--|| routers : zielt
  deployment_targets }o--o| config_revisions : ergibt
  templates ||--o{ changesets : erzeugt
  customers ||--o{ resource_ownership : besitzt
  resource_ownership }o--|| routers : auf
```

```mermaid
erDiagram
  tenants ||--o{ ipam_prefixes : hat
  ipam_prefixes ||--o{ ipam_prefixes : "Unterpraefix"
  ipam_prefixes ||--o{ ipam_addresses : enthaelt
  integrations ||--o{ resource_ownership : erzeugt
  webhooks ||--o{ webhook_deliveries : erzeugt
  routers ||--o{ alerts : betrifft
  routers ||--o{ backups : betrifft
  tenants ||--o{ audit_events : protokolliert
  audit_events ||--o{ audit_checkpoints : "gesichert durch"
  tenants ||--o{ jobs : hat
  tenants ||--o{ idempotency_keys : hat
```

### b.4 Indizes für große Tabellen (Vorschlag)

Planungsgröße 500 Router pro Controller ist eine Annahme ([OQ-015](../memory/OPEN_QUESTIONS.md#oq-015)); die
Indizes sind vor Lasttests (M-8.2) nicht verifiziert.

| Tabelle | Index | Zweck |
|---|---|---|
| `audit_events` | `(tenant_id, occurred_at DESC)`, `(tenant_id, target_type, target_id, occurred_at DESC)`, `(tenant_id, actor_id, occurred_at DESC)`, `UNIQUE (tenant_id, seq)` | Zeitachse, Objekt- und Benutzerhistorie. Zusätzlich deklarative Partitionierung nach Monat (Aufbewahrung per Partition, [OQ-024](../memory/OPEN_QUESTIONS.md#oq-024)). |
| `config_revisions` | `UNIQUE (router_id, number)`, `(tenant_id, router_id, created_at DESC)` | Historie, Rollback |
| `deployment_targets` | `(deployment_id)`, `(router_id, state)`, partiell `WHERE state IN ('queued','offline_waiting','delivering','applying','pending_confirm')` | offene Zustellungen je Router |
| `jobs` | partiell `(run_after) WHERE state IN ('queued','running')` | Job-Scheduler |
| `webhook_deliveries` | partiell `(next_attempt_at) WHERE state = 'pending'` | Zustellung |
| `alerts` | `(tenant_id, state, severity)`, `UNIQUE (tenant_id, fingerprint) WHERE state <> 'resolved'` | aktive Alarme, Deduplizierung |
| `resource_ownership` | `(tenant_id, customer_id)`, `(router_id, object_id)`, `(tenant_id, external_ref)` | Mandantenfilter, Integrationen |
| `ipam_prefixes` | GiST `(prefix inet_ops)` mit `tenant_id` | Enthaltensein-/Überlappungsabfragen |
| `ipam_addresses` | `UNIQUE (tenant_id, vrf, address)` (VRF aus Präfix denormalisiert), `(prefix_id)` | Eindeutigkeit |
| `sessions` | `(token_hash)`, `(user_id) WHERE revoked_at IS NULL` | Lookup, Widerruf |
| `api_tokens` | `UNIQUE (token_hash)` | Lookup |
| `idempotency_keys` | `(expires_at)` | Bereinigung |

### b.5 Row-Level Security (Vorschlag, Defense-in-Depth)

Die maßgebliche Mandantenprüfung erfolgt in der Anwendung in jeder Abfrage (ADR-0023). Zusätzlich:

```sql
ALTER TABLE routers ENABLE ROW LEVEL SECURITY;
ALTER TABLE routers FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON routers
  USING (tenant_id = current_setting('rp.tenant_id')::uuid)
  WITH CHECK (tenant_id = current_setting('rp.tenant_id')::uuid);
```

- Die Anwendung verbindet sich mit einer Rolle, die **nicht** Eigentümer der Tabellen ist und kein `BYPASSRLS` hat.
  Migrationen laufen mit einer separaten Eigentümerrolle.
- `rp.tenant_id` wird pro Datenbanktransaktion mit `SET LOCAL` gesetzt (verträglich mit Connection-Pooling);
  fehlt die Einstellung, schlägt `current_setting` fehl und die Abfrage liefert einen Fehler statt Daten.
- Betreiberfunktionen über mehrere Tenants (z. B. Super-Admin-Übersicht) laufen über eine eigene Datenbankrolle
  mit eng begrenzten, auditierten Sichten, nicht über das Abschalten von RLS.
- Kundenfilter (`customer_id`) bleiben in der Anwendung; RLS deckt nur die Tenant-Grenze ab.
- Auswirkungen auf Abfragepläne werden in M-1.4 gemessen; RLS kann entfallen, wenn der Nutzen den Aufwand nicht
  rechtfertigt (Entscheidung mit ADR-0023).

### b.6 Local Mode (Standalone)

Im Standalone-Betrieb nutzt der Controller SQLite mit demselben logischen Schema (Vorschlag,
[OQ-003](../memory/OPEN_QUESTIONS.md#oq-003)). Nicht verfügbar bzw. vereinfacht: RLS (ein Tenant), GiST-Indizes
(IPAM-Abfragen in der Anwendung), Partitionierung. Die Repository-Schicht abstrahiert die Unterschiede; SQL wird
pro Dialekt getestet.

## (c) Agent-Datenbank (SQLite)

Datei unter `/var/lib/router-platform/` (C-007), Eigentümer `rp-agent`, Modus 0600. WAL-Modus, `foreign_keys=ON`,
`synchronous=FULL` für Journal und Zustandswechsel. Kein Mandantenkonzept (ein Router).

| Tabelle | Kernspalten | Bemerkungen |
|---|---|---|
| `meta` | `key`, `value` | u. a. `db_schema_version`, `router_id`, `running_revision`, `confirmed_revision`, `engine_state`, `last_integrity_check` |
| `revisions` | `number` (PK), `hash`, `parent_number`, `schema_version`, `document` (JSON, Secrets als verschlüsselte Umschläge), `source`, `author`, `comment`, `ticket_ref`, `rollback_of`, `status`, `outcome`, `bundle_signature`, `deployment_id`, `created_at`, `applied_at`, `confirmed_at`, `synced_to_controller` | unveränderlich bis auf Status-/Zeitfelder |
| `confirm_state` | `revision` (PK, max. eine Zeile), `deadline_utc`, `timeout_seconds`, `armed_in_helper`, `extended_count`, `started_at` | Commit Confirmed |
| `candidate_sessions` | `id`, `unix_uid`, `unix_user`, `base_revision`, `operations` (JSON), `comment`, `created_at`, `updated_at` | lokale Bearbeitung über `rpctl` (Ergänzung zu ADR-0022) |
| `journal_transactions` | `id`, `kind` (`apply`, `rollback`, `boot`, `reconcile`, `recovery`), `target_revision`, `previous_revision`, `state`, `plan` (JSON), `error_code`, `error_detail`, `started_at`, `finished_at` | Write-Ahead |
| `journal_steps` | `transaction_id`, `seq`, `op`, `params` (JSON, Secrets verschlüsselt), `precondition`, `pre_state` (JSON), `compensation` (JSON), `idempotency_key`, `disruption`, `state`, `attempts`, `helper_error`, `started_at`, `finished_at` | PK `(transaction_id, seq)` |
| `rendered_artifacts` | `revision`, `artifact` (z. B. `frr`, `nft:rp_filter`, `keepalived`), `content` (bei Secrets verschlüsselt), `contains_secrets`, `sha256`, `boot_persisted` | Kompensation, Boot-Persistenz, Artefakt-Diff |
| `observed_snapshots` | `id`, `taken_at`, `scope`, `hash`, `data` (komprimiert) | nur für Drift-Vergleich und Diagnose; begrenzt (Vorschlag: letzte 10 je Scope) |
| `drift_events` | `id`, `detected_at`, `class`, `severity`, `object_path`, `object_id`, `expected`, `observed`, `state` (`open`, `adopted`, `restored`, `acknowledged`, `resolved`), `resolved_at` | Secrets maskiert |
| `outbox` | `id`, `kind` (`event`, `audit`, `revision`, `drift`, `metric_batch`), `priority`, `payload`, `created_at`, `attempts` | größenbegrenzt; bei Überlauf werden zuerst Metriken verworfen, Audit nie stillschweigend (Überlauf wird selbst als Audit-Ereignis vermerkt) |
| `local_audit` | `seq` (PK), `occurred_at`, `actor` (UID, Name, Quelle `cli`/`controller`/`system`), `action`, `target`, `outcome`, `details`, `prev_hash`, `hash`, `forwarded_at` | hash-verkettet, nur INSERT |
| `local_users` | `id`, `username`, `password_hash`, `totp_secret_enc`, `created_at`, `disabled_at` | **nur falls** ein lokales Notfallkonto beschlossen wird ([OQ-020](../memory/OPEN_QUESTIONS.md#oq-020)); sonst nicht angelegt |

Aufbewahrung: Revisionen und Journal unbegrenzt bis zu einem konfigurierbaren Limit (Vorschlag: letzte 500
Revisionen, älteste nur löschen, wenn sie vom Controller bestätigt gesichert sind); abgeschlossene Journal-
Transaktionen 90 Tage.

## (d) Was nie persistiert wird

| Daten | Umgang |
|---|---|
| Dynamische RIB/FIB-Einträge (BGP, OSPF), OSPF-LSDB, BGP-Adj-RIB | nur on demand abgefragt, paginiert; nie in Revisionen, Diffs, Snapshots für Drift oder Backups |
| ARP-/ND-Tabellen, Bridge-FDB | on demand |
| conntrack-Einträge | nie; nur aggregierte Statistik (Anzahl, Auslastung) als Metrik. Ausnahme mit eigener Rechtsgrundlage: CGNAT-Zuordnungsprotokolle (REQ-NAT-004), Konzept in Phase 5, Aufbewahrung [OQ-024](../memory/OPEN_QUESTIONS.md#oq-024) |
| Protokollzustände (BGP-Session-Status, VRRP-Rolle) | nur als Ereignis und Metrik, nicht als Konfiguration |
| Klartext-Secrets | nie in Datenbanken, Logs, Journal, Diffs oder Backups (Ausnahme: zwingend nötige Artefaktdateien mit restriktiven Rechten, siehe [CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md), Abschnitt 9) |
| Bootstrap-Tokens, API-Tokens, Session-Tokens | nur Hash |
| Private Schlüssel der Agents | nur auf dem Router (Datei, 0600 `rp-agent`), nie in einer Datenbank oder einem Backup des Controllers |
| Paketmitschnitte, Live-Messwerte hoher Auflösung | flüchtig (Live-Stream) |

## (e) Versionierung und Migrationen

| Gegenstand | Versionierung | Migration |
|---|---|---|
| Controller-Schema (PostgreSQL) | fortlaufend nummerierte SQL-Migrationen im Repository (`internal/store/postgres/migrations`, Werkzeug in M-1.2 festzulegen) | nur vorwärts; vor jeder Migration Backup; eine Instanz migriert unter einer Advisory-Lock; „expand/contract“, damit Controller N und N-1 während eines Updates parallel lesen können (Vorbereitung für Controller-HA, [OQ-016](../memory/OPEN_QUESTIONS.md#oq-016)) |
| Controller-Schema (SQLite, Local Mode) | eigene Migrationsreihe mit gleicher Nummerierung | wie oben, Backup per `VACUUM INTO` |
| Agent-Schema (SQLite) | `meta.db_schema_version` (zusätzlich `PRAGMA user_version`) | beim Agent-Start vor jeder anderen Aktion; vorher Sicherungskopie per `VACUUM INTO`; schlägt die Migration fehl, startet der Agent im Zustand `degraded` ohne Systemänderung |
| Konfigurationsschema | `schema_version` im Dokument | reine Funktionen `vN → vN+1`, siehe [CONFIGURATION_ENGINE.md](CONFIGURATION_ENGINE.md), Abschnitt 19 ([OQ-004](../memory/OPEN_QUESTIONS.md#oq-004)) |
| Protobuf (Agent-Protokoll) | Paketversion in `proto/` | nur additive Änderungen innerhalb einer Major-Version ([AGENT_PROTOCOL.md](../api/AGENT_PROTOCOL.md)) |

Software-Rollback bei Schemaänderungen: Da Migrationen nur vorwärts laufen, setzt ein Software-Rollback mit
Schemaänderung die Wiederherstellung des Backups vor der Migration voraus ([UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md)).
REQ-UPD-004, REQ-UPD-006.
