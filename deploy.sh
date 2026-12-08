#!/bin/bash
# 生成项目墙并部署到阿里云 ECS
set -euo pipefail
cd "$(dirname "$0")"

HOST=root@139.224.247.100
DEST=/var/www/neko-projects

python3 gen.py --out build
rsync -az --delete --exclude=reports build/ "$HOST:$DEST/"
echo "已部署: http://139.224.247.100/"
