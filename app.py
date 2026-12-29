"""전학나침반 Streamlit 실행 화면."""

from pathlib import Path
from types import SimpleNamespace

import streamlit as st
from dotenv import dotenv_values

from neis import DEFAULT_DATE, SCHOOLS
from schedule import analyze_schedule
from test_daemyeong_transfer import can_compare, event_order, load_schools, read_neis_key
from timetable import compare_timetables, first_week


def show_school(side, table, days, events):
    st.subheader(side["school"].name)
    st.caption(side["address"])
    st.write("학사일정 · " + side["schedule"].status)
    for event in events:
        if event["school"] == side["school"].code:
            st.write(event["day"].isoformat(), event["title"], event["audience"], event["priority"])

    st.write("시간표 · " + side["timetable"].status)
    if not side["classroom"]:
        return
    rows = []
    for day in days:
        lessons = []
        periods = table["periods"].get(day, {})
        for number in sorted(periods):
            lessons.append(f"{number}교시 {periods[number]}")
        text = " · ".join(lessons)
        if day in table["closures"]:
            text = table["closures"][day]
        elif not text:
            text = "시간표 미확인"
        rows.append({"날짜": day.isoformat(), "수업": text})
    st.table(rows)
    subjects = []
    for name in table["counts"]:
        subjects.append({"과목": name, "횟수": table["counts"][name], "비교": table["matches"][name]})
    if subjects:
        st.table(subjects)


def main():
    st.set_page_config(page_title="전학나침반", layout="wide")
    st.title("전학나침반")
    with st.sidebar:
        with st.form("transfer"):
            region = st.selectbox("학교 선택", list(SCHOOLS), format_func=school_pair)
            transfer = st.date_input("전학 예정일", DEFAULT_DATE)
            grade = st.selectbox("학년", [1, 2, 3], index=1)
            old_class = st.number_input("기존 반", min_value=1)
            new_class = st.number_input("새 반", min_value=0, value=1, help="배정 전에는 0을 입력하세요.")
            st.form_submit_button("비교하기", type="primary")
        with st.expander("사용 설명서"):
            st.markdown(Path(__file__).with_name("docs").joinpath("MANUAL.md").read_text(encoding="utf-8"))

    args = SimpleNamespace(region=region, grade=grade, old_class=old_class,
                           new_class=new_class, transfer_date=transfer)
    key = read_neis_key(dotenv_values(Path(__file__).with_name(".env"), interpolate=False))
    days = first_week(transfer)
    with st.spinner("두 학교의 시간표와 학사일정을 조회하고 있습니다."):
        try:
            schools = load_schools(args, key, days)
        except ValueError as error:
            st.error(str(error))
            return
    context = {"schools": schools, "days": days, "transfer": transfer,
               "grade": grade, "keyed": bool(key)}
    tables = compare_timetables(context)
    schedule = analyze_schedule(context)
    events = sorted(schedule["events"], key=event_order)
    st.caption(f"전학 예정일 {transfer} · {grade}학년 · 나이스 공개 자료")
    if not key:
        st.warning("공개 샘플로 요청당 최대 5건을 조회했습니다.")
    for event in events:
        if event["priority"] == "우선 확인":
            st.info(f"전학 첫 주 시험 · {event['day']} {event['title']} · 응시 여부와 범위를 확인하세요.")
    columns = st.columns(2)
    for index in range(2):
        with columns[index]:
            st.caption(["기존 학교", "새 학교"][index])
            show_school(schools[index], tables[index], days, events)
    if not can_compare(context, tables):
        st.write("주간 수업 횟수 비교 보류 · 학교별 공개 범위를 확인하세요.")
    st.subheader("시험 시작일 비교")
    if not schedule["differences"]:
        st.write("두 학교에서 서로 대응하는 시험을 확인하기 어렵습니다.")
    for exam, before, after, difference in schedule["differences"]:
        st.write(f"{exam[0]} {exam[1]}학기 {exam[2]} · {before} → {after} ({difference:+d}일)")


def school_pair(region):
    old, new = SCHOOLS[region]
    return f"{old.name} → {new.name}"


if __name__ == "__main__":
    main()
