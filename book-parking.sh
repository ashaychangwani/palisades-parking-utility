#!/bin/bash
#
# Palisades Parking Booking Agent Launcher
#
# Usage:
#   ./book-parking.sh 2026-01-25
#   ./book-parking.sh 2026-01-25 2026-01-26
#
# This script starts the booking agent in the background,
# so you can close your terminal and it will keep running.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$SCRIPT_DIR/logs"

# Create logs directory if it doesn't exist
mkdir -p "$LOG_DIR"

# Generate log filename with timestamp
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_FILE="$LOG_DIR/booking_${TIMESTAMP}.log"

# Check for required arguments
if [ $# -lt 1 ]; then
    echo "Usage: $0 <date> [end_date]"
    echo "  date:     Target date (YYYY-MM-DD)"
    echo "  end_date: Optional end date for range (YYYY-MM-DD)"
    echo ""
    echo "Examples:"
    echo "  $0 2026-01-25"
    echo "  $0 2026-01-25 2026-01-26"
    exit 1
fi

# Check if .env file exists
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    echo "Error: .env file not found at $SCRIPT_DIR/.env"
    echo "Please create it from .env.example and fill in your credentials."
    exit 1
fi

# Check for Python
if ! command -v python3 &> /dev/null; then
    echo "Error: python3 not found"
    exit 1
fi

echo "Starting Palisades Parking Booking Agent..."
echo "Target date(s): $@"
echo "Log file: $LOG_FILE"
echo ""

# Run the booking agent in the background
cd "$SCRIPT_DIR"
nohup python3 main.py "$@" > "$LOG_FILE" 2>&1 &
PID=$!

echo "Booking agent started (PID: $PID)"
echo ""
echo "To monitor progress:"
echo "  tail -f $LOG_FILE"
echo ""
echo "To stop the agent:"
echo "  kill $PID"
