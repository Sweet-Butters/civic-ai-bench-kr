# Brief: 모두의 AI 시민질문 벤치마크 — 측정·채점·분석 코드

## 목표
`D:/orca/workspaces/Tour_modoo/deliverables/modoo-ai-feedback/benchmark/` 아래에 공개 오픈소스로 낼 벤치마크 도구를 만든다. 데이터 형식은 같은 폴더의 `SCHEMA.md`가 기준이다(꼭 읽을 것). 질문 파일 `data/questions_part1..4.jsonl`(총 100문항)은 다른 작업자가 지금 만드는 중이라 아직 없거나 일부만 있을 수 있다. 코드는 질문 파일이 몇 개든 동작해야 하고, 테스트는 `tests/fixtures/`에 직접 만든 3~5문항짜리 가짜 데이터로 한다.

## 만들 것 (Python 3.13, 표준 라이브러리 우선. 그래프만 matplotlib 허용)
1. `bench/load.py` — `data/questions_part*.jsonl` 로드·검증(스키마 필드, id 중복, 카테고리 8개 문자열 일치). 오류는 파일·줄 번호와 함께 보고.
2. `bench/run_baseline.py` — 참고선 모델 응답 수집. 대상:
   - `sonnet`: `claude -p --model sonnet` (Claude Code CLI 2.1.x, 비대화형). 웹 검색 도구를 허용해 최신 정보로 답하게 한다(`--allowedTools WebSearch,WebFetch` 등 실제 동작하는 방법을 확인해서 사용하고, 검색이 켜졌는지 결과에 기록).
   - `sol`: `codex exec -m gpt-6-sol -c model_reasoning_effort="medium" --skip-git-repo-check` (codex-cli 0.166). 웹 검색을 켤 수 있으면 켜고, 켰는지 기록. 답변만 받도록 `-o`(output-last-message) 사용.
   - 두 모델에게 시스템 지시 없이 질문 문장만 그대로 준다(서비스 사용자와 동일 조건). 단 CLI가 작업 디렉터리 파일을 읽지 않도록 빈 임시 디렉터리에서 실행.
   - 출력: `results/raw/<service>/<id>.json` = {id, service, question, answer_text, started_at, finished_at, latency_s, tool_info(검색 사용 여부 등), error}. 이미 있으면 건너뜀(재개 가능). 동시 실행 수 옵션(기본 3).
3. `bench/judge.py` — LLM 심판 채점.
   - 피심사 답변: `results/raw/<service>/<id>.json` (서비스 5개: adot, eeum, toktok, sonnet, sol — 앞의 3개는 다른 작업자가 브라우저로 같은 형식으로 저장한다).
   - 심판 2명: `claude -p --model opus` 와 `codex exec -m gpt-6-luna`(모델명이 거절되면 오류 내용을 기록하고 사용 가능한 다른 GPT 모델을 쓰되 README에 적는다). 심판에게는 서비스 이름을 숨기고 질문·정답·채점 항목·답변만 준다.
   - fact형: correct / incorrect / not_attempted + 근거 한 줄. rubric형: 항목별 met true/false + 근거, 점수 = 충족 항목 points 합, 정규화 점수 = max(0, 합)/양수 points 합.
   - JSON 출력 강제(codex는 `--output-schema`, claude는 프롬프트+파싱 재시도). 결과 `results/judged/<judge>/<service>/<id>.json`. 재개 가능.
   - 두 심판 점수의 평균을 최종 점수로, 두 심판의 일치도(fact: Cohen's kappa, rubric: 항목 단위 kappa와 점수 상관)를 계산.
4. `bench/analyze.py` — 분석·리포트.
   - 서비스별 전체 점수, 카테고리×서비스 표, fact 정답률/오답률/미시도율, rubric 평균 정규화 점수.
   - 부트스트랩 95% 신뢰구간(질문 단위 재표본, 10,000회, 시드 고정), 서비스 쌍별 차이의 부트스트랩 CI.
   - 응답 시간 분포(중앙값, p90).
   - 출처 분석: 답변 텍스트/메타데이터의 URL·도메인을 뽑아 gov/public/news/blog/other로 분류(`.go.kr`, `.or.kr` 공공기관 목록 등 규칙 기반), 서비스별 공공 출처 비율.
   - 오답 유형 태깅은 심판 근거에서 키워드 규칙으로 1차 분류(숫자 오류, 오래된 정보, 못 찾음/거절, 지어냄) — 완벽할 필요 없고 방법을 README에 적는다.
   - 출력: `results/report/summary.md`(표), `results/report/scores.csv`, 그래프 PNG 3~4개(서비스별 점수+CI, 카테고리 히트맵, 응답시간 박스플롯).
5. `README.md` 초안(영어 기본 + `README.ko.md` 한국어): 목적, 데이터 형식, 측정 방법(세 서비스는 브라우저로 2026-12-20 1회 측정, 참고선은 CLI), 채점 방법, 실행 방법, 한계(1회 측정, 심판 편향, 소규모), 기여 방법(질문·정답 PR 규칙). 라이선스 파일: 코드 MIT, 데이터 CC BY 4.0.
6. `CONTRIBUTING.md`, `.gitignore`(results/raw의 캡처 이미지 등 대용량 제외 여부는 옵션으로 두고 기본은 포함).

## 제약
- 이 폴더 밖은 건드리지 않는다. git 커밋·푸시 하지 않는다.
- 실제 모델 호출은 테스트에서 하지 않는다(가짜 실행기로 대체). 단, 마지막에 fixture 1문항으로 sonnet·sol·두 심판을 실제로 한 번씩 호출해 동작을 확인하고 결과를 보고한다.
- 개인정보 넣지 않는다.

## 완료 조건
- `python -m pytest`(또는 `python -m unittest`) 전부 통과.
- fixture로 `run_baseline → judge → analyze` 전체가 끝까지 돌고 summary.md와 그래프가 생성됨.
- 실제 CLI 호출 확인 결과(검색 사용 여부 포함)를 보고.
- 최종 보고: 만든 파일 목록, 실행 명령, 실제 호출 결과, 확인 못 한 것.
