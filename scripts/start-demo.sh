#!/usr/bin/env bash
# Tập lệnh khởi động đồng thời Backend API, Worker định kỳ (D15) và Frontend (S11-01).
set -euo pipefail

DEV_MODE=false
DOCKER_MODE=false
SKIP_BUILD=false
SKIP_WORKER=false
BACKEND_PORT=5015
FRONTEND_PORT=3000

usage() {
  echo "Cách dùng: ./scripts/start-demo.sh [--dev] [--docker] [--skip-build] [--no-worker|--skip-worker] [--backend-port PORT] [--frontend-port PORT]"
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dev) DEV_MODE=true ;;
    --docker) DOCKER_MODE=true ;;
    --skip-build) SKIP_BUILD=true ;;
    --no-worker|--skip-worker) SKIP_WORKER=true ;;
    --backend-port)
      shift
      [ "$#" -gt 0 ] || { echo "Thiếu giá trị cho --backend-port"; usage; exit 1; }
      BACKEND_PORT="$1"
      ;;
    --backend-port=*)
      BACKEND_PORT="${1#*=}"
      ;;
    --frontend-port)
      shift
      [ "$#" -gt 0 ] || { echo "Thiếu giá trị cho --frontend-port"; usage; exit 1; }
      FRONTEND_PORT="$1"
      ;;
    --frontend-port=*)
      FRONTEND_PORT="${1#*=}"
      ;;
    *)
      echo "Tham số không hợp lệ: $1"
      usage
      exit 1
      ;;
  esac
  shift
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
  if [ "$BACKEND_PORT" != "5015" ] || [ "$FRONTEND_PORT" != "3000" ]; then
    echo "Chế độ --docker dùng cổng cố định 5015 và 3000 theo docker-compose.yml."
    exit 1
  fi
  echo "Khởi động bản demo local bằng Docker Compose..."
  cd "$REPO_ROOT"
  COMPOSE_ARGS=(compose --env-file "$FRONTEND_DIR/.env.local" up)
  if [ "$SKIP_BUILD" = false ]; then
    COMPOSE_ARGS+=(--build)
  fi
  if [ "$SKIP_WORKER" = true ]; then
    COMPOSE_ARGS+=(backend frontend)
  fi
  exec docker "${COMPOSE_ARGS[@]}"
fi

for cmd in uv node npm curl; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Không tìm thấy lệnh '$cmd'. Vui lòng cài đặt trước khi chạy."
    exit 1
  fi
done

if [ "$BACKEND_PORT" != "5015" ]; then
  export NEXT_PUBLIC_API_BASE_URL="http://localhost:$BACKEND_PORT"
  echo "Đã ghi đè NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL cho phiên chạy này."
  if [ "$DEV_MODE" = false ] && [ "$SKIP_BUILD" = true ]; then
    echo "Cảnh báo: dùng --skip-build cùng --backend-port $BACKEND_PORT có thể vẫn dùng URL API đã build trước đó." >&2
  fi
fi

if [ "$FRONTEND_PORT" != "3000" ]; then
  CUSTOM_ORIGIN="http://localhost:$FRONTEND_PORT"
  EXISTING_CORS="$(grep -E '^CORS_ALLOWED_ORIGINS=' "$BACKEND_DIR/.env" | tail -n 1 | cut -d'=' -f2- | tr -d '\r' | sed -e 's/^["'\'']//' -e 's/["'\'']$//' || true)"
  if [ -z "$EXISTING_CORS" ]; then
    export CORS_ALLOWED_ORIGINS="$CUSTOM_ORIGIN"
  elif [[ ",$EXISTING_CORS," != *",$CUSTOM_ORIGIN,"* ]]; then
    export CORS_ALLOWED_ORIGINS="$EXISTING_CORS,$CUSTOM_ORIGIN"
  else
    export CORS_ALLOWED_ORIGINS="$EXISTING_CORS"
  fi
  echo "Đã bổ sung $CUSTOM_ORIGIN vào CORS_ALLOWED_ORIGINS cho phiên chạy này."
fi

PIDS=()
kill_tree() {
  local pid="$1"
  local child
  if command -v pgrep >/dev/null 2>&1; then
    for child in $(pgrep -P "$pid" 2>/dev/null || true); do
      kill_tree "$child"
    done
  elif command -v pkill >/dev/null 2>&1; then
    pkill -TERM -P "$pid" 2>/dev/null || true
  fi
  if kill -0 "$pid" >/dev/null 2>&1; then
    kill -TERM "$pid" >/dev/null 2>&1 || true
  fi
}

cleanup() {
  for pid in "${PIDS[@]:-}"; do
    kill_tree "$pid"
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[1/3] Kiểm tra dependencies backend..."
(cd "$BACKEND_DIR" && uv sync --locked --all-groups)

echo "[2/3] Khởi động Backend API tại http://localhost:$BACKEND_PORT ..."
if [ "$DEV_MODE" = true ]; then
  (cd "$BACKEND_DIR" && exec uv run uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT" --reload) &
else
  (cd "$BACKEND_DIR" && exec uv run uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT") &
fi
BACKEND_PID=$!
PIDS+=("$BACKEND_PID")

if [ "$SKIP_WORKER" = false ]; then
  echo "      Khởi động Worker định kỳ (D15)..."
  (cd "$BACKEND_DIR" && exec uv run python -m app.worker --poll-seconds 60) &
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
