import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from neis import Feed, SCHOOLS


class ScreenTests(unittest.TestCase):
    def setUp(self):
        current = patch("school_directory.is_due", return_value=False)
        current.start()
        self.addCleanup(current.stop)
        self.classes = patch("neis.school_classes", side_effect=[Feed(list(range(1, 9)), "조회 완료"), Feed(list(range(1, 12)), "조회 완료")])
        self.fetch = self.classes.start()
        self.addCleanup(self.classes.stop)
        months = patch("neis.month_schedule", side_effect=self.month_schedule)
        self.months = months.start()
        self.addCleanup(months.stop)
        self.schools = []
        for school in SCHOOLS["seoul"]:
            self.schools.append({
                "school": school, "address": "서울", "classroom": 1,
                "schedule": Feed([], "조회 완료"), "timetable": Feed([], "조회 결과 없음"),
            })

    def month_schedule(self, key, school, start, end):
        for side in self.schools:
            if side["school"] == school:
                return side["schedule"]

    def open_comparison(self):
        with patch("test_daemyeong_transfer.read_neis_key", return_value="test"):
            with patch("school_directory.read_schools", return_value=list(SCHOOLS["seoul"])):
                screen = AppTest.from_file("app.py", default_timeout=20).run()
                screen.selectbox[0].select_index(0)
                screen.selectbox[1].select_index(1).run()
        return screen.button[-1].click().run()

    @patch("test_daemyeong_transfer.load_schools")
    def test_return_to_conditions(self, lookup):
        lookup.return_value = self.schools
        screen = self.open_comparison()
        self.assertFalse(screen.sidebar.selectbox)
        self.assertFalse(screen.selectbox)
        self.assertEqual(screen.button[0].label, "조건 수정")
        screen.run()
        self.assertEqual(len(screen.tabs), 4)
        lookup.assert_called_once()
        screen.button[0].click().run()
        self.assertFalse(screen.exception)
        self.assertFalse(screen.tabs)
        self.assertFalse(screen.sidebar.selectbox)
        self.assertEqual(screen.selectbox[0].value, screen.selectbox[0].options[0])
        self.assertEqual(screen.selectbox[1].value, screen.selectbox[1].options[1])

    @patch("test_daemyeong_transfer.load_schools")
    def test_calendar(self, lookup):
        from datetime import timedelta
        from neis import DEFAULT_DATE
        from timetable import GRADES

        for index, title, offset in [(0, "공개 수업", 0), (0, "개교기념일", -7), (1, "기말고사", 0),
                                     (1, "체험학습 <안내>", 0), (1, "방학식", 11)]:
            day = DEFAULT_DATE + timedelta(days=offset)
            row = {"AA_YMD": day.strftime("%Y%m%d"), "EVENT_NM": title}
            row.update(dict.fromkeys(GRADES, "Y"))
            self.schools[index]["schedule"].rows.append(row)
        lookup.return_value = self.schools
        screen = self.open_comparison()
        self.assertFalse(screen.exception)
        calendar = ""
        for block in screen.tabs[0].markdown:
            if "school-calendar" in block.value:
                calendar = block.value
        self.assertTrue(calendar)
        self.assertIn("전학일", calendar)
        self.assertNotIn("개교기념일", calendar)
        self.assertIn("방학식", calendar)
        self.assertIn("체험학습 &lt;안내&gt;", calendar)
        self.assertIn("기말고사", calendar)
        self.assertEqual(calendar.count('class="transfer-day"'), 1)
        self.assertEqual(calendar.count("<time "), 31)
        self.assertIn("기존", calendar)
        self.assertIn("새 학교", calendar)

        screen.button(key="next_month").click().run()
        self.assertIn("2027년 1월", screen.tabs[0].subheader[0].value)
        self.assertFalse(screen.exception)
        self.assertNotIn("전학일", screen.tabs[0].markdown[2].value)
        self.assertEqual(self.months.call_args.args[-1].isoformat(), "2027-01-31")
        screen.button(key="previous_month").click().run()
        self.assertEqual(self.months.call_count, 4)
        screen.button(key="previous_month").click().run()
        self.assertIn("개교기념일", screen.tabs[0].markdown[2].value)
        screen.button(key="transfer_month").click().run()
        self.assertIn("전학일", screen.tabs[0].markdown[2].value)
        lookup.assert_called_once()

    @patch("test_daemyeong_transfer.load_schools")
    def test_calendar_repeated_exam(self, lookup):
        from timetable import GRADES

        for side in self.schools:
            for title, description, grades in [
                ("기말고사", "2학년", "NYN"), ("기말고사 ", "1, 2학년", "YYN"),
                ("기말고사", "3학년", "NNY"), ("동아리 발표", "강당", "YYY"),
                ("동아리 발표", "운동장", "YYY")]:
                row = {"AA_YMD": "20261216", "EVENT_NM": title, "EVENT_CNTNT": description}
                row.update(dict(zip(GRADES, grades)))
                side["schedule"].rows.append(row)
        lookup.return_value = self.schools
        screen = self.open_comparison()
        self.assertFalse(screen.exception)
        grid = screen.tabs[0].markdown[2].value
        self.assertEqual(grid.count("기말고사"), 2)
        self.assertEqual(grid.count("동아리 발표"), 4)
        self.assertEqual(grid.count("기존 학교"), 3)
        self.assertEqual(grid.count("새 학교"), 3)

    @patch("neis.month_meals")
    @patch("test_daemyeong_transfer.load_schools")
    def test_monthly_meals(self, lookup, meals):
        lookup.return_value = self.schools
        meals.return_value = Feed([{"MLSV_YMD": "20261202", "DDISH_NM": "보리밥<br/>국 <식단> (1.2)"},
                                   {"MLSV_YMD": "20261130", "DDISH_NM": "지난달 메뉴"}], "조회 완료")
        screen = self.open_comparison()
        meals.assert_not_called()
        screen.session_state["report_tab"] = "급식표"
        screen.run()
        self.assertFalse(screen.exception)
        self.assertEqual(meals.call_args.args[1], SCHOOLS["seoul"][1])
        html = screen.tabs[3].markdown[-1].value
        self.assertIn("보리밥<br>국 &lt;식단&gt; (1.2)", html)
        self.assertNotIn("지난달 메뉴", html)
        self.assertNotIn("보리밥", screen.tabs[0].markdown[2].value)
        self.assertEqual(html.count("<time "), 31)
        meals.return_value = Feed([], "조회 결과 없음")
        screen.button(key="meal_next_month").click().run()
        self.assertFalse(screen.exception)
        self.assertEqual(meals.call_args.args[-1].isoformat(), "2027-01-31")
        self.assertIn("2026년 12월", screen.tabs[0].subheader[0].value)
        self.assertEqual(screen.tabs[3].markdown[-1].value.count("<time "), 31)
        screen.button(key="meal_previous_month").click().run()
        self.assertEqual(meals.call_count, 2)

    @patch("neis.week_data")
    @patch("test_daemyeong_transfer.load_schools")
    def test_week_navigation(self, lookup, week):
        lookup.return_value = self.schools
        week.return_value = (Feed([{"ALL_TI_YMD": "20261214", "PERIO": "2", "ITRT_CNTNT": "수학"}],
                                  "조회 완료"), Feed([], "조회 결과 없음"))
        screen = self.open_comparison()
        week.assert_not_called()
        screen.button(key="next_week").click().run()
        self.assertFalse(screen.exception)
        self.assertEqual(week.call_count, 2)
        self.assertIn("12/14", screen.tabs[1].markdown[0].value)
        self.assertIn("수학", screen.tabs[1].markdown[1].value)
        self.assertIn("전학 첫 주 기준", screen.tabs[2].caption[0].value)
        screen.button(key="previous_week").click().run()
        self.assertIn("12/7", screen.tabs[1].markdown[0].value)
        screen.button(key="previous_week").click().run()
        self.assertIn("11/30", screen.tabs[1].markdown[0].value)
        screen.button(key="transfer_week").click().run()
        self.assertIn("12/7", screen.tabs[1].markdown[0].value)
        self.assertEqual(week.call_count, 4)
        lookup.assert_called_once()

    @patch("event_classifier.generate_feedback", return_value="교재를 확인하세요.")
    @patch("event_classifier.make_classifier")
    @patch("test_daemyeong_transfer.load_schools")
    def test_manual_ai(self, lookup, classifier, feedback):
        from timetable import GRADES
        from event_classifier import Judgments

        lookup.return_value = self.schools
        row = {"AA_YMD": "20261209", "EVENT_NM": "특별 활동"}
        row.update(dict.fromkeys(GRADES, "Y"))
        self.schools[1]["schedule"].rows.append(row)
        classifier.return_value.invoke.return_value = Judgments(events=[])
        usage = patch("langchain_core.callbacks.get_usage_metadata_callback")
        tracker = usage.start()
        self.addCleanup(usage.stop)
        counts = tracker.return_value.__enter__.return_value
        counts.usage_metadata = {"test": {"input_tokens": 120, "output_tokens": 30, "total_tokens": 150}}
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test"}):
            screen = self.open_comparison()
            classifier.assert_not_called()
            tracker.assert_not_called()
            feedback.assert_not_called()
            screen.button(key="run_classification").click().run()
            classifier.return_value.invoke.assert_called_once()
            feedback.assert_not_called()
            screen.button(key="run_feedback").click().run()
            screen.button(key="next_month").click().run()
            screen.run()
            self.assertEqual(tracker.call_count, 2)
            captions = [item.value for item in screen.caption]
            self.assertTrue(any("입력 120 · 출력 30 · 합계 150" in value for value in captions))
            self.assertTrue(any("입력 240 · 출력 60 · 합계 300" in value for value in captions))
            feedback.assert_called_once()
            classifier.return_value.invoke.assert_called_once()
            self.assertFalse(screen.exception)
            self.assertTrue(any("교재를 확인하세요." in item.value for item in screen.text))
            screen.button[0].click().run()
            self.assertNotIn("feedback_result", screen.session_state)
            self.assertNotIn("token_usage", screen.session_state)

    @patch("event_classifier.generate_feedback", side_effect=TimeoutError("private"))
    @patch("event_classifier.make_classifier")
    @patch("test_daemyeong_transfer.load_schools")
    def test_no_candidates_or_failed_feedback(self, lookup, classifier, feedback):
        lookup.return_value = self.schools
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test"}):
            screen = self.open_comparison()
            screen.button(key="run_classification").click().run()
            classifier.assert_not_called()
            screen.button(key="run_feedback").click().run()
            screen.run()
            feedback.assert_called_once()
            self.assertFalse(screen.exception)
            self.assertEqual(len(screen.tabs), 4)
            self.assertNotIn("feedback_result", screen.session_state)
            self.assertNotIn("total", screen.session_state["token_usage"])
            self.assertTrue(any("토큰 사용량 미확인" in line.value for line in screen.caption))
        with patch.dict("os.environ", {"OPENAI_API_KEY": " "}):
            screen.button(key="run_feedback").click().run()
            feedback.assert_called_once()
            self.assertTrue(any("OPENAI_API_KEY" in item.value for item in screen.warning))

    def test_partial_week(self):
        self.schools[0]["timetable"].rows.append({
            "ALL_TI_YMD": "20261207", "PERIO": "1", "ITRT_CNTNT": "국어",
        })
        with patch("test_daemyeong_transfer.load_schools", return_value=self.schools):
            screen = self.open_comparison()
        self.assertFalse(screen.exception)
        self.assertEqual([tab.label for tab in screen.tabs], ["학사일정", "주간 시간표", "과목별 횟수", "급식표"])
        grid = screen.tabs[1].markdown[0].value
        self.assertIn("해당 날짜 시간표 미확인", grid)
        self.assertIn("국어", grid)
        self.assertIn("1교시", grid)
        self.assertIn("월", grid)
        self.assertIn("금", grid)
        self.assertEqual(screen.table[0].value["기존 학교"].tolist(), ["1회"])
        self.assertEqual(screen.table[0].value["새 학교"].tolist(), ["미확인"])

    def test_unassigned_class(self):
        with patch("test_daemyeong_transfer.load_schools", return_value=self.schools) as lookup:
            screen = self.open_comparison()
            screen.button[0].click().run()
            self.schools[1]["classroom"] = 0
            self.schools[1]["timetable"] = Feed([], "배정 반 미정")
            self.assertEqual(screen.selectbox[-2].options, list(map(str, range(1, 9))))
            self.assertEqual(screen.selectbox[-1].options, list(map(str, range(12))))
            screen.selectbox[-1].select_index(0)
            screen.button[-1].click().run()
        self.assertFalse(screen.exception)
        self.assertEqual(lookup.call_args.args[0].new_class, 0)
        self.assertEqual(len(screen.tabs[1].markdown), 1)
        self.assertIn("배정 반 미정", screen.tabs[1].info[0].value)

    @patch("test_daemyeong_transfer.load_schools")
    def test_school_year_and_grade_change(self, lookup):
        from datetime import date

        lookup.return_value = self.schools
        fetch = self.fetch
        fetch.side_effect = None
        fetch.return_value = Feed([1, 8], "조회 완료")
        screen = self.open_comparison()
        screen.button[0].click().run()
        screen.selectbox[-2].select_index(1).run()
        screen.date_input[0].set_value(date(2027, 2, 1)).run()
        self.assertEqual(fetch.call_count, 2)
        fetch.return_value = Feed([1, 3], "조회 완료")
        screen.selectbox[-3].select_index(2).run()
        self.assertEqual(screen.selectbox[-2].options, ["1", "3"])
        screen.button[-1].click().run()
        self.assertFalse(screen.exception)
        self.assertEqual(fetch.call_args.args[2:], (2026, 3))
        self.assertFalse(screen.selectbox)
        self.assertIn(lookup.call_args.args[0].old_class, [1, 3])
