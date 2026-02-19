#!/bin/bash

# Production Deployment Script for Samsung Prism
# Kafka Event Tagging System

set -e

echo "=================================="
echo "Samsung Prism - Event Tagging System"
echo "Production Deployment"
echo "=================================="

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "${YELLOW}➜ $1${NC}"
}

# Check prerequisites
check_prerequisites() {
    print_info "Checking prerequisites..."
    
    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed"
        exit 1
    fi
    print_success "Docker found"
    
    if ! command -v docker-compose &> /dev/null; then
        print_error "Docker Compose is not installed"
        exit 1
    fi
    print_success "Docker Compose found"
}

# Build Docker images
build_images() {
    print_info "Building Docker images..."
    docker-compose build --no-cache
    print_success "Images built successfully"
}

# Start services
start_services() {
    print_info "Starting services..."
    docker-compose up -d
    print_success "Services started"
}

# Wait for Kafka to be ready
wait_for_kafka() {
    print_info "Waiting for Kafka to be ready..."
    
    max_attempts=30
    attempt=0
    
    while [ $attempt -lt $max_attempts ]; do
        if docker-compose exec -T kafka kafka-broker-api-versions --bootstrap-server localhost:9092 &> /dev/null; then
            print_success "Kafka is ready"
            return 0
        fi
        
        attempt=$((attempt + 1))
        echo -n "."
        sleep 2
    done
    
    print_error "Kafka failed to start"
    return 1
}

# Create Kafka topics
create_topics() {
    print_info "Creating Kafka topics..."
    
    docker-compose exec -T kafka kafka-topics \
        --create --if-not-exists \
        --bootstrap-server localhost:9092 \
        --replication-factor 1 \
        --partitions 3 \
        --topic raw-logs
    
    docker-compose exec -T kafka kafka-topics \
        --create --if-not-exists \
        --bootstrap-server localhost:9092 \
        --replication-factor 1 \
        --partitions 3 \
        --topic tagged-logs
    
    print_success "Topics created"
}

# Show service status
show_status() {
    print_info "Service Status:"
    docker-compose ps
}

# Show logs
show_logs() {
    print_info "Recent logs:"
    docker-compose logs --tail=20 event-tagger
}

# Main deployment
main() {
    echo ""
    check_prerequisites
    echo ""
    
    build_images
    echo ""
    
    start_services
    echo ""
    
    wait_for_kafka
    echo ""
    
    create_topics
    echo ""
    
    show_status
    echo ""
    
    print_success "Deployment Complete!"
    echo ""
    echo "=================================="
    echo "Access Points:"
    echo "=================================="
    echo "Kafka UI:     http://localhost:8080"
    echo "Prometheus:   http://localhost:9090"
    echo "Grafana:      http://localhost:3000 (admin/admin)"
    echo ""
    echo "Commands:"
    echo "  View logs:       docker-compose logs -f event-tagger"
    echo "  Stop services:   docker-compose down"
    echo "  Restart:         docker-compose restart event-tagger"
    echo "=================================="
}

# Run main deployment
main
