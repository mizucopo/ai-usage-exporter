# ネイティブ PR 検証

Linux 品質ジョブに加えて、対象 OS ごとに配布物を自動検証します。PR と手動実行に対応し、
読み取り権限のみで動作します。Release・タグ・レジストリは更新しません。

Linux x64、Windows x64・ARM64、macOS ARM64 の全4対象を検証します。
Release が有効な場合は `.github/release.json` の配布対象と照合し、同じステージング処理と起動引数を使います。
`tests/release_smoke.py` があれば、PR と公開で同じ[製品固有の検証](native-distribution-configuration.md)を行います。

コミット済みの `Cargo.lock` を使い、各 runner 上で
`cargo build --release --locked`、ZIP/tar の作成、展開・起動と
SHA-256 検証を行います。実行可能ファイルがないライブラリでは
manifest のみを保持します。成果物は検証用 artifact としてのみ保存します。

## 製品固有の拡張

プロジェクトに `scripts/native-pr-hook.sh` があると、各対象の検証で
`before` と `after` を引数に各1回実行します。
LF 改行を使い、Git for Windows の Bash でも実行できるようにします。共通の runner 準備・
検査・検証 artifact の処理は workflow に残し、FFmpeg、ライセンス確認、
診断および追加データなど製品固有の処理を hook に入れます。
`NATIVE_PR_TARGET`、Rust の `after` では `NATIVE_PR_ARTIFACT_DIR` が参照できます。
いずれかの hook の失敗も CI を失敗させます。
認証情報、公開、production リソースへの書き込みを hook に含めません。

## 既存 PR CI から移行

1. 現行の検査・必須チェック名と固有の配布要件を記録します。
2. 作業ブランチで Copier を更新し、対象 OS とフックの有無を確認します。
   既存の `rust-quality-checks` / `tauri-quality-checks` ジョブ名は変わりません。
3. ネイティブ runner の実行結果を確認し、旧ワークフローと同じ検証範囲を
   確認してから重複を削除します。旧ネイティブジョブを必須チェックとして
   登録済みなら、先にマトリクス展開後の新しいチェック名を確認し、
   プロジェクトの管理者がブランチ保護を移行します。
   Copier はブランチ保護を変更しません。
