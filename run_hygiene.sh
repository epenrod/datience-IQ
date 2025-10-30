#!/bin/bash

# PostgreSQL Database Hygiene Runner Script
# This script loads credentials from .env file and runs the hygiene tool

# Check if .env file exists
if [ ! -f .env ]; then
    echo "Error: .env file not found!"
    echo "Please copy .env.example to .env and configure your database credentials."
    exit 1
fi

# Load environment variables from .env file
export $(cat .env | grep -v '^#' | xargs)

# Check if required variables are set
if [ -z "$DB_HOST" ] || [ -z "$DB_NAME" ] || [ -z "$DB_USER" ] || [ -z "$DB_PASSWORD" ]; then
    echo "Error: Missing required environment variables!"
    echo "Please ensure DB_HOST, DB_NAME, DB_USER, and DB_PASSWORD are set in .env"
    exit 1
fi

# Set defaults
DB_PORT=${DB_PORT:-5432}
DB_SCHEMA=${DB_SCHEMA:-public}

# Parse command line arguments
OPERATION=${1:-"--stats"}

echo "=================================================="
echo "PostgreSQL Database Hygiene Tool"
echo "=================================================="
echo "Host: $DB_HOST:$DB_PORT"
echo "Database: $DB_NAME"
echo "Schema: $DB_SCHEMA"
echo "User: $DB_USER"
echo "Operation: $OPERATION"
echo "=================================================="
echo ""

# Run the hygiene script
python3 db_hygiene.py \
    --host "$DB_HOST" \
    --port "$DB_PORT" \
    --database "$DB_NAME" \
    --user "$DB_USER" \
    --password "$DB_PASSWORD" \
    --schema "$DB_SCHEMA" \
    $OPERATION

exit_code=$?

if [ $exit_code -eq 0 ]; then
    echo ""
    echo "✓ Operation completed successfully"
else
    echo ""
    echo "✗ Operation failed with exit code $exit_code"
fi

exit $exit_code
