# ネイティブ PR 検証

`use_gh_actions_native_pr=true` で既存の Linux 品質ジョブに
`native-pr-checks` のマトリクスを追加します。PR と手動実行に対応し、
読み取り権限のみで動作します。Release・タグ・レジストリは更新しません。

対象は `rust_release_targets` です。Linux x64 が初期値です。必要に応じて
Windows x64 / ARM64、macOS ARM64 を選びます。Release を有効にしている
場合は `.github/release.json` の Rust の配布対象と一致させ、同じ
ステージング処理・起動引数を使います。対象を変える場合は
`copier update --trust --defaults --vcs-ref HEAD` で回答を変更します。

コミット済みの `Cargo.lock` を使い、選択した runner 上で
`cargo build --release --locked`、ZIP/tar の作成、展開・起動と
SHA-256 検証を行います。実行可能ファイルがないライブラリでは
manifest のみを保持します。成果物は検証用 artifact としてのみ保存します。

## 製品固有の拡張

`use_native_pr_hook=true` を選んだ場合のみ、プロジェクトが所有する
`scripts/native-pr-hook.sh` を `before` と `after` 引数で各1回実行します。
LF 改行を使い、Git for Windows の Bash でも実行できるようにします。共通の runner 準備・
検査・検証 artifact の処理は workflow に残し、FFmpeg、ライセンス確認、
診断および追加データなど製品固有の処理を hook に入れます。
`NATIVE_PR_TARGET`、Rust の `after` では `NATIVE_PR_ARTIFACT_DIR` が参照できます。
いずれかの hook の失敗も CI を失敗させます。
認証情報、公開、production リソースへの書き込みを hook に含めません。

## 既存 PR CI から移行

1. 現行の検査・必須チェック名と固有の配布要件を記録します。
2. 分離ブランチで Copier を更新し、必要なオプションだけ有効にします。
   既存の `rust-quality-checks` / `tauri-quality-checks` ジョブ名は変わりません。
3. ネイティブ runner の実行結果を確認し、旧ワークフローと同じ検証範囲を
   確認してから重複を削除します。旧ネイティブジョブを必須チェックとして
   登録済みなら、先にマトリクス展開後の新しいチェック名を確認し、
   プロジェクトの管理者がブランチ保護を移行します。
   Copier はブランチ保護を変更しません。
