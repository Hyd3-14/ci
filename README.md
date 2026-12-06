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
| `dependabot-automerge.yml` | 条件を満たした Dependabot の minor／patch 更新に auto-merge を有効化する。必須チェック名は input で差し替え可能。`allow_major: true` で major 更新も対象にする（既定は `false`）。triage と同じ値にそろえる。triage 側が `false` のまま automerge 側だけ `true` にしても、eligibility check が付かないので major は merge されない |
