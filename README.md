# Modoo AI Citizen Question Benchmark

Reproducible measurement and grading tools for Korean citizen questions. The question format is defined by [SCHEMA.md](SCHEMA.md). The intended dataset has 100 questions in `data/questions_part1..4.jsonl`; the tools also work with any available subset. The fixture is synthetic and is **not** benchmark data.

## Setup and commands

Python 3.13 is supported. Only Matplotlib is required for charts: `python -m pip install matplotlib`.

```sh
python -m bench.load --data-dir data
python -m bench.run_baseline --data-dir data --results-dir results --concurrency 3
python -m bench.judge --data-dir data --results-dir results --concurrency 3
python -m bench.analyze --data-dir data --results-dir results
python -m unittest discover -s tests -v
```

Use `--services sonnet luna` to narrow baseline collection or `--no-opus` on `bench.judge` to skip the optional agreement judge. Existing response and grade files are skipped, including error records. Remove a specific error JSON to retry it. The CLI calls run in fresh empty temporary directories; the question text alone is passed as stdin to baseline models. No benchmark answer or local file is passed to a baseline model. Never put personal information in questions or fixtures.

## Data and capture

Each UTF-8 JSONL line has the fields and exact eight category names from `SCHEMA.md`. `bench.load` checks field types, category, ID prefix, dates, rubric structure, and duplicates; errors identify file and line. Question authors must verify reference answers directly against official government, public institution, or law sources. The planned `adot`, `eeum`, `toktok`, and `liner` observations are one browser capture per question on **2026-12-20**, by a separate collector. `liner` is the Liner tab inside A.Dot All (라이너(에이닷올)). Save each as `results/raw/<service>/<id>.json` with `id`, `service`, `question`, `answer_text`, `started_at`, `finished_at`, `latency_s`, `tool_info`, and `error`. Baselines are collected once through Claude Code CLI 2.1.x (`sonnet`) and Codex CLI 0.166 (`luna`, `gpt-6-luna`). CLI search is enabled using Claude `--allowedTools WebSearch,WebFetch` and Codex `web_search="live"`. `tool_info.web_search_enabled` means the facility was configured; `web_search_used` is inferred from emitted tool events and can be null if not observable. Neither value proves that a cited source was read accurately.

## Grading and analysis

Blind judges receive only the question, reference answer, accepted variants, rubric, as-of date, and response text. The primary judge is Codex `gpt-6-sol` at medium reasoning effort, with JSON enforced by `--output-schema`. Its grade is stored under `results/judged/sol/`. The optional Claude Opus judge returns prompted JSON and is stored under `results/judged/opus/`. A rejected model name is recorded in that judge's error JSON without substitution. Fact verdicts are `correct`, `incorrect`, or `not_attempted` (scores 1, 0, 0). Rubric items are independently marked `met`; negative points apply when a prohibited behavior is present. The normalized score is `max(0, sum of met points) / sum of positive points`. **The Sol score alone is final**; Opus is used only for agreement statistics.

The report includes 10,000 question-level bootstrap resamples with fixed seed, paired service-difference intervals on shared questions, Sol fact outcome rates, rubric means, latency median and p90, and, when Opus grades exist, fact and rubric-item Cohen's kappa and judge-score Pearson correlation. The three charts show score intervals, category means, and latency distributions. An empty or incomplete dataset still produces a report. Source analysis extracts URL hosts from answers and tool metadata and classifies `.go.kr` as government, `.or.kr` and a small public-host list as public, and simple hostname patterns as news/blog/other. Public-source ratio counts unique public/government domains divided by all unique domains observed per service; it does not measure citation quality. Error tags use first matching Korean/English keyword in Sol reasons: numeric, outdated, not found/refused, fabricated, then other. These tags are exploratory.

## Limits and contributions

One observation per question cannot measure response variability. Small samples give unstable category intervals and agreement estimates. LLM judges can share biases, including a bias toward familiar model styles. CLI use differs from browser services, and `web_search_enabled` does not imply a search happened. Some browser timings and metadata may be unavailable.

See [CONTRIBUTING.md](CONTRIBUTING.md) for question and answer PR rules. Code is MIT licensed in [LICENSE](LICENSE); question data is CC BY 4.0 in [DATA_LICENSE](DATA_LICENSE).
