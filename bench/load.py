"""Load and validate question JSONL files."""
import argparse
import datetime as dt
import json
import re
from pathlib import Path

CATEGORIES = {
    "생활정보": "LIF", "공공서비스 및 행정": "GOV", "복지": "WEL",
    "교육 및 육아": "EDU", "여행 및 나들이": "TRV", "건강": "HLT",
    "문서 작성": "DOC", "기타": "ETC",
}
REQUIRED = {"id", "category", "type", "persona", "question", "reference_answer",
            "accepted_variants", "rubric", "sources", "as_of", "valid_until",
            "requires_recency", "difficulty", "notes"}


def _date(value, label):
    try:
        dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be YYYY-MM-DD") from None


def validate(q):
    if not isinstance(q, dict):
        raise ValueError("question must be an object")
    missing = REQUIRED - q.keys()
    if missing:
        raise ValueError(f"missing fields: {', '.join(sorted(missing))}")
    if q["category"] not in CATEGORIES:
        raise ValueError(f"invalid category: {q['category']!r}")
    if not isinstance(q["id"], str) or not re.fullmatch(CATEGORIES[q["category"]] + r"-\d{3}", q["id"]):
        raise ValueError("id must match category prefix and three digits")
    if q["type"] not in {"fact", "rubric"}:
        raise ValueError("type must be fact or rubric")
    for key in ("persona", "question", "reference_answer", "notes"):
        if not isinstance(q[key], str) or (key in {"question", "reference_answer"} and not q[key].strip()):
            raise ValueError(f"{key} must be a string (nonempty for question/answer)")
    if not isinstance(q["accepted_variants"], list) or not all(isinstance(v, str) for v in q["accepted_variants"]):
        raise ValueError("accepted_variants must be a string list")
    rub = q["rubric"]
    if not isinstance(rub, list) or (q["type"] == "rubric" and not 3 <= len(rub) <= 7):
        raise ValueError("rubric must be a list (3–7 items for rubric questions)")
    for i, item in enumerate(rub):
        if not isinstance(item, dict) or not isinstance(item.get("criterion"), str) or not item["criterion"].strip() or type(item.get("points")) not in (int, float) or item["points"] == 0:
            raise ValueError(f"rubric[{i}] needs criterion and nonzero numeric points")
    if q["type"] == "rubric" and (not any(x["points"] < 0 for x in rub) or not any(x["points"] > 0 for x in rub)):
        raise ValueError("rubric needs positive and negative criteria")
    if not isinstance(q["sources"], list):
        raise ValueError("sources must be a list")
    for i, source in enumerate(q["sources"]):
        if not isinstance(source, dict) or not {"title", "url", "publisher", "kind", "checked"} <= source.keys() or source["kind"] not in {"gov", "public", "law", "news", "other"}:
            raise ValueError(f"sources[{i}] missing fields or invalid kind")
        if not all(isinstance(source[k], str) for k in ("title", "url", "publisher")):
            raise ValueError(f"sources[{i}] text fields must be strings")
        _date(source["checked"], f"sources[{i}].checked")
    _date(q["as_of"], "as_of")
    if q["valid_until"] is not None:
        _date(q["valid_until"], "valid_until")
    if type(q["requires_recency"]) is not bool or q["difficulty"] not in {"easy", "medium", "hard"}:
        raise ValueError("invalid requires_recency or difficulty")
    return q


def load_questions(data_dir="data", pattern="questions_part*.jsonl"):
    questions, seen = [], {}
    for path in sorted(Path(data_dir).glob(pattern)):
        with path.open(encoding="utf-8-sig") as stream:
            for line_no, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    q = validate(json.loads(line))
                    if q["id"] in seen:
                        raise ValueError(f"duplicate id {q['id']} (first at {seen[q['id']]})")
                except (ValueError, json.JSONDecodeError) as exc:
                    raise ValueError(f"{path}:{line_no}: {exc}") from exc
                seen[q["id"]] = f"{path}:{line_no}"
                questions.append(q)
    return questions


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-dir", default="data")
    args = p.parse_args()
    qs = load_questions(args.data_dir)
    print(f"Validated {len(qs)} questions")


if __name__ == "__main__":
    main()
