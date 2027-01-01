"""Tests for the stage 1/2 normalization in grade.py.

Run from the repository root with either of:
    python -m unittest sci_expert.test_grade
    python sci_expert/test_grade.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import grade  # noqa: E402


class BoxedSpanTest(unittest.TestCase):
    def test_nested_fraction_matches_plain_gold(self):
        self.assertTrue(grade.exact_hit(r"The answer is $\boxed{\frac{1}{2}}$",
                                        r"\frac{1}{2}"))

    def test_different_boxed_fractions_do_not_match(self):
        # Both used to truncate to \frac{1 and exact-match each other.
        self.assertFalse(grade.exact_hit(r"$\boxed{\frac{1}{2}}$",
                                         r"$\boxed{\frac{1}{3}}$"))

    def test_nested_root_matches_plain_gold(self):
        self.assertTrue(grade.exact_hit(r"$\boxed{\sqrt{2}}$", r"\sqrt{2}"))

    def test_simple_boxed_answer_still_matches(self):
        self.assertTrue(grade.exact_hit(r"$\boxed{42}$", "42"))

    def test_final_boxed_span_wins(self):
        self.assertTrue(grade.exact_hit(r"$\boxed{1}$ then $\boxed{\frac{1}{2}}$",
                                        r"\frac{1}{2}"))

    def test_unclosed_boxed_span_is_ignored(self):
        self.assertEqual(grade._boxed_spans(r"$\boxed{\frac{1}{2}$"), [])

    def test_escaped_braces_do_not_close_the_span(self):
        self.assertEqual(grade._boxed_spans(r"\boxed{\{1, 2\}}"), [r"\{1, 2\}"])

    def test_tail_hit_sees_the_full_nested_gold(self):
        self.assertTrue(grade.tail_hit(r"so $\boxed{\frac{1}{2}}$", r"\frac{1}{2}"))


if __name__ == "__main__":
    unittest.main()
