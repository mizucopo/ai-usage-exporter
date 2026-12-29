# ai-usage-exporter

Codex の5時間・週間の利用制限について、残量とリセットまでの時間を Prometheus に公開する Rust のカスタムエクスポーターです。単一の ChatGPT アカウントを対象に、Codex CLI で取得した情報を `/metrics` から公開します。

## Docker で起動

[Docker Hub の公開イメージ](https://hub.docker.com/r/mizucopo/ai-usage-exporter) は `linux/amd64` と `linux/arm64` に対応し、Codex CLI を同梱しています。ソースの取得やビルドは不要です。

### 1. 公開イメージを取得

[最新安定版の GitHub Release](https://github.com/mizucopo/ai-usage-exporter/releases/latest) の **Docker Images** 欄で、`docker pull` に続く固定タグ付きのイメージ名を確認します。その値を `IMAGE` に設定し、通常起動まで同じシェルで実行してください。以下は `0.5.7` の例です。

```bash
IMAGE=mizucopo/ai-usage-exporter:0.5.7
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

## バイナリで起動

Docker を使わない場合は Linux x86_64、Windows x64・ARM64、macOS Apple Silicon 向けの配布バイナリを利用できます。Codex CLI の別途導入と file 方式の認証が必要です。展開・チェックサム確認・認証・停止方法は文書索引の「バイナリの起動・認証・停止」を参照してください。

## Prometheus で収集

取得できる制限期間は5時間・週間です。例えば同じホスト上の Prometheus から次のように収集できます。

```yaml
scrape_configs:
  - job_name: codex
    scrape_interval: 30s
    scrape_timeout: 15s
    static_configs:
      - targets: ["localhost:9173"]
```

取得状態と残量は異なります。メトリックスの意味、失敗時の動作、設定値は「設定とメトリックス」、通知条件は「Prometheus のアラート運用」を参照してください。

バグ報告や要望は [GitHub Issues](https://github.com/mizucopo/ai-usage-exporter/issues) で管理します。

## ドキュメント

- [Docker の再認証](docs/docker-authentication.md)
- [バイナリの起動・認証・停止](docs/native-installation.md)
- [設定とメトリックス](docs/configuration.md)
- [Prometheus のアラート運用](docs/prometheus-alerts.md)
- [開発環境と品質チェック](docs/development.md)
- [変更管理と公開](docs/change-management.md)
