import unittest
from unittest.mock import patch

from neis import Feed, SCHOOLS, school_classes


class ClassTests(unittest.TestCase):
    @patch("neis.neis")
    def test_actual_classes(self, fetch):
        school = SCHOOLS["seoul"][0]
        fetch.return_value = Feed([{"CLASS_NM": name} for name in ["10", "1", "3", "3", "0", "특수", None]], "조회 완료")
        self.assertEqual(school_classes("key", school, 2026, 2).rows, [1, 3, 10])
        self.assertEqual(fetch.call_args.args[2], "classInfo")
        self.assertEqual(fetch.call_args.kwargs, dict(ATPT_OFCDC_SC_CODE=school.office,
                         SD_SCHUL_CODE=school.code, AY=2026, GRADE=2))

    @patch("neis.neis", return_value=Feed([], "조회 실패 (HTTP)"))
    def test_failure(self, fetch):
        result = school_classes(None, SCHOOLS["seoul"][0], 2026, 2)
        self.assertFalse(result.rows)
        self.assertEqual(result.status, "조회 실패 (HTTP)")
