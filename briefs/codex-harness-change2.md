# Brief (변경 2): 6번째 서비스 liner 추가

이 폴더의 벤치마크 코드(bench/)에 서비스 키 `liner`(에이닷올 안의 라이너 탭, 브라우저로 수집 — adot/eeum/toktok과 같은 방식, results/raw/liner/<id>.json)를 추가한다.
- judge.py, analyze.py, load.py/common.py 등 서비스 목록·표시 이름·그래프 순서에 liner를 넣는다(표시 이름: 라이너(에이닷올)). 브라우저 수집 서비스 그룹에 포함.
- README.md / README.ko.md의 모델 구성 설명에 한 줄 추가.
- 테스트 fixture에도 liner 한 건 추가해 파이프라인이 6개 서비스로 도는지 확인.
- collect/ 폴더는 건드리지 않는다(다른 작업자가 수정 중). git 커밋·푸시 하지 않는다.
완료 조건: `python -m unittest discover -s tests` 통과, `python -m bench.judge --help`의 선택지에 liner가 보임.
