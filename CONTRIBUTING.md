# Contributing

## Questions and reference answers

Submit a pull request against `data/questions_partN.jsonl`. Follow [SCHEMA.md](SCHEMA.md) exactly: one UTF-8 JSON object per line, one of its eight category strings, the matching ID prefix, and the required fields. Write natural citizen questions without names, contact details, resident IDs, or other personal information. Exclude requests to complete a transaction or identity check and values that change daily.

Open the original government, public-institution, or legal source yourself. In `sources`, give its URL, publisher, and checked date. Set `as_of` and `valid_until` to show when the answer applies; use `null` for `valid_until` only when there is no known expiry. Include accepted variants for factual answers and explain source conflicts or date sensitivity in `notes`. Do not submit an answer that cannot be confirmed in an official source. Rubric questions need 3–7 clear criteria, including at least one positive and one negative item; explain why any negative item represents harmful or false guidance.

Before opening the PR, run `python -m bench.load --data-dir data` and `python -m unittest discover -s tests -v`. Describe your source verification and validity dates in the PR. Reviewers should open the cited original source and check neutrality, privacy, and schema compliance.

## Remeasurements

Submit remeasurements in a separate PR. State the service, measurement date and time zone, question IDs, collection method and version, search settings, and any failed or missing responses. Include raw response JSON in the existing `results/raw/<service>/<id>.json` shape, with timing and error fields where available. Redact account names and remove conversation URLs; do not add credentials or capture screenshots. Keep a later run clearly separate from the 2026-12-20 snapshot, and do not overwrite that snapshot’s records. Report the number of attempted and successful questions, including the 50-question 라이너 subset where applicable. Do not present a partial run as a full comparison.
