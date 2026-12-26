#!/bin/bash
# 双击我：启动本地小服务器并打开全家福
cd "$(dirname "$0")"
IP=$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null)
if lsof -i :8765 >/dev/null 2>&1; then
  echo "服务已在运行"
else
  nohup python3 -m http.server 8765 >/dev/null 2>&1 &
  sleep 1
fi
open "http://localhost:8765/index.html"
echo "全家福:  http://localhost:8765/index.html"
echo "三人对战: http://localhost:8765/battle.html"
echo "同一 WiFi 下平板/手机可访问: http://$IP:8765/index.html"
