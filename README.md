# 전학나침반 개발 환경

`langchain-dlab-main/langchain-dlab-main`의 `pyproject.toml`과 `poetry.lock`을 사용합니다. Python 3.11이 필요합니다.

```powershell
cd 전학나침반
poetry install --no-root --sync
poetry run jupyter notebook 환경_테스트.ipynb
```

노트북 첫 번째 코드 셀은 LangChain과 `.env` 로딩을 로컬에서 확인합니다. 마지막 셀의 `RUN_OPENAI_TEST`를 `True`로 바꾸면 실제 OpenAI API 요청을 보냅니다. 이 요청은 API 사용량이 발생합니다. `.env`는 로컬 비밀 설정이므로 Git에 추가하지 마세요.
