# Rust・Tauri の共通品質・配布設定

## ルートの Rust 品質チェック

- `Cargo.lock` をコミットしてください。Linux で fmt と `--locked` 付きの Clippy・テストを実行します。
- `rust_quality_tools` で Linux のルート Rust 品質チェックに必要なツールを選びます。既定の `[]` ではインストール手順を生成しません。
  `ffmpeg` は FFmpeg と ffprobe、`imagemagick` は ImageMagick、`jq` は jq を用意します。複数使う場合は `rust_quality_tools: [ffmpeg, jq]` のように指定します。
- `tests/test_*.py` があれば Python 標準の unittest も実行します。アプリ向け Python 設定は不要です。
- Linux では `cargo build --release --locked` で Thin LTO と strip を使ったビルドも検証します。

## Rust CLI の配布検証

Linux x64、Windows x64・ARM64、macOS ARM64 の各ランナーでアーカイブを作成し、展開・起動を検証します。
製品固有の検証を追加するには `tests/release_smoke.py` を用意します。ネイティブ PR と公開の両方で、次の引数を渡して Python 3.14 で実行します。

```sh
python -I tests/release_smoke.py --target TARGET --output DIRECTORY --verify-existing
```

`DIRECTORY/TARGET/manifest.json` に記録されたアーカイブを再ビルドせず検証し、失敗時は非ゼロで終了してください。
スクリプトがある場合は PR で Cargo のバージョンを使い、Windows と macOS でも fmt・Clippy・テストを実行します。
