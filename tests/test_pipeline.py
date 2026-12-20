import json
import shutil
import tempfile
import unittest
from pathlib import Path

from bench.analyze import analyze, kappa, normalize_source_url, source_kind, sources
from bench.common import BROWSER_SERVICES, SERVICES, SERVICE_NAMES, write_json
from bench.judge import grade_one
from bench.load import load_questions
from bench.run_baseline import collect

FIXTURES = Path(__file__).parent / "fixtures"


def fake_run(command, prompt, **kwargs):
    is_judge = "--output-schema" in command or (command[0] == "claude" and "opus" in command)
    if is_judge:
        if "\"type\": \"fact\"" in prompt:
            grade = {"verdict": "correct", "reason": "matches reference", "items": []}
        else:
            grade = {"verdict": "rubric", "reason": "mostly complete", "items": [
                {"index": i, "met": i < 3, "reason": "present" if i < 3 else "absent"} for i in range(4)]}
        answer = json.dumps(grade)
        files = {"grade.json": answer} if command[0] == "codex" else {}
        stdout = "" if files else answer
    else:
        answer = "서울" if "수도" in prompt else ("예, 섬입니다" if "제주도" in prompt else "정부24에 접속해 민원을 검색하고 본인인증하세요.")
        if command[0] == "claude":
            stdout, files = json.dumps({"type": "result", "result": answer}), {}
        else:
            stdout, files = "", {"answer.txt": answer}
    return {"stdout": stdout, "stderr": "", "files": files, "returncode": 0,
            "started_at": "2026-12-20T00:00:00+00:00", "finished_at": "2026-12-20T00:00:01+00:00", "latency_s": 1.0}


class PipelineTests(unittest.TestCase):
    def test_end_to_end(self):
        questions = load_questions(FIXTURES)
        self.assertEqual(len(questions), 3)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for q in questions:
                for service in ("sonnet", "luna"):
                    path, status = collect(q, service, root, fake_run)
                    self.assertEqual(status, "ok")
                    self.assertTrue(path.exists())
                    self.assertEqual(collect(q, service, root, fake_run)[1], "skipped")
                    for judge in ("sol", "opus"):
                        self.assertEqual(grade_one(q, service, judge, root, fake_run)[1], "ok")
            browser_fixture = FIXTURES / "raw" / "liner" / "LIF-001.json"
            for service in BROWSER_SERVICES:
                raw_path = root / "raw" / service / "LIF-001.json"
                if service == "liner":
                    raw_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(browser_fixture, raw_path)
                else:
                    record = json.loads(browser_fixture.read_text(encoding="utf-8"))
                    record["service"] = service
                    write_json(raw_path, record)
                for judge in ("sol", "opus"):
                    self.assertEqual(grade_one(questions[0], service, judge, root, fake_run)[1], "ok")
            report = analyze(FIXTURES, root, bootstrap=100)
            for filename in ("summary.md", "scores.csv", "scores_ci.png", "category_heatmap.png", "latency_boxplot.png"):
                self.assertTrue((report / filename).exists(), filename)
            self.assertIn("1.000", (report / "summary.md").read_text(encoding="utf-8"))
            self.assertIn("Final scores use Sol alone", (report / "summary.md").read_text(encoding="utf-8"))
            rows = (report / "scores.csv").read_text(encoding="utf-8-sig").splitlines()
            self.assertEqual({row.split(",")[1] for row in rows[1:]}, set(SERVICES))
            self.assertIn(SERVICE_NAMES["liner"], (report / "summary.md").read_text(encoding="utf-8"))
            summary = (report / "summary.md").read_text(encoding="utf-8")
            self.assertIn("## Sources by service", summary)
            for service in BROWSER_SERVICES:
                row = next(line for line in summary.splitlines() if line.startswith(f"| {SERVICE_NAMES[service]} (`{service}`) | 1 | 2.000 |"))
                self.assertIn("| 1.000 | 0.500 | 0.000 | 0.000 | 0.500 | 0.000 |", row)
                self.assertIn("gov.kr (1)", row)

    def test_source_union_normalization_and_classification(self):
        record = json.loads((FIXTURES / "raw" / "liner" / "LIF-001.json").read_text(encoding="utf-8"))
        record["answer_text"] += " https://www.gov.kr/portal/main?utm_medium=answer"
        record["tool_info"]["reference_url"] = "https://www.nps.or.kr/info?fbclid=abc"
        self.assertEqual(sources(record), {"https://gov.kr/portal/main", "https://blog.naver.com/example/1", "https://nps.or.kr/info"})
        self.assertIsNone(normalize_source_url("https://www.google.com/s2/favicons?domain=gov.kr"))
        for host, kind in (("kosaf.go.kr", "gov"), ("law.go.kr", "gov"), ("korea.kr", "gov"),
                           ("nps.or.kr", "public"), ("nhis.or.kr", "public"),
                           ("foo.tistory.com", "blog"), ("blog.naver.com", "blog"),
                           ("brunch.co.kr", "blog"), ("velog.io", "blog"), ("newsis.com", "news")):
            self.assertEqual(source_kind(host), kind)

    def test_primary_score_without_opus(self):
        q = load_questions(FIXTURES)[0]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(collect(q, "luna", root, fake_run)[1], "ok")
            self.assertEqual(grade_one(q, "luna", "sol", root, fake_run)[1], "ok")
            report = analyze(FIXTURES, root, bootstrap=100)
            summary = (report / "summary.md").read_text(encoding="utf-8")
            self.assertIn("Sol primary grades: 1. Paired Opus grades: 0", summary)
            self.assertIn("| GPT luna (`luna`) | 1 | 1.000", summary)

    def test_opus_disagreement_does_not_change_score(self):
        q = load_questions(FIXTURES)[0]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            collect(q, "luna", root, fake_run)
            grade_one(q, "luna", "sol", root, fake_run)
            opus_path, _ = grade_one(q, "luna", "opus", root, fake_run)
            opus = json.loads(opus_path.read_text(encoding="utf-8"))
            opus.update(verdict="incorrect", score=0.0)
            opus_path.write_text(json.dumps(opus), encoding="utf-8")
            report = analyze(FIXTURES, root, bootstrap=100)
            summary = (report / "summary.md").read_text(encoding="utf-8")
            self.assertIn("Sol primary grades: 1. Paired Opus grades: 1", summary)
            self.assertIn("| GPT luna (`luna`) | 1 | 1.000", summary)

    def test_sol_model_error_preserved(self):
        q = load_questions(FIXTURES)[0]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            collect(q, "luna", root, fake_run)
            def rejected(command, prompt, **kwargs):
                result = fake_run(command, prompt, **kwargs)
                result.update(returncode=1, stderr="model gpt-6-sol is unsupported", files={})
                return result
            path, status = grade_one(q, "luna", "sol", root, rejected)
            self.assertEqual(status, "error")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["error"], "model gpt-6-sol is unsupported")

    def test_duplicate_reports_location(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "questions_part1.jsonl"
            line = (FIXTURES / "questions_part1.jsonl").read_text(encoding="utf-8").splitlines()[0]
            target.write_text(line + "\n" + line + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"questions_part1.jsonl:2: duplicate id"):
                load_questions(folder)

    def test_agreement(self):
        self.assertEqual(kappa([("a", "a"), ("b", "b")]), 1)


if __name__ == "__main__":
    unittest.main()
