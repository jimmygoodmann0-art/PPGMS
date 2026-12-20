# Puntland Presidential Guard Management System (PPGMS): adaptation report

Somali: **Ciidanka Madaxtooyada Puntland** · English: **Puntland Presidential Guard** · Short name: **PPGMS**

## 1. Assessment (what the code actually is)
Django 5 + DRF, PostgreSQL, React/TypeScript (Vite), one Docker image (Render). Scoped RBAC (roles x org-unit scope), append-only audit log,
MFA, effective-dated personnel history. Ranks (`ranks`), command appointments (`personnel_command_appointments`) and unit assignment
(`organizational_units`) were already three separate tables, so "appointment is not rank" needed no redesign.

## 2. What changed
| Area | Change |
|---|---|
| Ranks | 14 Somali ranks seeded in `apps/ranks/catalogue.py` (`PPG_RANKS`), codes `PPG-01..PPG-14`, `sort_order` 1..14 (higher = more senior), Somali in `name_so`, English equivalent in `name_en`, new optional `abbreviation` (G. Dhexe, G. Sare). Migrations `0007` (field) and `0008` (data, reversible). |
| Legacy ranks | The 18-rank legacy list (`PA-xx`) is **retired, never deleted or auto-mapped**: inactive, `sort_order` + 1000, so nobody is orphaned or silently re-ranked. People holding one must be moved by an authorised user (`report_rank_remap` counts them). |
| Structure | `apps/organization/ppg_structure.py` + `apply_ppg_structure [--apply]`: command unit `PPG`; below it the **capital city's Guard** `PPG-GAROWE` (the Guard exists in four cities; only the capital is modelled; `add_ppg_city` adds others with the same pattern); below that the **two** Horin: `PPG-HORIN-ESCORT` (accompanies the President) and `PPG-HORIN-RESERVE`. Names are working labels from your description; rename them in the UI. An earlier single `PPG-HORIN` is renamed to the escort Horin, not duplicated (unit types `PPG_COMMAND` and the legacy template's `HORIN`, so Koox and Unug can sit below each Horin). Nothing else is created. |
| Horin roster | New page **Horin roster** (`/horin`, backend `GET /api/v1/personnel/horin-roster/`): serving members of the escort and reserve Horin, most senior first, same read scope as the personnel list. Moving someone between Horin is the existing Transfer action. |
| Horin tools | On the **Horin roster** page: (1) *readiness today* per Horin (strength, available, on approved leave, other statuses; leave counts appear only to readers allowed to see leave; no medical detail), (2) *leadership gaps* (vacant commander/deputy offices, a member who is not junior to the Horin leader, deputy outranking commander), (3) *reserve activation*: tick people and move them between Horin with a required reason (`POST /api/v1/personnel/horin-move/`, up to 50, all-or-nothing, same checks/history/audit as Transfer, office holders must be released first). Read: `GET /api/v1/personnel/horin-overview/`. Logic in `personnel/horin.py`. |
| Leadership | Appointment types `TALIYE_PPG` (commander) and `KU_XIGEEN_PPG` (deputy). **No appointments and no people are created.** Both holders are expected to be Gaashaanle Sare, stored as rank, not as appointment. |
| Chain of command | `personnel/services.py: line_allowed / is_command_pair`: a supervisor must be strictly senior, **except** the commander -> deputy line at equal rank, valid only while both open appointments exist in the same unit. Applied to supervisor edits, rank changes and change-requests. |
| Identity | Branch display name, unit names, app name, short name, page titles, manifest, login, dashboard, PDFs, e-mails, MFA issuer, offline/about/privacy pages. Ministry-of-Security and Defence-Force emblems removed. |
| Logo | The official Presidential Guard emblem ("Ciidanka Madaxtooyada Puntland / Presidential Guard"), supplied by you, is used as `frontend/public/ppg-logo.jpg` and for the icon set (favicon, PWA, Apple touch). To change it, replace those files. |
| Deployment | `Dockerfile` start-up runs `apply_ppg_structure --apply` instead of `apply_legacy_structure --apply`. `seed_reference_data` no longer creates Bari/Nugaal/Mudug (flag `--with-test-regions` exists for test fixtures only). |
| Tests | Rank codes `PA-xx` -> `PPG-xx` in existing tests; rank tests rewritten; new `apps/core/tests/test_ppg_identity.py`. |

**Deployment names:** the Render blueprint now creates web service `ppgms` and database `ppgms-db` (database `ppgms`, user `ppgms_user`); the settings defaults, Docker Compose files, CI, backup scripts (`ppgms-*.dump.age`) and deploy docs use `ppgms` / `ppgms_owner` / `ppgms_app`. A blueprint with new names creates a new service and an empty database, so an existing legacy deployment is not renamed or migrated by this change.

**Rename of the old identifiers (done):** the service-branch key is now `PPG` (organization migration `0016_rename_branch_code_to_ppg` renames it on databases created earlier, and gives it the Presidential Guard names only if they were still the defaults), environment variables are `PPGMS_*`, the API profile key is `guard`, log/check/browser-storage identifiers use `ppgms`, and the old regional template lives in `legacy_structure.py` / `apply_legacy_structure`. Three migration *file names* still contain the old word (`0003_official_puntland_army_ranks`, `0006_army_rank_categories`, `0003_puntland_army_structure`): they are recorded in existing databases' migration history and must not be renamed. Release-history documents (CHANGELOG, CHANGE_REPORT_*, DELIVERY_REPORT, MERGE_NOTES, CHANGED_FILES) are left as written, since they describe earlier releases. Existing databases that stored unit codes with the old suffix (for example `BARI-ARMY-A`) keep those codes; only newly created units use the new suffix. The vehicle position-archive trigger setting was renamed from the old prefix to `ppgms.purge_archive`: a database created before this change must be recreated or have that trigger function re-installed.

## 3. Modules
- **Retained as is:** accounts/MFA, audit, notifications, workflows (reports/approvals), personnel, attendance, documents, analytics, dashboard.
- **Retained with Guard terminology:** branding, ranks, organization (one command, two Horin), appointments.
- **Decision (owner): all legacy modules stay as they are; none are to be trimmed or disabled.** Retained, unmodified: vehicles, weapons, equipment, logistics, food, PPE, payroll/survivors, training, leave, schedules, medical, promotion, issuance, integrations. Nothing was disabled.
- **Legacy, unused by default:** `legacy_structure.py` / `apply_legacy_structure` (regions, Guuto, Urur) and the legacy unit types and appointment types (Taliye Qaybeed...). They remain only because existing tests and data refer to them.

## 4. Deploy / migrate
```
python manage.py migrate                # ranks 0007, 0008 (transactional on PostgreSQL)
python manage.py seed_reference_data    # idempotent
python manage.py apply_ppg_structure           # dry run
python manage.py apply_ppg_structure --apply   # writes, audited
python manage.py report_rank_remap      # who still holds a retired rank
```
Back up the database first. **Rollback:** `python manage.py migrate ranks 0006` reactivates the legacy ranks and deactivates (does not delete) the PPG ranks; units created by
`apply_ppg_structure` can be deactivated in the Organization page. Existing legacy regions/units are not touched by the upgrade.

## 5. Verification status (honest)
- Done: Python byte-compile of the whole backend; logic reviewed against the models.
- **NOT run:** the Django test suite and the frontend typecheck/lint/build. The build environment had no Django, PostgreSQL, or network, so no test result is claimed.
  Run `cd backend && python manage.py test` (PostgreSQL needed for the audit triggers) and `cd frontend && npm ci && npm run typecheck && npm test` before release.
  Expect to fix a few tests that encode old legacy assumptions.

## 6. Assumptions and decisions needed
1. **Logo:** done, official emblem supplied and installed.
2. **Rank chart** ("Darajada Ciidanka Soomaaliyeed") was supplied later and matches the seeded names, order and English labels. Insignia are cropped to `frontend/public/ranks/PPG-NN.png` and shown on the Ranks page. The chart also gives Arabic names; there is no Arabic field, so they are not stored. The chart title says Somali legacy, so confirm the Guard uses the same insignia.
3. Rank classes (enlisted/warrant/officer) were inferred from the English equivalents.
4. People on retired legacy ranks: provide a mapping or re-rank manually.
5. Existing legacy regional units/data: keep as history or retire? Not removed.
6. Each Horin has its own commander and deputy and one Koox (Active Koox, Reserve Koox; working labels) (offices `TALIYE_HORIN`, `KU_XIGEEN_HORIN`, working labels) and may hold Koox and Unug sub-units as in the legacy template; no person or sub-unit is created until you give the real details. The Guard commander and deputy sit above both Horin. Responsibility matrix for commander/deputy roles (the deputy has no automatic admin rights; assign roles explicitly). Roles such as `regional_chief` do not fit a one-Horin force; propose a trimmed role set.
7. legacy modules (weapons, vehicles, payroll, food...): decided, they all stay. The role list is also left as is; the deputy commander still gets no automatic administrator rights.
8. Somali UI text beyond the branding strings was not re-reviewed by a Somali speaker; sample-data seeding (`PPGMS_SAMPLE_MODE`) still targets legacy regions and is not supported for PPG.
9. The Colonel (Gaashaanle Sare) and his deputy lead the whole Presidential Guard in every city (offices `TALIYE_PPG`, `KU_XIGEEN_PPG` on the command `PPG`); each Horin has its own commander and deputy. Only the capital (assumed Garowe, `PPG-GAROWE`) is built. Another city later: `python manage.py add_ppg_city CODE --name-so ... --name-en ... --apply` creates the same pattern (city, escort and reserve Horin, one Koox each). There is no city-level commander: the Horin leaders report straight to the Colonel and his deputy (confirmed). The city unit only groups its Horin.
10. Every Horin (escort and reserve, and any city added later) gets the legacy template's five standard sections as units: Operations (Howlgelin), Administrative Office (Xafiiska), Finance (Maamulka Lacagta), Logistics and Supply (Saadka), Medical (Xubinta Caafimaadka). All seven default department tags are kept (Command and Administration, Human Resources, Medical Services, Finance, Logistics, Communications, Training). Please confirm the section names and Somali labels; they are the legacy template's. Nothing was invented; the default department tags are legacy and editable.
