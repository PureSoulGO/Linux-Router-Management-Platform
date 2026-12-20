## Zusammenfassung

<!-- Was ändert dieser PR und warum? Ein Thema pro PR. -->

## Bezug

- Anforderungen: <!-- z. B. REQ-CFG-011 -->
- Arbeitspaket / Meilenstein: <!-- z. B. T-2.08 / M-2.3 -->
- ADR: <!-- z. B. ADR-0012 oder "keiner nötig" (Begründung) -->
- Issue: <!-- Link -->

## Art der Änderung

- [ ] Dokumentation
- [ ] Feature
- [ ] Fehlerbehebung
- [ ] Refactoring ohne Verhaltensänderung
- [ ] Sicherheitsrelevant (Auth, Helper, PKI, Secrets, Mandantentrennung, Paketierung)
- [ ] Architekturänderung (ADR erforderlich)

## Tests

<!-- Nur tatsächlich ausgeführte Tests angeben. Nicht Ausgeführtes als "nicht getestet" kennzeichnen. -->

| Testart | Ausgeführt? | Ergebnis / Umgebung |
|---|---|---|
| Unit | | |
| Integration / Netzwerk-Namespace | | |
| Labor (Proxmox) | | |

## Checkliste ([Definition of Done](../docs/development/DEFINITION_OF_DONE.md))

- [ ] Keine Secrets, Standardpasswörter, produktiven IPs oder ASNs im Diff
- [ ] Keine Shell-Aufrufe mit Benutzereingaben, keine generische Befehlsausführung
- [ ] [Security-Checkliste](../docs/security/SECURITY_CHECKLIST.md) für betroffene Bereiche geprüft, Threat Model bei Bedarf aktualisiert
- [ ] API- und UI-Parität beachtet (falls zutreffend)
- [ ] Betroffene Dokumentation aktualisiert
- [ ] [PROJECT_STATUS.md](../docs/PROJECT_STATUS.md) und [CURRENT_STATE.md](../docs/memory/CURRENT_STATE.md) aktualisiert
- [ ] ADR angelegt bzw. aktualisiert und [DECISIONS.md](../docs/memory/DECISIONS.md) nachgezogen (falls zutreffend)
- [ ] `python3 tools/docs/check_links.py` ohne Fehler

## Risiken und Rollback

<!-- Was kann schiefgehen? Wie wird die Änderung zurückgenommen? -->
