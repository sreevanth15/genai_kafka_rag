#!/bin/bash
# Real-time System Monitor for Samsung Prism

echo "╔══════════════════════════════════════════════════════════════════╗"
echo "║     SAMSUNG PRISM - Real-Time System Monitor                     ║"
echo "╚══════════════════════════════════════════════════════════════════╝"
echo ""

echo "📊 KAFKA MESSAGES:"
docker exec kafka kafka-run-class kafka.tools.GetOffsetShell \
  --broker-list localhost:29092 --topic raw-logs --time -1 | \
  awk -F: '{print "  └─ Topic: " $1 " - Messages: " $3}'
echo ""

echo "💾 DATABASE STATS:"
docker exec event-postgres psql -U admin -d event_tracking -c \
  "SELECT 
    (SELECT COUNT(*) FROM raw_events) as raw_events,
    (SELECT COUNT(*) FROM tagged_events) as tagged_events,
    (SELECT COUNT(*) FROM alerts) as alerts;" -t
echo ""

echo "🤖 EVENT TAGGER STATUS:"
docker logs event-tagger 2>&1 | tail -3 | sed 's/^/  /'
echo ""

echo "📈 SERVICE STATUS:"
docker-compose ps --format "table {{.Name}}\t{{.Status}}" | tail -n +2 | \
  awk '{printf "  %-20s %s\n", $1, $2}'
echo ""

echo "╔══════════════════════════════════════════════════════════════════╗"
echo "║                    ACCESS POINTS                                 ║"
echo "╠══════════════════════════════════════════════════════════════════╣"
echo "║ Main Dashboard:  http://localhost:8000                           ║"
echo "║ Kafka UI:        http://localhost:8080                           ║"
echo "║ Qdrant DB:       http://localhost:6333/dashboard                 ║"
echo "║ Grafana:         http://localhost:3000 (admin/admin)             ║"
echo "║ Prometheus:      http://localhost:9090                           ║"
echo "╚══════════════════════════════════════════════════════════════════╝"
echo ""
echo "💡 Run:  watch -n 5 ./MONITOR_SYSTEM.sh   (auto-refresh every 5s)"
echo ""
