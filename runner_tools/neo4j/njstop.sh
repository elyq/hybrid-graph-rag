#!/usr/bin/env bash
# Stop Neo4j gracefully

# Defaults to the project-local .neo4j/ created by njsetup.sh; override with NEO4J_HOME.
NEO4J_HOME="${NEO4J_HOME:-.neo4j}"

if [ ! -d "${NEO4J_HOME}" ]; then
    echo "(!) Neo4j not configured"
    exit 1
fi

echo "🛑 Stopping Neo4j..."
neo4j stop --home="${NEO4J_HOME}" 2>/dev/null || pkill -f "neo4j" || echo "No Neo4j process found"
echo "✓ Neo4j stopped"
