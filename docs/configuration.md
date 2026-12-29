# 設定とメトリックス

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

## 取得処理とキャッシュ

同時 scrape の取得処理は1回にまとめます。

```mermaid
flowchart TD
    A["/metrics の取得"] --> B{"初回・TTL 失効・リセット時刻到達か"}
    B -->|いいえ| C["キャッシュから現在のリセット残秒を計算"]
    B -->|はい| D["Codex CLI から取得・解析"]
    D -->|成功| E["残量を更新・次のリセットまたは TTL まで保持"]
    D -->|失敗| F["残量を消去・TTL の間失敗を保持"]
    E --> C
    F --> G["成功フラグ 0 を公開"]
    C --> H["有効な枠と成功フラグを公開（失敗キャッシュの場合はフラグ 0）"]
```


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

README の「Prometheus で収集」にある scrape 設定例を利用できます。

`scrape_timeout`（例では15秒）は、取得タイムアウト（既定10秒）に HTTP 処理の余裕を足した値にし、`scrape_interval` 以下に収めてください。Prometheus を別コンテナーで動かす場合は、接続可能なエクスポーターのホスト名に置き換えてください。
