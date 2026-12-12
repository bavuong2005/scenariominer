#!/bin/sh
# Chạy ScenarioRunner trên <case_dir>/carla.xosc và ghi control_log.csv bằng control_logger.py.
# usage (trong carla-worker): sh run_case.sh <case_dir> [--render]
#   Mặc định bật no_rendering_mode cho nhanh; --render khi server CARLA cần kết xuất (ví dụ quay video).
# Kết quả: <case_dir>/control_log.csv, logger.out, sr.out. Server CARLA lấy từ CARLA_HOST/CARLA_PORT.
set -u
D=$(cd "$1" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
H=${CARLA_HOST:-host.docker.internal}
P=${CARLA_PORT:-2000}
NO_RENDER=--no-render
[ "${2:-}" = "--render" ] && NO_RENDER=
SR=${SCENARIO_RUNNER_ROOT:-/opt/scenario_runner-0.9.16}

python -u "$HERE/control_logger.py" --host "$H" --port "$P" --out "$D/control_log.csv" $NO_RENDER --seconds 240 \
  > "$D/logger.out" 2>&1 &
LOGGER=$!
sleep 3
cd "$SR" || exit 1
timeout 300 python -B -u scenario_runner.py --host "$H" --port "$P" --trafficManagerPort 8050 \
  --openscenario "$D/carla.xosc" --sync --timeout 60 > "$D/sr.out" 2>&1
echo "SR exit $?" >> "$D/sr.out"
wait $LOGGER
grep -E "SR exit|Unable|Error|error" "$D/sr.out" | tail -5
tail -1 "$D/logger.out"
