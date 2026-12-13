# Docker のビルド入力

ルートの `.dockerignore` はすべての Docker プロジェクトで同じです。Copier で更新し、共通ポリシーで差分を検査します。ローカルの許可ルールや優先される `Dockerfile.dockerignore` は追加しないでください。

## 共通の配置

最初に全ファイルを除外し、次の入力だけを許可します。

- ルートの `Dockerfile`、`README.md`、Rust と Python のマニフェスト、ロックファイル、ツールチェーン設定。
- `src/` 以下の `.rs`、`.py`、`.sh`。起動用のシェルスクリプトもここに配置します。
- `tests/` 直下の Rust テストと `tests/fixtures/public/` 以下の公開用テストデータ。実際の認証情報や業務データを入れないでください。

末尾で `.git`、`.env`、`.env.*`、Python のキャッシュ、仮想環境を除外します。Dockerfile ではステージごとに必要なファイルを明示してコピーし、テストデータを実行用イメージに入れないでください。

## 移行と検査

旧版で追加した入力は共通の配置に移し、Dockerfile、テスト、パスを参照する手順を合わせて更新します。ルートのコンテキストは `.` を使用します。共通設定にない入力が必要なら repo-template 側のルールとテストを更新してください。

`docker buildx build --check .` と実ビルドを行い、テストステージがある場合は `docker buildx build --target test .` も確認してください。

## Docker PR 検証

- `docker_quality_targets` が空なら Ubuntu の単一ジョブです。`amd64`、`arm64-native`、`arm64-qemu` を選ぶと対象別に実行し、`docker-quality-checks` で全件の成功を確認します。ARM64 は native または QEMU の一方を選びます。標準 Docker Release の公開アーキテクチャも同じ設定で決まります。
- Dockerfile に `test` ステージがあればそれを build し、ローカルの `DOCKER_TEST_IMAGE` として読み込みます。通常の runtime image は別に build されます。既定の Dockerfile/context と `.dockerignore` を両方で使います。
- PR と標準 Docker Release は `bash tests/docker_smoke.sh IMAGE` を自動実行します。スクリプトがない場合は省略します。スクリプト内では `docker run --rm --network none "$1" ...` を使い、失敗を呼び出し元に返してください。PR で検査対象を指定すると `DOCKER_DEFAULT_PLATFORM` に対象が入ります。
- 製品が所有する `.github/scripts/docker-quality-hook.sh` があれば repository root から `before`（10 分）、`after`（10 分）、`cleanup`（5 分）の順に呼びます。最初の2段階は成功時のみ、cleanup は checkout 後なら失敗時も実行します。未使用の phase は成功で戻し、cleanup は何度呼んでも安全にします。
- hook は `DOCKERFILE_PATH`、`DOCKER_BUILD_CONTEXT`、`LOCAL_IMAGE`、選択時の `DOCKER_QUALITY_PLATFORM`、`DOCKER_TEST_IMAGE` を使えます。製品の UID/GID や /health、cache 権限、ポート等の検証はここに置きます。読み取り専用 PR job で公開や認証を行わず、新規 clone から hook を実行して失敗時もリソースが残らないことを確認します。

## 任意の Docker Release 検証

- `tests/docker_release_checks.sh` があると、採番コミットを読み取り専用ジョブで検証します。

- 追加の検証は `tests/docker_smoke.sh` に置きます。引数は検証済みのローカルイメージ名 `release-check` です。公開やログインは行わず、必要なネットワーク分離をそのテストで明示します。
- Rust の Docker 公開では Clippy・テスト・リリースビルドに `--locked` を付けます。`tests/release_smoke.py` があれば、ネイティブ PR と公開で作成済みのアーカイブを検証します。
