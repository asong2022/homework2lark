# Intake Contract

## Purpose

The intake side of `shi-homework2lark` is Agent-only and orchestrates the local FastAPI from the conversation. The Agent chooses manual framing, configured candidate detection, a whole-image single-question route, or teacher-authorized baseline-new Quark wrongbook images after the teacher selects the collection mode. FastAPI remains the only writer of local evidence; Lark Base receives only eligible catalog projections.

## Entry Modes

| Mode | Detection | Teacher action | Result |
|---|---|---|---|
| `manual` | none | Teacher names questions; Agent determines complete normalized boxes from the original page | One saved crop and public problem ID per explicit box |
| `chat` | configured real detection Provider | Agent shows numbered candidates; teacher explicitly selects IDs | One ProblemRegion/ProblemAsset shell per selected Provider candidate |
| `single` | none | Treat an already-cropped image as one whole-image problem | One manual full-image region |

The normal experience stays in the Agent conversation. Teachers name question numbers or choose visible candidates; they are not asked to calculate or type coordinates.

`start --mode manual` uploads the page exactly once and creates no region. The Agent then writes one explicit `frame` payload for that session. Each region is one complete logical question, uses `normalized_top_left`, contains only `bbox`, and is saved with `selectionSource=manual` and no detection-candidate lineage. The input must contain 1 to 100 unique, finite, positive-area boxes fully inside the image.

One Yescan `StructureInfo`/group remains one candidate. The chat client never splits nested detail blocks or silently combines adjacent candidates. Text, choices and an embedded diagram inside the same group remain one complete question asset. A deliberate split/merge requires teacher confirmation; if the Agent cannot determine a safe complete boundary from the original page, request a one-question screenshot.

## Session Files

Session/selection outputs use schema version `1` and contain only:

- mode and public local asset/problem/region/run IDs;
- source file name, media type and dimensions;
- local API evidence paths;
- normalized/pixel candidate bboxes, reading order and confidence;
- configured Provider/model names and safe warnings.

They must not contain absolute input paths, image bytes/base64, storage keys, file hashes, Provider raw responses, API keys, Base tokens, attachment URLs/tokens, Lark record/field/table IDs or full CLI stderr.

Input images and existing JSON input/session files may use any readable relative or absolute user path, including paths outside the current repository. Generated session, selection and evidence output paths stay under the current working directory so the Skill does not scatter new artifacts without an explicit destination workflow. `-` is allowed only for JSON stdin.

## Command Contract

```text
health
start --file <jpg|jpeg|png> --mode <manual|chat|single> --output <relative-json>
frame --session <manual-session-json> --input <regions-json|-> --output <relative-json>
select --session <json-path> --candidate-id <id>... --output <relative-json>
ocr --problem-id <problem_xxx>
get --problem-id <problem_xxx>
save-revision --problem-id <problem_xxx> --input <json-path|->
publish --problem-id <problem_xxx>
download-evidence --problem-id <problem_xxx> --output-dir <relative-dir>
validate-metadata --input <json-path|->
base_metadata.py preview --input <json-path|->
base_metadata.py apply --input <json-path|->
quark_wrongbook.py baseline|sync|status
quark_wrongbook.py collect-new
quark_wrongbook.py ignore --question-id <id>...
quark_wrongbook.py import (--all-pending | --question-id <id>...)
intake_batch.py start --input <json-path> --state <json-path>
intake_batch.py status --state <json-path>
```

Before image upload, `start --mode chat` requires `regionDetectionProvider=yescan` and `regionDetectionReady=true` from the running service. Provider configuration checks make no external requests. Manual framing and whole-image intake remain available without automatic detection or OCR.

Manual frame input contains only:

```json
{
  "regions": [
    {"bbox": {"x": 0.05, "y": 0.12, "width": 0.9, "height": 0.18}}
  ]
}
```

The Agent derives these values from the original-resolution page after the teacher selects the question. A successful frame result returns the public problem IDs in reading order; OCR does not begin implicitly.

Quark wrongbook is a pre-`single` source adapter. Its first baseline stores current IDs as `baseline_excluded` with zero downloads and zero local/Base writes. Later sync stores only unseen IDs as pending. A teacher add/collect request authorizes `collect-new` to download every pending image into a temporary file and call the same `single` path; a read-only request does not download, while an explicit partial range still uses selected import. These commands stop with public problem IDs and do not themselves run OCR or publish. The full state/privacy contract is in `quark-wrongbook.md`.

For 1～20 ordinary images, `intake_batch.py` supplies resumable per-image orchestration. It uses one batch-wide `single` or `chat` mode, writes progress after every item, skips already-created items on retry and never auto-selects `chat` candidates. Its state contains no absolute paths, question text, student identity or credentials. Read `batch-intake.md` before using it.

`get` and `ocr` deliberately expose selected OCR/corrected text to the current Agent for teacher confirmation, but omit raw Provider response and private storage fields. `publish` omits remote record/table/field IDs from CLI output.

## Revision And Publication Gate

Revision input contains only:

```json
{
  "questionNumber": "12",
  "recognitionSource": "ai_vision",
  "correctedText": "教师确认后的完整题目",
  "correctionNote": "可选说明",
  "basedOnOcrRunId": null
}
```

`questionNumber` is an optional local normalization hint and is not sent to FastAPI. When present, `save-revision` removes a matching outer prefix such as `12.`, `12、` or `第12题：` from `correctedText`; it never removes a different number or a content-leading quantity such as `24支铅笔`. The same value is written separately through question metadata field `题号`. Agents should provide it whenever the source has a visible outer question number.

`recognitionSource` is `ai_vision`, `teacher`, or `ocr`. AI/teacher revisions may omit `basedOnOcrRunId` and never create an OCRRun. Old callers default to `ocr`: a missing basis is filled only from a real latest OCR run. Any supplied OCR ID must be succeeded and belong to this region. Every save appends a ProblemRevision and never edits OCR evidence.

Saving the revision makes it current immediately without another review command. Publication requires valid revision/source/crop plus the declared recognition provenance; only an OCR revision requires an OCR basis. Do not call OCR merely to pass a gate when the Agent can reliably read the source.

Publication preflights Base text/version before any mutation. Unknown remote edits return `lark_content_conflict`; preserve them. To adopt a teacher's Base correction, read the exact remote text, append a matching local revision with its true source, then publish; only the sync version changes when text already matches. Never force-overwrite teacher edits.

For the Quark source, “新增/收录/加入飞书今天或本次新增题” is explicit scope authorization for every current pending item. The Agent runs `collect-new` and does not ask for an item-by-item selection again. “查看/列出/有多少新增” runs only `sync/status`; a partial explicit range continues to use selected `import`. `collect-new` requires an existing baseline, lists the remote catalog once, durably discovers unseen IDs before downloads, and imports pending items one at a time through `single`.

## AI Metadata Boundary

The calling Agent may suggest page fields (`页面名称`, `时间`, `年级`, `页码`, `单元`, `课题名`, `错题来源`, `页面主知识点`, `备注`) and question fields (`题号`, `题目名称`, `分区标题`, `题型`, `对应知识点`, `图表说明`, `标准答案`, `答案备注`). Suggestions must be previewed beside the source/crop/corrected text. Question-side `时间`, `年级`, `页码` and `错题来源` are read-only lookups from the single linked page. Text choices remain inside `题干文本`; non-text choices and diagrams use `题干图片`, while `图片题目` keeps the complete crop.

`典型错例` and `错误表现` on the question row are read-only lookups from teacher-confirmed `错题记录` groups. Metadata enrichment never writes them and never fabricates a fallback student response.

When the teacher provides identities for a corrected assignment, prefer matching handwritten student number plus name against the private class roster and store the exact verified roster name only. Base options follow roster-number order, but student numbers remain private. Without a roster, AI visual reading is provisional and uncertain entries stay in a private exception list. After the corrected question exists in Base, the Agent first records visible real responses, then groups students with the same suggested cause and proposes one `错题记录` row per group. `对应学生` is multi-select, and every group requires a teacher-confirmed batch write.

Confirmed enrichment fills empty Base cells only by default. A non-empty cell is a conflict; replacing it requires a separate explicit confirmation. Enrichment failure cannot modify local evidence or undo a successful publication.

The validator accepts only `problemId`, optional `note`, page fields (`页面名称`, `时间`, `年级`, `页码`, `单元`, `课题名`, `错题来源`, `页面主知识点`, `备注`) and question fields (`题号`, `题目名称`, `分区标题`, `题型`, `对应知识点`, `图表说明`, `标准答案`, `答案备注`). It cannot propose system IDs, attachments, corrected text, review state, grouped-evidence lookups, lookup values or variant cells. It may replace only a numeric or `待整理…` primary-title placeholder; other non-empty teacher titles remain conflicts.

`错题来源` must be one of `教材 / 作业本 / 试卷 / 其他`; `题型` must be one of `选择题 / 填空题 / 判断题 / 计算题 / 解答题 / 操作题 / 应用题 / 开放题 / 其他`. Unknown values are rejected instead of silently adding a Base select option.

After successful publication, metadata enrichment is a standard completion step. `base_metadata.py preview` resolves the current question by hidden system ID plus its single linked page and returns only changed/unchanged/conflicting field names. `apply` requires a conflict-free plan, fills empty cells, and performs readback. Equal values are idempotent; different non-empty values block all writes. A normal enrichment is immediately usable and does not create a second persistent review task.

AI should fill every reliably derivable catalog field, but must not fabricate diagrams, textbook editions, answer evidence or knowledge labels. `图片题目` remains the complete text-plus-visual crop; `题干图片` is only an optional separately extracted non-text visual and never a second problem.

For scanned pages with embedded diagrams, PaddleOCR text/layout output and local visual inspection may run in parallel, but their authority differs: OCR supplies text evidence; the original-resolution page supplies visual truth. Crop both attachments from original pixels, mask only clearly foreign neighboring-question areas when unavoidable, preview locally, upload, then download/read back and visually verify both Base attachments.

For a complex table, the corrected text must preserve every readable title, header, row/column label, unit, value, original blank cell (`____`) and footnote. Use a readable Markdown table; merged/multilevel headers may be repeated or represented in consecutive header rows, but never guessed. An unreadable solving-critical cell is `[?]` and blocks publication and variant generation until the teacher confirms it. The complete crop remains the final visual authority, and the table never becomes a second problem.

## Failure Recovery

- Upload failure creates no source; retry the same input.
- Detection failure retains a successfully uploaded SourceAsset when the API returned one; switch to `manual + frame` if appropriate.
- Region/OCR failure retains source, selected bbox, crop and prior runs. Retry by the same public ID.
- Revision failure retains OCR and earlier revisions.
- Publication rejection retains the revision and reports which required source/revision fact is missing.
- Publication failure retains the corrected local asset. Retry the same problem ID; hidden IDs prevent duplicate questions and exact source-file hashes prevent the same image bytes from creating another page row.
- Direct `intake.py start` returns `source_requires_page_images` for PDF/DOC/DOCX because `/assets` accepts images. Use available local/Agent rendering to produce page images as defined in `source-routing.md`; MinerU/structure extraction is optional. Never pretend the image API directly stored the original document.
- Quark baseline/sync failure leaves the prior private state unchanged. Imported items resume downstream work from their stored public problem ID; baseline history never becomes pending on a later sync.
- Ordinary batch intake preserves every item whose `created` state and session were atomically written. A retry returns `no_change` for those items and calls FastAPI only for `failed` or `pending`; state damage or input digest conflict stops before further uploads.

## Staged Corrected-Work Campaign

When one assignment has many corrected pages, use `staged_intake.py` and the full [staged intake contract](staged-intake.md). This is a private evidence/progress layer before the existing mistake-group preview and confirmed Base write.

- One campaign freezes one rendered blank template, one private roster snapshot, and one assignment code.
- Default budget is 16 pages, configurable from 4 to 24. One student's complete `1..N` page set is atomic and never split across batches.
- `start/add/status/complete/export` are resumable local operations. Input page paths may be any readable absolute or relative path; campaign files store copied evidence and relative paths only.
- A batch result contains observed response, correction-mark evidence, linked question/page, and `incorrect/uncertain` only. An all-correct student appears with empty findings.
- Error cause, category, mastery, grouping and Base mutation remain later Agent/teacher actions. A completed batch is append-only: identical retry is a no-op and a conflicting retry is rejected.
- Ordinary stdout contains counts only. Roster, names, numbers, paths and responses remain in private campaign/export files.

## Provider Boundary

The Skill never supplies an OCR Provider per request. Provider selection remains process configuration in FastAPI. The current real OCR path is the hosted PaddleOCR Job API with model `PaddleOCR-VL-1.6`; Yescan supplies conversational whole-question candidates. For a blank-template plus many corrected copies, the preferred path makes at most one Yescan AI Agent `scene=question-ocr` call per blank template page and reuses those complete-question regions after local page registration. MinerU is a Skill-level PDF/Word structure path before page images enter FastAPI. No automatic voting, concurrent Provider comparison or silent fallback is allowed.
