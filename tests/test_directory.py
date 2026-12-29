import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from neis import Feed, School
import school_directory as directory


class DirectoryTests(unittest.TestCase):
    @patch("school_directory.search_schools")
    def test_monthly_refresh_and_failure(self, search):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "schools.csv"
            feeds = []
            for level in ["초등학교", "중학교", "고등학교"]:
                school = School("가람" + level, "B10", "001" + level, "서울로 1", level)
                feeds.append(Feed([school], "조회 완료"))
            search.side_effect = feeds
            self.assertTrue(directory.refresh("key", path))
            self.assertEqual(directory.read_schools("고등학교", path)[0].code, "001고등학교")
            original = path.read_bytes()
            search.side_effect = [feeds[0], Feed([], "조회 실패")]
            self.assertFalse(directory.refresh("key", path))
            self.assertEqual(path.read_bytes(), original)
            self.assertFalse(directory.is_due(path))

    @patch("neis.search_schools")
    @patch("school_directory.is_due", return_value=False)
    def test_local_and_online_search(self, due, search):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file("app.py", default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertGreater(len(app.selectbox[0].options), 3000)
        search.assert_not_called()
        search.return_value = Feed([School("신설중학교", "B10", "999", "새길 1")], "조회 완료")
        app.text_input[0].set_value("신설중학교").run()
        search.assert_called_once()
        self.assertIn("신설중학교 · 새길 1", app.selectbox[1].options)
