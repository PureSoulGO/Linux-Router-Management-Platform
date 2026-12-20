# ADR-0014: React und TypeScript für das Webinterface

| Feld | Wert |
|---|---|
| Status | Proposed |
| Datum | 2026-12-20 |
| Entscheider | Projektinhaber (ausstehend) |
| Betroffene Komponenten | Webinterface (`web/`), `rp-controller` (Auslieferung statischer Assets, CSP), CI |
| Verwandte ADRs | [ADR-0001](ADR-0001-modular-monorepo.md), [ADR-0017](ADR-0017-api-versioning.md), [ADR-0019](ADR-0019-monitoring-and-metrics-storage.md), [ADR-0024](ADR-0024-licensing-and-third-party-compliance.md) |
| Anforderungen | REQ-UI-001 bis REQ-UI-013, REQ-API-002, REQ-API-007, REQ-SEC-012 |

## Kontext

Das Webinterface ist das primäre Werkzeug für Betreiber und – eingeschränkt – für Kunden. Es zeigt große
Datenmengen (Routen, conntrack-Einträge, Audit-Ereignisse) mit serverseitiger Pagination (REQ-UI-009),
Konfigurations-Diffs (REQ-UI-006), Live-Metriken über WebSocket (REQ-UI-007), Topologien (REQ-UI-010), Dark
und Light Mode (REQ-UI-002) sowie Deutsch und Englisch (REQ-UI-003). Es ist API-first: Das UI nutzt
ausschließlich die öffentliche REST-API und keine privaten Endpunkte (REQ-API-002). Gestaltung und UX sind in
[DESIGN_SYSTEM.md](../frontend/DESIGN_SYSTEM.md) und [UX_SPECIFICATION.md](../frontend/UX_SPECIFICATION.md)
beschrieben.

## Problemstellung

Welcher Frontend-Stack erlaubt ein hochwertiges, barrierearmes, wartbares UI mit starkem Typsystem,
sicherer Auslieferung (strikte CSP) und langfristig verfügbarer Entwicklerbasis, ohne die Betriebsarchitektur
zu verkomplizieren (kein zusätzlicher Node.js-Laufzeitdienst)?

## Betrachtete Alternativen

| Alternative | Stärken | Schwächen | Bewertung |
|---|---|---|---|
| **React + TypeScript (SPA)** | Größtes Ökosystem, ausgereifte Headless-Komponenten (Radix), TanStack-Bibliotheken für Tabellen und Server-State, breite Entwicklerbasis | Viele Einzelbibliotheken, Disziplin bei Abhängigkeiten nötig | **Vorgeschlagen** |
| Vue 3 + TypeScript | Gute DX, offizieller Router/State | Kleineres Angebot an zugänglichen Headless-Komponenten | Gut, aber kein klarer Vorteil |
| Svelte/SvelteKit | Wenig Laufzeit-Overhead | Kleinere Basis; SvelteKit-Vorteile (SSR) hier nicht benötigt | Nicht gewählt |
| Angular | Integriertes Framework, starke Konventionen | Schwergewichtig, steilere Lernkurve, weniger flexibles Designsystem | Nicht gewählt |
| Serverseitige Templates (Go `html/template`) + htmx | Kein Build-Schritt, kleine Angriffsfläche | Live-Dashboards, komplexe Diffs, Tabellenzustände und Topologie schwer umsetzbar; Gefahr, eine zweite, private UI-API neben der REST-API zu bauen | Nicht gewählt; für einfache Notfallseiten denkbar |

## Vorgeschlagene Entscheidung

| Bereich | Wahl (Vorschlag) |
|---|---|
| Sprache | TypeScript im `strict`-Modus, keine `any`-Ausnahmen ohne Begründung |
| Framework | React (aktuelles stabiles Major, Recherchestand 2026-12, nicht verifiziert) |
| Build | Vite; Ausgabe sind ausschließlich statische Dateien mit Content-Hash im Dateinamen |
| Styling | Tailwind CSS mit Design-Tokens (CSS-Variablen) für Dark/Light Mode |
| Komponenten | shadcn/ui (als Quellcode übernommen, im Repo gepflegt) auf Basis von Radix UI Primitives |
| Server-State | TanStack Query (Caching, Invalidation, Retry, Abbruch) |
| Tabellen | TanStack Table (headless, serverseitige Pagination/Sortierung/Filter gemäß API) |
| Routing | TanStack Router (typisierte Routen und Suchparameter) |
| i18n | i18next + react-i18next, Sprachen `de` und `en`; Fehlertexte über API-Fehlercode `code` übersetzt |
| API-Client | aus OpenAPI 3.1 generierte Typen ([ADR-0017](ADR-0017-api-versioning.md)); keine handgeschriebenen DTOs |
| Charts | offen, [OQ-012](../memory/OPEN_QUESTIONS.md#oq-012) |
| Tests | Vitest (Unit/Komponenten), Playwright (E2E), axe-basierte Accessibility-Prüfungen |

**Auslieferung:** Die gebauten Assets werden in das Paket `router-platform-controller` bzw. das Controller-Image
aufgenommen und von `rp-controller` unter Port 8443 ausgeliefert. Es gibt keinen Node.js-Prozess zur Laufzeit
und keine Abhängigkeit von CDNs. Optional können die Assets per Go `embed` in das Binary eingebettet werden.

**Content Security Policy (Ausgangspunkt):**
`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self';
font-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'`.
**Kein `unsafe-inline`, kein `unsafe-eval`.** Zusätzlich `Strict-Transport-Security`, `X-Content-Type-Options:
nosniff`, `Referrer-Policy: no-referrer`, `Cross-Origin-Opener-Policy: same-origin`. Trusted Types werden als
zusätzliche Härtung evaluiert. Ob Radix- oder Chart-Komponenten mit `style-src 'self'` vollständig funktionieren
(DOM-Stilzuweisungen über CSSOM sind erlaubt, `style`-Attribute im HTML nicht), ist in Phase 1 zu prüfen.

## Begründung

React mit Radix/shadcn liefert zugängliche, tastaturbedienbare Primitives (REQ-UI-012), ohne ein fremdes
visuelles Erscheinungsbild aufzuzwingen; das erlaubt ein eigenständiges Designsystem (REQ-UI-001). TanStack
Query/Table passen direkt zu Cursor-Pagination, Filtern und Jobs der API. Eine reine SPA aus statischen
Dateien hält den Betrieb einfach (P7) und ermöglicht eine strikte CSP.

## Vorteile

- Breite Verfügbarkeit von Entwicklern und Bibliotheken; geringes Abhängigkeitsrisiko bei Kernbausteinen.
- Typsicherheit von API bis Komponente durch generierte Typen.
- UI-Updates ändern nichts am Router-Betrieb (REQ-UPD-008).
- Alle UI-Funktionen sind zwangsläufig auch über die API verfügbar.

## Nachteile und Risiken

- npm-Abhängigkeitsbaum ist groß; Supply-Chain-Risiko (gekaperte Pakete, Typosquatting).
  Gegenmaßnahmen: Lockfile, `npm ci`, osv-scanner, Abhängigkeits-Review, möglichst wenige Laufzeitabhängigkeiten.
- shadcn/ui-Komponenten sind kopierter Code; Upstream-Fixes müssen manuell übernommen werden.
- Schnelle Major-Wechsel im React-Ökosystem können Migrationsaufwand erzeugen.
- Strikte CSP kann einzelne Bibliotheken ausschließen.

## Sicherheitsauswirkungen

- XSS-Schutz: React-Escaping, Verbot von `dangerouslySetInnerHTML` (Lint-Regel), strikte CSP (REQ-SEC-012).
- CSRF: Cookie-Session mit `SameSite=Strict` und Synchronizer-Token ([AUTHENTICATION.md](../security/AUTHENTICATION.md)).
- Keine Secrets im Frontend-Bundle; Build-Variablen werden geprüft.
- Kunden-UI zeigt nur Daten, die die API für die Rolle `customer` liefert; Autorisierung geschieht ausschließlich
  serverseitig ([ADR-0023](ADR-0023-resource-ownership-and-tenant-isolation.md)).

## Auswirkungen auf Betrieb und Wartung

- Build-Toolchain (Node.js-LTS, Recherchestand) nur in CI und Entwicklung, nicht auf Routern oder Controllern.
- Frontend-Version ist an die Controller-Version gekoppelt (Lockstep, [ADR-0020](ADR-0020-packages-and-signed-updates.md)).
- Lizenzhinweise der npm-Abhängigkeiten werden in die NOTICE-Erzeugung aufgenommen ([ADR-0024](ADR-0024-licensing-and-third-party-compliance.md)).

## Revisionsbedingungen

- Eine Kernbibliothek (React, Radix, TanStack) wird nicht mehr gepflegt oder ändert ihre Lizenz.
- Strikte CSP lässt sich mit dem Stack nicht einhalten.
- Barrierefreiheits- oder Performanceziele werden nachweislich verfehlt.

## Offene Punkte

- Chart-Bibliothek: [OQ-012](../memory/OPEN_QUESTIONS.md#oq-012).
- Topologie-Darstellung (Graph-Bibliothek) wird mit M-6.1 bewertet.

## Referenzen

- React: https://react.dev/ · TypeScript: https://www.typescriptlang.org/ · Vite: https://vite.dev/
- Tailwind CSS: https://tailwindcss.com/ · shadcn/ui: https://ui.shadcn.com/ · Radix UI: https://www.radix-ui.com/
- TanStack: https://tanstack.com/ · i18next: https://www.i18next.com/
- CSP Level 3: https://www.w3.org/TR/CSP3/ · OWASP XSS Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html
- WCAG 2.2: https://www.w3.org/TR/WCAG22/
