#!/bin/bash

echo "🚀 Starting Samsung Prism Event Tagging System..."
echo ""

# Navigate to project
cd /Users/sreevanthsv/Desktop/samsung/new

# Stop any existing instances
echo "🧹 Cleaning up existing containers..."
docker-compose down 2>/dev/null

# Start all services
echo "🏁 Starting all services..."
docker-compose up -d

if [ $? -ne 0 ]; then
    echo "❌ Failed to start services. Check Docker is running."
    exit 1
fi

# Wait for initialization
echo "⏳ Waiting for services to initialize (45 seconds)..."
for i in {45..1}; do
    echo -ne "\r   $i seconds remaining...   "
    sleep 1
done
echo -e "\r   ✓ Initialization complete!     "

# Check status
echo ""
echo "📊 System Status:"
./MONITOR_SYSTEM.sh

echo ""
echo "✅ System is ready!"
echo ""
echo "📱 Access Points:"
echo "  • Main Dashboard:  http://localhost:8000"
echo "  • Kafka UI:        http://localhost:8080"
echo "  • Qdrant DB:       http://localhost:6333/dashboard"
echo "  • Grafana:         http://localhost:3000 (admin/admin)"
echo "  • Prometheus:      http://localhost:9090"
echo ""
echo "💡 Commands:"
echo "  • Monitor system:  ./MONITOR_SYSTEM.sh"
echo "  • View logs:       docker logs event-tagger -f"
echo "  • Stop system:     ./STOP_SYSTEM.sh"
echo ""
echo "🌐 Opening main dashboard in browser..."
sleep 2
open http://localhost:8000 2>/dev/null || echo "   (Open http://localhost:8000 in your browser)"
