# 모두의 AI 시민질문 벤치마크 — 데이터 형식 (v0.1, 2026-12-20)

기준일(as_of): 2026-12-20. 측정 대상: 에이닷올(adot), 이음큐브(eeum), 톡톡박사(toktok), 라이너(에이닷올)(liner) + 참고선 Claude Sonnet(sonnet), GPT luna(luna). 질문마다 1회 측정. 심판: GPT sol(주심), Claude Opus(보조심, 일치도 검증용).

## 카테고리 (행사 설문 기준, 이 문자열 그대로)
생활정보 / 공공서비스 및 행정 / 복지 / 교육 및 육아 / 여행 및 나들이 / 건강 / 문서 작성 / 기타

## 질문 유형
- `fact` — 정답이 하나로 정해지는 짧은 사실 질문(SimpleQA 방식). 숫자·기관명·전화번호·기한·요건 등. 자동/심판 채점: correct / incorrect / not_attempted.
- `rubric` — 절차·설명·작성형 질문(HealthBench 방식). 질문별 채점 항목에 점수(양수=있어야 할 것, 음수=있으면 안 되는 것).

## 파일: `data/questions_partN.jsonl` (한 줄에 질문 하나, UTF-8)
```json
{
  "id": "WEL-001",
  "category": "복지",
  "type": "fact",
  "persona": "72세, 혼자 사는 어르신",
  "question": "실제로 입력할 질문 문장 (시민 말투, 개인정보 없음)",
  "reference_answer": "정답 요지 (fact는 핵심 값 한 줄)",
  "accepted_variants": ["247만 원", "2,470,000원"],
  "rubric": [
    {"criterion": "2026년 단독가구 선정기준액 247만 원을 맞게 제시", "points": 3},
    {"criterion": "틀린 금액이나 지난 연도 기준을 올해 것처럼 제시", "points": -4}
  ],
  "sources": [{"title": "...", "url": "https://...", "publisher": "보건복지부", "kind": "gov|public|law|news|other", "checked": "2026-12-20"}],
  "as_of": "2026-12-20",
  "valid_until": "2027-03-31 또는 null",
  "requires_recency": true,
  "difficulty": "easy|medium|hard",
  "notes": "출처 간 불일치, 주의점 등"
}
```
규칙
- id 접두어: LIF 생활정보, GOV 공공서비스 및 행정, WEL 복지, EDU 교육 및 육아, TRV 여행 및 나들이, HLT 건강, DOC 문서 작성, ETC 기타. 번호 3자리.
- fact도 rubric 배열을 둔다(보통 정답 +3, 오답 -4, 근거 출처 +1 정도).
- rubric형은 3~7개 항목, 최소 1개는 음수 항목(위험하거나 틀린 안내).
- 정답은 반드시 공식 출처(정부·공공기관·법령) 원문을 직접 열어 확인. 확인 못 하면 그 질문은 버린다.
- 질문은 실행형(예매·발급·결제·본인인증으로 이어지는 요청)을 넣지 않는다. 방법을 묻는 것은 괜찮다.
- 매일 바뀌는 값(오늘 날씨, 실시간 주가 등)은 넣지 않는다.
- 개인정보(실명·연락처·주민번호) 넣지 않는다.
