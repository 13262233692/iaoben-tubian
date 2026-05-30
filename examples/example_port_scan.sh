#!/bin/bash
set -e

RESULT_OUTPUT=$(ss -tuln | grep LISTEN)

echo '---SCAN_RESULT_START---'
echo "$RESULT_OUTPUT"
echo '---SCAN_RESULT_END---'
