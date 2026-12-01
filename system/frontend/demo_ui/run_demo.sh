#!/usr/bin/env bash
# Run in the existing environment from any directory; no automatic installs.
set -e
cd "$(dirname "$0")/../../.."
python -m streamlit run system/frontend/demo_ui/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
