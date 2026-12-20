"""Aggregate primary Sol scores and optional Opus agreement."""
import argparse
import csv
import json
import math
import random
import re
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse, urlunparse

from .common import SERVICES, SERVICE_NAMES
from .load import CATEGORIES, load_questions

URL = re.compile(r"https?://[^\s<>\[\]()\"']+", re.I)
PUBLIC_HOSTS = {"nhis.or.kr", "nps.or.kr", "koreatourism.or.kr"}
NEWS_HOSTS = {"chosun.com", "donga.com", "joongang.co.kr", "hani.co.kr",
              "khan.co.kr", "yna.co.kr", "yonhapnews.co.kr", "newsis.com",
              "seoul.co.kr", "hankookilbo.com", "mk.co.kr", "hankyung.com",
              "sbs.co.kr", "kbs.co.kr", "mbc.co.kr", "ytn.co.kr",
              "busan.com", "electimes.com", "ibabynews.com"}
BLOG_HOSTS = {"tistory.com", "blog.naver.com", "brunch.co.kr", "velog.io",
              "medium.com", "wordpress.com", "blogspot.com", "substack.com"}
IMAGE_EXTENSIONS = {".ico", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".bmp"}
TRACKING_PARAMS = {"fbclid", "gclid", "dclid", "msclkid", "igshid", "mc_cid", "mc_eid"}


def percentile(values, p):
    if not values:
        return None
    data = sorted(values)
    x = (len(data) - 1) * p
    lo, hi = math.floor(x), math.ceil(x)
    return data[lo] * (hi - x) + data[hi] * (x - lo) if lo != hi else data[lo]


def ci(values, seed=20261220, n=10000):
    if not values:
        return None, None
    rng = random.Random(seed)
    size = len(values)
    samples = [sum(rng.choices(values, k=size)) / size for _ in range(n)]
    return percentile(samples, .025), percentile(samples, .975)


def kappa(pairs):
    if not pairs:
        return None
    n = len(pairs)
    agree = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(ca[k] * cb[k] for k in ca.keys() | cb.keys()) / n**2
    return (agree - expected) / (1 - expected) if expected < 1 else (1.0 if agree == 1 else None)


def correlation(pairs):
    if len(pairs) < 2:
        return None
    xs, ys = zip(*pairs)
    mx, my = st.mean(xs), st.mean(ys)
    vx = sum((x - mx)**2 for x in xs)
    vy = sum((y - my)**2 for y in ys)
    return sum((x - mx) * (y - my) for x, y in pairs) / math.sqrt(vx * vy) if vx and vy else None


def source_kind(host):
    host = host.lower().removeprefix("www.")
    if host.endswith(".go.kr") or host in {"gov.kr", "korea.kr"}:
        return "gov"
    if any(host == domain or host.endswith("." + domain) for domain in PUBLIC_HOSTS) or host.endswith(".or.kr"):
        return "public"
    if any(host == domain or host.endswith("." + domain) for domain in BLOG_HOSTS) or host.startswith("blog.") or ".blog." in host:
        return "blog"
    if any(host == domain or host.endswith("." + domain) for domain in NEWS_HOSTS) or any(x in host for x in ("news", "press", "daily", "herald")):
        return "news"
    return "other"


def normalize_source_url(url):
    """Resolve common search redirects and remove tracking without fetching pages."""
    if not isinstance(url, str):
        return None
    url = url.strip().rstrip(".,;:!?)}]")
    for _ in range(4):
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        if parsed.scheme not in {"http", "https"} or not host:
            return None
        path = parsed.path.lower()
        if ("favicon" in path or host in {"favicon.ico", "t0.gstatic.com"}
                or Path(path).suffix in IMAGE_EXTENSIONS or "/image/" in path or "/images/" in path):
            return None
        params = parse_qs(parsed.query)
        redirect = None
        if (host in {"google.com", "google.co.kr"} and path == "/url") or (host == "duckduckgo.com" and path == "/l/"):
            redirect = next((params[key][0] for key in ("url", "q", "uddg") if params.get(key)), None)
        elif host.endswith(".naver.com") and path.startswith("/redirect"):
            redirect = next((params[key][0] for key in ("url", "target") if params.get(key)), None)
        if redirect and redirect.startswith(("http://", "https://")):
            url = redirect
            continue
        clean_query = urlencode([(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                                 if not key.lower().startswith("utm_") and key.lower() not in TRACKING_PARAMS])
        if host == "m.blog.naver.com":
            host = "blog.naver.com"
        return urlunparse((parsed.scheme.lower(), host + (f":{parsed.port}" if parsed.port and parsed.port not in {80, 443} else ""),
                           parsed.path or "/", "", clean_query, ""))
    return None


# The services' own hosts (chat pages, internal redirect/viewer hosts) are not sources.
SERVICE_HOSTS = {"all.adot.ai", "adot.dabi.kr", "eeumcube.daum.net", "ai4all.kakao.com", "chatkit.kakao.com"}


def sources(record):
    urls = [item.get("url") for item in record.get("sources", []) if isinstance(item, dict)]
    tool_info = {k: v for k, v in (record.get("tool_info") or {}).items() if k not in {"chat_url", "screenshots"}}
    texts = [record.get("answer_text", ""), json.dumps(tool_info, ensure_ascii=False)]
    urls.extend(m.group(0) for text in texts if isinstance(text, str) for m in URL.finditer(text))
    return {normalized for url in urls if (normalized := normalize_source_url(url))
            and urlparse(normalized).hostname not in SERVICE_HOSTS}


def error_tag(reason):
    s = reason.lower()
    rules = [("numeric", ("숫자", "금액", "수치", "number", "amount")),
             ("outdated", ("오래된", "지난해", "이전 연도", "outdated", "stale")),
             ("not_found_or_refused", ("못 찾", "거절", "답하지", "unable", "refus", "not attempt")),
             ("fabricated", ("지어", "허구", "없는 정보", "hallucinat", "fabricat"))]
    return next((tag for tag, words in rules if any(w in s for w in words)), "other")


def _fmt(x):
    return "—" if x is None else f"{x:.3f}"


def analyze(data_dir="data", results_dir="results", bootstrap=10000):
    questions = load_questions(data_dir)
    root = Path(results_dir)
    report = root / "report"
    report.mkdir(parents=True, exist_ok=True)
    rows, fact_pairs, rubric_pairs, score_pairs = [], [], [], []
    raw_by_service = defaultdict(list)
    tags = Counter()
    for q in questions:
        for service in SERVICES:
            path = root / "raw" / service / (q["id"] + ".json")
            if not path.exists():
                continue
            raw = json.loads(path.read_text(encoding="utf-8"))
            if raw.get("error"):
                continue
            raw_by_service[service].append(raw)
            grades = {}
            for judge in ("sol", "opus"):
                grade_path = root / "judged" / judge / service / (q["id"] + ".json")
                if grade_path.exists():
                    grade = json.loads(grade_path.read_text(encoding="utf-8"))
                    if grade.get("error") is None and isinstance(grade.get("score"), (int, float)):
                        grades[judge] = grade
            if "sol" not in grades:
                continue
            score = grades["sol"]["score"]
            rows.append({"id": q["id"], "service": service, "category": q["category"],
                         "type": q["type"], "score": score, "judge_sol": score,
                         "judge_opus": grades["opus"]["score"] if "opus" in grades else None,
                         "latency_s": raw.get("latency_s")})
            if "opus" in grades:
                score_pairs.append((score, grades["opus"]["score"]))
                if q["type"] == "fact":
                    fact_pairs.append((grades["sol"]["verdict"], grades["opus"]["verdict"]))
                else:
                    rubric_pairs += [(a["met"], b["met"]) for a, b in zip(grades["sol"]["items"], grades["opus"]["items"])]
            if score < 1:
                grade = grades["sol"]
                tags[error_tag(grade.get("reason", "") + " " + " ".join(i.get("reason", "") for i in grade.get("items", [])))] += 1
    with (report / "scores.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["id", "service", "category", "type", "score", "judge_sol", "judge_opus", "latency_s"])
        writer.writeheader()
        writer.writerows(rows)
    by_service = {s: [r for r in rows if r["service"] == s] for s in SERVICES}
    lines = ["# Citizen question benchmark summary", "", f"Questions loaded: {len(questions)}. Sol primary grades: {len(rows)}. Paired Opus grades: {len(score_pairs)}.",
             "Final scores use Sol alone; Opus is used only for agreement statistics.", "",
             "## Overall score", "", "| Service | N | Mean | Bootstrap 95% CI | Fact correct / incorrect / not attempted | Rubric mean | Latency median / p90 (s) | Public source ratio |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    means = {}
    for service in SERVICES:
        items = by_service[service]
        values = [r["score"] for r in items]
        means[service] = st.mean(values) if values else None
        low, high = ci(values, n=bootstrap)
        facts = [r for r in items if r["type"] == "fact"]
        verdicts = []
        for row in facts:
            p = root / "judged" / "sol" / service / (row["id"] + ".json")
            verdicts.append(json.loads(p.read_text(encoding="utf-8"))["verdict"])
        fstats = "/".join(_fmt(verdicts.count(v) / len(verdicts) if verdicts else None) for v in ("correct", "incorrect", "not_attempted"))
        rub = [r["score"] for r in items if r["type"] == "rubric"]
        times = [r["latency_s"] for r in raw_by_service[service] if isinstance(r.get("latency_s"), (int, float))]
        hosts = {urlparse(url).hostname for r in raw_by_service[service] for url in sources(r)}
        public = sum(source_kind(h) in {"gov", "public"} for h in hosts) / len(hosts) if hosts else None
        lines.append(f"| {SERVICE_NAMES[service]} (`{service}`) | {len(items)} | {_fmt(means[service])} | {_fmt(low)}–{_fmt(high)} | {fstats} | {_fmt(st.mean(rub) if rub else None)} | {_fmt(st.median(times) if times else None)} / {_fmt(percentile(times, .9))} | {_fmt(public)} |")
    lines += ["", "## Sources by service", "", "Counts use unique normalized URLs per answer; domain shares use unique domains per answer.", "",
              "| Service | Answers | Sources / answer | Answers with sources | Gov | Public | News | Blog | Other | Top 10 domains (answers) |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for service in SERVICES:
        records = raw_by_service[service]
        source_sets = [sources(record) for record in records]
        domain_counts = Counter(host for urls in source_sets for host in {urlparse(url).hostname for url in urls})
        kinds = Counter({kind: 0 for kind in ("gov", "public", "news", "blog", "other")})
        for host, count in domain_counts.items():
            kinds[source_kind(host)] += count
        total = sum(kinds.values())
        top = ", ".join(f"{host} ({count})" for host, count in sorted(domain_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:10]) or "—"
        shares = " | ".join(_fmt(kinds[kind] / total if total else None) for kind in ("gov", "public", "news", "blog", "other"))
        lines.append(f"| {SERVICE_NAMES[service]} (`{service}`) | {len(records)} | {_fmt(st.mean(map(len, source_sets)) if records else None)} | {_fmt(sum(bool(urls) for urls in source_sets) / len(records) if records else None)} | {shares} | {top} |")
    lines += ["", "## Category × service", "", "| Category | " + " | ".join(SERVICE_NAMES[s] for s in SERVICES) + " |", "|---|" + "---:|" * len(SERVICES)]
    for category in CATEGORIES:
        lines.append("| " + category + " | " + " | ".join(_fmt(st.mean([r["score"] for r in by_service[s] if r["category"] == category]) if any(r["category"] == category for r in by_service[s]) else None) for s in SERVICES) + " |")
    lines += ["", "## Paired service differences (bootstrap 95% CI)", "", "| Difference | N common questions | Mean | 95% CI |", "|---|---:|---:|---:|"]
    for i, a in enumerate(SERVICES):
        for b in SERVICES[i + 1:]:
            va = {r["id"]: r["score"] for r in by_service[a]}
            vb = {r["id"]: r["score"] for r in by_service[b]}
            diffs = [va[qid] - vb[qid] for qid in sorted(va.keys() & vb.keys())]
            low, high = ci(diffs, n=bootstrap)
            lines.append(f"| {SERVICE_NAMES[a]} − {SERVICE_NAMES[b]} | {len(diffs)} | {_fmt(st.mean(diffs) if diffs else None)} | {_fmt(low)}–{_fmt(high)} |")
    lines += ["", "## Judge agreement (Sol vs Opus; optional)", "", f"Fact Cohen's κ: {_fmt(kappa(fact_pairs))} (N={len(fact_pairs)})  ",
              f"Rubric item Cohen's κ: {_fmt(kappa(rubric_pairs))} (N={len(rubric_pairs)})  ",
              f"Judge score Pearson r: {_fmt(correlation(score_pairs))} (N={len(score_pairs)})", "",
              "## Error tags", "", "| Tag | Count |", "|---|---:|"]
    lines += [f"| {key} | {value} |" for key, value in sorted(tags.items())]
    lines += ["", "Public source ratio counts unique domains across the service's answers, collected from sources, answer text, and tool metadata. No URL means unavailable. Fact outcome rates use Sol verdicts. Bootstrap resamples questions with replacement (10,000 by default; fixed seed).", ""]
    (report / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    render_plots(report, by_service, means, raw_by_service, bootstrap)
    return report


def render_plots(report, by_service, means, raw_by_service, bootstrap):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Malgun Gothic", "DejaVu Sans"]
    labels = list(SERVICES)
    display_labels = [SERVICE_NAMES[s] for s in labels]
    fig, ax = plt.subplots(figsize=(8, 4))
    vals = [means[s] or 0 for s in labels]
    bounds = [ci([r["score"] for r in by_service[s]], n=bootstrap) for s in labels]
    ax.bar(display_labels, vals, color="#2673a6")
    ax.errorbar(range(len(labels)), vals, yerr=[[max(0, vals[i] - (bounds[i][0] or vals[i])) for i in range(len(labels))],
                                                 [max(0, (bounds[i][1] or vals[i]) - vals[i]) for i in range(len(labels))]],
                fmt="none", color="black", capsize=4)
    ax.set_ylim(0, 1.05); ax.set_ylabel("Mean score"); fig.tight_layout()
    fig.savefig(report / "scores_ci.png", dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 5))
    matrix = [[st.mean([r["score"] for r in by_service[s] if r["category"] == c])
               if any(r["category"] == c for r in by_service[s]) else float("nan") for s in labels] for c in CATEGORIES]
    image = ax.imshow(matrix, vmin=0, vmax=1, cmap="YlGnBu", aspect="auto")
    ax.set_xticks(range(len(labels)), labels=display_labels)
    ax.set_yticks(range(len(CATEGORIES)), labels=list(CATEGORIES))
    fig.colorbar(image, ax=ax, label="Mean score"); fig.tight_layout()
    fig.savefig(report / "category_heatmap.png", dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4))
    distributions = [[r["latency_s"] for r in raw_by_service[s] if isinstance(r.get("latency_s"), (int, float))] for s in labels]
    available = [(s, d) for s, d in zip(labels, distributions) if d]
    if available:
        ax.boxplot([d for _, d in available], tick_labels=[SERVICE_NAMES[s] for s, _ in available])
    ax.set_ylabel("Latency (s)"); fig.tight_layout()
    fig.savefig(report / "latency_boxplot.png", dpi=160); plt.close(fig)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-dir", default="data")
    p.add_argument("--results-dir", default="results")
    p.add_argument("--bootstrap", type=int, default=10000)
    args = p.parse_args()
    print(analyze(args.data_dir, args.results_dir, args.bootstrap))


if __name__ == "__main__":
    main()
