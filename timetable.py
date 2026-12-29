"""전학 첫 주 시간표와 과목별 수업 횟수 비교."""

from collections import Counter, defaultdict
from datetime import date, timedelta
import re
import unicodedata

GRADES = ("ONE_GRADE_EVENT_YN", "TW_GRADE_EVENT_YN", "THREE_GRADE_EVENT_YN")
EXAM_TITLE = re.compile(r"정기고사|중간고사|기말고사|[12](?:차|회)(?:지필)?고사|지필평가")


def first_week(transfer):
    dates = [transfer + timedelta(days=offset) for offset in range(7)]
    return [day for day in dates if day.weekday() < 5]


def normalized(name):
    return "".join(unicodedata.normalize("NFKC", name).split())


def vacation_days(schedule, grade):
    days = {}
    for row in schedule.rows:
        title = row["EVENT_NM"].strip()
        if (row.get("SBTR_DD_SC_NM") == "휴업일" and row.get(GRADES[grade - 1]) == "Y"
                and normalized(title).endswith("방학")):
            days[date.fromisoformat(row["AA_YMD"])] = title
    return days


def compare_timetables(context):
    results = []
    for side in context["schools"]:
        periods = defaultdict(dict)
        for row in side["timetable"].rows:
            day = date.fromisoformat(row["ALL_TI_YMD"])
            if day in context["days"] and row.get("ITRT_CNTNT"):
                periods[day][int(row["PERIO"])] = row["ITRT_CNTNT"].strip()
        closures = {}
        for day, title in vacation_days(side["schedule"], context["grade"]).items():
            lessons = periods.get(day)
            if lessons and all(normalized(name) == normalized(title) for name in lessons.values()):
                closures[day] = title
                del periods[day]
        counts = Counter(
            subject for lessons in periods.values() for subject in lessons.values()
            if not EXAM_TITLE.search(normalized(subject))
        )
        results.append({"periods": periods, "counts": counts, "closures": closures})
    left, right = results
    for school, other in ((left, right), (right, left)):
        names = {normalized(subject) for subject in other["counts"]}
        school["matches"] = {name: "명칭 일치" if normalized(name) in names else "판단 보류"
                             for name in school["counts"]}
    return results
