# Docker の再認証

起動時の固定タグをコンテナーから取得し、エクスポーターを停止します。初回と同じボリュームを使って再度ログインしてください。

```bash
IMAGE=$(docker inspect --format '{{.Config.Image}}' ai-usage-exporter)
docker stop ai-usage-exporter
docker run --rm -it \
  -v ai-usage-exporter-codex:/var/lib/codex \
  --entrypoint codex "$IMAGE" \
  -c 'cli_auth_credentials_store="file"' login --device-auth
```

認証が完了したら `docker start ai-usage-exporter` で既存のコンテナーを起動し、README の「利用制限の取得を確認」の手順で再度確認します。
