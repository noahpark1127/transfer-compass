# 전학나침반 개발 환경

## 브라우저에서 실행하기

개발 환경을 설치한 뒤 전학나침반 폴더에서 `poetry run streamlit run app.py`를 실행하세요. 첫 화면 중앙에서 학교와 전학 조건을 선택하고 **비교하기**를 누르면 결과 화면으로 이동합니다. **조건 수정**을 누르면 선택한 조건이 입력된 화면으로 돌아갑니다. 전학 예정일과 학년을 선택하면 두 학교의 나이스 학급정보에 등록된 숫자 반이 각각 표시됩니다. 1~2월은 전년도 학급을 조회합니다. 새 반이 미정이면 0을 선택하세요. 인증키가 없으면 학교별 최대 5개 반만 표시됩니다.

## 기능별 사용법

[전학나침반 사용 설명서](docs/MANUAL.md)에서 학교 선택부터 결과 해석까지 확인할 수 있습니다. 아래 명령은 개발 환경 설치 후 전학나침반 폴더에서 실행하세요.

```powershell
poetry run python test_daemyeong_transfer.py --manual
poetry run python test_daemyeong_transfer.py --manual 시간표
```

## 개발 환경 설치

`langchain-dlab-main/langchain-dlab-main`의 `pyproject.toml`과 `poetry.lock`을 사용합니다. Python 3.11이 필요합니다.

```powershell
cd 전학나침반
poetry install --no-root --sync
poetry run jupyter notebook 환경_테스트.ipynb
```

노트북 첫 번째 코드 셀은 LangChain과 `.env` 로딩을 로컬에서 확인합니다. 마지막 셀의 `RUN_OPENAI_TEST`를 `True`로 바꾸면 실제 OpenAI API 요청을 보냅니다. 이 요청은 API 사용량이 발생합니다. `.env`는 로컬 비밀 설정이므로 Git에 추가하지 마세요.

첫 화면에서 **초등학교·중학교·고등학교** 중 하나를 선택하세요. 초등학교는 1~6학년, 중·고등학교는 1~3학년을 지원합니다. 기존 학교와 새 학교 칸에 학교 이름의 첫 글자부터 입력하세요. 대를 입력하면 대청중학교와 대명중학교 등이 나오고, 대명까지 입력하면 대명으로 시작하는 학교만 남습니다. 도로명 주소로 두 학교를 고른 뒤 **비교하기**를 누르세요. 학교 검색에는 전국 학교 기본정보가 담긴 schools.csv를 사용합니다. 목록에 없으면 **학교가 목록에 없나요?**를 열어 정식 학교명을 입력하고 Enter를 누르세요. 검색 결과가 두 선택 목록에 추가됩니다. 인증키가 없는 나이스 직접 검색은 최대 5건입니다.

## 전국 학교 목록 관리

나이스 schoolInfo에서 학교명, 교육청 코드, 학교 코드, 도로명 주소, 학교급만 schools.csv에 저장합니다. 인증키가 설정된 경우 파일 수정일이 지난달 이전이면 해당 월 첫 접속 시 갱신을 시도합니다. 세 학교급을 모두 조회한 후 파일을 교체합니다. 실패하면 기존 목록을 유지하고 새 세션에서 재시도합니다. 배포본에 최신 목록을 넣으려면 배포 전에 아래 명령으로 갱신하세요.

```powershell
poetry run python -c "from school_directory import refresh; from dotenv import dotenv_values; from test_daemyeong_transfer import read_neis_key; print(refresh(read_neis_key(dotenv_values('.env', interpolate=False))))"
```
## 선택 실행하는 AI 기능

비교 결과에서 **AI 행사 분류와 종합 피드백**을 여세요. 두 버튼은 독립적으로 동작하며 실행할 때마다 OpenAI 사용료가 발생할 수 있습니다.

- **AI 행사 분류 실행**은 규칙으로 판단하기 어려운 공개 행사명과 설명만 분류합니다. 대상이 없으면 요청을 생략합니다.
- **종합 피드백 생성**은 전학일, 학년, 반 배정 여부, 공개 일정과 첫 주 과목별 횟수로 준비할 일과 학교에 물어볼 질문을 정리합니다. 행사 분류를 먼저 실행할 필요가 없습니다.

비교하기, 주·월 변경, 탭 이동으로는 AI를 호출하지 않습니다. 결과는 현재 비교 세션에서 유지하고 조건 수정 시 지웁니다. .env 또는 환경변수에 OPENAI_API_KEY를 설정하세요. 모델은 OPENAI_MODEL로 지정하며 기본값은 gpt-4o-mini입니다.
