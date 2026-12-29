# ci

Hyd3-14 のリポジトリ横断で使う GitHub Actions の composite action・reusable workflow 置き場。

呼び出し側の repo には薄い caller workflow だけを置き、実行の実体はここに集約する。更新は、呼び出し側が `uses:` の ref を上げたときにだけ伝わる。

## 使い方

```yaml
name: PR Writing Check

on:
  pull_request:
    types: [opened, edited, reopened, synchronize]

permissions: {}

jobs:
  check:
    uses: Hyd3-14/ci/.github/workflows/pr-writing-check.yml@<commit-sha>
    permissions:
      contents: read
```

ref はタグではなく commit sha で固定する。

## Workflow 一覧

| Workflow | 内容 |
| --- | --- |
| `dependency-review.yml` | PRの依存変更レビュー（actions/dependency-review-action）。private repoでは変数 `ENABLE_DEPENDENCY_REVIEW=true` のときだけ動く。`continue_on_error` input（既定 `true`）で、レビューが実行できない場合や問題を検出した場合に workflow を失敗させるかを切り替えられる。従来どおり常に成功扱いにする場合は既定のまま、必須チェックとして失敗させたい場合は `false` を渡す |
| `secret-scan.yml` | gitleaks によるシークレット走査。呼び出し側に `.gitleaks.toml` がある場合だけ `GITLEAKS_CONFIG=.gitleaks.toml` を渡し、無い場合は gitleaks 既定ルールで動く。self-hosted runner 等の repo 固有の事情がある場合は使わない |
| `dependabot-triage.yml` | Dependabot PR への更新種別ラベル付けと、auto-merge 可否チェックの記録。ラベルは input で差し替え可能。`allow_major: true` で major 更新も auto-merge の対象にする（既定は `false`）。このとき major 更新には `labels_major`（人のレビュー用）ではなく `labels_minor` を付ける。新規リポジトリは共有 Renovate プリセットを推奨し、この workflow は既存 3 リポジトリの移行完了までのレガシーとして維持する |
| `dependabot-automerge.yml` | 条件を満たした Dependabot の minor／patch 更新に auto-merge を有効化する。必須チェック名は input で差し替え可能。`allow_major: true` で major 更新も対象にする（既定は `false`）。triage と必ず同じ値にそろえる。実質の切替点は triage 側の eligibility check で、automerge 側は `pull_request_target` 経路だけを制御する。triage が `false` のまま automerge だけ `true` にしても major は merge されないが、triage が `true` で automerge が `false` だと、`workflow_run` 経路で major が merge される。新規リポジトリは共有 Renovate プリセットを推奨し、この workflow は既存 3 リポジトリの移行完了までのレガシーとして維持する |
| `github-actions-static-checks.yml` | arbitre（旧 jactionlint）、zizmor、pinact による workflow の静的チェックを 1 job（`static-checks`）で直列実行する reusable workflow。実体は composite action `actions/github-actions-static-checks` に委譲する。既存 caller の後方互換（4 job → 2 job）として維持しており、新規・移行 caller は集約 job 不要で 1 job（1 分課金）に収まる composite action 方式を推奨する。self-hosted runner 等の repo 固有の事情がある場合は使わない |
| `pr-writing-check.yml` | PR タイトル（Conventional Commits + 日本語要約）と PR 本文（6 見出し・非空・`diff` ファイル木の罫線必須と実変更ファイル網羅・3 列完了条件表・廃止した `## 画面の変更` の拒否）の検査。チェッカー本体は `scripts/check-pr-title` / `scripts/check-pr-body` を `job.workflow_repository` / `job.workflow_sha` で checkout して実行する（同一リポジトリからのローカル参照では checkout 済みのファイルを使う）。`git diff --name-only` が取得できた場合は `--changed-files-file` でディレクトリ丸め省略や記載漏れも検出する（取得失敗時は警告してフォールバック）。`check_title` / `check_body` / `template_path` / `only_actor` は input で差し替え可能。呼び出し側にテンプレートがなければ `Hyd3-14/ci` の既定テンプレートを使う。廃止した `pr-tree-check.yml` のファイルツリー検査はこの workflow に統合済み |
| `issue-writing-check.yml` | Issue 本文と Issue Form 必須項目の突き合わせ検査。チェッカー本体は `scripts/check-issue-body` を `job.workflow_repository` / `job.workflow_sha` で checkout して実行する（同一リポジトリからのローカル参照では checkout 済みのファイルを使う）。`GITHUB_EVENT_PATH` から本文・Issue Type・ラベルを安全に読み取る。`template_dir` / `only_actor` は input で差し替え可能。`only_actor` に login を指定するとその利用者が起票した Issue だけを検査する（未指定・空文字は全 Issue を検査）。呼び出し側に Form がなければ `Hyd3-14/ci` の既定 Form を使う |

`Hyd3-14/ci` 自身の PR・push・Issue は `ci-self-checks.yml` と `issue-self-check.yml` からローカルの composite action・reusable workflow を参照して自動検査する。

## Composite Action 一覧

| Action | 内容 |
| --- | --- |
| `actions/github-actions-static-checks` | arbitre（旧 jactionlint フォールバック付き）、zizmor（`v1.33.1`）、pinact（`v5.0.2`）を 1 job 内で直列実行する composite action。呼び出し元の 1 job（`name: GitHub Actions Static Checks`）から直接呼べるため集約 job が不要になり、ジョブ単位の 1 分未満切り上げ課金を 4 job（4 分）から 1 job（1 分、最大 75% 削減）へ抑えられる。arbitre の版と shellcheck は呼び出し側の `mise.toml` / `mise.lock` を基準とし、すでに `PATH` に揃っていれば `mise-action` の再インストールを省略する。設定は呼び出し側の `.github/arbitre.yaml` / `.github/arbitre.yml` / `.github/jactionlint.yaml` / `.github/jactionlint.yml` を優先し、いずれも無ければ action 自身の同梱ファイル（`.github/arbitre.yaml`）を直接参照するため追加の `actions/checkout` は不要。`token` / `run_arbitre` / `run_zizmor` / `run_pinact` / `skip_when_unchanged` を input で指定できる |

### GitHub Actions Static Checks の呼び出し例（推奨: Composite Action 方式）

新規・移行 caller では、1 job で完結する composite action 方式を使う。

```yaml
name: GitHub Actions Static Checks

on:
  pull_request:
    types: [opened, reopened, synchronize]
  push:
    branches:
      - main

permissions: {}

jobs:
  github-actions-static-checks:
    name: GitHub Actions Static Checks
    runs-on: ${{ vars.CI_RUNNER || 'ubuntu-latest' }}
    timeout-minutes: 15
    permissions:
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Run GitHub Actions static checks
        uses: Hyd3-14/ci/actions/github-actions-static-checks@<commit-sha>
```

PR で `.github/`・`mise.toml` / `.mise.toml`・`mise.lock`・`action.yml` / `action.yaml`・`zizmor.yml` / `zizmor.yaml`・`pinact.yml` / `pinact.yaml` / `.pinact.yml` / `.pinact.yaml` に変更がないときに 3 チェックを高速スキップし、Ruleset の必須チェックを成功終了させる場合は、`actions/checkout` に `fetch-depth: 0` を付けたうえで `skip_when_unchanged: 'true'` を指定する（浅いクローン等で差分を取得できない場合は安全側として全チェックを実行する）。

```yaml
    steps:
      - name: Checkout
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Run GitHub Actions static checks
        uses: Hyd3-14/ci/actions/github-actions-static-checks@<commit-sha>
        with:
          skip_when_unchanged: "true"
```

既存の reusable workflow（`.github/workflows/github-actions-static-checks.yml`）も内部を 1 job（`static-checks`）へ統合して後方互換を維持しているため、呼び出し側の workflow 構造を変えずに pinned SHA を更新するだけで 4 job から 2 job（呼び出し側の集約 job 込み）へ削減される。

### PR / Issue Writing Check の呼び出し例

PR 側（`.github/workflows/pr-writing-check.yml`）:

```yaml
name: PR Writing Check
on:
  pull_request:
    types: [opened, edited, reopened, synchronize]
permissions: {}
jobs:
  check:
    uses: Hyd3-14/ci/.github/workflows/pr-writing-check.yml@<commit-sha>
    permissions:
      contents: read
```

個人 Private repo では呼び出し元リポジトリの `.github/pull_request_template.md` を廃止しても、`Hyd3-14/ci` の既定テンプレート（`.github/pull_request_template.md`）へ自動でフォールバックする。

公開 OSS で外部コントリビュータの PR を弾かずに、自分と Agent の PR だけを厳格検査する場合は `only_actor` を指定する（未指定・空文字なら全 PR を検査する）。

```yaml
jobs:
  check:
    uses: Hyd3-14/ci/.github/workflows/pr-writing-check.yml@<commit-sha>
    with:
      only_actor: Hyd3-14
    permissions:
      contents: read
```

Issue 側（`.github/workflows/issue-writing-check.yml`）:

ラベル付与・解除ごとの不要な 1 分課金を避けるため、トリガーには `labeled`・`unlabeled` を含めない。

```yaml
name: Issue Writing Check
on:
  issues:
    types: [opened, edited, reopened, typed, untyped]
permissions: {}
jobs:
  check:
    uses: Hyd3-14/ci/.github/workflows/issue-writing-check.yml@<commit-sha>
    permissions:
      contents: read
```

公開 OSS で外部コントリビュータの Issue を弾かずに、自分と Agent の Issue だけを厳格検査する場合は `only_actor` を指定する（未指定・空文字なら全 Issue を検査する）。

```yaml
jobs:
  check:
    uses: Hyd3-14/ci/.github/workflows/issue-writing-check.yml@<commit-sha>
    with:
      only_actor: Hyd3-14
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

`github>Hyd3-14/ci` はこのリポジトリが Public であることを前提に、ルートの `default.json` を参照する。`minor` / `patch` / `digest` は必須チェックを含む全 status check の通過後に自動マージし、`major` は別 PR に分離してレビューする。`vite-plus` は設定差分の確認が必要なため自動マージせず、workflow 内の `jdx/mise` のバージョンピン（`uses-with`）は Renovate の対象外にする。PR には `area: dependency` ラベルを付ける。新規リポジトリの依存更新は Dependabot ではなくこのプリセットに寄せ、既存の `dependabot-triage.yml` / `dependabot-automerge.yml` は移行完了までのレガシーとして残す。

## Runner の切り替え

全 workflow の `runs-on` は呼び出し側 repo の変数 `CI_RUNNER` を参照する（`vars.CI_RUNNER || 'ubuntu-latest'`）。呼び出し側で `CI_RUNNER` を設定すれば、その repo の reusable job だけが指定した runner（例: Sengi の `sengi-basic-2-ubuntu-2404`）で動き、未設定の repo は従来どおり `ubuntu-latest` で動く。`dependency-review.yml` が `ENABLE_DEPENDENCY_REVIEW` を呼び出し側の変数で読むのと同じ方式。
