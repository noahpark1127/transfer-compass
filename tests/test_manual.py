"""사용 설명서가 자료 조회 전에 열리는지 확인한다."""

from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch

import test_daemyeong_transfer as app


class ManualTests(unittest.TestCase):
    def read_manual(self, *options):
        output = StringIO()
        with patch("sys.argv", ["demo", *options]), redirect_stdout(output):
            with patch.object(app, "dotenv_values") as config, patch.object(app, "load_schools") as lookup:
                self.assertEqual(0, app.main())
                config.assert_not_called()
                lookup.assert_not_called()
        return output.getvalue()

    def test_all_topics(self):
        text = self.read_manual("--manual")
        for name in ["시작", "학교", "시간표", "일정", "시험", "AI", "설정", "오류"]:
            self.assertIn("## " + name, text)

    def test_one_topic(self):
        text = self.read_manual("--manual", "시간표")
        self.assertIn("--new-class 0", text)
        self.assertNotIn("## 시험", text)

    def test_help_shows_manual(self):
        with self.assertRaises(SystemExit) as exit_code:
            text = StringIO()
            with patch("sys.argv", ["demo", "--help"]), redirect_stdout(text):
                app.main()
        self.assertEqual(0, exit_code.exception.code)
        self.assertIn("--manual", text.getvalue())
