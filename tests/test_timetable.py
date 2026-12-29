from datetime import date
from contextlib import redirect_stdout
from io import StringIO
from unittest import TestCase

from neis import Feed, SCHOOLS
from schedule import analyze_schedule
from test_daemyeong_transfer import print_report
from timetable import compare_timetables


class WinterBreakTests(TestCase):
    def setUp(self):
        self.day = date(2026, 12, 30)
        self.holiday = dict(AA_YMD="20261230", EVENT_NM="겨울방학",
                            SBTR_DD_SC_NM="휴업일", TW_GRADE_EVENT_YN="Y")
        self.rows = [dict(ALL_TI_YMD="20261230", PERIO=str(n), ITRT_CNTNT="겨울방학")
                     for n in range(1, 7)]
        self.school = dict(timetable=Feed(self.rows, "조회 완료"),
                           schedule=Feed([self.holiday], "조회 완료"))
        self.context = dict(days=[self.day], schools=[self.school, self.school], grade=2)

    def test_break_is_one_day_without_lessons(self):
        self.school["schedule"].rows.append(dict(self.holiday, EVENT_NM="신정", SBTR_DD_SC_NM="공휴일"))
        result = compare_timetables(self.context)[0]
        self.assertEqual({}, result["counts"])
        self.assertNotIn(self.day, result["periods"])
        self.assertEqual({self.day: "겨울방학"}, result["closures"])
        self.assertEqual(6, len(self.rows))
        self.assertEqual(2, len(self.school["schedule"].rows))

    def test_other_grade_does_not_close_the_day(self):
        self.holiday["TW_GRADE_EVENT_YN"] = "N"
        self.assertIn(self.day, compare_timetables(self.context)[0]["periods"])

    def test_report_preserves_both_events_and_blocks_weekly_difference(self):
        old, new = SCHOOLS["daegu"]
        self.context.update(transfer=self.day, keyed=True)
        self.context["schools"] = [
            dict(school=old, address="대구", classroom=1, timetable=Feed([], "조회 완료"),
                 schedule=Feed([], "조회 완료")),
            dict(self.school, school=new, address="대구", classroom=1),
        ]
        self.school["schedule"].rows.append(dict(self.holiday, EVENT_NM="신정", SBTR_DD_SC_NM="공휴일"))
        report = dict(timetable=compare_timetables(self.context), schedule=analyze_schedule(self.context))
        output = StringIO()
        with redirect_stdout(output):
            print_report(self.context, report)
        new_report = output.getvalue().split("새 학교")[1]
        self.assertEqual(1, new_report.count("겨울방학"))
        self.assertIn("신정", new_report)
        self.assertIn("주간 수업 횟수 비교 보류", new_report)
        self.assertNotIn("마지막 교시", new_report)

    def test_mixed_day_keeps_lessons(self):
        self.rows[0]["ITRT_CNTNT"] = "수학"
        self.assertEqual("수학", compare_timetables(self.context)[0]["periods"][self.day][1])
