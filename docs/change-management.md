# 変更管理と公開

メンテナーと開発作業者が、Issue の確認、実装、検証、公開の順に参照する文書です。通常の品質確認と公開の有無は別に判断します。

## Docker Hub の公開先

公開先は `mizucopo/ai-usage-exporter`、ログイン名は `mizucopo` です。採番元は Cargo.toml の package.version です。公開の権限設定、`DOCKERHUB_TOKEN`、採番・復旧の詳細は「採番・公開」を参照してください。

## 文書索引

- [Issue の運用と着手条件](agents/issue-tracker.md)
  - [Issue と PR のラベル](agents/triage-labels.md)
- [エージェントの作業指針](../AGENTS.md)
  - [用語と設計資料の扱い](agents/domain.md)
  - [README と詳細文書の書き方](agents/readme.md)
  - [Codex スキルの選び方](agents/skills.md)
- [PR の進め方とリリース分類](../CONTRIBUTING.md)
  - [コミット](agents/commits.md)
  - [既存コミットからの PR 作成](agents/create-pr.md)
  - [必須 CI と Codex レビュー](agents/codex-review.md)
  - [PR 本文のひな形](../.github/pull_request_template.md)
- [採番・公開](release.md)
