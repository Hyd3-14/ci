from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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
        for author in ("dependabot[bot]", "release-please[bot]", "github-actions[bot]", "renovate[bot]", "app/renovate"):
            result = check_pr_body.check(broken, TEMPLATE, author=author)
            self.assertTrue(result["skipped"], author)
            self.assertTrue(result["ok"], author)
        result = check_pr_body.check(broken, TEMPLATE, author="someone", base_ref="production")
        self.assertTrue(result["skipped"])

    def test_テンプレートから必須見出しを抽出する(self) -> None:
        self.assertEqual(len(check_pr_body.extract_template_headings(TEMPLATE)), 6)

    def test_repo_pr_treeの単一ファイルは通過する(self) -> None:
        tree = """```diff
+README.md  # +12 新規。手順を追記する
```"""
        body = VALID_BODY.replace(VALID_CHANGES, tree)
        self.assertTrue(check_pr_body.check(body, TEMPLATE)["ok"])
        result = check_pr_body.check(body, TEMPLATE, changed_files=["README.md"])
        self.assertTrue(result["ok"], result["problems"])

    def test_repo_pr_treeの複数ファイルと畳み込みディレクトリと混在ステータスは通過する(self) -> None:
        actual_tree = """```diff
 README.md                              # +4 -1 変更。説明を足す
 .github/
 └── workflows/
     └── pr-writing-check.yml           # +20 -2 変更。差分配線を追加する
 docs/
+├── operations/
+│   └── runbook.md                     # +30 新規。運用手順を足す
-└── a/b/c/
-    └── old.txt                        # +0 -5 削除。旧手順を消す
```"""
        expected = [
            "README.md",
            ".github/workflows/pr-writing-check.yml",
            "docs/operations/runbook.md",
            "docs/a/b/c/old.txt",
        ]
        body = VALID_BODY.replace(VALID_CHANGES, actual_tree)
        res_without = check_pr_body.check(body, TEMPLATE)
        self.assertTrue(res_without["ok"], res_without["problems"])
        res_with = check_pr_body.check(body, TEMPLATE, changed_files=expected)
        self.assertTrue(res_with["ok"], res_with["problems"])

    def test_repo_pr_treeのルート直下複数ファイルは罫線なしでも通過する(self) -> None:
        tree = """```diff
+a.txt  # +1 新規。追加する
-b.txt  # +0 -1 削除。消す
```"""
        body = VALID_BODY.replace(VALID_CHANGES, tree)
        result = check_pr_body.check(body, TEMPLATE, changed_files=["a.txt", "b.txt"])
        self.assertTrue(result["ok"], result["problems"])

    def test_eliss163のスペースのみアドリブ木を拒否する(self) -> None:
        adlib = """```diff
 .github/
-   ISSUE_TEMPLATE/      # (+0 -363) 廃止したテンプレートを削除
-   workflows/ci.yml     # (+1 -1) ワークフローを更新
```"""
        body = VALID_BODY.replace(VALID_CHANGES, adlib)
        problems_no_list = check_pr_body.validate_body(body, TEMPLATE)
        self.assertTrue(any("ツリー罫線" in p for p in problems_no_list), problems_no_list)
        problems_with_list = check_pr_body.validate_body(
            body,
            TEMPLATE,
            changed_files=[".github/ISSUE_TEMPLATE/bug.yml", ".github/workflows/ci.yml"],
        )
        self.assertTrue(any("ツリー罫線" in p for p in problems_with_list), problems_with_list)
        self.assertTrue(any("記載漏れ" in p for p in problems_with_list), problems_with_list)

    def test_ディレクトリ丸め省略で実ファイル欠落を検出する(self) -> None:
        omitted = """```diff
 .github/
-├── ISSUE_TEMPLATE/     # +0 -363 削除。廃止テンプレート
 └── workflows/
     └── ci.yml          # +1 -1 変更。更新
```"""
        body = VALID_BODY.replace(VALID_CHANGES, omitted)
        # --changed-files-file 未指定時は従来通り通過
        self.assertTrue(check_pr_body.check(body, TEMPLATE)["ok"])
        # 指定時は実ファイルの記載漏れを検出
        problems = check_pr_body.validate_body(
            body,
            TEMPLATE,
            changed_files=[".github/ISSUE_TEMPLATE/bug.yml", ".github/workflows/ci.yml"],
        )
        self.assertTrue(
            any("記載漏れ" in p and ".github/ISSUE_TEMPLATE/bug.yml" in p for p in problems),
            problems,
        )

    def test_changed_files_fileをCLIと環境変数で渡せる(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".txt", delete=False) as tmp:
            tmp.write("scripts/check-pr-body\nscripts/repo-pr\nscripts/missing.py\n")
            list_path = Path(tmp.name)
        try:
            rc_cli = check_pr_body.main([
                "--body", VALID_BODY,
                "--template", str(REPO_ROOT / ".github" / "pull_request_template.md"),
                "--changed-files-file", str(list_path),
            ])
            self.assertEqual(rc_cli, 1)
            with mock.patch.dict(os.environ, {"PR_CHANGED_FILES_FILE": str(list_path)}):
                rc_env = check_pr_body.main([
                    "--body", VALID_BODY,
                    "--template", str(REPO_ROOT / ".github" / "pull_request_template.md"),
                ])
            self.assertEqual(rc_env, 1)
        finally:
            list_path.unlink(missing_ok=True)

    def test_1ファイルPRはdiffツリーなしでも通過する(self) -> None:
        body_without_tree = VALID_BODY.replace(f"{VALID_CHANGES}\n\n", "")
        result = check_pr_body.check(body_without_tree, TEMPLATE, changed_files=["README.md"])
        self.assertTrue(result["ok"], result["problems"])

        result_two = check_pr_body.check(body_without_tree, TEMPLATE, changed_files=["README.md", "scripts/check-pr-body"])
        self.assertFalse(result_two["ok"])
        self.assertTrue(any("ファイルツリーがありません" in p for p in result_two["problems"]), result_two["problems"])

    def test_Mのみ2ファイルのrepo_pr_tree出力は通過する(self) -> None:
        m_only_tree = """```diff
 agent-skills/
 ├── registry.md        # +5 -5 変更。索引を更新する
 └── skills.lock.json   # +32 -32 変更。lockを更新する
```"""
        body = VALID_BODY.replace(VALID_CHANGES, m_only_tree)
        self.assertTrue(check_pr_body.check(body, TEMPLATE)["ok"])
        result = check_pr_body.check(
            body,
            TEMPLATE,
            changed_files=["agent-skills/registry.md", "agent-skills/skills.lock.json"],
        )
        self.assertTrue(result["ok"], result["problems"])

        plain_flat = VALID_BODY.replace(
            VALID_CHANGES,
            "```diff\n agent-skills/\n ├── registry.md\n └── skills.lock.json\n```",
        )
        problems = check_pr_body.validate_body(
            plain_flat,
            TEMPLATE,
            changed_files=["agent-skills/registry.md", "agent-skills/skills.lock.json"],
        )
        self.assertTrue(any("+ / -" in p for p in problems), problems)


    def test_英語テンプレートの正規本文と未記入を検証できる(self) -> None:
        en_template = (REPO_ROOT / "templates" / "en" / "pull_request_template.md").read_text(encoding="utf-8")
        valid_body = """## ELI5 (Impact on Users)

Target: Developers

OSS repositories can validate English PR templates automatically.

## Related Issues

None

## Summary & Design Decisions

Add English template support to check-pr-body.

## Changes

- Add English PR template

## Verification

- Automated: python3 -m unittest discover -s scripts/tests
- Manual: None
- Unconfirmed: None

## Notes & Residual Risks

Revertable: Yes

Impact scope: OSS repositories using default_language: en
"""
        ok_res = check_pr_body.check(valid_body, en_template)
        self.assertTrue(ok_res["ok"], ok_res["problems"])

        bad_body = valid_body.replace("Target: Developers", "Target:")
        bad_res = check_pr_body.check(bad_body, en_template)
        self.assertFalse(bad_res["ok"])

if __name__ == "__main__":
    unittest.main()
