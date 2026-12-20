# ADR-0020: Pakete, Repositories und signierte Updates

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | Paketierung (`packaging/`), CI/Release-Pipeline, `rp-installer`, `rp-updater`, Controller-Container-Images, Compose-Dateien |
| Verwandte ADRs | [ADR-0001](ADR-0001-modular-monorepo.md), [ADR-0002](ADR-0002-go-backend-and-agent.md), [ADR-0016](ADR-0016-native-router-services.md), [ADR-0017](ADR-0017-api-versioning.md), [ADR-0024](ADR-0024-licensing-and-third-party-compliance.md) |
| Anforderungen | REQ-UPD-001 bis REQ-UPD-008, REQ-SEC-016, REQ-SEC-017, REQ-INS-004, REQ-MR-006, REQ-EXT-007, REQ-EXT-008, REQ-OS-003 |

## Kontext

Die Plattform wird auf bestehenden Distributionen installiert (REQ-GEN-001), zunächst Debian 13, Debian 12 und
Ubuntu 24.04 auf AMD64 und ARM64. Router sind kritische Infrastruktur; ein manipuliertes Update hätte
Root-Zugriff auf alle Router eines Betreibers. Updates dürfen das Routing nicht unterbrechen (REQ-UPD-008).
Abläufe stehen in [UPDATE_STRATEGY.md](../deployment/UPDATE_STRATEGY.md) und
[RELEASE_PROCESS.md](../development/RELEASE_PROCESS.md).

## Problemstellung

In welchem Format werden Komponenten ausgeliefert, wie werden Integrität und Herkunft abgesichert, und wie
werden Versionen und Kompatibilität zwischen Controller und Agents geregelt?

## Betrachtete Alternativen

| Alternative | Bewertung |
|---|---|
| **Native DEB-Pakete aus eigenem APT-Repository** (RPM später) | **Vorgeschlagen.** Distributionstypisch, Abhängigkeiten und Signaturprüfung durch APT, Offline-Spiegel möglich. |
| Snap | **Abgelehnt.** Confinement für Netzwerk-Administration ungeeignet bzw. nur mit Classic Confinement; automatische Updates schwer kontrollierbar; auf Debian unüblich. |
| Flatpak | **Abgelehnt.** Für Desktop-Anwendungen gedacht, nicht für Systemdienste. |
| Nur Container | **Abgelehnt für Router** ([ADR-0016](ADR-0016-native-router-services.md)); für den Controller zusätzlich angeboten. |
| `curl … \| bash` | **Abgelehnt.** Keine Signaturprüfung, keine Reproduzierbarkeit, keine sauberen Updates/Deinstallation. |

## Vorgeschlagene Entscheidung

1. **Paketformat:** DEB, gebaut mit **nfpm** (über **GoReleaser** orchestriert) für `amd64` und `arm64`.
   Pakete (provisorisch, [OQ-001](../memory/OPEN_QUESTIONS.md#oq-001)): `router-platform-agent` (rp-agent, rp-helper,
   rpctl), `router-platform-controller` (rp-controller inkl. Web-Assets, rpctl), `router-platform-standalone`
   (Metapaket). RPM für RHEL-Familie folgt später (REQ-EXT-008) mit demselben Werkzeug.
2. **APT-Repository:** eigenes Repository mit signiertem `InRelease` (OpenPGP); Einbindung über deb822-`.sources`
   mit `Signed-By:` auf einen dedizierten Keyring (kein globales `trusted.gpg`). Schlüsselrotation wird über ein
   Keyring-Paket angekündigt.
3. **Artefaktsignatur und Herkunft:** Binärartefakte, Pakete, Compose-Dateien und **Controller-Container-Images**
   (OCI, multi-arch, non-root) werden mit **cosign** signiert. Zu jeder Release gehören **SBOM** (SPDX oder
   CycloneDX, z. B. mit syft erzeugt) und **SLSA-Provenance** (Ziel: SLSA Build Level 3, zunächst angestrebt,
   nicht zugesichert). Builds sind so reproduzierbar wie praktikabel (`-trimpath`, feste Toolchain, `SOURCE_DATE_EPOCH`).
4. **Kanäle:** `stable`, `beta`, `nightly` als getrennte Repository-Suites bzw. Image-Tags. `nightly` ist nie für
   Produktion vorgesehen.
5. **Versionierung:** **SemVer im Lockstep** für alle Komponenten einer Release (Controller, Agent, Helper, CLI,
   Web-UI). Die öffentliche API hat zusätzlich eigene Regeln ([ADR-0017](ADR-0017-api-versioning.md)).
6. **Kompatibilitätsfenster:** Der Controller unterstützt Agents der Minor-Versionen **N und N-1** derselben
   Major-Version (Vorschlag, [OQ-021](../memory/OPEN_QUESTIONS.md#oq-021)). Reihenfolge bei Updates: zuerst
   Controller, dann Agents (rollierend, HA-Gruppen zeitversetzt, REQ-UPD-007).
7. **Updater nutzt den Paketmanager:** `rp-updater` installiert ausschließlich über APT (später DNF) aus
   konfigurierten, signierten Quellen, mit gepinnten Zielversionen. Kein eigenes Herunterladen und Ersetzen von
   Binaries. Vor dem Update: Health Check, Backup des Agent-Speichers, Prüfung des Kompatibilitätsfensters.
   Software-Rollback durch Installation der vorherigen Paketversion aus dem Repository (REQ-UPD-006),
   Datenbankmigrationen sind vorwärtsgerichtet; vor Migrationen wird gesichert.
8. **Kein Routing-Neustart:** Maintainer-Skripte starten nur Plattformdienste (`rp-agent`, `rp-helper`,
   `rp-controller`) neu, niemals FRR, keepalived oder conntrackd. Ein Neustart von Agent/Helper verändert den
   Kernel-Zustand nicht. FRR-Updates bleiben in der Hand der Distribution bzw. des Betreibers.
9. **Offline/Air-Gapped:** Repository und Images sind spiegelbar; Signaturprüfung funktioniert offline
   (REQ-EXT-007).

## Begründung

Native Pakete nutzen bewährte Mechanismen der Distribution für Abhängigkeiten, Signaturprüfung, Updates und
Deinstallation. Mehrschichtige Signaturen (APT-Repository, cosign, Provenance) decken unterschiedliche
Verteilungswege ab. Lockstep-Versionen vereinfachen Kompatibilitätsmatrix und Support.

## Vorteile

- Vertraute Werkzeuge für Betreiber (`apt`, unattended-upgrades bewusst deaktivierbar, Spiegel).
- Nachweisbare Herkunft und Inhalte jeder Release (SBOM, Provenance).
- Klare Kompatibilitätsregeln zwischen Controller und Agents.

## Nachteile und Risiken

- Pflege eines eigenen Repositorys und der Signierschlüssel (Verwahrung: [OQ-013](../memory/OPEN_QUESTIONS.md#oq-013)).
- Kompromittierte CI wäre ein Single Point of Failure; Gegenmaßnahmen: geschützte Release-Workflows,
  Freigabe durch Menschen, Provenance-Prüfung.
- Lockstep erzwingt Releases auch unveränderter Komponenten.
- APT-Abhängigkeiten auf Distributionspakete (FRR, keepalived) unterscheiden sich je Distribution.

## Sicherheitsauswirkungen

Signierte Repositories und Artefakte (REQ-SEC-016), SBOM und Abhängigkeitsscans (REQ-SEC-017), kein
unsignierter Installationspfad. Ein Diebstahl des Signierschlüssels ist ein kritisches Risiko und wird im
[THREAT_MODEL.md](../security/THREAT_MODEL.md) behandelt. Der Updater führt keine heruntergeladenen Skripte aus.

## Auswirkungen auf Betrieb und Wartung

- Rollierende Updates werden vom Controller orchestriert (REQ-MR-006), mit Abbruch bei fehlgeschlagenem Health Check.
- Release-Notes enthalten Kompatibilitätsangaben und Migrationshinweise.
- Ältere Paketversionen bleiben im Repository verfügbar, damit Rollback möglich ist.

## Revisionsbedingungen

- Neue Zielplattformen ohne APT/DNF (z. B. immutable Distributionen).
- Signaturverfahren (OpenPGP-Profile, Sigstore) ändern sich grundlegend.
- Lockstep erweist sich als hinderlich (z. B. eigenständiger Agent-Release-Zyklus nötig).

## Referenzen

- nfpm: https://nfpm.goreleaser.com/ · GoReleaser: https://goreleaser.com/
- Debian Repository Format: https://wiki.debian.org/DebianRepository/Format · sources.list(5) (deb822, `Signed-By`)
- Sigstore cosign: https://docs.sigstore.dev/ · SLSA: https://slsa.dev/spec/v1.0/
- SPDX: https://spdx.dev/ · CycloneDX: https://cyclonedx.org/ · syft: https://github.com/anchore/syft
- Semantic Versioning: https://semver.org/ · Reproducible Builds: https://reproducible-builds.org/
