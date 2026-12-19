#!/usr/bin/env bash
# Gate do projeto: lint, tipos, testes e build. Não chama LLM nem serviço pago.
set -uo pipefail
cd "$(dirname "$0")/.."

# Os testes não devem enviar traces nem tocar no banco da demo.
export LANGSMITH_TRACING=false
unset DATABASE_URL
export COREPACK_ENABLE_DOWNLOAD_PROMPT=0

api() (
  set -e
  cd api
  uv sync --locked --quiet
  uv run ruff check --config pyproject.toml . ../evals
  uv run ruff format --config pyproject.toml --check . ../evals
  uv run mypy
  uv run pytest -q
)

web() (
  set -e
  cd web
  corepack pnpm install --frozen-lockfile --silent
  corepack pnpm lint
  corepack pnpm typecheck
  corepack pnpm test
  corepack pnpm build
)

logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT
api >"$logs/api" 2>&1 & pid_api=$!
web >"$logs/web" 2>&1 & pid_web=$!

falhou=0
wait "$pid_api" || falhou=1
echo "== api"; cat "$logs/api"
wait "$pid_web" || falhou=1
echo "== web"; cat "$logs/web"

[ "$falhou" -eq 0 ] && echo "verify: passou" || echo "verify: FALHOU"
exit "$falhou"
