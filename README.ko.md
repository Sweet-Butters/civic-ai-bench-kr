# 모두의 AI 시민질문 벤치마크

한국 시민 질문에 대한 서비스 응답을 재현 가능하게 수집·채점·분석하는 도구입니다. 데이터 형식은 [SCHEMA.md](SCHEMA.md)를 따릅니다. 본 질문 100개가 아직 준비되지 않아도 일부 파일만으로 실행됩니다. `tests/fixtures`는 합성 테스트 데이터이며 본 평가에 포함하지 않습니다.

## 설치와 실행

Python 3.13과 그래프용 Matplotlib가 필요합니다: `python -m pip install matplotlib`.

```sh
python -m bench.load --data-dir data
python -m bench.run_baseline --data-dir data --results-dir results --concurrency 3
python -m bench.judge --data-dir data --results-dir results --concurrency 3
python -m bench.analyze --data-dir data --results-dir results
python -m unittest discover -s tests -v
```

참고선은 `--services sonnet luna`로 선택할 수 있고, 채점 시 `--no-opus`를 주면 보조심을 생략합니다. 이미 있는 응답·채점 JSON은 오류 기록도 포함하여 건너뜁니다. 재시도하려면 해당 JSON만 삭제합니다. 참고선 모델은 빈 임시 폴더에서 실행하며 질문 문장만 입력합니다. 질문이나 fixture에 개인정보를 넣지 마세요.

## 수집과 채점

에이닷올(`adot`), 이음큐브(`eeum`), 톡톡박사(`toktok`), 라이너(에이닷올)(`liner`)는 별도 수집자가 브라우저에서 2026-12-20 기준 질문당 1회 측정합니다. 라이너는 에이닷올 안의 라이너 탭이며 응답은 `results/raw/liner/<id>.json`에 저장합니다. `sonnet`, `luna`(`gpt-6-luna`) 참고선은 CLI에서 1회 측정합니다. Claude에는 `WebSearch,WebFetch`를 허용하고 Codex에는 `web_search="live"`를 설정합니다. `tool_info`는 검색 설정 여부와 실제 도구 이벤트 관찰 여부를 구분합니다.

서비스 이름을 숨긴 채 주심 `gpt-6-sol`(추론 강도 medium)과 보조심 Opus가 독립 채점합니다. 주심은 `--output-schema`로 JSON을 강제하고 결과를 `results/judged/sol/`에 저장합니다. Opus 결과는 `results/judged/opus/`에 저장하며 생략할 수 있습니다. 모델명이 거절되면 해당 오류를 채점 JSON에 기록합니다. fact는 정답/오답/미시도, rubric은 항목별 충족 여부를 채점합니다. 음수 항목은 금지한 행동이 실제 나타났을 때 적용됩니다. 정규화 점수는 `max(0, 충족 항목 점수 합) / 양수 항목 점수 합`입니다. **최종 점수는 Sol 점수만 사용**하고 Opus는 일치도 검증에만 사용합니다.

보고서에는 질문 단위 부트스트랩 10,000회(고정 시드), 공통 질문에 대한 서비스 쌍 차이, Sol 기준 정답률, 응답시간 중앙값과 p90이 포함됩니다. Opus 채점이 있으면 Cohen의 κ 및 심판 점수 상관도 표시합니다. 출처 비율은 답변·메타데이터에 나온 고유 도메인을 규칙으로 분류한 값입니다. 오답 유형은 Sol 근거의 숫자·오래된 정보·못 찾음/거절·지어냄 관련 키워드로 처음 일치하는 항목에 태깅합니다. 출처의 정확성이나 오답 원인을 확정하는 분석은 아닙니다.

## 한계와 기여

질문당 1회 측정이므로 응답 변동을 알 수 없습니다. 소규모 표본에서는 카테고리 결과와 신뢰구간이 불안정합니다. 심판 모델 편향과 브라우저/CLI 측정 환경 차이도 있습니다. 질문과 정답 PR 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md)에 있습니다. 코드는 [MIT](LICENSE), 데이터는 [CC BY 4.0](DATA_LICENSE)입니다.
