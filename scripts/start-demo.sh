#!/usr/bin/env bash
# Tập lệnh khởi động đồng thời Backend API, Worker định kỳ (D15) và Frontend (S11-01).
set -euo pipefail

DEV_MODE=false
DOCKER_MODE=false
SKIP_BUILD=false
SKIP_WORKER=false
BACKEND_PORT=5015
FRONTEND_PORT=3000

for arg in "$@"; do
  case "$arg" in
    --dev) DEV_MODE=true ;;
    --docker) DOCKER_MODE=true ;;
    --skip-build) SKIP_BUILD=true ;;
    --no-worker) SKIP_WORKER=true ;;
    *)
      echo "Tham số không hợp lệ: $arg"
      echo "Cách dùng: ./scripts/start-demo.sh [--dev] [--docker] [--skip-build] [--no-worker]"
      exit 1
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$REPO_ROOT/backend"
FRONTEND_DIR="$REPO_ROOT/frontend"

if [ ! -f "$BACKEND_DIR/.env" ]; then
  echo "Thiếu file '$BACKEND_DIR/.env'. Hãy sao chép từ backend/.env.example."
  exit 1
fi

if [ ! -f "$FRONTEND_DIR/.env.local" ]; then
  echo "Thiếu file '$FRONTEND_DIR/.env.local'. Hãy sao chép từ frontend/.env.example."
  exit 1
fi

if [ "$DOCKER_MODE" = true ]; then
  if ! command -v docker >/dev/null 2>&1; then
    echo "Không tìm thấy lệnh 'docker'. Vui lòng cài đặt trước khi chạy."
    exit 1
  fi
  echo "Khởi động bản demo local bằng Docker Compose (Backend + Worker + Frontend)..."
  cd "$REPO_ROOT"
  if [ "$SKIP_BUILD" = true ]; then
    exec docker compose --env-file "$FRONTEND_DIR/.env.local" up
  else
    exec docker compose --env-file "$FRONTEND_DIR/.env.local" up --build
  fi
fi

for cmd in uv node npm curl; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Không tìm thấy lệnh '$cmd'. Vui lòng cài đặt trước khi chạy."
    exit 1
  fi
done

PIDS=()
cleanup() {
  for pid in "${PIDS[@]:-}"; do
    if kill -0 "$pid" >/dev/null 2>&1; then
      kill "$pid" >/dev/null 2>&1 || true
    fi
  done
}
trap cleanup EXIT INT TERM

echo "[1/3] Kiểm tra dependencies backend..."
(cd "$BACKEND_DIR" && uv sync --locked --all-groups)

echo "[2/3] Khởi động Backend API tại http://localhost:$BACKEND_PORT ..."
if [ "$DEV_MODE" = true ]; then
  (cd "$BACKEND_DIR" && uv run uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT" --reload) &
else
  (cd "$BACKEND_DIR" && uv run uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT") &
fi
BACKEND_PID=$!
PIDS+=("$BACKEND_PID")

if [ "$SKIP_WORKER" = false ]; then
  echo "      Khởi động Worker định kỳ (D15)..."
  (cd "$BACKEND_DIR" && uv run python -m app.worker --poll-seconds 60) &
  PIDS+=("$!")
fi

HEALTH_URL="http://localhost:$BACKEND_PORT/health"
READY=false
for _ in $(seq 1 30); do
  if ! kill -0 "$BACKEND_PID" >/dev/null 2>&1; then
    echo "Backend API đã thoát sớm."
    exit 1
  fi
  if curl -fsS "$HEALTH_URL" >/dev/null 2>&1; then
    READY=true
    break
  fi
  sleep 1
done

if [ "$READY" = false ]; then
  echo "Backend API không phản hồi tại $HEALTH_URL sau 30 giây."
  exit 1
fi
echo "      Backend API đã sẵn sàng ($HEALTH_URL)."

echo "[3/3] Khởi động Frontend tại http://localhost:$FRONTEND_PORT ..."
cd "$FRONTEND_DIR"
if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  npm ci
fi

if [ "$DEV_MODE" = true ]; then
  npm run dev -- --port "$FRONTEND_PORT"
else
  if [ "$SKIP_BUILD" = false ]; then
    npm run build
  fi
  npm run start -- --port "$FRONTEND_PORT"
fi
