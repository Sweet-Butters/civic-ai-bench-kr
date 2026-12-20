"""Collect one response per question from CLI reference models."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .common import BASELINE_SERVICES, call, write_json
from .load import load_questions


def collect(q, service, results_dir=Path("results"), runner=call):
    path = Path(results_dir) / "raw" / service / (q["id"] + ".json")
    if path.exists():
        return path, "skipped"
    if service == "sonnet":
        command = ["claude", "-p", "--model", "sonnet", "--allowedTools", "WebSearch,WebFetch",
                   "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
        search_enabled = True
    elif service == "luna":
        command = ["codex", "exec", "-m", "gpt-6-luna",
                   "-c", 'web_search="live"', "--skip-git-repo-check", "--ephemeral",
                   "--json", "-o", "answer.txt", "-"]
        search_enabled = True
    else:
        raise ValueError(f"unknown service: {service}")
    result = runner(command, q["question"])
    answer = result["files"].get("answer.txt", result["stdout"]).strip()
    used = None
    if service == "sonnet" and result["returncode"] == 0:
        try:
            events = [json.loads(line) for line in result["stdout"].splitlines() if line.strip()]
            answer = next((event.get("result", "") for event in reversed(events) if event.get("type") == "result"), "")
            used = any(block.get("type") == "tool_use" and block.get("name") in {"WebSearch", "WebFetch"}
                       for event in events for block in event.get("message", {}).get("content", [])
                       if isinstance(block, dict))
        except (ValueError, AttributeError):
            pass
    if service == "luna":
        try:
            events = [json.loads(line) for line in result["stdout"].splitlines() if line.strip()]
            used = any("web_search" in json.dumps(event).lower() for event in events)
        except ValueError:
            used = None
    record = {"id": q["id"], "service": service, "question": q["question"],
              "answer_text": answer if result["returncode"] == 0 else "",
              "started_at": result["started_at"], "finished_at": result["finished_at"],
              "latency_s": result["latency_s"],
              "tool_info": {"web_search_enabled": search_enabled, "web_search_used": used,
                            "command": command},
              "error": None if result["returncode"] == 0 and answer else
              (result["stderr"] or "empty answer")}
    write_json(path, record)
    return path, "ok" if record["error"] is None else "error"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-dir", default="data")
    p.add_argument("--results-dir", default="results")
    p.add_argument("--services", nargs="+", choices=BASELINE_SERVICES, default=BASELINE_SERVICES)
    p.add_argument("--concurrency", type=int, default=3)
    args = p.parse_args()
    if args.concurrency < 1:
        p.error("--concurrency must be positive")
    qs = load_questions(args.data_dir)
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        jobs = [pool.submit(collect, q, s, args.results_dir) for q in qs for s in args.services]
        for job in as_completed(jobs):
            path, status = job.result()
            print(status, path)


if __name__ == "__main__":
    main()
