#!/bin/bash

echo "🛑 Stopping Samsung Prism Event Tagging System..."
echo ""

cd /Users/sreevanthsv/Desktop/samsung/new

echo "📊 Current Status:"
docker-compose ps
echo ""

read -p "Do you want to remove data volumes? (y/N): " remove_volumes

if [[ $remove_volumes =~ ^[Yy]$ ]]; then
    echo "🧹 Stopping and removing all data..."
    docker-compose down -v
    
    if [ $? -eq 0 ]; then
        echo "✅ All services stopped and data removed"
    else
        echo "❌ Error stopping services"
        exit 1
    fi
else
    echo "🛑 Stopping services (keeping data)..."
    docker-compose down
    
    if [ $? -eq 0 ]; then
        echo "✅ All services stopped (data preserved)"
    else
        echo "❌ Error stopping services"
        exit 1
    fi
fi

echo ""
echo "💡 To restart: ./START_SYSTEM.sh"
echo "💡 Or manually: docker-compose up -d"
