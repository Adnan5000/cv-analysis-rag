#!/usr/bin/env sh
# Quick backend health check. Usage: ./scripts/check_backend.sh [base_url]
# Default base_url: http://localhost:8000

BASE="${1:-http://localhost:8000}"
echo "Checking backend at $BASE ..."
echo ""

if command -v curl >/dev/null 2>&1; then
  echo "GET $BASE/"
  curl -s -w "\nHTTP %{http_code}\n" "$BASE/"
  echo ""
  echo "GET $BASE/health"
  curl -s -w "\nHTTP %{http_code}\n" "$BASE/health"
else
  echo "curl not found. Open in browser:"
  echo "  $BASE/health"
  echo "  $BASE/docs"
fi
