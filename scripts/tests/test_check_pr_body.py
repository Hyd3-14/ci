from __future__ import annotations

import unittest
from pathlib import Path

from helpers import load_script

check_pr_body = load_script("check-pr-body")

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = (REPO_ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")

VALID_CHANGES = """```diff
 scripts/
+├── check-pr-body                # +120 新規。書式検査を追加する
 └── repo-pr                      # +40 -2 変更。ツリー生成を直す
```"""

VALID_BODY = f"""## ELI5（利用者への変化）

対象: 開発者

書式逸脱をCIで検出できるようになる。

## 関連Issue

closes #103

## 概要・設計判断

Python標準ライブラリで検査する。

## 変更点

{VALID_CHANGES}

- 検査を追加する

## 検証結果

- 自動: mise run validate
- 手動: なし
- 未確認: なし

| 完了条件 | 結果 | 根拠・証跡 |
| --- | --- | --- |
| 無印diffを検出する | 通過 | unittest |

## 補足・残リスク

取り消せるか: 戻せる（revertで戻る）

影響範囲: Issue・PR作成フロー
"""


class CheckPrBodyTest(unittest.TestCase):
    def test_正規の本文は通過する(self) -> None:
        result = check_pr_body.check(VALID_BODY, TEMPLATE)
        self.assertTrue(result["ok"], result["problems"])

    def test_必須見出しの欠落を検出する(self) -> None:
        body = VALID_BODY.replace("## 概要・設計判断\n\nPython標準ライブラリで検査する。\n\n", "")
        problems = check_pr_body.validate_body(body, TEMPLATE)
        self.assertTrue(any("概要・設計判断" in p for p in problems), problems)

    def test_廃止した画面の変更節を検出する(self) -> None:
        body = VALID_BODY.replace("## 検証結果", "## 画面の変更\n\nなし\n\n## 検証結果")
        problems = check_pr_body.validate_body(body, TEMPLATE)
        self.assertTrue(any("廃止" in p and "画面の変更" in p for p in problems), problems)

    def test_空セクションとコメントだけのセクションを検出する(self) -> None:
        body = VALID_BODY.replace("Python標準ライブラリで検査する。", "<!-- 書くこと -->")
        problems = check_pr_body.validate_body(body, TEMPLATE)
        self.assertTrue(any("概要・設計判断" in p for p in problems), problems)

    def test_未記入プレースホルダーを検出する(self) -> None:
        body = VALID_BODY.replace("対象: 開発者", "対象:")
        problems = check_pr_body.validate_body(body, TEMPLATE)
        self.assertTrue(any("対象:" in p for p in problems), problems)
        body2 = VALID_BODY.replace("closes #103", "closes #")
        problems2 = check_pr_body.validate_body(body2, TEMPLATE)
        self.assertTrue(any("closes" in p for p in problems2), problems2)

    def test_無印diffブロックを拒否する(self) -> None:
        flat = VALID_BODY.replace(VALID_CHANGES, "```diff\n scripts/\n ├── check-pr-body\n └── repo-pr\n```")
        problems = check_pr_body.validate_body(flat, TEMPLATE)
        self.assertTrue(any("+ / -" in p for p in problems), problems)

    def test_非diffブロックのファイル木を拒否する(self) -> None:
        flat = VALID_BODY.replace(VALID_CHANGES, "```text\n├── scripts/check-pr-body\n└── scripts/repo-pr\n```")
        problems = check_pr_body.validate_body(flat, TEMPLATE)
        self.assertTrue(any("非diff" in p for p in problems), problems)

    def test_完了条件表が2列なら検出する(self) -> None:
        body = VALID_BODY.replace(
            "| 完了条件 | 結果 | 根拠・証跡 |\n| --- | --- | --- |\n| 無印diffを検出する | 通過 | unittest |",
            "| 完了条件 | 結果 |\n| --- | --- |\n| 無印diffを検出する | 通過 |",
        )
        problems = check_pr_body.validate_body(body, TEMPLATE)
        self.assertTrue(any("3列" in p for p in problems), problems)

    def test_完了条件表の空セルを検出する(self) -> None:
        body = VALID_BODY.replace("| 無印diffを検出する | 通過 | unittest |", "| 無印diffを検出する |  | unittest |")
        problems = check_pr_body.validate_body(body, TEMPLATE)
        self.assertTrue(any("3列とも" in p for p in problems), problems)

    def test_botとproduction宛はスキップする(self) -> None:
        broken = "本文だけ"
        for author in ("dependabot[bot]", "release-please[bot]", "github-actions[bot]", "renovate[bot]"):
            result = check_pr_body.check(broken, TEMPLATE, author=author)
            self.assertTrue(result["skipped"], author)
            self.assertTrue(result["ok"], author)
        result = check_pr_body.check(broken, TEMPLATE, author="someone", base_ref="production")
        self.assertTrue(result["skipped"])

    def test_テンプレートから必須見出しを抽出する(self) -> None:
        self.assertEqual(len(check_pr_body.extract_template_headings(TEMPLATE)), 6)


if __name__ == "__main__":
    unittest.main()
