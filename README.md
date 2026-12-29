# 전학나침반 개발 환경

## 브라우저에서 실행하기

개발 환경을 설치한 뒤 전학나침반 폴더에서 `poetry run streamlit run app.py`를 실행하세요. 처음에는 서울 예시를 조회합니다. 왼쪽에서 학교와 전학 조건을 선택하고 **비교하기**를 누르세요. 새 반이 미정이면 0을 입력하세요.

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
