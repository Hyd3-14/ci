from __future__ import annotations

import unittest

from helpers import load_script

check_pr_title = load_script("check-pr-title")


class CheckPrTitleTest(unittest.TestCase):
    def test_正常系(self) -> None:
        for title in (
            "feat(ci): PRタイトルの形式を検査する",
            "fix: 逸脱検知の誤検出を直す",
            "docs!: 書式規則を変更する",
            "feat(repo): bot PRをスキップする",
            "revert: 前の変更を取り消す",
        ):
            self.assertEqual(check_pr_title.validate_title(title), [], title)

    def test_異常系(self) -> None:
        for title in (
            "",
            "PRタイトルの形式を検査する",
            "unknown: 未知の種別で書く",
            "feat:Add without space",
            "feat(ci): ",
            "feat(ci) PRタイトルの形式を検査する",
            "feat(ci): check the PR title format",
            "feat(ci): PRタイトルを直す (#42)",
        ):
            self.assertNotEqual(check_pr_title.validate_title(title), [], title)

    def test_botはスキップする(self) -> None:
        for author in ("dependabot[bot]", "release-please[bot]", "github-actions[bot]", "renovate[bot]", "app/renovate"):
            result = check_pr_title.check("bump lodash from 1 to 2", author=author)
            self.assertTrue(result["skipped"], author)
            self.assertTrue(result["ok"], author)


if __name__ == "__main__":
    unittest.main()
