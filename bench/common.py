"""Shared file and subprocess helpers."""
import json
import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

SERVICE_NAMES = {
    "adot": "에이닷올", "eeum": "이음큐브", "toktok": "톡톡박사",
    "liner": "라이너(에이닷올)", "sonnet": "Claude Sonnet", "luna": "GPT luna",
}
BROWSER_SERVICES = ("adot", "eeum", "toktok", "liner")
BASELINE_SERVICES = ("sonnet", "luna")
SERVICES = BROWSER_SERVICES + BASELINE_SERVICES


def stamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def call(command, prompt, timeout=240, input_files=None):
    """Run in an empty directory; prompt is passed through stdin verbatim."""
    started = stamp()
    start = time.monotonic()
    try:
        executable = shutil.which(command[0])
        if executable is None:
            raise FileNotFoundError(command[0])
        command = [executable, *command[1:]]
        temp_root = Path(__file__).resolve().parents[1] / ".tmp"
        temp_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="modoo-bench-", dir=temp_root) as cwd:
            for name, content in (input_files or {}).items():
                (Path(cwd) / name).write_text(content, encoding="utf-8")
            process = subprocess.run(command, input=prompt, text=True, encoding="utf-8",
                                     errors="replace", stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     cwd=cwd, timeout=timeout)
            output_files = {p.name: p.read_text(encoding="utf-8") for p in Path(cwd).iterdir() if p.is_file()}
        return {"stdout": process.stdout, "stderr": process.stderr, "returncode": process.returncode,
                "files": output_files, "started_at": started, "finished_at": stamp(),
                "latency_s": round(time.monotonic() - start, 3)}
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"stdout": "", "stderr": str(exc), "returncode": -1, "files": {},
                "started_at": started, "finished_at": stamp(),
                "latency_s": round(time.monotonic() - start, 3)}
