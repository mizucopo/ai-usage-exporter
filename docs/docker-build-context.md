# Docker build context

`.dockerignore` は `**` で全入力を除外し、`Dockerfile` と選択した言語の通常 build 入力だけを許可します。Rust は `Cargo.toml`・`Cargo.lock`・`rust-toolchain.toml`・`src/`、Python は `pyproject.toml`・`uv.lock`・`.python-version`・`src/` を許可し、併用時は両方を含みます。`.git`・`.env`・Python cache・仮想環境は source 内でも除外します。root の Cargo `target/` は deny-all で除外し、`src/target/` 等の正当な source は保持します。Dockerfile は project が用意してください。

Python は uv でアプリケーションを editable install します。依存を先にキャッシュする場合は `uv sync --locked --no-dev --no-install-project` を実行し、`src/` をコピーした後に `uv sync --locked --no-dev` を実行してください。メタデータが参照する README や LICENSE、package data、追加のロックファイルなどは、実際に必要なパスだけを追加してください。

## Policy の配置

標準の PR と公開ビルドはリポジトリ直下の `Dockerfile` とコンテキスト `.` を使います。ルートの `.dockerignore` と同じ基準で追加のコンテキストも検査してください。

Dockerfile の隣に `<Dockerfile名>.dockerignore` がある場合は、context 直下の policy より優先されます。project が用意するこのファイルや Docker project hook の追加 context にも、deny-all と必要な入力の明示許可を適用して検証してください。配置と優先順位は [Docker の仕様](https://docs.docker.com/build/concepts/context/#dockerignore-files) を参照してください。

## Project 固有の入力

Dockerfile の `COPY`・`ADD` が必要とする入力は順序付きの Copier データ `docker_build_context_rules` として指定できます。既定の入力規則の後、秘密情報の除外規則の前に挿入するので、必要な入力だけを許可できます。既定値は空で、既存の出力を変更しません。ディレクトリは親も許可してください。独自 `build.rs`・workspace member・設定も同じ方法で追加できます。例えば Rust の test stage 用には次の規則を設定します。

```dockerignore
!tests/
tests/**
!tests/*.rs
!tests/fixtures/
tests/fixtures/**
!tests/fixtures/public-test-ca.pem
```

Docker の `!directory/` は子も許可するため、上の例は親を許可した直後に `directory/**` で子を再度除外し、必要なファイルだけを許可しています。fixture は確認した公開テスト用ファイルだけを指定します。全 project で `tests/**`・`tests/fixtures/**` を許可する既定値はありません。ディレクトリ全体が公開テスト用と確認できた project は、個別に `!tests/fixtures/**` を追加できます。不要な入力や秘密を含むディレクトリ全体を許可しないでください。

build context に含めても runtime image への包含は別です。Dockerfile の test stage だけに `COPY tests ./tests` し、runtime stage には必要な成果物だけをコピーしてください。

## Copier 更新

ルート の `.dockerignore` は Copier 管理のまま、project の追加を commit して clean な専用 branch で `copier update --trust --defaults --vcs-ref HEAD` を実行します。言語別入力や context policy を追加する更新と project の追記が競合する場合、Copier は両方を conflict marker 内に残します。既存の context 固有 policy がある場合も、template の言語別入力と必要な project 入力を残して marker を除去し、完全な差分を確認してください。`copier recopy` による上書きは使いません。

更新後は実際の build と、利用する test stage を検証します。allowlist 外の `.git`・`.env`・ローカル成果物・cache 等が context に入らず、必要な manifest・source・テスト入力だけが含まれることを確認してください。

## Docker PR 検証

- `docker_quality_targets` が空なら Ubuntu の単一ジョブです。`amd64`、`arm64-native`、`arm64-qemu` を選ぶと対象別に実行し、`docker-quality-checks` で全件の成功を確認します。ARM64 は native または QEMU の一方を選びます。
- Dockerfile に `test` ステージがあればそれを build し、ローカルの `DOCKER_TEST_IMAGE` として読み込みます。通常の runtime image は別に build されます。既定の Dockerfile/context と `.dockerignore` を両方で使います。
- PR と標準 Docker Release は `bash tests/docker_smoke.sh IMAGE` を自動実行します。スクリプトがない場合は省略します。スクリプト内では `docker run --rm --network none "$1" ...` を使い、失敗を呼び出し元に返してください。PR で検査対象を指定すると `DOCKER_DEFAULT_PLATFORM` に対象が入ります。
- 製品が所有する `.github/scripts/docker-quality-hook.sh` があれば repository root から `before`（10 分）、`after`（10 分）、`cleanup`（5 分）の順に呼びます。最初の2段階は成功時のみ、cleanup は checkout 後なら失敗時も実行します。未使用の phase は成功で戻し、cleanup は何度呼んでも安全にします。
- hook は `DOCKERFILE_PATH`、`DOCKER_BUILD_CONTEXT`、`LOCAL_IMAGE`、選択時の `DOCKER_QUALITY_PLATFORM`、`DOCKER_TEST_IMAGE` を使えます。製品の UID/GID や /health、cache 権限、ポート等の検証はここに置きます。読み取り専用 PR job で公開や認証を行わず、新規 clone から hook を実行して失敗時もリソースが残らないことを確認します。

## 任意の Docker Release 検証

- `tests/docker_release_checks.sh` があると、採番コミットを読み取り専用ジョブで検証します。

- 追加の検証は `tests/docker_smoke.sh` に置きます。引数は検証済みのローカルイメージ名 `release-check` です。公開やログインは行わず、必要なネットワーク分離をそのテストで明示します。
- Rust の Docker 公開では Clippy・テスト・リリースビルドに `--locked` を付けます。`tests/release_smoke.py` があれば、ネイティブ PR と公開で作成済みのアーカイブを検証します。
