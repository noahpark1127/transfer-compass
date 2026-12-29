"""대명중학교 전학 시나리오 통합 테스트.

설계: https://app.notion.com/p/41d8f45194c68025a048d0ddcb9be56e
실데이터: python test_daemyeong_transfer.py
AI 분류: python test_daemyeong_transfer.py --transfer-date 2026-09-07 --openai
오프라인: python -m unittest discover -v

.env 또는 환경변수에서 NEIS_API_KEY와 OPENAI_API_KEY를 읽는다.
나이스 키가 없으면 요청당 최대 5건의 공개 샘플을 사용한다.
"""

import argparse
import os
from datetime import date
from pathlib import Path
import sys

import httpx
from dotenv import dotenv_values

from neis import DEFAULT_DATE, SCHOOLS, school_data
from schedule import analyze_schedule
from timetable import compare_timetables, first_week


LABELS = {"exam": "시험", "field_trip": "체험", "school_closure": "휴업·방학",
          "other": "기타", "unknown": "분류 보류"}


def print_timetable(days, table, keyed):
    for day in days:
        if day in table["closures"]:
            continue
        periods = table["periods"].get(day, {})
        lessons = []
        for number in sorted(periods):
            lessons.append(f"{number}교시 {periods[number]}")
        text = ", ".join(lessons)
        if not periods:
            text = "해당 날짜 시간표 미확인"
        elif keyed:
            text += f" (공개된 마지막 교시 {max(periods)}교시)"
        print(f"  {day} {text}")

    subjects = []
    for name in sorted(table["counts"]):
        count = table["counts"][name]
        match = table["matches"][name]
        subjects.append(f"{name} {count}회 [{match}]")
    if subjects:
        print("  확인분:", ", ".join(subjects))


def event_order(event):
    return event["day"], event["title"]


def print_event(event):
    days = event["d_day"]
    if days == 0:
        d_day = "전학 당일"
    elif days > 0:
        d_day = f"전학 {days}일 후"
    else:
        d_day = f"전학 {abs(days)}일 전"

    evidence = ""
    if "evidence" in event:
        evidence = f' / 근거 "{event["evidence"]}"'
    labels = []
    for label in [LABELS[event["category"]], event["source"], event["priority"]]:
        if label not in labels:
            labels.append(label)
    text = " · ".join(labels)
    print(f"  {event['day']} {event['title']} ({d_day}, {event['audience']}) [{text}]{evidence}")


def can_compare(context, tables):
    if not context["keyed"]:
        return False
    for table in tables:
        if table["closures"]:
            return False
        for day in context["days"]:
            if day not in table["periods"]:
                return False
    return True


def print_report(context, result):
    coverage = "공개 샘플(요청당 최대 5건)"
    if context["keyed"]:
        coverage = "인증키 조회"
    print(f"\n가상 전학일 {context['transfer']} · {context['grade']}학년 · 나이스 {coverage}")
    schedule = result["schedule"]
    events = sorted(schedule["events"], key=event_order)
    for index in range(2):
        side = context["schools"][index]
        school = side["school"]
        label = ["기존", "새"][index]
        print(f"\n{label} 학교 | {school.name} ({side['address']})")
        print(f"  시간표 {side['timetable'].status} / 학사일정 {side['schedule'].status}")
        if side["classroom"]:
            print_timetable(context["days"], result["timetable"][index], context["keyed"])
        for event in events:
            if event["school"] == school.code:
                print_event(event)

    comparison = "보류"
    if can_compare(context, result["timetable"]):
        comparison = "가능"
    print(f"\n주간 수업 횟수 비교 {comparison}")
    print(f"시험 시작일 비교 {len(schedule['differences'])}건")
    for (audience, semester, round_number), before, after, difference in schedule["differences"]:
        print(f"  {audience} {semester}학기 {round_number} | {before} → {after} ({difference:+d}일)")
    print(schedule["ai_state"])


def show_manual(topic):
    """사용자가 선택한 제목부터 다음 제목 직전까지 출력한다."""
    path = Path(__file__).with_name("docs") / "MANUAL.md"
    manual = path.read_text(encoding="utf-8")
    if topic == "전체":
        print(manual.rstrip())
        return

    printing = False
    for line in manual.splitlines():
        if line.startswith("## "):
            if printing:
                break
            if line == "## " + topic:
                printing = True
        if printing:
            print(line)


def read_options():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    topics = ["전체", "시작", "학교", "시간표", "일정", "시험", "AI", "설정", "오류"]
    parser.add_argument("--manual", nargs="?", const="전체", choices=topics,
                        help="사용 설명서 전체 또는 한 항목 보기 (예: --manual 시간표)")
    parser.add_argument("--region", choices=SCHOOLS, default="seoul", help="학교 쌍 선택 (기본 서울)")
    parser.add_argument("--transfer-date", type=date.fromisoformat, default=DEFAULT_DATE,
                        help="전학 예정일 (YYYY-MM-DD)")
    parser.add_argument("--grade", type=int, choices=(1, 2, 3), default=2, help="학년 (기본 2)")
    parser.add_argument("--old-class", type=int, default=1, help="기존 학교 반 번호 (기본 1)")
    parser.add_argument("--new-class", type=int, default=1, help="배정 반 미정은 0")
    parser.add_argument("--openai", action="store_true", help="분류가 필요한 실제 공개 행사로 API를 호출")
    parser.add_argument("--model", help="기본값은 OPENAI_MODEL 또는 gpt-4o-mini")
    parser.add_argument("--env-file", type=Path, default=Path(__file__).with_name(".env"),
                        help="API 키가 있는 설정 파일. 기본값은 전학나침반 폴더의 .env")
    args = parser.parse_args()
    if args.manual:
        return args, {}
    if args.old_class < 1 or args.new_class < 0:
        parser.error("기존 반은 1 이상, 새 반은 0 이상이어야 합니다.")
    config = dotenv_values(args.env_file, interpolate=False)
    if args.openai and not (os.getenv("OPENAI_API_KEY") or config.get("OPENAI_API_KEY")):
        parser.error("OpenAI 검증에는 OPENAI_API_KEY가 필요합니다.")
    return args, config


def read_neis_key(config):
    for name in ["NEIS_API_KEY", "NEIS_KEY", "NICE_API_KEY"]:
        value = os.getenv(name) or config.get(name)
        if value and value.strip():
            return value.strip()
    return None


def load_schools(args, key, days):
    schools = []
    selected = getattr(args, "schools", None)
    if selected is None:
        selected = SCHOOLS[args.region]
    classrooms = [args.old_class, args.new_class]
    with httpx.Client(base_url="https://open.neis.go.kr/hub/", timeout=20) as client:
        for index in range(2):
            school = selected[index]
            data = school_data(client, key, school, args.grade, classrooms[index], args.transfer_date, days)
            schools.append(data)
    return schools


def lookup_failed(schools):
    for school in schools:
        if "실패" in school["schedule"].status or "실패" in school["timetable"].status:
            return True
        if school["classroom"] and not school["timetable"].rows:
            return True
    return False


def main():
    # 1. 실행 옵션과 인증키 읽기
    args, config = read_options()
    if args.manual:
        show_manual(args.manual)
        return 0

    key = read_neis_key(config)
    classifier = None
    if args.openai:
        from event_classifier import make_classifier

        openai_key = os.getenv("OPENAI_API_KEY") or config.get("OPENAI_API_KEY")
        model = args.model or os.getenv("OPENAI_MODEL") or config.get("OPENAI_MODEL") or "gpt-4o-mini"
        classifier = make_classifier(openai_key, model)

    # 2. 두 학교 자료 조회
    days = first_week(args.transfer_date)
    try:
        schools = load_schools(args, key, days)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1

    # 3. 같은 자료로 시간표와 학사일정을 차례로 분석
    context = {"schools": schools, "days": days, "transfer": args.transfer_date,
               "grade": args.grade, "keyed": bool(key)}
    tables = compare_timetables(context)
    schedule = analyze_schedule(context, classifier)

    # 4. 결과 출력과 조회 상태 확인
    print_report(context, {"timetable": tables, "schedule": schedule})
    if lookup_failed(schools):
        print("통합 테스트 미통과: 나이스 조회 상태를 확인하세요.", file=sys.stderr)
        return 1
    if args.openai and not schedule["ai_called"]:
        print("OpenAI 실호출을 검증하지 못했습니다. 행사 분류 상태를 확인하세요.", file=sys.stderr)
        return 1
    if key:
        print("통합 테스트 통과")
    else:
        print("공개 샘플로 통합 테스트 통과")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
