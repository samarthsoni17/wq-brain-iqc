#!/usr/bin/env bash
# Routine environment setup script (cached by claude.ai between runs).
set -e
pip install -q requests
echo "cloud env ready: $(python3 --version), requests installed"
