# Brief: 공개 저장소 README 정리 (civic-ai-bench-kr)

이 폴더는 공개 저장소 https://github.com/Sweet-Butters/civic-ai-bench-kr 이다. README.md(영어)와 README.ko.md(한국어)를 공개용으로 다시 쓴다. 두 파일은 같은 내용, 같은 구조.

## 구조
1. 제목과 한 줄 소개: Korean civic-question benchmark for "모두의 AI"(A.(에이닷올, SKT), 이음큐브(KT·Daum), 톡톡박사(Kakao)) plus 라이너(in 에이닷올), Claude Sonnet, GPT luna.
2. 고지 박스(맨 위): 개인이 만든 독립 프로젝트이며 정부·서비스 운영사와 관계없음. 결과는 2026-12-20 하루, 질문당 1회 측정한 스냅숏. 상표는 각 소유자의 것.
3. Why: 출시 직후 정확성 불만이 많았지만 반복 측정 수단이 없었음. 시민이 실제로 묻는 질문(복지, 행정, 건강, 교육·육아, 여행, 생활정보, 문서 작성, 기타 8개 카테고리)에 공식 출처로 검증한 정답과 유효기간을 붙여 채점.
4. Results: `<!-- RESULTS:START -->` 와 `<!-- RESULTS:END -->` 사이를 비워 둔다(나중에 results/report/summary.md 내용을 넣음). 그래프 자리: results/report/scores_ci.png, category_heatmap.png, latency_boxplot.png 링크.
5. Method: 문항 100개(fact SimpleQA식 / rubric HealthBench식), 수집(브라우저 서비스는 사람 계정으로 ego lite 자동 입력, 참고선은 CLI+웹검색), 채점(주심 GPT sol, 보조 Claude Opus, 이름 가림, 일치도 κ 공개), 통계(질문 단위 부트스트랩 95% CI, 같은 문항끼리 비교), 출처 분석(도메인 gov/public/news/blog/other).
6. Limitations: 1회 측정, LLM 심판 편향(같은 회사 모델 Opus–Sonnet, sol–luna), 라이너는 50문항 부분집합, 브라우저 자동 입력은 서비스 약관상 회색지대일 수 있어 결과 재현 시 각자 판단, 정답의 유효기간(예: 2027-04 기초연금 개편), 수집 실패 문항.
7. Data & licenses: 코드 MIT, 데이터 CC BY 4.0. 답변 원문은 각 서비스 출력이며 인용 목적으로 포함. 개인정보 제거 방침(계정 이름 가림, 대화 주소 삭제, 캡처 이미지는 저장소에 없음).
8. Reproduce: 기존 README의 실행 명령을 정리(bench.load / run_baseline / judge / analyze, collect/run.sh).
9. Contributing: 질문·정답 추가 PR 규칙(SCHEMA.md 형식, 공식 출처 필수, valid_until), 재측정 결과 기여 방법. CONTRIBUTING.md도 이에 맞게 갱신.
10. Citation/contact는 넣지 않는다(개인정보).

## 제약
- 개인 이름, 이메일, 로컬 경로(C:/Users/..., D:/orca/...)를 쓰지 않는다. 기존 문서에 로컬 경로가 있으면 상대 경로로 바꾼다.
- 결과 수치는 지어내지 않는다(Results 칸은 비워 둠).
- 다른 파일(bench/, collect/, data/, results/)은 건드리지 않는다. git 커밋·푸시 하지 않는다.
완료 조건: README.md, README.ko.md, CONTRIBUTING.md 갱신. `grep -rn "Users/" README* CONTRIBUTING.md` 결과 없음.
