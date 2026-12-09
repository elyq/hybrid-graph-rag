#!/usr/bin/env bash
# Neo4j Management Helper Script

set -e

NEO4J_HOME="${HOME:-/var/lib/neo4j}"
NEO4J_DATA="${NEO4J_HOME}/data"
NEO4J_LOGS="${NEO4J_HOME}/logs"

function start_neo4j() {
    echo "🚀 Starting Neo4j..."

    if pgrep -f neo4j > /dev/null; then
        echo "(!)  Neo4j is already running"
        return 0
    fi

    neo4j start

    echo "✓ Neo4j started"
    echo "   Browser: http://localhost:7474"
    echo "   Bolt: bolt://localhost:7687"
}

function stop_neo4j() {
    echo "🛑 Stopping Neo4j..."
    neo4j stop
    echo "✓ Neo4j stopped"
}

function status_neo4j() {
    neo4j status
}

function reset_password() {
    echo "🔑 Resetting Neo4j password..."
    neo4j-admin dbms set-initial-password password
    echo "✓ Password set to: password"
}

function help_message() {
    cat << EOF
Neo4j Management Helper

Usage: $0 [command]

Commands:
    start       Start Neo4j server
    stop        Stop Neo4j server
    restart     Restart Neo4j server
    status      Check Neo4j status
    reset-pw    Reset password to 'password'
    ingest      Ingest graph data into Neo4j
    browser     Open Neo4j Browser
    help        Show this help message

Examples:
    $0 start
    $0 ingest
    $0 browser
EOF
}

case "${1:-help}" in
    start)
        start_neo4j
        ;;
    stop)
        stop_neo4j
        ;;
    restart)
        stop_neo4j
        sleep 2
        start_neo4j
        ;;
    status)
        status_neo4j
        ;;
    reset-pw)
        reset_password
        ;;
    ingest)
        python -m runner_tools.neo4j.neo4j_ingest
        ;;
    browser)
        python neo.py view
        ;;
    help|--help|-h)
        help_message
        ;;
    *)
        echo "(!) Unknown command: $1"
        help_message
        exit 1
        ;;
esac
