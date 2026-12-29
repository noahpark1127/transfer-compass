"""학사일정 읽기 → 행사 분류 → 시험 날짜 비교."""

from datetime import date, timedelta

from timetable import GRADES, is_exam, normalized


def gather_events(context):
    events = []
    grade = context["grade"]
    for side in context["schools"]:
        seen = []
        school = side["school"].code
        grade_count = 3
        if side["school"].level == "초등학교":
            grade_count = 6
        for row in side["schedule"].rows:
            grades = []
            for field in GRADES[:grade_count]:
                grades.append(row.get(field))
            if grades[grade - 1] == "N":
                continue
            title, description = row["EVENT_NM"], row.get("EVENT_CNTNT") or ""
            day = date.fromisoformat(row["AA_YMD"])
            if grades == ["Y"] * grade_count:
                audience = "전교 공통"
            elif grades[grade - 1] == "Y":
                audience = f"{grade}학년"
            else:
                audience = "대상 미확인"
            signature = (day, title, description, grades)
            if signature in seen:
                continue
            seen.append(signature)
            events.append({
                "event_id": f"{school}-{len(seen):03d}", "school": school, "day": day,
                "title": title, "description": description, "audience": audience,
                "d_day": (day - context["transfer"]).days,
                "closure": row.get("SBTR_DD_SC_NM") in {"휴업일", "공휴일"},
            })
    return events


def classify_by_rule(event):
    title = normalized(event["title"])
    if is_exam(title):
        return "exam"
    if event["closure"] or "휴업일" in title:
        return "school_closure"
    if "현장체험학습" in title:
        return "field_trip"
    return "unknown"


def apply_judgments(candidates, judgments):
    by_id = {}
    for event in candidates:
        by_id[event["event_id"]] = event

    # 같은 행사에 답이 두 개 이상 오면 어느 쪽도 채택하지 않는다.
    counts = {}
    for item in judgments:
        if item.event_id not in counts:
            counts[item.event_id] = 0
        counts[item.event_id] += 1
    accepted = 0
    for item in judgments:
        event = by_id.get(item.event_id)
        evidence = (item.evidence_text or "").strip()
        if (event is None or counts[item.event_id] != 1 or item.status != "classified"
                or item.category == "unknown" or not evidence):
            continue
        if evidence in event["title"] or evidence in event["description"]:
            event.update(category=item.category, source="AI 분류", evidence=evidence)
            if item.category == "field_trip" and item.priority_hint == "prepare":
                event["priority"] = "미리 준비"
            accepted += 1
    return accepted


def has_exam_round(title, number):
    # 예를 들어 1차 지필고사와 1회 고사는 모두 1차로 읽는다.
    for ending in ["차", "회"]:
        for name in ["고사", "평가", "지필고사", "지필평가"]:
            if number + ending + name in title:
                return True
    return False


def exam_key(event):
    raw = normalized(event["title"] + " " + event["description"])
    if event["source"] != "Python 규칙" or event["category"] != "exam":
        return None
    if event["audience"] == "대상 미확인":
        return None

    semesters = []
    rounds = []
    for number in ["1", "2"]:
        if number + "학기" in raw:
            semesters.append(number)
        if has_exam_round(raw, number):
            rounds.append(number + "차")
    for title in ["중간고사", "기말고사"]:
        if title in raw:
            rounds.append(title)
    if len(semesters) == 1 and len(rounds) == 1:
        return event["audience"], semesters[0], rounds[0]
    return None


def exam_days(events, school_code):
    groups = {}
    for event in events:
        if event["school"] != school_code:
            continue
        key = exam_key(event)
        if key is not None:
            if key not in groups:
                groups[key] = []
            if event["day"] not in groups[key]:
                groups[key].append(event["day"])
    return groups


def exam_start(days):
    # 어제도 같은 시험이었다면 오늘은 시험 시작일이 아니다.
    starts = []
    for day in days:
        yesterday = day - timedelta(days=1)
        if yesterday not in days:
            starts.append(day)
    if len(starts) == 1:
        return starts[0]
    return None


def exam_differences(events, context):
    if not context["keyed"]:
        return []
    for school in context["schools"]:
        if school["schedule"].status != "조회 완료":
            return []

    old = exam_days(events, context["schools"][0]["school"].code)
    new = exam_days(events, context["schools"][1]["school"].code)
    differences = []
    for key in sorted(old):
        if key in new:
            before = exam_start(old[key])
            after = exam_start(new[key])
            if before and after:
                difference = (after - before).days
                differences.append((key, before, after, difference))
    return differences


def analyze_schedule(context, classifier=None):
    events = gather_events(context)
    candidates = []
    for event in events:
        category = classify_by_rule(event)
        event["category"] = category
        event["priority"] = "참고"
        if category == "unknown":
            event["source"] = "학교 확인 필요"
            if event["title"].strip() not in ["", "-", "미정"]:
                candidates.append(event)
        else:
            event["source"] = "Python 규칙"

    ai_called = False
    ai_state = "OpenAI 분류 대상 없음"
    if candidates:
        ai_state = "OpenAI 호출 생략"
        if classifier is not None:
            from event_classifier import classify_events

            judgments, error = classify_events(classifier, candidates)
            if error:
                ai_state = error
            else:
                accepted = apply_judgments(candidates, judgments)
                ai_called = True
                ai_state = f"OpenAI 응답 수신 · 원문 근거 검증 통과 {accepted}/{len(candidates)}건"

    new_code = context["schools"][1]["school"].code
    for event in events:
        if event["audience"] == "대상 미확인" or event["category"] == "unknown":
            event["priority"] = "학교 확인 필요"
        elif (event["school"] == new_code and event["category"] == "exam"
              and event["source"] == "Python 규칙" and 0 <= event["d_day"] <= 7):
            event["priority"] = "우선 확인"
    return {"events": events, "differences": exam_differences(events, context),
            "ai_state": ai_state, "ai_called": ai_called}
