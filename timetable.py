"""전학 첫 주 시간표와 과목별 수업 횟수 비교."""

from datetime import date, timedelta
import unicodedata

GRADES = ("ONE_GRADE_EVENT_YN", "TW_GRADE_EVENT_YN", "THREE_GRADE_EVENT_YN",
          "FR_GRADE_EVENT_YN", "FIV_GRADE_EVENT_YN", "SIX_GRADE_EVENT_YN")


def is_exam(title):
    for name in ["정기고사", "중간고사", "기말고사", "지필평가"]:
        if name in title:
            return True
    for prefix in ["1차", "2차", "1회", "2회"]:
        if prefix + "고사" in title or prefix + "지필고사" in title:
            return True
    return False


def first_week(transfer):
    # 월요일은 0, 금요일은 4이다.
    days = []
    for offset in range(7):
        day = transfer + timedelta(days=offset)
        if day.weekday() < 5:
            days.append(day)
    return days


def normalized(name):
    # 전각 문자와 공백을 정리한 뒤 이름을 비교한다.
    name = unicodedata.normalize("NFKC", name)
    return "".join(name.split())


def vacation_days(schedule, grade):
    days = {}
    grade_field = GRADES[grade - 1]
    for row in schedule.rows:
        if row.get("SBTR_DD_SC_NM") != "휴업일":
            continue
        if row.get(grade_field) != "Y":
            continue
        title = row["EVENT_NM"].strip()
        if normalized(title).endswith("방학"):
            day = date.fromisoformat(row["AA_YMD"])
            days[day] = title
    return days


def read_periods(rows, days):
    # 날짜별로 교시 번호와 과목명을 저장한다.
    periods = {}
    for row in rows:
        day = date.fromisoformat(row["ALL_TI_YMD"])
        if day in days and row.get("ITRT_CNTNT"):
            if day not in periods:
                periods[day] = {}
            number = int(row["PERIO"])
            periods[day][number] = row["ITRT_CNTNT"].strip()
    return periods


def is_vacation(lessons, title):
    if not lessons:
        return False
    for subject in lessons.values():
        if normalized(subject) != normalized(title):
            return False
    return True


def count_subjects(periods):
    counts = {}
    for day in periods:
        for subject in periods[day].values():
            # 시험은 시간표에 표시하고 과목 횟수에서만 뺀다.
            if is_exam(normalized(subject)):
                continue
            if subject not in counts:
                counts[subject] = 0
            counts[subject] += 1
    return counts


def school_timetable(school, days, grade):
    periods = read_periods(school["timetable"].rows, days)
    vacations = vacation_days(school["schedule"], grade)
    closures = {}
    for day in vacations:
        title = vacations[day]
        if day in periods and is_vacation(periods[day], title):
            closures[day] = title
            del periods[day]

    counts = count_subjects(periods)
    return {"periods": periods, "counts": counts, "closures": closures}


def match_subjects(counts, other_counts):
    other_names = []
    for subject in other_counts:
        other_names.append(normalized(subject))

    matches = {}
    for subject in counts:
        if normalized(subject) in other_names:
            matches[subject] = "명칭 일치"
        else:
            matches[subject] = "판단 보류"
    return matches


def compare_timetables(context):
    """두 학교의 첫 주 시간표를 만들고 과목명을 양쪽에서 비교한다."""
    days = context["days"]
    grade = context["grade"]
    old = school_timetable(context["schools"][0], days, grade)
    new = school_timetable(context["schools"][1], days, grade)
    old["matches"] = match_subjects(old["counts"], new["counts"])
    new["matches"] = match_subjects(new["counts"], old["counts"])
    return [old, new]
