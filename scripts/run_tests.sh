#!/usr/bin/env bash
# 运行全部测试（协议、存储、集成）。
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -v
