"""Replace names listed in collect/.redact_names (local, untracked) in collected answers."""
import glob
import re
from pathlib import Path

names_file = Path(__file__).with_name(".redact_names")
names = [n.strip() for n in names_file.read_text(encoding="utf-8").splitlines() if n.strip()] if names_file.exists() else []
for f in glob.glob("results/raw/*/*.json"):
    s = open(f, encoding="utf-8").read()
    t = s
    for n in names:
        t = t.replace(n, "[이름 가림]")
    t = re.sub(r'"(chat_url|frame_url)": "[^"]*"', r'"\1": null', t)
    if t != s:
        open(f, "w", encoding="utf-8").write(t)
