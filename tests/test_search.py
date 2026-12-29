import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from neis import Feed, School, search_schools


class SearchTests(unittest.TestCase):
    @patch("neis.neis")
    def test_school_levels(self, fetch):
        for level in ["초등학교", "고등학교"]:
            fetch.return_value = Feed([dict(SCHUL_NM="가람" + level, SCHUL_KND_SC_NM=level,
                                              ATPT_OFCDC_SC_CODE="B10", SD_SCHUL_CODE="123")], "조회 완료")
            result = search_schools("key", level=level)
            self.assertEqual(result.rows[0].level, level)
            self.assertEqual(fetch.call_args.kwargs["SCHUL_KND_SC_NM"], level)

    @patch("neis.neis")
    def test_timetable_service_by_level(self, fetch):
        from neis import DEFAULT_DATE, school_data
        from timetable import first_week

        for level, service, grade in [("초등학교", "elsTimetable", 6), ("중학교", "misTimetable", 2),
                                      ("고등학교", "hisTimetable", 3)]:
            fetch.reset_mock()
            school = School("가람" + level, "B10", "111", "서울", level)

            fetch.side_effect = [ Feed([], "조회 결과 없음"), Feed([], "조회 결과 없음")]
            school_data(None, "key", school, grade, 1, DEFAULT_DATE, first_week(DEFAULT_DATE))
            self.assertEqual(fetch.call_args_list[0].args[2], service)
            self.assertEqual(fetch.call_args_list[0].kwargs["GRADE"], grade)

    def test_sixth_grade_schedule(self):
        from datetime import date
        from schedule import gather_events
        from timetable import vacation_days

        school = School("가람초등학교", "B10", "111", "서울", "초등학교")
        row = {"AA_YMD": "20261207", "EVENT_NM": "겨울방학", "SBTR_DD_SC_NM": "휴업일",
               "FOUR_GRADE_EVENT_YN": "N", "FIV_GRADE_EVENT_YN": "N", "SIX_GRADE_EVENT_YN": "Y"}
        feed = Feed([row], "조회 완료")
        context = {"schools": [{"school": school, "schedule": feed}], "grade": 6, "transfer": date(2026, 12, 7)}
        self.assertEqual(gather_events(context)[0]["audience"], "6학년")
        self.assertEqual(vacation_days(feed, 6), {context["transfer"]: "겨울방학"})
        context["grade"] = 5
        self.assertFalse(gather_events(context))

    @patch("neis.neis")
    def test_school_codes_and_addresses(self, fetch):
        rows = []
        for office, kind in [("B10", "중학교"), ("D10", "중학교"), ("B10", "초등학교")]:
            rows.append(dict(SCHUL_NM="가람중학교", SCHUL_KND_SC_NM=kind,
                             ATPT_OFCDC_SC_CODE=office, SD_SCHUL_CODE=office + "123",
                             ORG_RDNMA=office + " 도로 1"))
        fetch.return_value = Feed(rows, "조회 완료")
        result = search_schools("key", " 가람 ")
        self.assertEqual([school.office for school in result.rows], ["B10", "D10"])
        self.assertEqual(result.rows[1].address, "D10 도로 1")
        self.assertEqual(fetch.call_args.kwargs, {"SCHUL_NM": "가람", "SCHUL_KND_SC_NM": "중학교"})

    @patch("neis.neis")
    def test_blank_and_error(self, fetch):
        self.assertFalse(search_schools(None, " ").rows)
        fetch.assert_not_called()
        fetch.return_value = Feed([], "조회 실패 (HTTP)")
        self.assertEqual(search_schools(None, "가람").status, "조회 실패 (HTTP)")

    @patch("neis.school_classes", return_value=Feed([1], "조회 완료"))
    @patch("test_daemyeong_transfer.load_schools", side_effect=ValueError("조회 중단"))
    @patch("school_directory.read_schools")
    @patch("school_directory.is_due", return_value=False)
    def test_select_pair(self, due, search, load, classes):
        first = School("가람중학교", "B10", "111", "서울로 1")
        second = School("가람중학교", "D10", "222", "대구로 2")
        search.return_value = [first, second]
        with patch("test_daemyeong_transfer.read_neis_key", return_value="test"):
            screen = AppTest.from_file("app.py", default_timeout=20).run()
            self.assertFalse(screen.radio)
            self.assertFalse(screen.button)
            self.assertEqual(len(screen.selectbox), 2)
            self.assertIsNone(screen.selectbox[0].value)
            load.assert_not_called()
            self.assertIn("대구로 2", screen.selectbox[0].options[1])
            screen.selectbox[0].select_index(1).run()
            screen.selectbox[1].select_index(0).run()
            screen.button[-1].click().run()
        search.assert_called_once_with("중학교")
        self.assertFalse(screen.exception)
        self.assertEqual(load.call_args.args[0].schools, (second, first))

    @patch("neis.neis")
    def test_all_middle_schools(self, fetch):
        fetch.return_value = Feed([], "조회 결과 없음")
        search_schools("key")
        self.assertEqual(fetch.call_args.kwargs, {"SCHUL_KND_SC_NM": "중학교", "pSize": 1000})
