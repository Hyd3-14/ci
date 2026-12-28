# ci

Hyd3-14 のリポジトリ横断で使う GitHub Actions の reusable workflow 置き場。

呼び出し側の repo には薄い caller workflow だけを置き、実行の実体はここに集約する。更新は、呼び出し側が `uses:` の ref を上げたときにだけ伝わる。

## 使い方

```yaml
name: PR Body Check

on:
  pull_request:
    types: [opened, edited, synchronize]

permissions:
  contents: read
  pull-requests: read

jobs:
  pr-tree:
    uses: Hyd3-14/ci/.github/workflows/pr-tree-check.yml@<commit-sha>
    permissions:
      contents: read
      pull-requests: read
```

ref はタグではなく commit sha で固定する。

## Workflow 一覧

| Workflow | 内容 |
| --- | --- |
| `pr-tree-check.yml` | PR本文のファイルツリーと実diffの突き合わせ。チェッカー本体は [Hyd3-14/skills](https://github.com/Hyd3-14/skills) の lean-pr に同梱されたものを使う。`only_actor` で指定 login の PR だけに限定できる（未指定・空文字は全 PR を検査） |
| `dependency-review.yml` | PRの依存変更レビュー（actions/dependency-review-action）。private repoでは変数 `ENABLE_DEPENDENCY_REVIEW=true` のときだけ動く |
| `secret-scan.yml` | gitleaks によるシークレット走査。self-hosted runner 等の repo 固有の事情がある場合は使わない |
| `dependabot-triage.yml` | Dependabot PR への更新種別ラベル付けと、auto-merge 可否チェックの記録。ラベルは input で差し替え可能。`allow_major: true` で major 更新も auto-merge の対象にする（既定は `false`）。このとき major 更新には `labels_major`（人のレビュー用）ではなく `labels_minor` を付ける |
| `dependabot-automerge.yml` | 条件を満たした Dependabot の minor／patch 更新に auto-merge を有効化する。必須チェック名は input で差し替え可能。`allow_major: true` で major 更新も対象にする（既定は `false`）。triage と必ず同じ値にそろえる。実質の切替点は triage 側の eligibility check で、automerge 側は `pull_request_target` 経路だけを制御する。triage が `false` のまま automerge だけ `true` にしても major は merge されないが、triage が `true` で automerge が `false` だと、`workflow_run` 経路で major が merge される |
| `github-actions-static-checks.yml` | jactionlint、zizmor、pinact による workflow の静的チェック。jactionlint の版と設定は呼び出し側の `mise.lock` と `.github/jactionlint.yaml` が正。集約 job「GitHub Actions Static Checks」は必須チェック名の完全一致が必要なため呼び出し側に置く。self-hosted runner 等の repo 固有の事情がある場合は使わない |
| `pr-writing-check.yml` | PR タイトル（Conventional Commits + 日本語要約）と PR 本文（6 見出し・非空・`diff` ファイル木の罫線必須と実変更ファイル網羅・3 列完了条件表・廃止した `## 画面の変更` の拒否）の検査。チェッカー本体は `scripts/check-pr-title` / `scripts/check-pr-body` を `job.workflow_repository` / `job.workflow_sha` で checkout して実行する。`git diff --name-only` が取得できた場合は `--changed-files-file` でディレクトリ丸め省略や記載漏れも検出する（取得失敗時は警告してフォールバック）。`check_title` / `check_body` / `template_path` / `only_actor` は input で差し替え可能。呼び出し側にテンプレートがなければ `Hyd3-14/ci` の既定テンプレートを使う |
| `issue-writing-check.yml` | Issue 本文と Issue Form 必須項目の突き合わせ検査。チェッカー本体は `scripts/check-issue-body` を `job.workflow_repository` / `job.workflow_sha` で checkout して実行する。`GITHUB_EVENT_PATH` から本文・Issue Type・ラベルを安全に読み取る。`template_dir` は input で差し替え可能で、呼び出し側に Form がなければ `Hyd3-14/ci` の既定 Form を使う |

### PR / Issue Writing Check の呼び出し例

PR 側（`.github/workflows/pr-writing-check.yml`）:

```yaml
name: PR writing check
on:
  pull_request:
    types: [opened, edited, reopened]
permissions: {}
jobs:
  check:
    uses: Hyd3-14/ci/.github/workflows/pr-writing-check.yml@<commit-sha>
    permissions:
      contents: read
```

個人 Private repo では呼び出し元リポジトリの `.github/pull_request_template.md` を廃止しても、`Hyd3-14/ci` の既定テンプレート（`.github/pull_request_template.md`）へ自動でフォールバックする。

公開 OSS で外部コントリビュータの PR を弾かずに、自分と Agent の PR だけを厳格検査する場合は `only_actor` を指定する（`pr-tree-check.yml` も同じ入力を受け付ける。未指定・空文字なら全 PR を検査する）。

```yaml
jobs:
  check:
    uses: Hyd3-14/ci/.github/workflows/pr-writing-check.yml@<commit-sha>
    with:
      only_actor: Hyd3-14
    permissions:
      contents: read
  pr-tree:
    uses: Hyd3-14/ci/.github/workflows/pr-tree-check.yml@<commit-sha>
    with:
      only_actor: Hyd3-14
    permissions:
      contents: read
      pull-requests: read
```

Issue 側（`.github/workflows/issue-writing-check.yml`）:

```yaml
name: Issue writing check
on:
  issues:
    types: [opened, edited, reopened, typed, untyped, labeled, unlabeled]
permissions: {}
jobs:
  check:
    uses: Hyd3-14/ci/.github/workflows/issue-writing-check.yml@<commit-sha>
    permissions:
      contents: read
```

## 共有 Renovate プリセット

ルートの `default.json` は、`Hyd3-14` の各リポジトリから `github>Hyd3-14/ci` で継承する Renovate の共有プリセット。リポジトリのルートに次の `renovate.json` を置くと、週次スケジュール（`Asia/Tokyo`、毎週月曜 9:00〜12:59）、公開後 7 日間の待機、エコシステム別のグルーピング、チェック通過後の自動マージを取り込める。

```json
{
  "extends": ["github>Hyd3-14/ci"]
}
```

`github>Hyd3-14/ci` はこのリポジトリが Public であることを前提に、ルートの `default.json` を参照する。`minor` / `patch` / `digest` は必須チェックを含む全 status check の通過後に自動マージし、`major` は別 PR に分離してレビューする。`vite-plus` は設定差分の確認が必要なため自動マージせず、workflow 内の `jdx/mise` のバージョンピン（`uses-with`）は Renovate の対象外にする。PR には `area: dependency` ラベルを付ける。

## Runner の切り替え

全 workflow の `runs-on` は呼び出し側 repo の変数 `CI_RUNNER` を参照する（`vars.CI_RUNNER || 'ubuntu-latest'`）。呼び出し側で `CI_RUNNER` を設定すれば、その repo の reusable job だけが指定した runner（例: Sengi の `sengi-basic-2-ubuntu-2404`）で動き、未設定の repo は従来どおり `ubuntu-latest` で動く。`dependency-review.yml` が `ENABLE_DEPENDENCY_REVIEW` を呼び出し側の変数で読むのと同じ方式。
