# Designsystem

> **Status:** Entwurf (Phase 0), basiert auf [ADR-0014](../adr/ADR-0014-react-typescript-frontend.md) (Proposed).
> Phase 0 liefert ein Designkonzept, **keine** Implementierung (REQ-UI-013). Alle Token-Werte sind **Vorschläge**;
> Kontrastwerte sind vor der Umsetzung mit einem Kontrastprüfer zu messen und hier nachzutragen (C-006).
> Ansichten und Abläufe: [UX_SPECIFICATION.md](UX_SPECIFICATION.md).

Abgedeckte Anforderungen: REQ-UI-001, REQ-UI-002, REQ-UI-003, REQ-UI-008, REQ-UI-009, REQ-UI-011, REQ-UI-012,
REQ-MON-009 ([REQUIREMENTS.md](../REQUIREMENTS.md)).

Technische Basis (Proposed, ADR-0014): React + TypeScript, Tailwind CSS, shadcn/ui (Radix-Primitives),
TanStack Query/Table/Router, i18next. Das Designsystem wird als Tailwind-Theme auf CSS-Variablen abgebildet; Komponenten
aus shadcn/ui werden in das Repository übernommen und an diese Tokens angepasst.

---

## 1. Designprinzipien

| # | Prinzip | Bedeutung für Entwürfe |
|---|---|---|
| D1 | **Instrument statt Dashboard-Template** | Die Oberfläche ist ein Messgerät für Netzbetrieb: jede Fläche zeigt etwas Entscheidungsrelevantes. Keine Deko-Grafiken, keine KPI-Kacheln ohne Handlungsbezug, keine Farbverläufe. |
| D2 | **Ruhig** | Neutraler Grundton, Farbe nur für Status und primäre Aktion. Im Normalzustand ist der Bildschirm fast farblos; Abweichungen fallen dadurch sofort auf. |
| D3 | **Dicht** | Netzbetrieb braucht viele Daten pro Bildschirm. Kompakte Tabellen (Zeilenhöhe 32 px Standard, 28 px kompakt), Tabellarziffern, keine überdimensionierten Abstände. |
| D4 | **Präzise** | Exakte Werte mit Einheit, Zeitzone und Quelle. Keine gerundeten Prozentangaben, wo Bytes gemeint sind. Soll- und Ist-Zustand sind visuell unterscheidbar. |
| D5 | **Gefahr ist sichtbar** | Zerstörerische oder riskante Aktionen sind farblich und textlich gekennzeichnet und brauchen eine passende Bestätigung ([UX_SPECIFICATION.md](UX_SPECIFICATION.md)). |
| D6 | **Ehrlich** | Unbekannte, veraltete oder nicht verfügbare Daten werden als solche gezeigt („unbekannt", „Stand vor 3 min", „nicht verfügbar: …"), nie durch Platzhalterwerte ersetzt. |
| D7 | **Eigenständig** | Kein Nachbau proprietärer Router-UIs (Layout, Iconografie, Farbschemata oder Begriffe fremder Hersteller werden nicht kopiert). Konventionen der Netzwerktechnik (z. B. CIDR-Notation, Interface-Namen) werden selbstverständlich verwendet. |

## 2. Farbsystem

Farben werden ausschließlich über **semantische Tokens** verwendet; Rohwerte erscheinen nur in der Token-Definition.
Die Werte sind als OKLCH-nahe Abstufungen gedacht und hier als Hex angegeben (Vorschlag).

### 2.1 Neutrale und Akzent-Tokens

| Token | Verwendung | Light | Dark |
|---|---|---|---|
| `--color-bg` | Seitenhintergrund | `#F6F7F9` | `#0E1116` |
| `--color-surface` | Karten, Tabellen, Panels | `#FFFFFF` | `#161A21` |
| `--color-surface-raised` | Popover, Dialoge, Menüs | `#FFFFFF` | `#1D222B` |
| `--color-surface-sunken` | Code-/Config-Blöcke, Eingabefelder | `#EEF0F3` | `#0B0E12` |
| `--color-border` | Standardrand, Tabellenlinien | `#DDE1E7` | `#2A303A` |
| `--color-border-strong` | Fokus-nahe Ränder, Trenner in dichten Tabellen | `#C3C9D2` | `#3A4250` |
| `--color-text` | Primärtext | `#14181F` | `#E6E9EE` |
| `--color-text-muted` | Sekundärtext, Labels | `#5A6372` | `#9AA3B2` |
| `--color-text-subtle` | Platzhalter, deaktiviert | `#8A93A1` | `#6B7483` |
| `--color-accent` | Primäre Aktion, Links, Auswahl | `#2F5BD3` | `#7C9DF5` |
| `--color-accent-contrast` | Text auf Akzentfläche | `#FFFFFF` | `#0E1116` |
| `--color-accent-subtle` | Auswahlhintergrund, Hover | `#E7EDFC` | `#1C2742` |
| `--color-focus-ring` | Fokusindikator (immer sichtbar, 2 px + 2 px Offset) | `#2F5BD3` | `#9DB6FF` |
| `--color-danger-action` | Gefährliche Aktionen (Buttons) | `#B42318` | `#F0857A` |

### 2.2 Statusfarben

Statusfarben sind **dezent** (gedämpfte Hintergründe, kräftiger nur Icon und Text) und wurden so gewählt, dass sie sich
auch bei Rot-Grün-Schwäche über Helligkeit und Ton unterscheiden (Blau/Orange-Achse statt reinem Rot/Grün für die
häufigsten Paare). Die Eignung ist mit einer Farbenblindheitssimulation zu prüfen, bevor die Werte als final gelten.

| Status | Bedeutung | Icon (Form) | Text-/Icon-Farbe Light / Dark | Hintergrund Light / Dark |
|---|---|---|---|---|
| `ok` | betriebsbereit, bestätigt | Kreis mit Haken | `#1F7A4D` / `#5CCB94` | `#E6F4EC` / `#12291E` |
| `warn` | beeinträchtigt, Aufmerksamkeit nötig | Dreieck mit Ausrufezeichen | `#9A5B00` / `#F2B54C` | `#FDF1DC` / `#2E2410` |
| `critical` | Ausfall, Fehler, Gefahr | Achteck mit Kreuz | `#B42318` / `#F0857A` | `#FCE8E6` / `#33171A` |
| `info` | Hinweis, laufender Vorgang | Kreis mit „i" | `#2F5BD3` / `#8DA9F7` | `#E7EDFC` / `#18223A` |
| `unknown` | kein Datenstand, offline, veraltet | Kreis gestrichelt mit „?" | `#5A6372` / `#9AA3B2` | `#EEF0F3` / `#1D222B` |
| `pending` | wartet auf Bestätigung (pending-confirm) | Sanduhr | `#6B4FBF` / `#B3A0F2` | `#EFEAFB` / `#241D3A` |

**Regel: Status nie nur über Farbe.** Jeder Status hat Icon-Form **und** Textlabel (z. B. „Offline", „Pending confirm").
In Diagrammen werden Serien zusätzlich über Linienstil oder Marker unterschieden.

### 2.3 Dark und Light Mode

- Alle Tokens als CSS-Variablen auf `:root` (Light) und `[data-theme="dark"]`; Default folgt `prefers-color-scheme`,
  Benutzerwahl (System/Hell/Dunkel) wird im Benutzerprofil gespeichert (REQ-UI-002).
- Kein Theme-Flackern: Theme-Attribut wird vor dem ersten Render gesetzt (kleines Inline-Skript mit CSP-Hash bzw. Nonce).
- Dark Mode ist kein invertierter Light Mode: Flächen werden mit steigender Ebene heller statt mit Schatten abgegrenzt.
- Diagrammfarben haben eigene Werte pro Modus (Abschnitt 7).

## 3. Typografie

| Rolle | Schrift (Vorschlag) | Lizenz | Hinweis |
|---|---|---|---|
| UI-Text | **Inter** (variable) | SIL Open Font License 1.1 (Recherchestand 2026-12, vor Übernahme prüfen) | Tabellarziffern (`font-feature-settings: "tnum"`) in Tabellen und Metriken; Alternative: IBM Plex Sans (OFL) |
| Monospace | **JetBrains Mono** oder **IBM Plex Mono** | SIL OFL 1.1 (Recherchestand 2026-12, vor Übernahme prüfen) | IP-Adressen, Präfixe, MAC-Adressen, Interface-Namen, Konfiguration, Diffs, Fehlercodes, Request-IDs |

- Schriften werden **selbst gehostet** (WOFF2 aus dem Build, ausgeliefert vom Controller). Keine externen Font-CDNs, keine
  Drittanbieter-Requests aus der UI (Datenschutz, Air-Gap-Fähigkeit, CSP `font-src 'self'`).
- Lizenztexte der Schriften werden im Paket mitgeliefert und in die Drittlizenzprüfung aufgenommen
  ([LICENSING.md](../development/LICENSING.md), [ADR-0024](../adr/ADR-0024-licensing-and-third-party-compliance.md)).

**Typografische Skala (Vorschlag, rem bei 16 px Basis):**

| Token | Größe / Zeilenhöhe | Gewicht | Verwendung |
|---|---|---|---|
| `--text-xs` | 12 / 16 px | 400–500 | Tabellen-Metadaten, Achsenbeschriftungen, Badges |
| `--text-sm` | 13 / 20 px | 400 | Standard in Tabellen und Formularen (dicht) |
| `--text-base` | 14 / 22 px | 400 | Fließtext, Dialoge |
| `--text-md` | 16 / 24 px | 600 | Kartentitel |
| `--text-lg` | 20 / 28 px | 600 | Seitentitel |
| `--text-xl` | 24 / 32 px | 600 | Overview-Kennzahlen (sparsam) |
| `--text-mono-sm` | 12.5 / 18 px | 400 | Config, Diffs, IPs in Tabellen |

Keine Großbuchstaben-Überschriften über ganze Zeilen; Zahlen rechtsbündig in Tabellen; IP-Adressen linksbündig in Mono.

## 4. Abstände, Radien, Schatten, Layout

| Token | Wert (Vorschlag) | Verwendung |
|---|---|---|
| `--space-1` … `--space-8` | 4, 8, 12, 16, 20, 24, 32, 48 px | 4-px-Raster; Karteninnenabstand 16 px (dicht) / 20 px |
| `--radius-sm` | 6 px | Eingabefelder, Badges, Buttons |
| `--radius-md` | 8 px | Menüs, Popover, Toasts |
| `--radius-lg` | 12 px | Karten, Dialoge |
| `--radius-full` | 9999 px | Status-Punkte, Avatar |
| `--shadow-sm` | `0 1px 2px rgb(16 24 40 / 0.06)` | Karten im Light Mode (optional, statt Rand) |
| `--shadow-md` | `0 4px 12px rgb(16 24 40 / 0.10)` | Popover, Dialoge |
| `--shadow-none` | `none` | Dark Mode: Ebenen über Flächenfarbe |
| `--border-width` | 1 px | Standard |
| `--sidebar-width` | 248 px (eingeklappt 56 px) | Hauptnavigation |
| `--topbar-height` | 48 px | Kontextleiste (Router-/Tenant-Kontext, Suche, Verbindungsindikator) |
| `--commitbar-height` | 44 px | Commit-Leiste (nur sichtbar bei offenen Änderungen) |
| `--content-max-width` | keine für Tabellen; 1200 px für Formulare | Tabellen nutzen volle Breite |

Schatten werden sparsam eingesetzt; Hierarchie entsteht primär über Fläche und Rand.

## 5. Komponenten

Jede Komponente existiert in Light/Dark, ist tastaturbedienbar und hat definierte Zustände (default, hover, focus-visible,
active, disabled, loading, error).

| Komponente | Spezifikation |
|---|---|
| **Karte** | `surface`, Radius 12 px, 1 px `border`, Titel (`text-md`) + optionale Aktionen rechts + optionaler Status-Badge; Inhalt dicht. Keine verschachtelten Karten. |
| **Datentabelle** | TanStack Table; **serverseitige** Pagination (Cursor), Sortierung und Filter gemäß [API_DESIGN.md](../api/API_DESIGN.md) Abschnitt 6; Spaltenauswahl und -breite pro Benutzer gespeichert; fixierter Kopf; Zeilenhöhe 32/28 px; Mono-Spalten für Netzobjekte; Auswahl mit Checkbox für Massenaktionen; Virtualisierung ab ca. 200 sichtbaren Zeilen; Anzeige „ca. N Einträge", wenn nur Schätzung vorhanden; leere, Lade- und Fehlerzustände eingebaut; Export (CSV/JSON) nur als serverseitiger Job bei großen Mengen. |
| **Status-Badge** | Icon-Form + Label + Statusfarbe (Abschnitt 2.2); Größen sm/md; optional Tooltip mit Zeitstempel und Quelle („Agent, vor 12 s"). |
| **Diff-Viewer** | Zwei Modi: **Modell-Diff** (strukturierter Baum: hinzugefügt/geändert/entfernt pro Objekt, Pfadanzeige) und **Artefakt-Diff** (zeilenbasiert, unified oder side-by-side, Mono, Zeilennummern). Markierung zusätzlich durch `+`/`−`-Präfix und Icons, nicht nur Farbe. Secrets erscheinen als `***` mit Hinweis „geändert". Gefahrenmarker an kritischen Pfaden (Management-Interface, BGP-Export, Firewall-Default-Policy). Große Diffs eingeklappt mit Zusammenfassung pro Bereich. |
| **Commit-Leiste** | Am unteren Rand im Router-Kontext fixiert, sobald der Candidate Änderungen enthält: Anzahl Änderungen, Validierungsstatus, Buttons „Diff", „Verwerfen", „Commit…"; bei `pending-confirm` Countdown und „Bestätigen"/„Jetzt zurückrollen". Wireframe in [UX_SPECIFICATION.md](UX_SPECIFICATION.md). |
| **Gefahrenbestätigung** | Dialog mit `critical`-Kennzeichnung, Klartext der Auswirkung („Diese Änderung betrifft das Interface, über das Sie gerade verbunden sind"), Liste der betroffenen Objekte, erzwungener Commit-Confirmed-Modus wo vorgeschrieben (REQ-FW-010); bei hoher Tragweite Eingabe des Router-Namens zur Bestätigung. Primärbutton in `danger-action`; Fokus startet auf „Abbrechen". |
| **Toast** | Kurzmeldungen unten rechts, max. 3 gleichzeitig, Erfolg verschwindet nach 5 s, Fehler bleiben bis zur Bestätigung; `aria-live="polite"` (Fehler `assertive`); enthält bei Fehlern Link „Details". Toasts melden nie Erfolg für nicht bestätigte Router-Änderungen (nur „angenommen"). |
| **Fehlerdialog** | Titel (übersetzt nach `code`), Beschreibung, Abschnitt „Technische Details" mit `code`, `request_id`, Zeitstempel (UTC), HTTP-Status, betroffenem Feld (`pointer`); Button „Details kopieren" (kopiert als Text/JSON ohne Secrets) (REQ-UI-008). |
| **Formularfelder** | Label oben, Hilfetext unten, Fehlermeldung unter dem Feld mit Icon; Spezialfelder: CIDR-Eingabe (IPv4/IPv6, Validierung clientseitig nur als Hilfe, maßgeblich serverseitig), Port-/Bereichsfeld, Bandbreitenfeld mit Einheitenwahl (kbit/s, Mbit/s, Gbit/s), ASN-Feld (asplain), Secret-Feld (write-only, zeigt „gesetzt" statt Wert). |
| **Kontextleiste** | Zeigt globalen Kontext oder Router-Kontext (Name, Status-Badge, Revision, Rolle), Tenant-Wechsler (falls berechtigt), globale Suche (Cmd/Ctrl+K), WebSocket-Verbindungsindikator. |
| **Capability-Hinweis** | Inline-Hinweis `unknown`-Stil: „Nicht verfügbar: Kernel-Modul `vrf` fehlt" mit Link zur Capability-Ansicht; deaktivierte Steuerelemente erklären immer, warum. |
| **Leerer Zustand** | Kurzer Satz, was hier erscheinen würde, und die passende Primäraktion (nur wenn berechtigt); keine Illustrationen. |
| **Skeleton** | Für Ladezustände von Tabellen und Karten in der finalen Geometrie (verhindert Layoutsprünge). |

## 6. Icons

- Vorschlag: **lucide** (ISC-Lizenz laut Recherchestand 2026-12; die Aufgabenstellung nennt MIT – vor Übernahme prüfen und in
  [LICENSING.md](../development/LICENSING.md) festhalten). Einheitliche Strichstärke 1.5 px, Größen 16 px (Tabellen) und 20 px (Navigation).
- Icons ergänzen Text, ersetzen ihn nicht (Ausnahme: Icon-Buttons mit `aria-label` und Tooltip).
- Keine Herstellerlogos oder an proprietäre Produkte angelehnte Symbole.

## 7. Diagramme

| Regel | Festlegung |
|---|---|
| Einheiten | Traffic in **bit/s** (nicht Byte/s), Pakete in **pps**; Byte-Werte nur für Volumen (z. B. Monatsvolumen) und dann ausdrücklich in B/kB/MB … |
| Präfixe | **SI-Präfixe** (k = 10³, M = 10⁶, G = 10⁹) für bit/s und pps; Binärpräfixe (KiB, MiB) nur für Speichergrößen |
| Zahlenformat | lokalisiert (de: `1,25 Gbit/s`, en: `1.25 Gbit/s`), drei signifikante Stellen in Achsen, exakte Werte im Tooltip |
| Zeitachse | lokale Zeit des Browsers, Umschalter auf UTC; Zeitzone in der Achsenbeschriftung; Tooltip zeigt beide |
| Richtung | RX und TX getrennt; Darstellung TX oberhalb, RX unterhalb der Nulllinie optional („Spiegeldiagramm") |
| Counter-Resets | Raten werden serverseitig reset-sicher berechnet (REQ-MON-009); erkannte Resets/Neustarts werden als vertikale Marker mit Tooltip („Zählerreset: Agent-Neustart 14:02 UTC") dargestellt; Datenlücken werden als Lücke gezeigt, nicht interpoliert |
| Live-Modus | Kennzeichnung „Live" mit Auflösung (z. B. 1 s), Pausieren möglich; Wechsel von Live- auf historische Daten zeigt die Aggregationsstufe |
| Serienfarben | eigene Diagramm-Palette pro Modus (6 Farben, Reihenfolge fest), zusätzlich Linienstile für Barrierefreiheit; Statusfarben nicht für Serien wiederverwenden |
| Bibliothek | offen: ECharts vs. uPlot vs. Recharts ([OQ-012](../memory/OPEN_QUESTIONS.md#oq-012)); Anforderungen: Canvas-Rendering für hohe Punktzahlen, Live-Append, Tastaturzugang zu Datenpunkten oder Tabellenalternative, Theme über Tokens |

Jedes Diagramm bietet eine **Tabellenansicht** der Daten (Barrierefreiheit und Präzision).

## 8. Animationen

- Nur funktional: Zustandswechsel (Dialog öffnen, Toast, Ausklappen), Dauer 120–200 ms, `ease-out`.
- Keine Dauerschleifen außer Ladeindikatoren und dem Commit-Confirmed-Countdown (dieser ändert nur Zahl und Fortschritt).
- `prefers-reduced-motion: reduce` → Übergänge auf 0 ms bzw. Überblenden ohne Bewegung; Live-Diagramme springen statt zu gleiten.

## 9. Barrierefreiheit

Ziel: **WCAG 2.2 AA** (REQ-UI-012).

- Kontrast Text ≥ 4,5 : 1, große Schrift und UI-Komponenten ≥ 3 : 1; Prüfung aller Token-Paare in beiden Modi in CI
  (automatisierter Token-Kontrasttest) – Ergebnisse erst nach Messung eintragen.
- Vollständige Tastaturbedienung, sichtbarer Fokus (Token `focus-ring`), logische Fokusreihenfolge, Fokusfalle in Dialogen,
  Rückkehr des Fokus nach Schließen; Mindestzielgröße 24 × 24 px (WCAG 2.2, 2.5.8).
- Semantisches HTML und Radix-Primitives; Tabellen mit `<th scope>`; Live-Regionen für Statusänderungen gedrosselt
  (keine Ansage pro Metrik-Update).
- Formulare: Fehler mit Text, programmatisch verknüpft (`aria-describedby`).
- Automatisierte Prüfungen (z. B. axe-core in Playwright) plus manuelle Prüfung mit Screenreader vor Phasenfreigaben
  ([TEST_STRATEGY.md](../development/TEST_STRATEGY.md)).

## 10. Internationalisierung

REQ-UI-003: Deutsch und Englisch; Englisch ist Fallback-Sprache.

- **Keine verketteten Strings**; ganze Sätze als Übersetzungsschlüssel mit Platzhaltern.
- **ICU MessageFormat** für Plurale und Auswahl (z. B. `{count, plural, one {# Änderung} other {# Änderungen}}`).
- Zahlen, Einheiten, Datum und Zeit über `Intl` (`NumberFormat`, `DateTimeFormat`, `RelativeTimeFormat`); eigene
  Formatter für bit/s, pps und Bytes mit den Regeln aus Abschnitt 7.
- Netzwerkobjekte (IP, Präfix, ASN, Interface-Namen, Konfigurationsschlüssel) werden **nie** übersetzt oder lokalisiert formatiert.
- Fehlermeldungen werden über `code` übersetzt; fehlt eine Übersetzung, erscheint der englische `title` plus `code`.
- Layouts vertragen 30 % Textverlängerung (Deutsch); keine festen Breiten für Buttons mit Text.
- Übersetzungsschlüssel werden in CI auf Vollständigkeit geprüft (de/en).

## 11. Umsetzungshinweise für Phase 1

- Tokens als einzige Quelle (z. B. `web/src/styles/tokens.css`), daraus Tailwind-Theme; ein Lint verbietet Rohfarben in Komponenten.
- Komponentenkatalog (z. B. Storybook oder Ladle, Entscheidung in Phase 1) mit Light/Dark und Zustandsvarianten als
  Grundlage für visuelle Regressionstests.
- Content Security Policy ohne `unsafe-inline` für Skripte; keine externen Ressourcen.
