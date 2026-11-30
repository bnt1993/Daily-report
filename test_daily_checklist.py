import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

from daily_checklist import DailyChecklistApp

class Value:
    def __init__(self, value):
        self.value = value
    def get(self):
        return self.value

class ChecklistTests(unittest.TestCase):
    def setUp(self):
        self.app = DailyChecklistApp.__new__(DailyChecklistApp)
        self.app.root = None
        self.app.current_date = date(2026, 11, 30)
        self.app.raw_data = {}
        self.app.templates = []
        self.app.settings = {}
        self.app.sort_column = "priority"
        self.app.sort_desc = False
        self.app.filter_var = Value("Tất cả")
        self.app.priority_filter_var = Value("Tất cả")
        self.app.search_var = Value("")
        self.app.save_data = Mock(return_value=True)

    def test_vietnamese_search_and_priority(self):
        self.app.search_var = Value("doi chieu")
        self.app.priority_filter_var = Value("Cao")
        tasks = [
            {"title": "Đối chiếu kho", "status": "Chưa làm", "priority": "Cao"},
            {"title": "Đối chiếu số liệu", "status": "Chưa làm", "priority": "Thấp"},
            {"title": "Kiểm kho", "status": "Chưa làm", "priority": "Cao"},
        ]
        self.assertEqual(self.app.visible_tasks(tasks), tasks[:1])

    def test_template_deduplication(self):
        self.app.templates = [{"title": "Kiểm kho", "active": True},
                              {"title": "kiểm kho", "active": True},
                              {"title": "Không nạp", "active": False}]
        self.assertEqual(self.app.apply_templates_to_date(self.app.current_date), 1)
        self.assertEqual(self.app.apply_templates_to_date(self.app.current_date), 0)
        self.assertEqual(len(self.app.get_current_tasks()), 1)

    def test_csv_formula_protection(self):
        self.assertEqual(self.app.csv_safe("=1+1"), "'=1+1")
        self.assertEqual(self.app.csv_safe("  @SUM(A1)"), "'  @SUM(A1)")
        self.assertEqual(self.app.csv_safe("Kiểm kho"), "Kiểm kho")

    def test_atomic_save_backup_and_bad_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "daily_checklist.json"
            self.app.data_file = str(path)
            path.write_text("{}", encoding="utf-8")
            self.app.raw_data = {"_templates": [], "_settings": {}}
            self.assertTrue(DailyChecklistApp.save_data(self.app))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), self.app.raw_data)
            self.assertEqual(json.loads(Path(str(path) + ".bak").read_text(encoding="utf-8")), {})
            self.assertEqual(self.app.load_data(), self.app.raw_data)
            path.write_text("bad JSON", encoding="utf-8")
            with patch("daily_checklist.messagebox.showerror"), self.assertRaises(SystemExit):
                self.app.load_data()
            self.assertEqual(path.read_text(encoding="utf-8"), "bad JSON")

    def test_failed_save_preserves_original(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "daily_checklist.json"
            path.write_text("{}", encoding="utf-8")
            self.app.data_file = str(path)
            self.app.raw_data = {"_settings": {}}
            with patch("daily_checklist.os.replace", side_effect=OSError("blocked")), patch("daily_checklist.messagebox.showerror"):
                self.assertFalse(DailyChecklistApp.save_data(self.app))
            self.assertEqual(path.read_text(encoding="utf-8"), "{}")
            self.assertTrue(self.app.dirty)
            self.assertEqual(list(Path(directory).glob(".daily-*.tmp")), [])

if __name__ == "__main__":
    unittest.main()
