# 전학나침반 프로젝트 구조

[서비스 요구사항](PROJECT.md)을 구현할 때 기존 코드를 찾고 변경 범위를 정하는 기준이다. 경로는 `전학나침반/`을 기준으로 한다.

## 1. 파일 구조

`[예정]`은 구현 단계에서 추가할 파일과 폴더를 뜻한다.

```text
전학나침반/
├── .streamlit/config.toml          # 화면 기본 테마
├── docs/
│   ├── MANUAL.md                   # 명령행에서 읽는 기능별 사용 설명서
│   ├── PROJECT.md                  # 서비스 요구사항
│   ├── PROJECT_STRUCTURE.md        # 파일 구조와 모듈 역할
│   ├── streamlit.css               # 화면 배너, 입력 폼, 표 스타일
│   └── DESIGN.md                   # 화면 디자인 기준
├── tests/                          # 모듈별 테스트
│   ├── __init__.py                 # 테스트 패키지
│   ├── test_search.py              # 중학교 검색, 동명 학교와 선택 순서 검증
│   ├── test_classes.py             # 학급 조회와 번호 검증
│   ├── test_app.py                 # 탭, 미정 반, 일부 공개 화면 검증
│   ├── test_manual.py              # 설명서 전체·항목별 출력 검증
│   ├── test_transfer.py            # 나이스 조회와 학사일정 검증
│   └── test_timetable.py           # 방학 집계와 보고서 검증
├── app.py                          # Streamlit 학교 선택과 비교 보고서
├── workflow.py                     # [예정] 분석 흐름과 보고서 구성
├── schools.csv                     # 전국 학교 기본정보
├── school_directory.py             # 내장 목록 읽기와 월별 갱신
├── neis.py                         # 나이스 API 조회
├── timetable.py                    # 과목·시간표 비교
├── schedule.py                     # 학사일정·시험 비교
├── event_classifier.py             # LangChain 행사 분류
├── test_daemyeong_transfer.py      # 명령행 시연과 보고서 출력
├── 환경_테스트.ipynb               # 개발 환경 확인
├── AGENTS.md                       # 개발 및 기록 규칙
├── README.md                       # 개발 환경 설정 안내
├── pyproject.toml                  # Python 버전과 의존성
├── poetry.lock                     # 의존성 버전 고정
├── poetry.toml                     # Poetry 설정
├── .env                            # 로컬 API 키 설정
└── .gitignore                      # Git 추적 제외 규칙
```

### 현재 파일과 역할

| 경로 | 용도 |
| --- | --- |
| [AGENTS.md](../AGENTS.md) | 기술 범위, 모듈화, 테스트 주도 개발과 기록 규칙 |
| [README.md](../README.md) | Python 3.11 개발 환경과 노트북 실행 안내 |
| `pyproject.toml`, `poetry.lock`, `poetry.toml` | 학습 환경에서 가져온 의존성 선언, 잠금 파일과 로컬 환경 설정 |
| [환경_테스트.ipynb](../환경_테스트.ipynb) | LangChain 로딩과 모델 연결을 확인하는 개발용 노트북 |
| [test_daemyeong_transfer.py](../test_daemyeong_transfer.py) | 지역별 예시 학교를 사용하는 명령행 실행과 보고서 출력 |
| [docs/PROJECT.md](PROJECT.md) | 사용자 흐름, 기능별 판단 기준과 시나리오별 완료 조건 |
| [docs/PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md) | 현재 파일, 구현할 모듈의 역할과 데이터 흐름 |
| [docs/DESIGN.md](DESIGN.md) | 화면 구성과 시각 디자인 참고 기준 |

| `timetable.py` | 첫 주 평일 선정, 과목명 비교, 학사일정과 방학 표기 대조, 교시별 수업 집계 |
| `tests/test_timetable.py` | 대구 방학 사례, 학년별 휴업 대상, 수업이 섞인 날과 명령행 출력 검증 |
| `neis.py` | 학교 코드 확인, 나이스 자료 조회, 페이지 처리 |
| `schedule.py` | 행사 선별, 분류 근거 확인, 시험 시작일 비교 |
| `event_classifier.py` | LangChain 프롬프트, 응답 형식과 모델 호출 |
| `tests/test_transfer.py` | 학년별 일정, 시험 비교, AI 응답과 나이스 페이지 조회 테스트 |

### 처음 코드를 읽는 순서

사용법을 찾을 때는 [사용 설명서](MANUAL.md)를 연다. `show_manual()`은 문서의 2단계 제목을 기준으로 요청한 부분을 출력한다. 주제명을 바꾸면 `read_options()`의 선택 목록과 `tests/test_manual.py`를 함께 확인한다.

1. `test_daemyeong_transfer.py`의 `main()`에서 입력, 두 학교 조회, 비교, 출력 순서를 읽는다.
2. `timetable.py`의 `compare_timetables()`에서 기존 학교와 새 학교의 시간표를 만든다. `count_subjects()`에서 같은 과목을 만날 때마다 횟수를 1씩 더한다.
3. `schedule.py`의 `analyze_schedule()`에서 학년별 일정을 고르고 행사 유형을 정한다. `exam_start()`는 전날에도 같은 시험이 있었는지 확인해 첫날을 찾는다.
4. `print_report()`에서 두 학교 결과가 어떻게 출력되는지 확인한다. 나이스 요청 형식은 `neis.py`, AI 응답 형식은 `event_classifier.py`에 있다.

## 2. 구현할 파일과 책임

기능별로 필요한 시점에 파일을 만든다. 화면과 명령행에서 같은 분석 함수를 사용하며, 모델 호출 없이도 비교 규칙을 테스트할 수 있게 구성한다.

| 예정 경로 | 담당할 일 | 기존 코드에서 재사용할 부분 |
| --- | --- | --- |
| `app.py` 확장 | 전국 초·중·고등학교를 학교급별로 검색한다. 학사일정, 주간 시간표, 과목별 횟수, 급식표 탭을 표시한다. show_calendar와 show_meals는 draw_month를 공유한다. neis.py의 month_schedule과 month_meals로 각 달의 자료를 조회한다. 초등학교는 elsTimetable, 중학교는 misTimetable, 고등학교는 hisTimetable을 사용한다. | `main`, `show_results` |
| `neis.py` 확장 | 학교 검색과 코드 검증, 페이지별 조회, 응답 상태 처리, 학교별 원본과 조회 범위 정리 | `School`, `Feed`, `neis`, `school_data` |
| `timetable.py` 확장 | 최근 4주 경향과 과목 대응 기준 확장 | `first_week`, `normalized`, `compare_timetables` |
| `workflow.py` | 두 학교의 조회 결과를 공통 입력으로 만들고 두 분석 결과를 합쳐 준비 요약과 학교 확인 질문 구성 | `main`의 분석 함수 호출, `print_report`의 결과 정리 부분 |
| `tests/test_*.py` | 나이스 응답 예시, 시간표·일정 경계 조건, 모델 응답 검증과 전체 결과 테스트 | `TransferTests`의 사례와 모의 응답 |

화면 표시는 `app.py`에서 처리한다. 비교 모듈에는 학교별 데이터와 날짜를 인자로 전달하고 결과를 반환한다. 공통 표기 정리나 시험명 판별 규칙은 한 곳에서 관리해 시간표와 학사일정의 판정이 일치하도록 한다.

## 3. 조회부터 보고서까지

1. **학교 선택** — app.py가 school_directory.py의 read_schools로 schools.csv를 읽는다. 검색 목록에 없는 학교는 schoolInfo로 검색한다. 사용자가 주소로 학교를 선택하면 교육청 코드와 학교 코드를 짝으로 보관한다. 기존 학교와 새 학교의 순서를 유지한다. app.py의 class_options가 neis.py의 school_classes로 학교별 classInfo를 조회한다. 학교, 학년도, 학년이 바뀌면 목록을 갱신한다.
2. **자료 조회** — `workflow.py`가 두 학교의 `SchoolSchedule`과 반이 확인된 학교의 `misTimetable`을 요청한다. 첫 주와 과거 4주의 조회 범위를 구분한다. 새 반 미정은 정상적인 입력 상태로 처리한다.
3. **공통 입력 구성** — 나이스 날짜를 Python 날짜로 통일하고 화면에는 `YYYY-MM-DD`로 표시한다. 학교별 자료에 조회 범위와 상태를 남긴다. 일정에는 원문을 다시 찾을 수 있는 ID를 부여한다.
4. **두 분석 실행** — 같은 입력을 `compare_timetables()`와 `analyze_schedule()`에 순서대로 전달한다. 시간표 분석은 학사일정의 휴업 정보도 읽는다.
5. **결과 통합** — `workflow.py`가 두 결과를 합치고 Python으로 날짜, 우선순위와 확인 질문을 정리한다. `app.py`는 계산된 값과 근거를 표시한다.

### 모듈 사이에 전달할 정보

| 데이터 | 필요한 항목 |
| --- | --- |
| 공통 분석 입력 | 전학일, 학년, 첫 주 날짜, 기존 학교와 새 학교의 식별 정보·반·조회 자료 |
| 학교별 조회 자료 | 출처 API, 요청 기간, 조회 상태, 원본 행. 조회 완료·결과 없음·조회 실패·공개 샘플·배정 반 미정을 구별한다. |
| 시간표 결과 | 날짜별 교시와 원문, 과목 대응 상태, 수업 횟수, 마지막 교시, 실제 관측일, 비교 보류 사유 |
| 학사일정 결과 | 전체 일정과 개인 일정, 원본 ID, 학교, 날짜, 대상 학년, 행사명·설명, 유형과 근거, 전학일 기준 일수, 시험일 비교 결과 |
| 보고서 | 우선 확인할 일, 과목표, 날짜별 시간표, 달력, 학교에 문의할 질문, 출처와 자료별 조회 상태 |

### 행사 분류 경계

`schedule.py`는 학년별 대상 여부를 먼저 확인하고 원본 전체 일정은 보존한다. 규칙으로 분류되지 않은 행사 중 공개 문구에 판단할 단서가 있는 건만 `event_classifier.py`로 전달한다.

- 모델 입력은 `event_id`, `title`, `description`으로 제한한다. `ChatPromptTemplate`과 `FewShotChatMessagePromptTemplate`에 명확한 사례, 설명으로 판단하는 사례, 판단 보류 사례를 넣는다.
- `Judgments.events`의 각 응답은 `event_id`, `category`, `status`, `evidence_text`, `priority_hint`를 갖는다. 분류값은 `exam`, `field_trip`, `school_closure`, `other`, `unknown` 중 하나다.
- 요청한 ID에 정확히 한 건의 `classified` 응답이 있고, 유형이 확정되며 근거가 같은 ID의 원문에 포함될 때만 채택한다. `needs_review`, 누락·중복 ID, 근거 불일치, 호출·파싱 실패는 해당 항목의 판단을 보류한다.
- 최종 날짜와 대상은 나이스 자료에서 가져온다. 중요도 제안은 `prepare`, `reference`, `null` 범위에서 참고하고 우선순위는 Python이 정한다.

## 4. 기존 시연 코드와 구현 시 주의점

| 항목 | 현재 동작과 필요한 작업 |
| --- | --- |
| 학교 선택 | Streamlit의 read_conditions에서 전학 조건을 입력하고 main에서 비교 결과를 세션에 저장한다. edit_conditions로 선택값을 복원한다. search_pair에서 학교급별 내장 목록을 세션에 저장하고 choose_school에서 학교명 앞부분과 주소로 선택한다. neis.py의 search_schools가 교육청 코드와 학교 코드를 보관한다. SCHOOLS는 명령행 시연에 사용한다. 보령 예시는 현재 보령중 → 대명중 순서다. 기록의 시나리오를 검증할 때는 대명중 → 보령중으로 설정한다. |
| 조회 기간 | 시험 분석은 전학 7일 전부터 11일 후까지, 시간표는 전학일부터 7일 중 평일을 조회한다. 학사일정과 급식표는 각각 선택한 달의 첫날부터 말일까지 조회한다. 최근 4주 경향과 서울 월말 행사는 별도 기간 조회가 필요하다. |
| 수업 집계 | 시험 표기는 시간표에 보존한다. 해당 학년의 휴업일에 모든 교시가 같은 방학명과 일치하면 `closures`에 날짜별로 저장하고 수업 집계와 마지막 교시에서 제외한다. 보고서는 학사일정에서 방학을 표시하고 주간 횟수 비교를 보류한다. |
| 일정 보존 | 현재 `gather_events`는 해당 학년이 제외된 행을 건너뛴다. 학교 전체 보기에는 필터 적용 전 원본을 사용한다. |

## 5. 검증과 기록

프로젝트 루트에서 현재 오프라인 테스트를 실행한다.

```powershell
poetry run python -m unittest discover -v
```

기능을 추가하거나 오류를 고칠 때 먼저 실패하는 테스트를 작성하고, 최소 구현과 리팩터링 후 전체 테스트를 실행한다. 모듈 분리 시 다음 기준을 적용한다.

| 검증 대상 | 주요 사례 |
| --- | --- |
| 나이스 조회 | 동명 학교, 인증 응답의 여러 페이지, 결과 없음과 요청 실패, 공개 샘플의 비교 제한 |
| 시간표 | 반 미정, 일부 날짜만 공개, 시험 교시 보존, 반복된 방학 행 제외, 관측일이 다른 두 학교 |
| 일정과 분류 | 같은 날 다른 학년 행사, 시험 차수 누락, 모델 호출 생략, 중복 ID·잘못된 근거·시간 초과 때 원본 유지 |
| 보고서 | [서울·대구·보령 시나리오](PROJECT.md#6-시나리오별-완료-기준)의 입력과 기대 결과 대조 |

실데이터 시연은 `test_daemyeong_transfer.py`를 직접 실행한다. 현재 스크립트는 `NEIS_API_KEY`가 없으면 요청당 최대 5건의 공개 샘플을 사용한다. `--openai`는 모델 분류 후보가 있을 때 실제 모델을 호출하는 옵션이다. 키는 로컬 환경변수 또는 `.env`에서 읽고 코드·로그·기록에 값을 남기지 않는다.

작업 전 [프로젝트 기록 색인](../../프로젝트%20기록/README.md)을 검색한다. 기능 변경과 오류 발견 시 [AGENTS.md](../AGENTS.md)의 9절에 따라 해당 기록과 색인을 갱신한다. 기능 기준이 바뀌면 [PROJECT.md](PROJECT.md)를, 파일이나 책임이 바뀌면 이 문서를 함께 수정한다.

주간 시간표는 app.py의 selected_week에서 기간을 정하고 neis.py의 week_data로 두 학교의 해당 주 시간표와 휴업일을 조회한다. 조건 수정 시 주별 저장 자료를 비운다.

app.py의 show_ai에서 명시적 버튼 입력을 확인한 후에만 event_classifier.py의 make_classifier 또는 generate_feedback을 호출한다. feedback_data는 학교명, 주소, 반 번호와 인증키를 제외하고 규칙 분석 결과를 전달한다. 분류와 종합 안내는 서로 독립적이다.

AI 실행 시 LangChain이 응답에서 확인한 입력·출력·합계 토큰을 기능별 최근 요청과 현재 비교 누적으로 표시한다. 사용량이 없는 응답은 미확인으로 표시하고 누적에서 제외한다. 조건 수정 시 기록을 지운다.
