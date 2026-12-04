#!/bin/bash

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

project_dir="$(cd "$(dirname "$0")" && pwd)" || exit 1
site_url="http://127.0.0.1:5173"
backend_url="http://127.0.0.1:8000"
backend_pid=""
frontend_pid=""

cleanup() {
  local pid
  for pid in "$frontend_pid" "$backend_pid"; do
    if [[ -n "$pid" ]]; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
    fi
  done
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

fetch_local() {
  /usr/bin/curl --noproxy '*' -fs --max-time 1 "$1"
}

backend_ready() {
  fetch_local "$backend_url/api/health" | grep -Fq '"service":"EASY FINAL API"'
}

frontend_ready() {
  fetch_local "$site_url/" | grep -Fq '<title>EASY FINAL</title>'
}

wait_until_ready() {
  local check="$1" pid="$2" label="$3"
  local deadline=$((SECONDS + 15))
  while (( SECONDS < deadline )); do
    if "$check"; then return 0; fi
    if ! kill -0 "$pid" 2>/dev/null; then break; fi
    sleep 0.25
  done
  printf '%s启动失败，请查看终端里的错误信息。\n' "$label" >&2
  return 1
}

if ! backend_ready; then
  if [[ ! -x "$project_dir/backend/.venv/bin/uvicorn" ]]; then
    printf '后端依赖还没安装，请在 backend 目录运行 uv sync。\n' >&2
    exit 1
  fi
  printf '正在启动后端…\n'
  (
    cd "$project_dir/backend" || exit 1
    exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
  ) &
  backend_pid=$!
  wait_until_ready backend_ready "$backend_pid" "后端" || exit 1
fi

if ! frontend_ready; then
  if ! command -v node >/dev/null || [[ ! -f "$project_dir/frontend/node_modules/vite/bin/vite.js" ]]; then
    printf '请先安装 Node.js，并在 frontend 目录运行 npm install。\n' >&2
    exit 1
  fi
  printf '正在启动前端…\n'
  (
    cd "$project_dir/frontend" || exit 1
    exec node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort
  ) &
  frontend_pid=$!
  wait_until_ready frontend_ready "$frontend_pid" "前端" || exit 1
fi

if ! fetch_local "$site_url/api/health" | grep -Fq '"service":"EASY FINAL API"'; then
  printf '网页未能连接 EASY FINAL 后端，请检查终端里的错误信息。\n' >&2
  exit 1
fi

printf 'EASY FINAL 已就绪：%s\n' "$site_url"
if [[ "${1:-}" != "--no-open" ]]; then
  /usr/bin/open "$site_url" || printf '可以在浏览器里手动打开上面的地址。\n'
fi

if [[ -n "$frontend_pid" || -n "$backend_pid" ]]; then
  printf '使用时请保留这个终端窗口。按 Control+C 停止。\n'
  while true; do
    if [[ -n "$frontend_pid" ]] && ! kill -0 "$frontend_pid" 2>/dev/null; then
      printf '前端已停止。\n' >&2
      exit 1
    fi
    if [[ -n "$backend_pid" ]] && ! kill -0 "$backend_pid" 2>/dev/null; then
      printf '后端已停止。\n' >&2
      exit 1
    fi
    sleep 1
  done
fi
