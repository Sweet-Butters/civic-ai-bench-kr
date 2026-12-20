# Brief (변경 3): 출처 분석이 수집된 sources 필드를 쓰도록 수정

문제: results/raw/<service>/<id>.json에는 브라우저 수집 서비스(adot, eeum, toktok, liner)가 화면에서 뽑은 출처가 `sources: [{url, title}]`로 저장돼 있다. 그런데 bench/analyze.py의 출처 분석(공공 출처 비율, 도메인 분류)은 답변 본문 텍스트의 URL만 보고 있어 이 네 서비스의 공공 출처 비율이 전부 0으로 나온다.

할 일
- 출처 수집 함수를 `sources[].url` + 답변 본문 URL + 기존 메타데이터 URL의 합집합(중복 제거)으로 바꾼다.
- 리디렉션·추적용 URL(예: 검색엔진 리디렉트, utm 파라미터)은 실제 도메인을 쓰도록 정규화. 파비콘/이미지 URL은 제외.
- 리포트에 서비스별로: 답변당 평균 출처 수, 출처가 하나라도 있는 답변 비율, 도메인 분류(gov/public/news/blog/other) 비율, 상위 도메인 10개를 표로 추가.
- 분류 규칙 보강: `.go.kr`, `.or.kr`의 공공기관(국민연금공단 nps.or.kr, 건강보험 nhis.or.kr, 한국장학재단 kosaf.go.kr 등), `law.go.kr`, `korea.kr`는 gov/public; tistory.com, blog.naver.com, brunch.co.kr, velog.io, 기타 개인 블로그는 blog; 주요 언론사 도메인은 news.
- 테스트에 sources 필드가 있는 fixture를 추가해 비율이 0이 아니게 나오는지 확인.
- collect/ 폴더와 data/ 는 건드리지 않는다. git 커밋·푸시 하지 않는다.
완료 조건: `python -m unittest discover -s tests` 통과.
