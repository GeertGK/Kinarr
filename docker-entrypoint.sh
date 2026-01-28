#!/bin/bash
set -e

# Ensure data directory exists and is writable
DATA_DIR="${DATA_DIR:-/app/data}"

if [ ! -d "$DATA_DIR" ]; then
    echo "Creating data directory: $DATA_DIR"
    mkdir -p "$DATA_DIR"
fi

# Test if directory is writable
if [ ! -w "$DATA_DIR" ]; then
    echo "ERROR: Data directory is not writable: $DATA_DIR"
    echo "Please ensure the mounted volume has correct permissions."
    echo "On the host, run: sudo chown -R 1000:1000 /path/to/your/config"
    exit 1
fi

echo "Data directory ready: $DATA_DIR"

# Execute the main command
exec "$@"
