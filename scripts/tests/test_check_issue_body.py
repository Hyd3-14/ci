from __future__ import annotations

import unittest
from pathlib import Path

from helpers import load_script

check_issue_body = load_script("check-issue-body")

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_DIR = REPO_ROOT / ".github" / "ISSUE_TEMPLATE"
FORMS = check_issue_body.load_forms(TEMPLATE_DIR)

VALID_FEATURE = """### 背景

書式逸脱がレビューをすり抜ける。

### 提案

linterとCIで検出する。

### 完了条件

- [ ] 検出できる
"""

VALID_BUG = """### 概要

保存が失敗する。

### 再現手順

1. 編集して保存する

### 期待する挙動

保存できる。

### 実際の挙動

500エラーになる。
"""


class CheckIssueBodyTest(unittest.TestCase):
    def test_Formを読み込める(self) -> None:
        types = {form["type"] for form in FORMS}
        self.assertIn("Feature", types)
        self.assertIn("Bug", types)
        self.assertEqual(len(FORMS), 6)

    def test_正常系は型指定でも推定でも通過する(self) -> None:
        self.assertTrue(check_issue_body.check(VALID_FEATURE, FORMS, issue_type="Feature")["ok"])
        self.assertTrue(check_issue_body.check(VALID_FEATURE, FORMS)["ok"])
        self.assertTrue(check_issue_body.check(VALID_BUG, FORMS, issue_type="Bug")["ok"])

    def test_必須セクション欠落を検出する(self) -> None:
        body = VALID_FEATURE.replace("### 提案\n\nlinterとCIで検出する。\n\n", "")
        problems = check_issue_body.validate_body(body, FORMS, "Feature")
        self.assertTrue(any("提案" in p for p in problems), problems)

    def test_空本文とプレースホルダーを検出する(self) -> None:
        self.assertNotEqual(check_issue_body.validate_body("", FORMS, "Feature"), [])
        body = VALID_FEATURE.replace("linterとCIで検出する。", "...")
        problems = check_issue_body.validate_body(body, FORMS, "Feature")
        self.assertTrue(any("プレースホルダー" in p for p in problems), problems)
        body = VALID_FEATURE.replace("linterとCIで検出する。", "_No response_")
        problems = check_issue_body.validate_body(body, FORMS, "Feature")
        self.assertTrue(any("提案" in p for p in problems), problems)
        body = VALID_FEATURE.replace("- [ ] 検出できる", "- [ ] ...")
        problems = check_issue_body.validate_body(body, FORMS, "Feature")
        self.assertTrue(any("プレースホルダー" in p for p in problems), problems)

    def test_bot作成Issueはスキップする(self) -> None:
        for kwargs in ({"author": "dependabot[bot]"}, {"author_type": "Bot"}, {"author": "my-bot[bot]"}):
            result = check_issue_body.check("", FORMS, **kwargs)
            self.assertTrue(result["skipped"], kwargs)
            self.assertTrue(result["ok"], kwargs)


    def test_英語IssueFormを読み込んで検証できる(self) -> None:
        forms = check_issue_body.load_forms(REPO_ROOT / "templates" / "en" / "ISSUE_TEMPLATE")
        self.assertGreaterEqual(len(forms), 6)
        valid_body = """### Background

OSS repos need English issue templates.

### Proposal

Add templates/en/ISSUE_TEMPLATE/*.yml.

### Acceptance Criteria

- [ ] English feature form passes check-issue-body
"""
        res = check_issue_body.check(valid_body, forms, issue_type="Feature")
        self.assertTrue(res["ok"], res["problems"])

        missing_body = "### Background\n\nOnly background.\n"
        bad = check_issue_body.check(missing_body, forms, issue_type="Feature")
        self.assertFalse(bad["ok"])

if __name__ == "__main__":
    unittest.main()
