# ai-usage-exporter

Codex の5時間・週間の利用制限について、残量とリセットまでの時間を Prometheus に公開する Rust のカスタムエクスポーターです。単一の ChatGPT アカウントを対象に、Codex CLI の `account/rateLimits/read` で取得した情報を `/metrics` から公開します。

## Docker で起動

[Docker Hub の公開イメージ](https://hub.docker.com/r/mizucopo/ai-usage-exporter) は `linux/amd64` と `linux/arm64` に対応し、Codex CLI を同梱しています。ソースの取得やビルドは不要です。

### 1. 公開イメージを取得

[最新安定版の GitHub Release](https://github.com/mizucopo/ai-usage-exporter/releases/latest) の **Docker Images** 欄で、`docker pull` に続く固定タグ付きのイメージ名を確認します。その値を `IMAGE` に設定し、通常起動まで同じシェルで実行してください。以下は `0.5.6` の例です。

```bash
IMAGE=mizucopo/ai-usage-exporter:0.5.6
docker pull "$IMAGE"
```

### 2. 初回認証

認証情報を保存する専用の永続ボリュームを作成します。ログインと通常起動では、同じユーザー（UID/GID `10001`）がこのボリュームを `CODEX_HOME`（`/var/lib/codex`）として使います。Codex CLI が認証情報をファイルに保存・更新できるよう、書き込み可能な状態で使ってください。

```bash
docker volume create ai-usage-exporter-codex
docker run --rm -it \
  -v ai-usage-exporter-codex:/var/lib/codex \
  --entrypoint codex "$IMAGE" \
  -c 'cli_auth_credentials_store="file"' login --device-auth
```

表示された案内に従ってブラウザーで ChatGPT アカウントにログインし、ターミナルで認証の完了を確認します。

### 3. 通常起動

次の例では、Docker ホストからのみアクセスできるようにポートを公開します。別のコンテナーから収集する場合は、Prometheus とエクスポーターを同じユーザー定義の Docker ネットワークに接続してください。

```bash
docker run -d --name ai-usage-exporter \
  -p 127.0.0.1:9173:9173 \
  -v ai-usage-exporter-codex:/var/lib/codex \
  "$IMAGE"
```

### 4. 利用制限の取得を確認

```bash
curl -fsS http://127.0.0.1:9173/metrics
```

出力に **`ai_usage_exporter_scrape_success 1.0`** があれば取得成功です。認証や通信に失敗しても HTTP は応答します。`ai_usage_exporter_scrape_success 0.0` の場合は `docker logs ai-usage-exporter` でエラーの分類を確認してください。

### 再認証

起動時の固定タグをコンテナーから取得し、エクスポーターを停止します。初回と同じボリュームを使って再度ログインしてください。

```bash
IMAGE=$(docker inspect --format '{{.Config.Image}}' ai-usage-exporter)
docker stop ai-usage-exporter
docker run --rm -it \
  -v ai-usage-exporter-codex:/var/lib/codex \
  --entrypoint codex "$IMAGE" \
  -c 'cli_auth_credentials_store="file"' login --device-auth
```

認証が完了したら `docker start ai-usage-exporter` で既存のコンテナーを起動し、手順4で再度確認します。

## バイナリで起動

[GitHub Releases](https://github.com/mizucopo/ai-usage-exporter/releases) で対象のリリースを開き、Assets から自分の OS / CPU に合う archive と、archive 名の末尾に `.sha256` が付いたファイルを取得します。ファイル名の `<tag>` は選んだリリースのタグに置き換えます。古いリリースでは、対応する archive や `.sha256` がない場合があります。

| OS / CPU | Archive | 実行ファイル |
| --- | --- | --- |
| Linux x86_64 (GNU) | `ai-usage-exporter-<tag>-linux-x86_64.tar.gz` | `ai-usage-exporter` |
| Windows x86_64 / x64 | `ai-usage-exporter-<tag>-windows-x86_64.zip` | `ai-usage-exporter.exe` |
| Windows ARM64 | `ai-usage-exporter-<tag>-windows-arm64.zip` | `ai-usage-exporter.exe` |
| macOS Apple Silicon / ARM64 | `ai-usage-exporter-<tag>-macos-arm64.tar.gz` | `ai-usage-exporter` |

Windows ZIP は exporter の `.exe`、Linux / macOS の tar.gz は実行ファイルを archive 直下に含みます。Codex CLI は同梱しません。[公式の導入手順](https://github.com/openai/codex#installation)に従って同じ OS / CPU の Codex CLI を別途用意し、`codex --version` が通る PATH に置きます。Windows は native `codex.exe` または公式 npm package の `codex.cmd` と、その package に含まれる native executable に対応します。任意の `.cmd` / PowerShell wrapper は使えません。公式 native archive を使う場合は、実行ファイルを `codex.exe` にリネームして PATH に配置します。

Windows の MSVC バイナリは `VCRUNTIME140.dll` を使用します。起動前に [Microsoft Visual C++ v14 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) の最新の対応 package が導入されていることを確認してください。exporter が x64 なら X64、ARM64 なら ARM64 を選びます。runtime は archive に同梱しません。`VCRUNTIME140.dll` が見つからない場合は、この package を別途導入します。

exporter は scrape 時に Codex の `app-server` を子プロセスとして起動し、認証の保存方式に `file` を指定します。CLI と exporter を同じユーザー・同じ書き込み可能な `CODEX_HOME` で実行し、開始前に Codex CLI でログインしてください。既に file 方式でログイン済みなら、その `CODEX_HOME` を使えます。keyring だけに認証が保存されている場合は、運用者が CLI の file 方式でログインを用意する必要があります。exporter 自身はログインを行いません。

Windows PowerShell の例

```powershell
$archive = 'ai-usage-exporter-<tag>-windows-x86_64.zip' # ARM64 は windows-arm64.zip
$expected = (Get-Content "$archive.sha256").Split(' ')[0]
if ((Get-FileHash $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) {
    throw 'SHA-256 mismatch'
}
Expand-Archive $archive -DestinationPath .\ai-usage-exporter
$env:CODEX_HOME = Join-Path $env:USERPROFILE '.codex-exporter'
# 初回のみ、表示された案内に従ってログイン
codex -c 'cli_auth_credentials_store="file"' login --device-auth
$env:AI_USAGE_EXPORTER_HOST = '127.0.0.1'
$env:AI_USAGE_EXPORTER_PORT = '9173'
.\ai-usage-exporter\ai-usage-exporter.exe --help
.\ai-usage-exporter\ai-usage-exporter.exe
# 別の PowerShell から: (Invoke-WebRequest http://127.0.0.1:9173/metrics).Content
```

macOS ARM64（Linux は archive 名と `sha256sum -c` に置換）:

```bash
archive='ai-usage-exporter-<tag>-macos-arm64.tar.gz'
shasum -a 256 -c "$archive.sha256"
mkdir -p ai-usage-exporter
tar -xzf "$archive" -C ai-usage-exporter
export CODEX_HOME="$HOME/.codex-exporter"
# 初回のみ、表示された案内に従ってログイン
codex -c 'cli_auth_credentials_store="file"' login --device-auth
export AI_USAGE_EXPORTER_HOST=127.0.0.1
export AI_USAGE_EXPORTER_PORT=9173
./ai-usage-exporter/ai-usage-exporter --help
./ai-usage-exporter/ai-usage-exporter
# 別の terminal から: curl http://127.0.0.1:9173/metrics
```

停止は起動した terminal で `Ctrl+C`（Windows は `Ctrl+Break` も対応）を使います。macOS / Linux は `SIGTERM` でも停止できます。実行中の scrape は取得タイムアウトまで待って子プロセスを回収し、終了します。設定の既定値・キャッシュ・Prometheus の仕様は Docker と共通で、下の環境変数表を参照してください。バイナリの署名・macOS notarization は提供していません。

起動引数は単独の `--help` / `-h`、または `--version` / `-V` のみ対応します。引数なしで通常起動します。未知のオプション・位置引数・余分な引数は、標準エラーに使い方を表示して終了コード `2` で終了し、サーバーを起動しません。ポートなどの設定は起動引数ではなく環境変数で指定してください。

PR CI は4対象の native runner で、mock CLI による通信・`/metrics`・キャッシュ・停止、および配布 archive の checksum・展開・起動を検証します。これは実アカウント・一般利用者の実機での確認とは別です。実認証・課金 API はテストで使用しません。

## 設定

環境変数で変更できます。

| 環境変数 | デフォルト | 内容 |
| --- | --- | --- |
| `AI_USAGE_EXPORTER_HOST` | `0.0.0.0` | HTTP 待受アドレス |
| `AI_USAGE_EXPORTER_PORT` | `9173` | HTTP ポート（1〜65535） |
| `AI_USAGE_EXPORTER_CACHE_TTL_SECONDS` | `300` | 取得結果のキャッシュ秒数（正の有限値） |
| `AI_USAGE_EXPORTER_FETCH_TIMEOUT_SECONDS` | `10` | Codex 起動・初期化・取得全体のタイムアウト秒数（正の有限値） |
| `CODEX_HOME` | Docker: `/var/lib/codex` | Codex CLI の認証情報などの保存先 |

例えばキャッシュを60秒に変更する場合、`docker run` に `-e AI_USAGE_EXPORTER_CACHE_TTL_SECONDS=60` を追加します。コンテナー内のポートを変更する場合は `-p` の転送先ポートも合わせてください。

初回 scrape で取得し、同時 scrape の取得処理は1回にまとめます。キャッシュは設定期間か次のリセット時刻の早い方で失効します。リセットまでの秒数は scrape ごとに現在時刻から再計算します。

認証・通信・応答解析の失敗時は、残量・リセットのメトリックスを公開せず、成功フラグを `0` にします。次の取得は設定したキャッシュ期間だけ待ちます。過去のリセット時刻を含む応答でも連続取得しません。

取得失敗時は標準エラーに `Codex quota fetch failed: <分類>` を1回出力します。分類は `process_start`（起動失敗）、`timeout`、`invalid_response`（不正な応答）、`request_rejected`、`request_failed`（その他の通信・処理失敗）です。利用枠データの解析失敗は `Codex quota parsing failed: <固定の理由>` で区別します。生の応答、子プロセスの stdout/stderr、認証情報、コマンド引数やパスは出力しません。成功時やキャッシュヒット時には失敗ログを出力しません。

## メトリックス

| メトリックス | 内容 |
| --- | --- |
| `codex_rate_limit_remaining_ratio` | 残量（0〜1） |
| `codex_rate_limit_reset_timestamp_seconds` | リセットの Unix 時刻 |
| `codex_rate_limit_reset_seconds` | リセットまでの秒数（最小0） |
| `ai_usage_exporter_scrape_success` | 最新取得結果が有効なら1、失敗なら0 |
| `ai_usage_exporter_last_success_timestamp_seconds` | 最終取得成功の Unix 時刻。成功前は0 |

上の3メトリックスは、`codex` の制限情報から期間の長さで5時間・週間を識別し、返された枠だけを `window="5h"` または `window="weekly"` で公開します。週間枠のみ・5時間枠のみでも、有効な残量とリセット情報があれば取得成功とします。`null` または省略された枠は推測・補完せず、前回取得時に存在していても公開しません。残量は使用率25%なら `0.75` です。

両枠がない場合や、返された枠に不正データ・未対応の期間・期限切れ・同一期間の重複がある場合は取得失敗とし、残量・リセットのメトリックスを公開しません。取得成功フラグはキャッシュ内の最新取得結果を示し、毎回 Codex にアクセスしたことは意味しません。

Prometheus 設定例（エクスポーターと同じホストで実行する場合）:

```yaml
scrape_configs:
  - job_name: codex
    scrape_interval: 30s
    scrape_timeout: 15s
    static_configs:
      - targets: ["localhost:9173"]
```

`scrape_timeout`（例では15秒）は、取得タイムアウト（既定10秒）に HTTP 処理の余裕を足した値にし、`scrape_interval` 以下に収めてください。Prometheus を別コンテナーで動かす場合は、接続可能なエクスポーターのホスト名に置き換えてください。

## Prometheus アラート

[アラートルール例](examples/prometheus/codex-alerts.yml)を `prometheus.yml` と同じディレクトリに置き、上の `codex` ジョブと組み合わせます。`prometheus.yml` の `rule_files` に次のファイルを追加します。

```yaml
rule_files:
  - codex-alerts.yml
```

- `CodexExporterScrapeFailed` は、接続不能やタイムアウトなどで Prometheus が exporter を scrape できない場合（`up == 0`）に発火します。
- `CodexQuotaFetchFailed` は、同じ `job` と `instance` で scrape が成功し（`up == 1`）、Codex 利用枠の取得が失敗している場合（`ai_usage_exporter_scrape_success == 0`）に発火します。停止した exporter の scrape 失敗を観測すると、前回の取得失敗の値が参照できても、この条件から外れます。

どちらも条件が最初に成立した評価から `for: 2m` の間、各評価で成立し続けると発火します。2分は変更できる目安です。この例では `codex` ジョブの scrape と、ルールグループの評価がそれぞれ30秒間隔です。実際の発火時刻には、失敗を scrape で観測し、次にルールを評価するまでの時間も影響します。Codex の取得より先に scrape がタイムアウトすると `up == 0` になります。

取得失敗の結果も TTL（既定300秒）でキャッシュされ、期限切れ後の scrape で再取得します。同じ失敗結果が複数回観測されるだけでも `for: 2m` を満たすため、発火から取得を試みた回数は判断できません。

この例の対象は、Prometheus に登録中の `codex` ジョブの scrape と Codex 利用枠の取得成否です。設定からの削除やサービスディスカバリからの消失で対象の `up` 系列がなくなる場合は、`up == 0` では検知できません。

リポジトリのルートから、上で読み込むルールを検証できます。

```bash
promtool check rules examples/prometheus/codex-alerts.yml
promtool test rules examples/prometheus/codex-alerts.test.yml
```

## 開発

```bash
cargo fmt --all --check
cargo clippy --locked --all-targets --all-features -- -D warnings
cargo test --locked --all-targets --all-features
cargo run --locked --bin ai-usage-exporter
```

ローカル実行には `PATH` 上の Codex CLI とログイン済みの `CODEX_HOME` が必要です。実装は `src/`、テストは `tests/` に配置します。

### Docker イメージのローカルビルド（開発・検証用）

ソースの変更を検証する場合は、リポジトリのルートで公開版と区別できる `:local` タグを付けてビルドします。

```bash
docker build --check .
docker build -t ai-usage-exporter:local .
```

Dockerfile は Codex CLI `0.153.4` の公式 Linux musl バイナリを SHA-256 で検証します。最終イメージは Alpine と Rust の実行バイナリ、Codex CLI、CA 証明書で構成します。

`Dockerfile`、`Cargo.toml` の依存関係、`Cargo.lock` はこのリポジトリで管理します。`.dockerignore` は Copier が管理します。Docker の `COPY` 対象を追加するときは、[Docker のビルド入力](docs/docker-build-context.md)に沿ってファイルを配置してください。許可範囲を広げる場合は、`repo-template` で共通ルールとビルドテストを更新し、`copier update` で取り込みます。

## Docker Hub への公開

公開先は `mizucopo/ai-usage-exporter`、ログイン名は `mizucopo` です。GitHub Actions の repository secret `DOCKERHUB_TOKEN` に、このイメージへの push 権限を持つトークンを設定してください。

PR 全体の差分を分類し、公開する PR には `release:patch`・`release:minor`・`release:major` のラベルを一つ付けます。採番元は `Cargo.toml` の `package.version` で、GitHub Actions が squash merge 後に採番し、Docker イメージ、Git tag、GitHub Release を公開します。PR では Rust 品質チェックと Docker ビルドを実行します。詳細は [CONTRIBUTING.md](CONTRIBUTING.md) と [docs/release.md](docs/release.md) を参照してください。
