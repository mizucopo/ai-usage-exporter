# 開発環境と品質チェック

```bash
cargo fmt --all --check
cargo clippy --locked --all-targets --all-features -- -D warnings
cargo test --locked --all-targets --all-features
cargo run --locked --bin ai-usage-exporter
```

ローカル実行には `PATH` 上の Codex CLI とログイン済みの `CODEX_HOME` が必要です。実装は `src/`、テストは `tests/` に配置します。

## Docker イメージのローカルビルド（開発・検証用）

ソースの変更を検証する場合は、リポジトリのルートで公開版と区別できる `:local` タグを付けてビルドします。

```bash
docker build --check .
docker build -t ai-usage-exporter:local .
```

Dockerfile は指定バージョンの Codex CLI の公式 Linux musl バイナリを SHA-256 で検証します。最終イメージは Alpine と Rust の実行バイナリ、Codex CLI、CA 証明書で構成します。

`Dockerfile`、`Cargo.toml` の依存関係、`Cargo.lock` はこのリポジトリで管理します。`.dockerignore` は Copier が管理します。Docker の `COPY` 対象を追加するときは、「Docker のビルド入力」に沿ってファイルを配置してください。許可範囲を広げる場合は、`repo-template` で共通ルールとビルドテストを更新し、`copier update` で取り込みます。

## 関連文書

- [用語と処理構成](../CONTEXT.md)
- [言語ツールと製品設定](language-configuration.md)
  - [Rust のセットアップと品質チェック](../.codex/languages/rust.md)
- [Docker のビルド入力](docker-build-context.md)
- [Rust の共通品質・配布設定](native-distribution-configuration.md)
  - [ネイティブ PR 検証](native-pr-checks.md)
- [セキュリティ検査](security-checks.md)
- [プロジェクト固有の指示](../.codex/project.md)
