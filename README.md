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
| `pr-tree-check.yml` | PR本文のファイルツリーと実diffの突き合わせ。チェッカー本体は [Hyd3-14/skills](https://github.com/Hyd3-14/skills) の lean-pr に同梱されたものを使う |
| `dependency-review.yml` | PRの依存変更レビュー（actions/dependency-review-action）。private repoでは変数 `ENABLE_DEPENDENCY_REVIEW=true` のときだけ動く |
| `secret-scan.yml` | gitleaks によるシークレット走査。self-hosted runner 等の repo 固有の事情がある場合は使わない |
| `dependabot-triage.yml` | Dependabot PR への更新種別ラベル付けと、auto-merge 可否チェックの記録。ラベルは input で差し替え可能。`allow_major: true` で major 更新も auto-merge の対象にする（既定は `false`）。このとき major 更新には `labels_major`（人のレビュー用）ではなく `labels_minor` を付ける |
| `dependabot-automerge.yml` | 条件を満たした Dependabot の minor／patch 更新に auto-merge を有効化する。必須チェック名は input で差し替え可能。`allow_major: true` で major 更新も対象にする（既定は `false`）。triage と必ず同じ値にそろえる。実質の切替点は triage 側の eligibility check で、automerge 側は `pull_request_target` 経路だけを制御する。triage が `false` のまま automerge だけ `true` にしても major は merge されないが、triage が `true` で automerge が `false` だと、`workflow_run` 経路で major が merge される |
| `github-actions-static-checks.yml` | jactionlint、zizmor、pinact による workflow の静的チェック。jactionlint の版と設定は呼び出し側の `mise.lock` と `.github/jactionlint.yaml` が正。集約 job「GitHub Actions Static Checks」は必須チェック名の完全一致が必要なため呼び出し側に置く。self-hosted runner 等の repo 固有の事情がある場合は使わない |

## Runner の切り替え

全 workflow の `runs-on` は呼び出し側 repo の変数 `CI_RUNNER` を参照する（`vars.CI_RUNNER || 'ubuntu-latest'`）。呼び出し側で `CI_RUNNER` を設定すれば、その repo の reusable job だけが指定した runner（例: Sengi の `sengi-basic-2-ubuntu-2404`）で動き、未設定の repo は従来どおり `ubuntu-latest` で動く。`dependency-review.yml` が `ENABLE_DEPENDENCY_REVIEW` を呼び出し側の変数で読むのと同じ方式。
