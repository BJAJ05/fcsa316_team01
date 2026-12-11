#!/usr/bin/env bash
# Analyse the project with SonarQube (settings: sonar-project.properties).
#
#   export SONAR_TOKEN=...      # a SonarQube analysis token; never commit it
#   scripts/sonar-scan.sh       # from anywhere in the repo
#
# Optional: SONAR_HOST_URL (default http://localhost:9000); SONAR_SKIP_TESTS=1 reuses the last
# backend/coverage.xml instead of running pytest again (handy for a quick re-scan in a demo).
# Needs backend/venv (pip install -r requirements-dev.txt) and frontend/node_modules (npm ci).
# Linux/macOS; on Windows run the same steps by hand (see docs/lab11/README.md).
set -euo pipefail

cd "$(dirname "$0")/.."
: "${SONAR_TOKEN:?Set SONAR_TOKEN to a SonarQube analysis token first}"
SONAR_HOST_URL="${SONAR_HOST_URL:-http://localhost:9000}"
SCANNER="@sonar/scan@5.1.0"

echo "== Backend: tests with coverage"
if [[ "${SONAR_SKIP_TESTS:-0}" == "1" && -f backend/coverage.xml ]]; then
  echo "   skipped (SONAR_SKIP_TESTS=1): reusing backend/coverage.xml"
else
  (cd backend && ./venv/bin/pytest -q --cov --cov-report=xml:coverage.xml)
fi

echo "== Backend: Pylint report"
# Parseable format, with paths from the repo root, as SonarQube's Pylint import expects.
(cd backend && ./venv/bin/pylint . --exit-zero --score=n \
  --msg-template='backend/{path}:{line}: [{msg_id}({symbol}), {obj}] {msg}' > pylint-report.txt)

echo "== Frontend: ESLint report"
# ESLint exits with an error code when it finds problems; the report is still written.
(cd frontend && npx eslint . --format json --output-file eslint-report.json || true)

echo "== SonarQube scan -> $SONAR_HOST_URL"
npx --yes "$SCANNER" -Dsonar.host.url="$SONAR_HOST_URL" -Dsonar.token="$SONAR_TOKEN"
