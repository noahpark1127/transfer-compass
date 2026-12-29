"""전학나침반 Streamlit 실행 화면."""

from calendar import monthrange
from datetime import date, timedelta
import os
import re
from html import escape
from pathlib import Path
from types import SimpleNamespace

import streamlit as st
import neis
import school_directory
from dotenv import dotenv_values

from neis import DEFAULT_DATE, search_schools
from schedule import analyze_schedule
from test_daemyeong_transfer import can_compare, event_order, load_schools, read_neis_key
from timetable import compare_timetables, first_week, is_exam, normalized


def load_style():
    style = Path(__file__).with_name("docs").joinpath("streamlit.css")
    st.markdown(f"<style>{style.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def show_header():
    st.markdown("""
        <div class="compass">
            <h1>전학나침반</h1>
            <p>전학 첫 주에 챙길 시험과 수업을 두 학교의 공개 자료로 확인하세요.</p>
        </div>
    """, unsafe_allow_html=True)


def calendar_event(event, label, color):
    title = escape(event["title"])
    audience = escape(event["audience"])
    priority = event["priority"]
    detail = audience
    if priority != "참고":
        detail += " · " + escape(priority)
    return (f'<div class="school-event {color}"><small>{label}</small>'
            f'<strong>{title}</strong><small>{detail}</small></div>')


def change_month(prefix, target):
    st.session_state[prefix + "month"] = target
    if prefix == "meal_":
        st.session_state["report_tab"] = "급식표"
    else:
        st.session_state["report_tab"] = "학사일정"


def select_month(transfer, prefix=""):
    first = transfer.replace(day=1)
    start = st.session_state.get(prefix + "month", first)
    end = start.replace(day=monthrange(start.year, start.month)[1])
    previous = (start - timedelta(days=1)).replace(day=1)
    following = end + timedelta(days=1)
    left, title, reset, right = st.columns([1, 2, 1, 1])
    left.button("‹ 이전 달", key=prefix + "previous_month", on_click=change_month,
                args=(prefix, previous), use_container_width=True)
    title.subheader(f"{start.year}년 {start.month}월")
    reset.button("전학 월", key=prefix + "transfer_month", on_click=change_month,
                 args=(prefix, first), use_container_width=True)
    right.button("다음 달 ›", key=prefix + "next_month", on_click=change_month,
                 args=(prefix, following), use_container_width=True)
    return start, end


def calendar_schools(schools, key, start, end):
    # 달을 이동해도 전학일 기준 시험 비교와 시간표 자료는 보존한다.
    saved = st.session_state.setdefault("monthly_schedules", {})
    result = []
    for side in schools:
        school = side["school"]
        cache_key = (school.office, school.code, start)
        if cache_key in saved:
            feed = saved[cache_key]
        else:
            feed = neis.month_schedule(key, school, start, end)
            if "실패" not in feed.status:
                saved[cache_key] = feed
        monthly = side.copy()
        monthly["schedule"] = feed
        result.append(monthly)
    return result


def show_calendar(context, key):
    transfer = context["transfer"]
    start, end = select_month(transfer)
    with st.spinner("두 학교의 월별 일정을 조회하고 있습니다."):
        schools = calendar_schools(context["schools"], key, start, end)
    monthly = context.copy()
    monthly["schools"] = schools
    events = sorted(analyze_schedule(monthly)["events"], key=event_order)
    columns = st.columns(2)
    by_day = {}
    for index, side in enumerate(schools):
        label = ["기존 학교", "새 학교"][index]
        color = ["original", "destination"][index]
        school = side["school"]
        with columns[index]:
            st.markdown(f'<div class="school-key {color}">{label} · {escape(school.name)}</div>',
                        unsafe_allow_html=True)
            st.caption(side["address"] + " · " + side["schedule"].status)
        count = 0
        shown_exams = set()
        for event in events:
            if event["school"] != school.code:
                continue
            day = event["day"]
            if day < start or day > end:
                continue
            # 같은 시험이 여러 학년 조합이나 설명으로 등록돼도 선택 학년에는 한 번만 표시한다.
            title = normalized(event["title"])
            if is_exam(title):
                exam = (day, title, event["audience"])
                if exam in shown_exams:
                    continue
                shown_exams.add(exam)
            if day not in by_day:
                by_day[day] = []
            by_day[day].append(calendar_event(event, label, color))
            count += 1
        if count == 0 and "실패" not in side["schedule"].status:
            columns[index].caption("해당 학년에 표시할 일정이 없습니다.")

    draw_month(start, end, transfer, by_day)


def draw_month(start, end, transfer, by_day):
    html = '<div class="calendar-scroll"><table class="school-calendar"><thead><tr>'
    for weekday in "월화수목금토일":
        html += f'<th scope="col">{weekday}</th>'
    html += "</tr></thead><tbody>"
    day = start - timedelta(days=start.weekday())
    while day <= end:
        html += "<tr>"
        for weekday in range(7):
            if day < start or day > end:
                html += '<td class="outside"></td>'
            else:
                style = ""
                badge = ""
                if day == transfer:
                    style = ' class="transfer-day"'
                    badge = "<span>전학일</span>"
                html += f'<td{style}><time datetime="{day}">{day.day}</time>{badge}'
                for item in by_day.get(day, []):
                    html += item
                html += "</td>"
            day += timedelta(days=1)
        html += "</tr>"
    html += "</tbody></table></div>"
    st.markdown(html, unsafe_allow_html=True)


def show_meals(context, key):
    transfer = context["transfer"]
    start, end = select_month(transfer, "meal_")
    old, new = context["schools"]
    options = ["새 학교 · " + new["school"].name, "기존 학교 · " + old["school"].name]
    choice = st.selectbox("급식표를 볼 학교", options, key="meal_school")
    side = new
    if choice == options[1]:
        side = old
    school = side["school"]
    saved = st.session_state.setdefault("monthly_meals", {})
    cache_key = (school.office, school.code, start)
    if cache_key not in saved:
        with st.spinner("점심 식단을 조회하고 있습니다."):
            result = neis.month_meals(key, school, start, end)
        if "실패" in result.status:
            st.error("급식표 · " + result.status)
            st.button("급식표 다시 조회")
            return
        saved[cache_key] = result
    result = saved[cache_key]
    st.caption(f"{side['address']} · 나이스 중식 · {result.status}")
    by_day = {}
    for row in result.rows:
        raw_day = row.get("MLSV_YMD") or ""
        if not raw_day.isdecimal() or len(raw_day) != 8:
            continue
        try:
            day = date.fromisoformat(raw_day)
        except ValueError:
            continue
        if not start <= day <= end:
            continue
        dishes = []
        for dish in re.split(r"<br\s*/?>|\n", row.get("DDISH_NM") or "", flags=re.I):
            if dish.strip():
                dishes.append(escape(dish.strip()))
        if dishes:
            menu = "<br>".join(dishes)
            by_day.setdefault(day, []).append(f'<div class="meal-menu">{menu}</div>')
    if not by_day:
        st.info("이달에 공개된 점심 식단이 없습니다.")
    draw_month(start, end, transfer, by_day)


def move_week(offset):
    st.session_state["week_offset"] = offset
    st.session_state["report_tab"] = "주간 시간표"


def selected_week(context, tables, key):
    offset = st.session_state.get("week_offset", 0)
    start = context["transfer"] + timedelta(weeks=offset)
    days = first_week(start)
    left, title, reset, right = st.columns([1, 2, 1, 1])
    left.button("‹ 이전 주", key="previous_week", on_click=move_week, args=(offset - 1,))
    title.subheader(f"{days[0]:%Y.%m.%d} – {days[-1]:%Y.%m.%d}")
    reset.button("전학 주", key="transfer_week", on_click=move_week, args=(0,))
    right.button("다음 주 ›", key="next_week", on_click=move_week, args=(offset + 1,))
    if offset == 0:
        return days, tables, context["schools"]

    saved = st.session_state.setdefault("weekly_tables", {})
    if offset in saved:
        return days, saved[offset][0], saved[offset][1]

    schools = []
    complete = True
    with st.spinner("선택한 주의 수업과 휴업일을 확인하고 있습니다."):
        for side in context["schools"]:
            weekly = side.copy()
            if side["classroom"]:
                lessons, events = neis.week_data(key, side["school"], context["grade"], side["classroom"], days)
                weekly["timetable"] = lessons
                weekly["schedule"] = events
                if "실패" in lessons.status or "실패" in events.status:
                    complete = False
                    st.warning(f"{side['school'].name} · 시간표 {lessons.status} · 학사일정 {events.status}")
            schools.append(weekly)
    weekly_tables = compare_timetables(dict(context, schools=schools, days=days))
    if complete:
        saved[offset] = (weekly_tables, schools)
    else:
        st.button("이번 주 다시 조회")
    return days, weekly_tables, schools


def show_timetable(side, table, days):
    if not side["classroom"]:
        st.info("배정 반 미정 · 반이 정해지면 새 반을 입력해 다시 비교하세요.")
        return
    st.caption("시간표 · " + side["timetable"].status)
    html = '<div class="week-scroll"><table class="week-grid"><thead><tr><th>교시</th>'
    last = 1
    for day in days:
        weekday = "월화수목금토일"[day.weekday()]
        html += f'<th scope="col">{weekday}<small>{day.month}/{day.day}</small></th>'
        periods = table["periods"].get(day, {})
        if periods:
            last = max(last, max(periods))
    html += "</tr></thead><tbody>"
    for number in range(1, last + 1):
        html += f'<tr><th scope="row">{number}교시</th>'
        for day in days:
            periods = table["periods"].get(day, {})
            if day in table["closures"] or not periods:
                if number == 1:
                    reason = table["closures"].get(day, "해당 날짜 시간표 미확인")
                    html += f'<td class="no-class" rowspan="{last}">{escape(reason)}</td>'
                continue
            subject = periods.get(number, "")
            if subject:
                html += f'<td>{escape(subject)}</td>'
            else:
                html += '<td class="empty-period">—</td>'
        html += "</tr>"
    html += "</tbody></table></div>"
    st.markdown(html, unsafe_allow_html=True)


def show_subjects(context, tables):
    rows = {}
    for index, table in enumerate(tables):
        label = ["기존 학교", "새 학교"][index]
        side = context["schools"][index]
        st.caption(f"{label} · {side['school'].name} · {side['timetable'].status}")
        for name, count in table["counts"].items():
            subject = normalized(name)
            if subject not in rows:
                rows[subject] = {"과목": name, "기존 학교": None, "새 학교": None,
                                 "비교": table["matches"][name]}
            row = rows[subject]
            if row[label] is None:
                row[label] = 0
            row[label] += count
            if row["과목"] != name and index == 1:
                row["과목"] += " / " + name
    if rows:
        for row in rows.values():
            for label in ["기존 학교", "새 학교"]:
                if row[label] is None:
                    row[label] = "미확인"
                else:
                    row[label] = f"{row[label]}회"
        st.table(list(rows.values()))
        st.caption("미확인은 해당 학교의 공개 시간표에서 과목을 찾지 못한 경우입니다.")
    else:
        st.write("집계할 수업이 없습니다.")


def feedback_data(context, tables, schedule):
    report = {"전학일": context["transfer"].isoformat(), "학년": context["grade"],
              "첫 주 횟수 비교 가능": can_compare(context, tables)}
    for index, side in enumerate(context["schools"]):
        events = []
        for event in schedule["events"]:
            if event["school"] == side["school"].code:
                events.append({"날짜": event["day"].isoformat(), "행사": event["title"],
                               "대상": event["audience"], "중요도": event["priority"]})
        label = ["기존 학교", "새 학교"][index]
        report[label] = {"반 배정": bool(side["classroom"]), "학사일정": side["schedule"].status,
                         "시간표": side["timetable"].status, "행사": events, "수업 횟수": tables[index]["counts"]}
    return report


def record_tokens(label, metadata):
    usage = st.session_state.setdefault("token_usage", {})
    counts = None
    if metadata:
        counts = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        for model_usage in metadata.values():
            for field in counts:
                counts[field] += model_usage[field]
        if "total" not in usage:
            usage["total"] = counts.copy()
        else:
            for field in counts:
                usage["total"][field] += counts[field]
    else:
        usage["incomplete"] = True
    usage[label] = counts


def show_tokens():
    usage = st.session_state.get("token_usage", {})
    for label in ["행사 분류", "종합 피드백", "total"]:
        if label not in usage:
            continue
        counts = usage[label]
        if label == "total":
            label = "현재 비교 누적"
            if usage.get("incomplete"):
                label += " (확인된 사용량만)"
        else:
            label += " 최근 요청"
        if counts is None:
            st.caption(f"{label} · 토큰 사용량 미확인")
        else:
            st.caption(f"{label} · 입력 {counts['input_tokens']:,} · 출력 {counts['output_tokens']:,} · 합계 {counts['total_tokens']:,} 토큰")


def show_ai(context, tables, schedule):
    with st.expander("AI 행사 분류와 종합 피드백"):
        st.caption("버튼을 누를 때만 OpenAI에 자료를 전송하며 비용이 발생할 수 있습니다. "
                   "행사 분류는 모호한 행사명과 설명을, 종합 피드백은 학년·전학일·반 배정 여부와 공개 일정·수업 횟수를 사용합니다.")
        left, right = st.columns(2)
        classify = left.button("AI 행사 분류 실행", key="run_classification")
        feedback = right.button("종합 피드백 생성", key="run_feedback")
        if classify or feedback:
            config = dotenv_values(Path(__file__).with_name(".env"), interpolate=False)
            token = os.getenv("OPENAI_API_KEY") or config.get("OPENAI_API_KEY")
            model = os.getenv("OPENAI_MODEL") or config.get("OPENAI_MODEL") or "gpt-4o-mini"
            if classify and schedule["ai_state"] == "OpenAI 분류 대상 없음":
                st.info("추가 분류가 필요한 행사가 없습니다.")
            elif not token or not token.strip():
                st.warning("AI 실행에는 .env의 OPENAI_API_KEY 설정이 필요합니다.")
            else:
                from langchain_core.callbacks import get_usage_metadata_callback

                label = "행사 분류" if classify else "종합 피드백"
                with get_usage_metadata_callback() as tracker:
                    try:
                        import event_classifier
                        with st.spinner("AI 응답을 기다리고 있습니다."):
                            if classify:
                                classifier = event_classifier.make_classifier(token, model)
                                result = analyze_schedule(context, classifier)
                                st.session_state["classification_result"] = result
                            elif feedback:
                                data = feedback_data(context, tables, schedule)
                                st.session_state["feedback_result"] = event_classifier.generate_feedback(token, model, data)
                    except Exception:
                        # API 예외 원문에는 요청 정보가 포함될 수 있다.
                        st.error("AI 요청에 실패했습니다. 인증키와 모델 설정을 확인한 뒤 다시 실행하세요.")
                record_tokens(label, tracker.usage_metadata)

        show_tokens()
        if "classification_result" in st.session_state:
            result = st.session_state["classification_result"]
            st.caption(result["ai_state"])
            names = {"exam": "시험", "field_trip": "체험학습", "school_closure": "휴업", "other": "기타"}
            for event in result["events"]:
                if event["source"] == "AI 분류":
                    label = "기존 학교"
                    if event["school"] == context["schools"][1]["school"].code:
                        label = "새 학교"
                    st.text(f"{label} · {event['day']} {event['title']} · {names[event['category']]} "
                            f"· 근거: {event['evidence']}")
                elif event["category"] == "unknown":
                    st.text(f"{event['day']} {event['title']} · 학교 확인 필요")
        if "feedback_result" in st.session_state:
            st.subheader("AI 종합 피드백 · 전학 첫 주")
            st.text(st.session_state["feedback_result"])


def show_results(context, tables, schedule, key):
    events = sorted(schedule["events"], key=event_order)
    for event in events:
        if event["priority"] == "우선 확인":
            timing = "전학 당일"
            if event["d_day"] > 0:
                timing = f"전학 {event['d_day']}일 후"
            st.info(f"{timing} · {event['day']} {event['title']} — 새 학교에 응시 여부와 시험 범위를 확인하세요.")

    calendar, week, subjects, meals = st.tabs(
        ["학사일정", "주간 시간표", "과목별 횟수", "급식표"], key="report_tab", on_change="rerun"
    )
    if meals.open:
        with meals:
            show_meals(context, key)
    with calendar:
        show_calendar(context, key)
    with week:
        days, weekly_tables, sides = selected_week(context, tables, key)
        columns = st.columns(2)
        for index, side in enumerate(sides):
            with columns[index]:
                st.caption(["기존 학교", "새 학교"][index])
                st.subheader(side["school"].name)
                st.caption(side["address"])
                show_timetable(side, weekly_tables[index], days)
    with subjects:
        st.caption("전학 첫 주 기준 · 시간표의 주 이동과 관계없이 전학일부터 7일간의 평일을 집계합니다.")
        show_subjects(context, tables)
        if not can_compare(context, tables):
            st.info("주간 수업 횟수 비교 보류 · 학교별 공개 범위를 확인하세요.")
    with calendar:
        st.subheader("시험 시작일 비교")
        if not schedule["differences"]:
            st.write("두 학교에서 서로 대응하는 시험을 확인하기 어렵습니다.")
        for exam, before, after, difference in schedule["differences"]:
            st.write(f"{exam[0]} {exam[1]}학기 {exam[2]} · {before} → {after} ({difference:+d}일)")


def choose_school(label, choices):
    previous = st.session_state.get(label)
    options = list(choices)
    index = None
    if previous in choices:
        index = options.index(previous)
    selected = st.selectbox(label, options, index=index, filter_mode="prefix",
                            placeholder="학교명 입력 · 예: 대명")
    st.session_state[label] = selected
    return choices.get(selected)


def school_choices(schools):
    choices = {}
    for school in schools:
        option = f"{school.name} · {school.address}"
        if option in choices:
            option += f" ({school.office} / {school.code})"
        choices[option] = school
    return choices


def search_pair(key):
    previous = st.session_state.get("school_level", "중학교")
    level = st.segmented_control("학교급", ["초등학교", "중학교", "고등학교"],
                                 default=previous, width="stretch")
    if not level:
        st.caption("학교급을 선택하세요.")
        return None
    if previous != level:
        st.session_state.pop("last_lookup", None)
        st.session_state.pop("previous", None)
    st.session_state["school_level"] = level
    if key and "refresh_checked" not in st.session_state:
        if school_directory.is_due():
            with st.spinner("전국 학교 목록을 갱신하고 있습니다."):
                if not school_directory.refresh(key):
                    st.warning("학교 목록 갱신에 실패했습니다. 기존 목록과 나이스 검색을 이용하세요.")
        st.session_state["refresh_checked"] = True

    directory = "directory_" + level
    if directory not in st.session_state:
        st.session_state[directory] = school_choices(school_directory.read_schools(level))
    choices = st.session_state[directory]
    with st.expander("학교가 목록에 없나요?", expanded=not choices):
        name = st.text_input("나이스에서 검색할 학교명", key="lookup_" + level,
                             placeholder="정식 학교명 입력 후 Enter")
        if name.strip() and st.session_state.get("last_lookup") != (level, name):
            result = search_schools(key, name, level)
            if result.rows:
                choices.update(school_choices(result.rows))
                st.session_state["last_lookup"] = (level, name)
                st.caption("검색 결과를 아래 두 학교 선택 목록에 추가했습니다.")
            else:
                st.warning(result.status)
        if not key:
            st.caption("공개 샘플은 최대 5건입니다.")
    if not choices:
        return None

    before = choose_school(f"기존 {level}", choices)
    after = choose_school(f"새 {level}", choices)
    if before is None or after is None:
        return None
    return before, after


def class_options(key, school, year, grade, side):
    # 반을 고를 때마다 같은 학교의 목록을 다시 요청하지 않는다.
    cache_key = (school.office, school.code, year, grade, bool(key))
    saved = st.session_state.get(side)
    if saved and saved[0] == cache_key:
        return saved[1]

    result = neis.school_classes(key, school, year, grade)
    if result.rows:
        st.session_state[side] = (cache_key, result.rows)
    else:
        st.session_state.pop(side, None)
        st.warning(f"{school.name} {year}학년도 {grade}학년 반 목록을 확인할 수 없습니다. · {result.status}")
    return result.rows


def read_conditions(key):
    pair = search_pair(key)
    if pair is None:
        st.caption("이름이 같은 학교는 도로명 주소로 구분하세요.")
        return

    previous = st.session_state.get("previous")
    transfer_date = DEFAULT_DATE
    grade_index = 1
    if previous:
        transfer_date = previous.transfer_date
        grade_index = previous.grade - 1
    date_column, grade_column = st.columns([2, 1])
    transfer = date_column.date_input("전학 예정일", transfer_date)
    grades = [1, 2, 3]
    if pair[0].level == "초등학교":
        grades = [1, 2, 3, 4, 5, 6]
    grade = grade_column.selectbox("학년", grades, index=grade_index)
    year = transfer.year
    if transfer.month < 3:
        year -= 1
    with st.spinner("학교별 반 목록을 확인하고 있습니다."):
        old_options = class_options(key, pair[0], year, grade, "old_options")
        new_options = class_options(key, pair[1], year, grade, "new_options")
    if not key:
        st.caption("공개 샘플은 학교별 최대 5개 반만 표시합니다.")
    if not old_options:
        st.button("반 목록 다시 조회")
        return
    before, after = st.columns(2)
    old_index = 0
    if previous and previous.schools[0] == pair[0] and previous.old_class in old_options:
        old_index = old_options.index(previous.old_class)
    old_class = before.selectbox("기존 반", old_options, index=old_index)
    new_choices = [0] + new_options
    default_index = 0
    if new_options:
        default_index = 1
    if previous and previous.schools[1] == pair[1] and previous.new_class in new_choices:
        default_index = new_choices.index(previous.new_class)
    new_class = after.selectbox("새 반 (미정은 0)", new_choices, index=default_index)
    if st.button("비교하기", type="primary", use_container_width=True):
        return SimpleNamespace(schools=pair, grade=grade, old_class=old_class,
                               new_class=new_class, transfer_date=transfer)


def edit_conditions():
    st.session_state.pop("token_usage", None)
    st.session_state.pop("classification_result", None)
    st.session_state.pop("feedback_result", None)
    st.session_state.pop("month", None)
    st.session_state.pop("week_offset", None)
    st.session_state.pop("weekly_tables", None)
    st.session_state.pop("monthly_schedules", None)
    st.session_state.pop("meal_school", None)
    st.session_state.pop("meal_month", None)
    st.session_state.pop("monthly_meals", None)
    args, _ = st.session_state.pop("comparison")
    st.session_state["previous"] = args


def main():
    st.set_page_config(page_title="전학나침반", layout="wide")
    load_style()
    key = read_neis_key(dotenv_values(Path(__file__).with_name(".env"), interpolate=False))

    if "comparison" not in st.session_state:
        with st.container(key="transfer_card"):
            show_header()
            args = read_conditions(key)
            with st.expander("사용 설명서"):
                st.markdown(Path(__file__).with_name("docs").joinpath("MANUAL.md").read_text(encoding="utf-8"))
            if args is None:
                return
            with st.spinner("두 학교의 시간표와 학사일정을 조회하고 있습니다."):
                try:
                    schools = load_schools(args, key, first_week(args.transfer_date))
                except ValueError as error:
                    st.error(str(error))
                    return
            st.session_state["comparison"] = (args, schools)
            st.rerun()

    args, schools = st.session_state["comparison"]
    show_header()
    st.button("조건 수정", on_click=edit_conditions)
    transfer = args.transfer_date
    grade = args.grade
    days = first_week(transfer)
    context = {"schools": schools, "days": days, "transfer": transfer,
               "grade": grade, "keyed": bool(key)}
    tables = compare_timetables(context)
    schedule = analyze_schedule(context)
    st.caption(f"전학 예정일 {transfer} · {grade}학년 · 나이스 공개 자료")
    if not key:
        st.warning("공개 샘플로 요청당 최대 5건을 조회했습니다.")
    show_ai(context, tables, schedule)
    show_results(context, tables, schedule, key)


if __name__ == "__main__":
    main()
