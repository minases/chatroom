#!/usr/bin/env bash
# 一键启动本机演示：服务端 + 两个客户端命令提示。
# 用法：scripts/demo_local.sh [端口]
set -euo pipefail
cd "$(dirname "$0")/.."

PORT="${1:-9000}"
DB="${DB:-chatroom.db}"

echo "启动聊天室服务端 127.0.0.1:${PORT}（数据库: ${DB}）"
python3 server.py --host 127.0.0.1 --port "${PORT}" --db "${DB}" &
SERVER_PID=$!
trap 'kill "${SERVER_PID}" 2>/dev/null || true' EXIT

sleep 1
cat <<EOF

服务端已启动。请另开两个终端，分别执行：

  python3 client.py --port ${PORT} --user alice --register
  python3 client.py --port ${PORT} --user bob --register

进入后可直接输入中文消息；用 /help 查看命令，/quit 退出。
按 Ctrl+C 结束服务端。

EOF

wait "${SERVER_PID}"
