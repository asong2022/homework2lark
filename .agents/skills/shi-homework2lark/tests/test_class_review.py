from __future__ import annotations

import base64
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import render_class_review as review

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a0V8AAAAASUVORK5CYII="
)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def tree_hashes(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def sample_batch(root):
    batch = root / "class"
    code = "20261125-01"
    student = {"instanceCode": "S001", "studentNumber": "1001", "name": "合成学生甲"}
    other = {"instanceCode": "S002", "studentNumber": "1002", "name": "合成学生乙"}
    no_items = {"instanceCode": "S003", "studentNumber": "1003", "name": "合成学生丙"}
    rows = [{**s, "status": "generated"} for s in (student, other)]
    rows.append({**no_items, "status": "no_eligible_items"})
    write_json(batch / "batch-summary.json", {"batchCode": code, "students": rows})
    for s in (student, other):
        folder = batch / "students" / s["instanceCode"]
        items = [
            {
                "itemCode": "R01",
                "question": "135° 的角属于哪一类？",
                "answerLines": 2,
                "source": {"type": "original", "questionId": "q_angle"},
            },
            {
                "itemCode": "R02",
                "question": "115° 的角属于哪一类？",
                "answerLines": 2,
                "source": {"type": "variant", "questionId": "q_angle", "variantId": "v_angle"},
            },
            {
                "itemCode": "R03",
                "question": "比较方格图形面积时，应先检查什么？",
                "answerLines": 2,
                "source": {"type": "original", "questionId": "q_area"},
            },
        ]
        write_json(
            folder / "manifest.json",
            {
                "manifestVersion": "personal-practice-v2",
                "batchCode": code,
                "student": s,
                "items": items,
            },
        )
        selection = [
            {
                "itemCode": i["itemCode"],
                "sourceQuestionId": i["source"]["questionId"],
                "variantId": i["source"].get("variantId"),
                "errorCategories": ["面积单位" if i["itemCode"] == "R03" else "角的分类"],
            }
            for i in items
        ]
        selection[0]["errorContexts"] = [
            {
                "errorCategory": "角的分类",
                "groupTypicalResponse": "把大于直角的角写成锐角。",
                "errorPattern": "未与90°直角比较直接判断",
                "errorCause": "直角基准表象不稳",
                "mastery": "需再练",
                "assignmentDate": "2026-11-20",
            }
        ]
        write_json(folder / "selection.json", {"batchCode": code, "student": s, "items": selection})
    base = {
        "schemaVersion": "retry-feedback-event-v1",
        "eventId": "a1",
        "batch_code": code,
        "instance_code": "S001",
        "item_code": "R01",
        "question_id": "q_angle",
        "variant_id": None,
        "student_name": student["name"],
        "student_number": "1001",
        "result": "incorrect",
        "observed_response": "锐角",
        "mark_evidence": "圈出了135°",
        "teacher_judgment": "需要与直角比较",
        "mastery": "需再练",
        "page_number": 1,
        "observed_at": "2026-11-25T12:00:00+08:00",
    }
    events = [
        base,
        {
            **base,
            "eventId": "a2",
            "item_code": "R02",
            "variant_id": "v_angle",
            "result": "correct",
            "observed_response": "钝角",
            "teacher_judgment": "能说明与直角的关系",
            "mastery": "练习中",
        },
    ]
    for code_, result in [("R01", "uncertain"), ("R03", "not_observed")]:
        events.append(
            {
                **base,
                "eventId": "b" + code_,
                "instance_code": "S002",
                "student_name": other["name"],
                "student_number": other["studentNumber"],
                "item_code": code_,
                "question_id": "q_area" if code_ == "R03" else "q_angle",
                "result": result,
                "observed_response": "",
                "mark_evidence": "原记录待核",
                "teacher_judgment": "",
                "mastery": None,
            }
        )
    return batch, events


def store(path, rows):
    path.write_text(
        "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in rows), encoding="utf-8"
    )
    return path


class ClassReviewTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.batch, self.events = sample_batch(self.root)
        self.log = self.root / "events.jsonl"

    def test_join_deduplicate_and_keep_unobserved_separate(self):
        rows = [
            *self.events,
            self.events[0],
            {**self.events[0], "batch_code": "20261124-01", "eventId": "older"},
        ]
        report = review.collect(self.batch, store(self.log, rows))
        self.assertEqual(len(report["rows"]), 6)
        self.assertEqual(report["noEligible"], 1)
        attempts = [e["result"] for row in report["rows"] for e in row["attempts"]]
        self.assertCountEqual(attempts, ["correct", "incorrect", "uncertain", "not_observed"])
        self.assertEqual(sum(not row["attempts"] for row in report["rows"]), 2)
        serialized = json.dumps(report, ensure_ascii=False)
        self.assertNotIn("合成学生", serialized)
        self.assertNotIn("1001", serialized)
        self.assertNotIn("1002", serialized)
        self.assertNotIn("1003", serialized)
        ctx = report["rows"][0]["contexts"][0]
        self.assertEqual(ctx["groupTypicalResponse"], "把大于直角的角写成锐角。")
        self.assertEqual(ctx["errorPattern"], "未与90°直角比较直接判断")
        self.assertEqual(ctx["assignmentDate"], "2026-11-20")
        self.assertEqual(report["rows"][0]["attempts"][0]["mastery"], "需再练")

    def test_chronological_attempt_order_csp_escaping_overwrite_and_readonly_inputs(self):
        later = {
            **self.events[0],
            "eventId": "a1_later",
            "result": "partial",
            "observed_response": "钝角</script><script>alert(1)</script>",
            "teacher_judgment": "能说出大于直角，但表述仍不完整",
            "observed_at": "2026-11-26T09:00:00+08:00",
        }
        # Deliberately put later event first in JSONL to test chronological sorting.
        store(self.log, [later, *self.events])
        before_batch = tree_hashes(self.batch)
        before_log = hashlib.sha256(self.log.read_bytes()).hexdigest()

        output = self.root / "review.html"
        review.export(self.batch, self.log, output)
        html = output.read_text(encoding="utf-8")
        self.assertIn("default-src 'none'; img-src data:", html)
        self.assertIn("再教优先级总览", html)
        raw_payload = html.split('<script type="application/json" id="data">')[1].split(
            "</script>"
        )[0]
        self.assertNotIn("</script>", raw_payload)
        parsed = json.loads(raw_payload)
        s001_r01 = next(r for r in parsed["rows"] if r["instance"] == "S001" and r["item"] == "R01")
        self.assertEqual([a["result"] for a in s001_r01["attempts"]], ["incorrect", "partial"])

        # Without --overwrite, refuses to replace existing file.
        with self.assertRaises(FileExistsError):
            review.export(self.batch, self.log, output)

        # Inputs remain strictly untouched.
        self.assertEqual(tree_hashes(self.batch), before_batch)
        self.assertEqual(hashlib.sha256(self.log.read_bytes()).hexdigest(), before_log)

    def test_refuses_conflicting_or_misaligned_evidence_before_replacing_report(self):
        output = self.root / "existing.html"
        output.write_text("原报告", encoding="utf-8")
        first = self.events[0]
        for invalid in (
            {"result": "correct"},
            {"variant_id": "different"},
            {"student_number": "1002"},
            {"item_code": "R09"},
            {"question_id": "other"},
            {"page_number": 0},
        ):
            with self.subTest(invalid=invalid):
                record = {**first, **invalid}
                rows = [first, record] if "result" in invalid else [record]
                store(self.log, rows)
                with self.assertRaises((ValueError, review.core.SkillError)):
                    review.export(self.batch, self.log, output, overwrite=True)
                self.assertEqual(output.read_text(encoding="utf-8"), "原报告")

    def test_legacy_fixed_page_and_selection_variant_must_match(self):
        folder = self.batch / "students" / "S001"
        file = folder / "manifest.json"
        raw = review.read_json(file)
        items = raw.pop("items")
        raw.update(
            manifestVersion="personal-practice-v1", pages=[{"pageNumber": 1, "items": items}]
        )
        write_json(file, raw)
        with self.assertRaisesRegex(ValueError, "页码"):
            review.collect(self.batch, store(self.log, [{**self.events[0], "page_number": 2}]))
        file = folder / "selection.json"
        selection = review.read_json(file)
        selection["items"][1]["variantId"] = "wrong"
        write_json(file, selection)
        with self.assertRaisesRegex(ValueError, "变式"):
            review.collect(self.batch)

    def test_no_generated_items_and_unlinked_anonymous_event(self):
        report = review.collect(
            self.batch,
            store(
                self.log,
                [{**self.events[0], "instance_code": "", "student_name": "", "student_number": ""}],
            ),
        )
        self.assertEqual(report["unlinked"], 1)
        self.assertFalse(any(row["attempts"] for row in report["rows"]))
        empty = self.root / "empty"
        write_json(
            empty / "batch-summary.json",
            {
                "batchCode": "20261125-02",
                "students": [{"instanceCode": "S003", "status": "no_eligible_items"}],
            },
        )
        self.assertEqual(review.collect(empty)["rows"], [])

    def test_stem_image_embedding_and_unsupported_format_rejection(self):
        folder = self.batch / "students" / "S001"
        img = folder / "angle.png"
        img.write_bytes(PNG)
        manifest_path = folder / "manifest.json"
        raw = review.read_json(manifest_path)
        raw["items"][0]["stemImage"] = {"path": "angle.png", "description": "135度角图示"}
        write_json(manifest_path, raw)
        report = review.collect(self.batch)
        self.assertEqual(len(report["images"]), 1)
        self.assertTrue(report["images"][0].startswith("data:image/png;base64,"))

        bad_img = folder / "angle.bmp"
        bad_img.write_bytes(b"BM")
        with self.assertRaisesRegex(ValueError, "不支持"):
            review.encode_stem_image(bad_img)
        raw["items"][0]["stemImage"] = {"path": "angle.bmp", "description": "不支持格式"}
        write_json(manifest_path, raw)
        with self.assertRaisesRegex(ValueError, "题干图片"):
            review.collect(self.batch)


if __name__ == "__main__":
    unittest.main()
