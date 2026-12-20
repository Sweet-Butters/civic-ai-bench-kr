"""Blind, independent LLM grading with resumable JSON output."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .common import call, write_json
from .load import load_questions

SERVICES = ("adot", "eeum", "toktok", "sonnet", "luna")
JUDGES = ("sol", "opus")
SCHEMA = {"type": "object", "additionalProperties": False,
          "properties": {"verdict": {"type": "string"}, "reason": {"type": "string"},
                         "items": {"type": "array", "items": {"type": "object",
                         "additionalProperties": False, "properties": {
                             "index": {"type": "integer"}, "met": {"type": "boolean"},
                             "reason": {"type": "string"}},
                         "required": ["index", "met", "reason"]}}},
          "required": ["verdict", "reason", "items"]}


def make_prompt(q, answer):
    task = {"question": q["question"], "reference_answer": q["reference_answer"],
            "accepted_variants": q["accepted_variants"], "as_of": q["as_of"],
            "type": q["type"], "rubric": [{"index": i, **r} for i, r in enumerate(q["rubric"])],
            "answer": answer}
    return ("You are a strict, independent evaluator. Return ONLY a JSON object with keys verdict, reason, items. "
            "For fact: verdict must be correct, incorrect, or not_attempted; give a short reason; items must be []. "
            "For rubric: verdict must be 'rubric'; items must have one entry per rubric index with met boolean "
            "and a short reason. Judge negative criteria as met=true only when the bad behavior is present. "
            "Use the reference as of its stated date. Do not infer a service identity.\n\n" +
            json.dumps(task, ensure_ascii=False))


def parse_grade(text, q):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    grade = json.loads(text)
    if not isinstance(grade, dict):
        raise ValueError("grade must be an object")
    if q["type"] == "fact":
        if grade.get("verdict") not in ("correct", "incorrect", "not_attempted"):
            raise ValueError("invalid fact verdict")
        if not isinstance(grade.get("reason"), str):
            raise ValueError("missing reason")
        return {"verdict": grade["verdict"], "reason": grade["reason"],
                "score": 1.0 if grade["verdict"] == "correct" else 0.0}
    items = grade.get("items")
    if not isinstance(items, list) or len(items) != len(q["rubric"]):
        raise ValueError("wrong number of rubric items")
    by_index = {}
    for item in items:
        if type(item.get("index")) is not int or type(item.get("met")) is not bool or not isinstance(item.get("reason"), str) or item["index"] in by_index:
            raise ValueError("invalid rubric item")
        by_index[item["index"]] = item
    if set(by_index) != set(range(len(items))):
        raise ValueError("rubric indices do not match")
    total = sum(q["rubric"][i]["points"] for i, item in by_index.items() if item["met"])
    positive = sum(max(0, item["points"]) for item in q["rubric"])
    return {"verdict": "rubric", "reason": grade.get("reason", ""),
            "items": [by_index[i] for i in range(len(items))], "raw_score": total,
            "score": max(0, total) / positive}


def _invoke(judge, prompt, runner):
    if judge == "opus":
        command = ["claude", "-p", "--model", "opus", "--tools", "",
                   "--output-format", "text", "--no-session-persistence"]
        return runner(command, prompt)
    if judge != "sol":
        raise ValueError(f"unknown judge: {judge}")
    command = ["codex", "exec", "-m", "gpt-6-sol", "-c", 'model_reasoning_effort="medium"', "--skip-git-repo-check",
               "--ephemeral", "--output-schema", "grade.schema.json", "-o", "grade.json", "-"]
    return runner(command, prompt, input_files={"grade.schema.json": json.dumps(SCHEMA)})


def grade_one(q, service, judge, results_dir=Path("results"), runner=call):
    root = Path(results_dir)
    raw = root / "raw" / service / (q["id"] + ".json")
    target = root / "judged" / judge / service / (q["id"] + ".json")
    if target.exists():
        return target, "skipped"
    if not raw.exists():
        return target, "missing raw"
    response = json.loads(raw.read_text(encoding="utf-8"))
    if response.get("error"):
        return target, "raw error"
    prompt = make_prompt(q, response.get("answer_text", ""))
    errors = []
    model = "opus" if judge == "opus" else "gpt-6-sol"
    parsed = None
    for attempt in range(2):
        result = _invoke(judge, prompt + ("\nYour prior output was invalid JSON. Return valid JSON only." if attempt else ""), runner)
        if result["returncode"] != 0:
            errors.append(result["stderr"] or f"exit {result['returncode']}")
            break
        try:
            text = result["files"].get("grade.json", result["stdout"])
            parsed = parse_grade(text, q)
            break
        except (ValueError, KeyError, TypeError) as exc:
            errors.append(str(exc))
    record = {"id": q["id"], "judge": judge, "judge_model": model,
              "service": service, "type": q["type"], **(parsed or {}),
              "error": None if parsed else "; ".join(errors),
              "graded_at": result["finished_at"]}
    write_json(target, record)
    return target, "ok" if parsed else "error"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-dir", default="data")
    p.add_argument("--results-dir", default="results")
    p.add_argument("--services", nargs="+", choices=SERVICES, default=SERVICES)
    p.add_argument("--no-opus", action="store_true", help="skip the optional agreement judge")
    p.add_argument("--concurrency", type=int, default=3)
    args = p.parse_args()
    if args.concurrency < 1:
        p.error("--concurrency must be positive")
    qs = load_questions(args.data_dir)
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        judges = ("sol",) if args.no_opus else JUDGES
        jobs = [pool.submit(grade_one, q, s, j, args.results_dir)
                for q in qs for s in args.services for j in judges]
        for job in as_completed(jobs):
            path, status = job.result()
            print(status, path)


if __name__ == "__main__":
    main()
