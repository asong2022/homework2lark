"""Export a local read-only teacher snapshot from a class worksheet batch and retry facts."""

from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import homework2lark as core
import practice_sheet
import retry_batch
import retry_evidence

IMAGE_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}

CONTEXT_FIELDS = (
    "errorCategory",
    "groupTypicalResponse",
    "errorPattern",
    "errorCause",
    "mastery",
    "assignmentDate",
)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def same_student(record, student) -> bool:
    return record.get("name") == student.name and retry_evidence._number(
        str(record.get("studentNumber", ""))
    ) == retry_evidence._number(student.student_number)


def check_selection(path: Path, manifest):
    if not path.is_file():
        return {}
    source = read_json(path)
    identity = source["student"]
    if (
        source["batchCode"] != manifest.batch_code
        or identity["instanceCode"] != manifest.student.instance_code
        or not same_student(identity, manifest.student)
    ):
        raise ValueError("选题快照与本批练习实例不一致")
    items = {i.item_code: i.source for i in manifest.items}
    selected = {}
    for item in source["items"]:
        code = item["itemCode"]
        expected = items.get(code)
        if (
            code in selected
            or not expected
            or item["sourceQuestionId"] != expected.question_id
            or item.get("variantId") != expected.variant_id
        ):
            raise ValueError("选题快照的题号、原题或变式与练习清单不一致")
        categories = item.get("errorCategories") or (
            [item["errorCategory"]] if item.get("errorCategory") else []
        )
        if not isinstance(categories, list) or not all(
            isinstance(c, str) and c.strip() for c in categories
        ):
            raise ValueError("选题快照的错因格式无效")
        contexts = [
            {
                k: record[k].strip()
                for k in CONTEXT_FIELDS
                if isinstance(record.get(k), str) and record[k].strip()
            }
            for record in item.get("errorContexts", [])
            if isinstance(record, dict)
        ]
        selected[code] = (
            list(dict.fromkeys(c.strip() for c in categories)),
            [record for record in contexts if record],
        )
    return selected


def encode_stem_image(path: Path) -> str:
    mime = IMAGE_MIME_TYPES.get(path.suffix.lower())
    if not mime:
        raise ValueError(f"不支持的题干图片格式：{path.name}")
    if not path.is_file():
        raise ValueError(f"题干图片缺失：{path}")
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def collect(batch: Path, event_store: Path | None = None) -> dict:
    summary = read_json(batch / "batch-summary.json")
    batch_code = summary["batchCode"]
    practice_sheet._validate_batch_code(batch_code)
    students = {}
    for row in summary["students"]:
        instance = row["instanceCode"]
        if instance in students or row["status"] not in {"generated", "no_eligible_items"}:
            raise ValueError("班级汇总包含重复实例或未知状态")
        students[instance] = row
    expected = {i for i, row in students.items() if row["status"] == "generated"}
    has_manifests = any((batch / "students").glob("S[0-9][0-9][0-9]/manifest.json"))
    entries = retry_batch.load_manifests(batch) if has_manifests or expected else {}
    if set(entries) != {(batch_code, instance) for instance in expected}:
        raise ValueError("班级汇总与练习清单的实例不一致")

    rows = {}
    student_by_instance = {}
    known_pages = {}
    image_numbers: dict[str, int] = {}
    attempt_records: dict[tuple[str, str], list[tuple[object, str, dict]]] = {}

    for (_, instance), entry in sorted(entries.items()):
        manifest = entry.manifest
        if (
            entry.path.parent.name != instance
            or not manifest.student
            or not same_student(students[instance], manifest.student)
        ):
            raise ValueError("批次清单中的学生身份不一致")
        student_by_instance[instance] = manifest.student
        snapshots = check_selection(entry.path.with_name("selection.json"), manifest)
        for page in manifest.pages:
            for item in page.items:
                known_pages[instance, item.item_code] = page.page_number
        for item in manifest.items:
            categories, contexts = snapshots.get(item.item_code, ([], []))
            row = {
                "instance": instance,
                "item": item.item_code,
                "questionId": item.source.question_id,
                "variantId": item.source.variant_id,
                "stem": item.question,
                "categories": categories,
                "contexts": contexts,
                "attempts": [],
            }
            if item.stem_image:
                uri = encode_stem_image(item.stem_image.path)
                row["image"] = image_numbers.setdefault(uri, len(image_numbers))
                row["imageDescription"] = item.stem_image.description
            key = (instance, item.item_code)
            rows[key] = row
            attempt_records[key] = []

    unlinked = 0
    events = retry_evidence.load_events(event_store) if event_store else ()
    for event in events:
        if event.batch_code != batch_code:
            continue
        if not event.instance_code:
            unlinked += 1
            continue
        key = (event.instance_code, event.item_code)
        row = rows.get(key)
        if (
            not row
            or row["questionId"] != event.question_id
            or row["variantId"] != event.variant_id
        ):
            raise ValueError("反馈实例、题号、原题或变式与本批清单不一致")
        if (
            event.page_number is not None
            and key in known_pages
            and event.page_number != known_pages[key]
        ):
            raise ValueError("反馈页码与固定分页清单不一致")
        student = student_by_instance[event.instance_code]
        if (event.student_name or event.student_number) and not retry_evidence.for_student(
            (event,), student.name, student.student_number
        ):
            raise ValueError("反馈身份与练习清单不一致")
        attempt = {
            "time": event.occurred_at,
            "result": event.result,
            "response": event.observed_response,
            "mark": event.mark_evidence,
            "judgment": event.teacher_judgment,
        }
        if event.mastery:
            attempt["mastery"] = event.mastery
        attempt_records[key].append((event.time, event.event_id, attempt))

    for key, entries_list in attempt_records.items():
        entries_list.sort(key=lambda item: (item[0], item[1]))
        rows[key]["attempts"] = [item[2] for item in entries_list]

    return {
        "batch": batch_code,
        "generated": len(expected),
        "noEligible": len(students) - len(expected),
        "unlinked": unlinked,
        "rows": list(rows.values()),
        "images": list(image_numbers),
    }


def export(batch: Path, event_store: Path | None, output: Path, *, overwrite: bool = False) -> Path:
    output = output.resolve()
    if output.suffix.lower() != ".html":
        raise ValueError("输出文件需要 .html 扩展名")
    if event_store and output == event_store.resolve():
        raise ValueError("输出不能覆盖原始反馈记录")
    if not overwrite and output.exists():
        raise FileExistsError(f"输出文件已存在，请换用新文件名或传 --overwrite：{output}")
    report = collect(batch, event_store)
    template = Path(__file__).resolve().parents[1] / "templates" / "class-review.html"
    payload = (
        json.dumps(report, ensure_ascii=False, separators=(",", ":"))
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
    )
    html = template.read_text(encoding="utf-8").replace("CLASS_REVIEW_DATA", payload, 1)
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        "w", encoding="utf-8", newline="\n", dir=output.parent, suffix=".tmp", delete=False
    ) as handle:
        temporary = Path(handle.name)
        handle.write(html)
    try:
        if overwrite:
            temporary.replace(output)
        elif os.name == "nt":
            temporary.rename(output)
        else:
            os.link(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    return output


if __name__ == "__main__":
    core.force_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True, type=Path)
    parser.add_argument("--event-store", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--overwrite", action="store_true", help="明确替换已有 HTML")
    args = parser.parse_args()
    try:
        written = export(args.batch, args.event_store, args.output, overwrite=args.overwrite)
    except (OSError, ValueError, KeyError, TypeError, core.SkillError) as error:
        parser.exit(1, f"未生成复盘页：{error}\n")
    print(written)
