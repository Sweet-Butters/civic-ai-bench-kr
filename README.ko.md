# 한국 시민 AI 벤치마크

“모두의 AI”의 A.(에이닷올, SKT), 이음큐브(KT·Daum), 톡톡박사(Kakao)와 에이닷올 안의 라이너, Claude Sonnet, GPT luna를 평가하는 한국 시민 질문 벤치마크입니다.

> **독립 프로젝트.** 개인이 만들었으며 정부 또는 서비스 운영사와 관계없습니다. 결과는 **2026-12-20** 하루에 질문당 한 번 측정한 스냅숏입니다. 상표는 각 소유자의 것입니다.

## 배경

출시 직후 정확성에 대한 불만이 많았지만 서비스를 반복해서 측정할 수단이 없었습니다. 이 벤치마크는 시민이 실제로 물을 법한 질문 100개를 사용합니다. 분야는 복지, 공공서비스 및 행정, 건강, 교육 및 육아, 여행 및 나들이, 생활정보, 문서 작성, 기타의 8개입니다. 각 질문에는 공식 출처로 확인한 정답과 유효기간을 붙입니다. 정확한 카테고리 이름과 문항 형식은 [SCHEMA.md](SCHEMA.md)에 있습니다.

## 결과

<!-- RESULTS:START -->
<!-- RESULTS:END -->

보고서 그래프(`analyze` 명령으로 생성):

- [점수와 95% 신뢰구간](results/report/scores_ci.png)
- [카테고리별 점수](results/report/category_heatmap.png)
- [응답시간](results/report/latency_boxplot.png)

## 방법

질문 100개는 SimpleQA 방식의 짧고 검증 가능한 `fact` 정답과 HealthBench 방식의 항목별 `rubric` 채점을 사용합니다. 기준 정답은 정부·공공기관·법령의 원문에서 확인하며 `as_of`와 `valid_until` 날짜를 둡니다.

브라우저 서비스에는 사람 계정으로 ego-lite를 이용해 질문을 자동 입력했습니다. 참고선인 Claude Sonnet과 GPT luna는 웹검색을 켠 CLI로 실행했습니다. 해당 서비스마다 문항당 한 번 제출했습니다. 주심은 GPT sol, 보조심은 Claude Opus이며 둘 다 서비스 이름을 가린 답변을 봅니다. 보고 점수는 sol이 결정하고 Opus는 Cohen의 κ를 포함한 심판 일치도 공개에 사용합니다. 보고서는 질문 단위 부트스트랩 10,000회로 95% 신뢰구간을 구하고, 서비스 간 차이는 공통 문항끼리 비교합니다. 출처 분석은 인용된 도메인을 정부·공공·뉴스·블로그·기타로 분류합니다. 도메인 수만으로 인용의 정확성을 판단할 수는 없습니다.

## 한계

문항당 1회 측정으로는 응답 변동성을 알 수 없습니다. LLM 심판은 익숙한 답변 스타일을 선호할 수 있으며 Opus–Sonnet, sol–luna 사이의 같은 회사 모델 편향 가능성도 있습니다. 라이너는 50문항 부분집합으로 측정했으므로 그 분모를 함께 봐야 합니다. 브라우저 자동 입력은 서비스 약관상 회색지대일 수 있어 수집을 재현하는 사람은 각자 판단해야 합니다. 기준 정답은 만료될 수 있습니다. 예를 들어 2027-04에 기초연금 기준이 바뀐다면 다시 확인해야 합니다. 수집 실패와 누락 답변은 성공한 응답으로 간주하지 않고 분모와 함께 보고해야 합니다.

## 데이터와 라이선스

코드는 [MIT](LICENSE), 질문 데이터는 [CC BY 4.0](DATA_LICENSE)입니다. 답변 원문은 각 서비스의 출력으로 인용과 분석 목적으로 포함하며, 데이터 라이선스로 소유권을 주장하지 않습니다. 계정 이름은 가리고 대화 주소는 삭제하며 수집 캡처 이미지는 저장소에 포함하지 않습니다.

## 재현 방법

Python 3.13을 사용합니다. 그래프를 만들려면 `python -m pip install matplotlib`로 Matplotlib를 설치합니다. 브라우저 수집에는 설정된 ego-lite 브라우저와 각 서비스의 사람 계정이 필요합니다.

```sh
python -m bench.load --data-dir data
bash collect/run.sh adot
bash collect/run.sh eeum
bash collect/run.sh toktok
bash collect/run.sh liner
python -m bench.run_baseline --data-dir data --results-dir results --concurrency 3
python -m bench.judge --data-dir data --results-dir results --concurrency 3
python -m bench.analyze --data-dir data --results-dir results
```

`collect/run.sh`는 브라우저 서비스별로 실행하며 `--ids ID1,ID2`, `--limit N`, `--test`를 받습니다. 참고선은 `--services sonnet luna`로 선택하고 보조심은 `--no-opus`로 생략할 수 있습니다. Python 명령은 오류 기록을 포함해 기존 응답·채점 파일을 건너뜁니다. 재시도하려면 해당 오류 JSON을 삭제합니다. 보고서를 해석하기 전에 수집 실패를 확인하세요.

## 기여

질문이나 정답은 [SCHEMA.md](SCHEMA.md)에 맞춰 PR로 제출하세요. 정확한 카테고리와 ID 형식을 지키고 공식 출처 원문을 인용하며 `as_of`와 `valid_until`을 설정해야 합니다. 재측정 결과에는 서비스, 날짜, 문항 ID, 수집 방법, 실패 내역, 답변 원문 기록을 포함해 2026-12-20 스냅숏과 구분하세요. 자세한 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md)에 있습니다.
