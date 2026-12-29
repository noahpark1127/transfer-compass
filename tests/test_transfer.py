"""학교 조회와 학사일정 비교를 모의 데이터로 검증한다."""

import unittest
from unittest.mock import Mock

from event_classifier import Judgment, Judgments
from neis import Feed, SCHOOLS, DEFAULT_DATE, neis
from schedule import analyze_schedule, gather_events
from timetable import GRADES, compare_timetables, first_week


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.context = {
            "schools": [{"school": school, "schedule": Feed([], "조회 완료"), "timetable": Feed([], "미확인")}
                        for school in SCHOOLS["seoul"]],
            "days": first_week(DEFAULT_DATE), "grade": 2, "transfer": DEFAULT_DATE, "keyed": True,
        }

    def event(self, side, title, day="20261209", grades=("Y", "Y", "N"), description=""):
        row = dict(AA_YMD=day, EVENT_NM=title, EVENT_CNTNT=description)
        self.context["schools"][side]["schedule"].rows.append({**row, **dict(zip(GRADES, grades))})

    def test_unknown_class_keeps_grade_exam_and_skips_model(self):
        self.event(1, "2학기기말고사")
        self.event(1, "3학년 행사", grades=("N", "N", "Y"))
        classifier = Mock()
        events = analyze_schedule(self.context, classifier)["events"]
        self.assertEqual([("2학기기말고사", 2)], [(e["title"], e["d_day"]) for e in events])
        self.assertFalse(compare_timetables(self.context)[1]["periods"])
        classifier.invoke.assert_not_called()

    def test_partial_timetable_has_no_invented_days(self):
        table = self.context["schools"][1]["timetable"]
        table.rows = [{"ALL_TI_YMD": "20261207", "PERIO": "1", "ITRT_CNTNT": "국어"},
                      {"ALL_TI_YMD": "20261208", "PERIO": "2", "ITRT_CNTNT": "수학"}]
        self.assertEqual(set(self.context["days"][:2]), set(compare_timetables(self.context)[1]["periods"]))

    def test_exam_period_stays_on_timetable_but_is_not_a_subject(self):
        self.context["schools"][0]["timetable"].rows = [
            {"ALL_TI_YMD": "20261207", "PERIO": "1", "ITRT_CNTNT": "1, 2학년 기말고사"},
            {"ALL_TI_YMD": "20261207", "PERIO": "2", "ITRT_CNTNT": "수학"},
        ]
        result = compare_timetables(self.context)[0]
        self.assertEqual({"수학": 1}, result["counts"])
        self.assertEqual("1, 2학년 기말고사", result["periods"][DEFAULT_DATE][1])

    def test_missing_exam_round_blocks_comparison(self):
        self.event(0, "2학기 정기고사", "20261208")
        self.event(1, "2학기기말고사")
        self.assertEqual([], analyze_schedule(self.context)["differences"])
        self.context["schools"][0]["schedule"].rows[0]["EVENT_NM"] = "2학기기말고사"
        self.event(1, "2학기기말고사", "20261210")
        self.assertEqual([1], [item[-1] for item in analyze_schedule(self.context)["differences"]])

    def test_model_output_needs_unique_id_and_verbatim_evidence(self):
        self.event(1, "교외활동", description="과학관 활동")
        event = gather_events(self.context)[0]
        good = Judgment(event_id=event["event_id"], category="field_trip", status="classified",
                        evidence_text="과학관 활동", priority_hint="prepare")
        classifier = Mock()
        for judgments in ([good.model_copy(update={"event_id": "없음"}),
                           good.model_copy(update={"evidence_text": "꾸며낸 근거"})], [good, good]):
            classifier.invoke.return_value = Judgments(events=judgments)
            result = analyze_schedule(self.context, classifier)["events"][0]
            self.assertEqual(("학교 확인 필요", "교외활동"), (result["source"], result["title"]))
        classifier.invoke.return_value = Judgments(events=[good])
        self.assertEqual("AI 분류", analyze_schedule(self.context, classifier)["events"][0]["source"])

    def test_timeout_keeps_raw_event(self):
        self.event(1, "교외활동")
        classifier = Mock()
        classifier.invoke.side_effect = TimeoutError
        result = analyze_schedule(self.context, classifier)
        self.assertIn("실패", result["ai_state"])
        self.assertEqual("교외활동", result["events"][0]["title"])

    def test_missing_structured_response_keeps_raw_event(self):
        self.event(1, "교외활동")
        classifier = Mock()
        classifier.invoke.return_value = None
        result = analyze_schedule(self.context, classifier)
        self.assertFalse(result["ai_called"])
        self.assertEqual("학교 확인 필요", result["events"][0]["source"])

    def test_neis_authenticated_pagination(self):
        client = Mock()
        def response_for(page):
            response = Mock()
            response.json.return_value = {
                "SchoolSchedule": [{"head": [{"list_total_count": 101}, {"RESULT": {"CODE": "INFO-000"}}]},
                                   {"row": [{"number": n} for n in (range(100) if page == 1 else [100])]}],
            }
            return response

        client.get.side_effect = lambda service, params: response_for(params["pIndex"])
        result = neis(client, "local-test-key", "SchoolSchedule")
        self.assertEqual(101, len(result.rows))
        self.assertEqual([1, 2], [call.kwargs["params"]["pIndex"] for call in client.get.call_args_list])
