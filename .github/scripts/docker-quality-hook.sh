#!/usr/bin/env bash
set -euo pipefail

case "${1:-}" in
  before|cleanup) ;;
  after)
    docker run --rm --network none --platform "${DOCKER_QUALITY_PLATFORM:?}" \
      --mount "type=bind,source=$PWD/.github/scripts/docker-smoke.sh,target=/tmp/smoke.sh,readonly" \
      --entrypoint sh "${LOCAL_IMAGE:?}" /tmp/smoke.sh
    ;;
  *) printf 'Unknown Docker quality hook phase: %s\n' "${1:-}" >&2; exit 2 ;;
esac
