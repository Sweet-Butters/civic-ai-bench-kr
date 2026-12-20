# Brief (변경 1): 참고선·심판 모델 교체

`D:/orca/workspaces/Tour_modoo/deliverables/modoo-ai-feedback/benchmark/`의 벤치마크 코드(방금 만든 것)를 다음과 같이 바꾼다. 원래 요구사항은 `briefs/codex-harness.md`, 데이터 형식은 `SCHEMA.md`.

## 변경
- 참고선(피심사) 모델: `sonnet`(그대로) + `luna` = `codex exec -m gpt-6-luna` (웹 검색 가능하면 켜고 기록). 기존 `sol` 참고선은 제거. 서비스 키 목록: adot, eeum, toktok, sonnet, luna.
- 심판: 주심 = `codex exec -m gpt-6-sol -c model_reasoning_effort="medium"` (판정은 `--output-schema`로 JSON 강제), 보조심 = `claude -p --model opus`. 최종 점수는 주심 점수. 보조심은 일치도(kappa, 상관) 산출용으로만 쓰고 리포트에 함께 표시. 보조심 실행은 옵션 플래그로 끌 수 있게.
- 결과 경로: `results/judged/sol/...`, `results/judged/opus/...`.
- README·README.ko·리포트 문구도 모델 구성에 맞게 수정.

## 완료 조건
- 테스트 전부 통과. fixture로 run_baseline(sonnet, luna) → judge(sol, opus) → analyze 끝까지 실행.
- fixture 1문항으로 luna 실제 호출과 sol 심판 실제 호출을 한 번씩 해서 결과를 보고(모델명이 거절되면 그 오류를 그대로 보고).
- 이 폴더 밖은 건드리지 않고, git 커밋·푸시 하지 않는다.
