# Reliability and Learning Loop

## 1. Scope / Trigger

Use for first-use readiness, optional OCR, Base republishing/enrichment, private retry evidence and canonical packaging. Keep the Agent-only interface and four Base tables. No student table, Web client, automatic marking or cloud upload is implied.

## 2. Signatures

```text
POST /regions/{regionId}/revisions
  {recognitionSource: ocr|ai_vision|teacher, basedOnOcrRunId: string|null, correctedText: string}
POST /problems/{problemId}/publications/lark
GET /health -> status, database, runtimeId, configurationId, ocrProvider, regionDetectionProvider, ocrConfigured, regionDetectionReady
onboarding.py --repo-root . prepare|check|verify
runtime_service.py prepare-db --repo-root .
personal_practice.py plan ... [--event-store class-private.jsonl]
class_practice.py build ... [--event-store class-private.jsonl]
retry_evidence.py context|summary --event-store ... --output ...
```

Migration: `0006_recognition_source`. Current feedback plan: `retry-feedback-plan-v2`; existing v1 plans and event IDs remain readable.

## 3. Contracts

- Recognition source defaults to OCR for old clients. OCR requires a same-region succeeded run; AI/teacher may have no run. Any explicit reference is validated. Never fabricate an OCR attempt. Historical OCR is not the selected baseline for an unrelated current AI revision.
- Migration preserves existing IDs/pointers and marks old revisions OCR. Downgrade refuses non-OCR evidence rather than losing it.
- Before any remote mutation, publisher compares question text, integer revision marker and source relation. Only known prior/current content may advance. Adopt a Base edit as a new local immutable revision before resync; matching text requires only marker advancement. Never overwrite teacher metadata/attachments blindly. These checks are not a remote transaction/CAS guarantee.
- Metadata apply captures and rechecks touched cells before each write. Report partial completion honestly if a later table conflicts.
- `prepare` migrates and starts only this repository's runtime, hidden on Windows. `check/verify` require migration head and healthy API with matching repository/database identity. Never kill an unknown listener. Missing OCR credentials do not block image intake. Report actual image/PDF/Word-input/Word-output capabilities separately.
- Match retry events to a class-scoped private roster by both name and number, never by `Sxxx` alone. Anonymous events do not personalize. Preserve all active error contexts for each original, and do not apply one student's result to a multi-student group.
- Individual planning consumes latest actionable feedback not older than assignment evidence; uncertain/unobserved observations remain context only. A single correct result does not imply mastered.
- Counts are attempts unless explicitly identified as unique students. Accuracy denominator is only correct+partial+incorrect; unknown/unobserved are separate. Category summaries reflect selection targets, not new diagnoses; overlapping category subtotals are not additive headcounts.
- Public `main` history is canonical. Private history is preserved separately, not rebased into public releases. Packages/install copies derive from the same checked source version; never maintain different code under the same version string.
- Windows uses the same runtime helper for migration/start/health; `prepare-db` performs the safe migration preparation without launching a service. See `local-development-launcher.md` for its exact modes and encoding contract.
- Compare both runtime identity (repository/database) and loaded configuration (effective settings, including changed credentials) before reuse. The API computes its opaque marker from startup settings. The probe uses the same Settings class and explicit subprocess environment as migration and serve, including empty overrides. Only the matching live API reports OCR and candidate capabilities. Never return settings values or run cloud validation/model inference on health.
- In a v1 plan, accept either the original 2.3.0 archive ID including roster labels or the later label-independent ID. Verify the supplied projection against that event and its original ID before upgrading both in memory. V2 accepts only canonical IDs. Normalize verified historical IDs on read and before append. Keep unrelated anonymous IDs opaque. Do not rewrite the log.

## 4. Validation & Error Matrix

| Condition | Result | Preserved |
| --- | --- | --- |
| missing OCR baseline on OCR source | 422 | source/crop/prior revisions |
| AI/teacher with no OCR | revision saved, publication eligible | honest null baseline |
| unknown Base text/version/relation | 409 `lark_content_conflict`, no remote mutation | teacher edit + local revision |
| metadata changed since plan | `metadata_changed_before_write` | newly edited cells; prior partial result reported |
| absent/behind migration | readiness blocked; prepare action | existing data; read-only check creates no DB |
| occupied wrong runtime port | explicit runtime error | unrelated process untouched |
| same runtime with stale or absent configuration marker | `runtime_configuration_changed`, `restart_runtime` | no migration or termination of that listener |
| disabled or unconfigured detector | `detection_not_configured` before chat upload | manual and single still work |
| replay of one fact under old and current IDs | one observation, no second append | original log bytes |
| changed observation or invalid old projection | distinct event or validation failure respectively | previously recorded observations |
| no PDF/Word input renderer | capability requires renderer, not false ready | original material |
| one student feedback | private-only projection | other students/group state |
| uncertain/unobserved | append history, no mastery/time change | observation + previous valid result |

## 5. Good / Base / Bad Cases

- Good: no OCR Token, prepare a fresh local database, upload a question, save `ai_vision`, publish explicitly.
- Good: an existing 2.3.0 event and its modern replay count once. A different answer in the same batch remains distinct.
- Base: teacher changes Base text; republish stops, Agent adopts the edit locally, then syncs only the new marker.
- Bad: declare ready after checking a Token/file, run old code on the same port, infer student identity from S001, or mark 10 unreadable answers wrong.

## 6. Tests Required

- Recognition API roundtrip, invalid/cross-region references, old OCR preservation and safe downgrade refusal.
- Publisher no-op, known predecessor, teacher conflict with zero remote mutations, explicit adoption; metadata race check.
- Real isolated empty-DB prepare + healthy HTTP image/revision flow, repeated prepare reuse, unrelated-port protection.
- Same original/multiple causes, per-student isolation, stale vs actionable retry, uncertain/no-observation denominator, v1-to-v2 plan normalization and stable event IDs.
- Full backend/Skill checks, generated OpenAPI drift, package build/verify and tracked-artifact privacy scan. Isolated checks are not live Base/cloud OCR acceptance.
- Test a frozen event produced by the actual 2.3.0 bundle, both v1 ID rules, mixed logs and changed content. Change providers and rotate credentials with an isolated API alive, assert restart action without terminations and reuse after restoring settings.

## 7. Wrong vs Correct

```python
# Wrong: fake provenance and leakage of an individual's outcome to the whole group.
revision = save(text, based_on_ocr_run_id="pretend")
group.mastery = individual_retry.mastery

# Correct: honest provenance; a class-scoped private event informs only that student.
revision = save(text, recognition_source="ai_vision", based_on_ocr_run_id=None)
events = load_private_class_events()
personal_plan = select(roster_student, all_error_contexts, events)
```

## Scenario: Complete Architecture Retirement

### 1. Scope / Trigger

Apply whenever one executable path replaces another. A replacement is incomplete while normal help, unused production symbols or current installation instructions still advertise the former path.

### 2. Signatures

```text
homework2lark.py schema-check|list-selected|get|validate|download-images
variant_catalog.py schema-check|ensure-schema|list-available|validate|write|download-images
```

Same-row `write/attach-diagram/list-available` on homework2lark.py and catalog `migrate-inline` are retired. Original read JSON omits the old always-zero `diagramRequiredCount/diagramReadyCount` fields.

### 3. Contracts

- Current argparse actions and help describe supported behavior only. Unknown/retired commands fail before any Base gateway or write is constructed; do not keep dummy service methods just to return a migration error.
- Data compatibility is distinct: Alembic history, old worksheet manifests, retry events and live legacy Base schemas remain readable until a verified data migration retires them.
- Production schema resolution owns actual validation. Test field dictionaries belong to tests and must not be exported by the production publisher for fixture compatibility.
- Accepted ADRs explain current choices; Superseded ADRs and status-labelled proposals explain history. Current setup/contribution instructions cannot require deleted Web tooling. Specs/tests own executable details rather than copying a second current workflow into every historical document.

### 4. Validation & Error Matrix

| Condition | Result | Side effects |
| --- | --- | --- |
| retired CLI action | argparse exit 2 with supported choices | no Base access |
| current independent variant write | normal catalog validation/idempotency | only authorized catalog mutation |
| old persisted manifest/event/Base format | retained compatibility rules | no forced history rewrite |
| npm command in current setup/contribution guide | repository instruction regression fails | none |

### 5. Good / Base / Bad Cases

- Good: remove dead same-row commands/helpers, retain independent catalog behavior and data readers.
- Base: legacy caller receives invalid-choice before accessing its target; current help names only valid alternatives.
- Bad: leave a full `--replace-all` action that always fails, invent zero counts for absent capability, or remove migration history because old table names look obsolete.

### 6. Tests Required

- Skill CLI tests: retired actions reject with exit 2, do not appear in usage/help, and never construct a Base gateway.
- Existing catalog/publisher tests: active writes remain idempotent and both supported Base schemas still resolve from independent fixtures.
- `test_repository_instructions.py`: current README/AI_INSTALL/CONTRIBUTING do not require a JavaScript workspace.
- Full Skill/package verification after resource changes; preserve unrelated in-progress source and rebuild generated output from the same tree.

### 7. Wrong vs Correct

```text
Wrong: new path works -> keep old commands as permanent error-only methods -> old docs stay Accepted
Correct: migrate real consumers -> remove dead actions/helpers -> mark old decisions -> verify current path
```
