import unittest

from src.utils import format_student_name


class DemoTests(unittest.TestCase):
    def test_format_student_name(self):
        self.assertEqual(format_student_name("  ada lovelace "), "Ada Lovelace")
