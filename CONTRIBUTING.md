# Contributing

Submit questions as a pull request against a `data/questions_partN.jsonl` file. Follow `SCHEMA.md` exactly, including one JSON object per line, the eight category strings, and the category-specific ID prefix. Keep citizen wording natural and free of names, phone numbers, resident IDs, and other personal data. Avoid execution requests and daily-changing values.

For each answer, open the original government, public institution, or law page yourself. Cite its URL, publisher, and checked date in `sources`; include `as_of`, `valid_until` if relevant, accepted fact variants, and notes about conflicting sources. Do not submit a question whose answer you cannot confirm at an official source. Rubric questions need 3–7 clear criteria with at least one positive and one negative point item. Explain why each negative criterion is harmful or false.

Run `python -m bench.load --data-dir data` and `python -m unittest discover -s tests -v` before opening the PR. Describe the source verification and any date sensitivity in the PR. A reviewer should check the original source and question neutrality before merging. Do not include real user captures, account credentials, or personal data in fixtures.
