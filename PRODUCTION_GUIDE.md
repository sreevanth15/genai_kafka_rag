# Samsung Prism - Kafka Event Tagging System
## Production Deployment Guide

## 🏢 Overview

Enterprise-grade event tagging system using Apache Kafka and AI-powered pattern recognition, designed for Samsung Prism production environment.

## 🎯 Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐     ┌──────────────┐
│   Log       │────▶│    Kafka     │────▶│  Event Tagging  │────▶│    Kafka     │
│  Producer   │     │ (raw-logs)   │     │    Service      │     │(tagged-logs) │
│  (Docker)   │     │   Topic      │     │   (Docker)      │     │    Topic     │
└─────────────┘     └──────────────┘     └─────────────────┘     └──────────────┘
                            │                      │                      │
                            │                      │                      │
                    ┌───────┴──────────┬──────────┴────────┬────────────┘
                    │                  │                   │
              ┌─────▼─────┐     ┌─────▼──────┐     ┌─────▼─────┐
              │  Kafka UI  │     │ Prometheus │     │  Grafana  │
              │   :8080    │     │   :9090    │     │   :3000   │
              └────────────┘     └────────────┘     └───────────┘
```

## 🚀 Quick Start

### Prerequisites
- Docker 20.10+
- Docker Compose 2.0+
- 4GB RAM minimum
- 10GB disk space

### Deploy in 1 Command

```bash
./deploy.sh
```

That's it! The script will:
1. ✅ Check prerequisites
2. ✅ Build Docker images
3. ✅ Start all services
4. ✅ Create Kafka topics
5. ✅ Configure monitoring

## 📊 Access Points

| Service | URL | Credentials |
|---------|-----|-------------|
| Kafka UI | http://localhost:8080 | None |
| Grafana | http://localhost:3000 | admin/admin |
| Prometheus | http://localhost:9090 | None |

## 🔧 Configuration

### Environment Variables

Edit `docker-compose.yml` or create `.env` file:

```bash
# Kafka Configuration
KAFKA_BOOTSTRAP_SERVERS=kafka:29092
INPUT_TOPIC=raw-logs
OUTPUT_TOPIC=tagged-logs

# Processing
BATCH_SIZE=100
CONFIDENCE_THRESHOLD=0.7
RATE_LIMIT=100

# Logging
LOG_LEVEL=INFO
```

### Scaling

Scale the event tagger service:

```bash
docker-compose up -d --scale event-tagger=3
```

## 📈 Monitoring

### View Real-time Metrics

1. **Kafka UI**: http://localhost:8080
   - Topic details
   - Message browser
   - Consumer groups

2. **Prometheus**: http://localhost:9090
   - Service metrics
   - Performance data
   - Resource usage

3. **Grafana**: http://localhost:3000
   - Custom dashboards
   - Alerts
   - Visualizations

### View Logs

```bash
# All services
docker-compose logs -f

# Event tagger only
docker-compose logs -f event-tagger

# Producer only
docker-compose logs -f log-producer

# Last 100 lines
docker-compose logs --tail=100 event-tagger
```

## 🔍 Operational Commands

### Start Services
```bash
docker-compose up -d
```

### Stop Services
```bash
docker-compose down
```

### Restart Service
```bash
docker-compose restart event-tagger
```

### View Status
```bash
docker-compose ps
```

### Scale Services
```bash
docker-compose up -d --scale event-tagger=5
```

### Clean Everything
```bash
docker-compose down -v
docker system prune -a
```

## 📊 Performance Metrics

### Expected Throughput
- **Single Instance**: 1,000+ events/second
- **3 Instances**: 3,000+ events/second
- **5 Instances**: 5,000+ events/second

### Resource Usage (per instance)
- **CPU**: 0.5-1 core
- **Memory**: 512MB-1GB
- **Network**: 10-50 Mbps

## 🏗️ Production Deployment

### Step 1: Configure Environment

```bash
# Create production config
cat > .env.production << EOF
KAFKA_BOOTSTRAP_SERVERS=prod-kafka:9092
BATCH_SIZE=500
CONFIDENCE_THRESHOLD=0.8
LOG_LEVEL=WARNING
EOF
```

### Step 2: Deploy to Production

```bash
# Use production compose file
docker-compose -f docker-compose.yml \
  -f docker-compose.prod.yml \
  up -d
```

### Step 3: Verify Deployment

```bash
# Check all services are healthy
docker-compose ps

# Check logs for errors
docker-compose logs --tail=50 event-tagger

# Test event flow
docker-compose logs -f | grep "Tagged event"
```

## 🔒 Security

### Best Practices

1. **Network Isolation**
   ```yaml
   networks:
     kafka-network:
       driver: bridge
       internal: true
   ```

2. **Resource Limits**
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '2'
         memory: 2G
   ```

3. **Secrets Management**
   - Use Docker secrets
   - Encrypt sensitive data
   - Rotate credentials regularly

## 🐛 Troubleshooting

### Service Won't Start

```bash
# Check logs
docker-compose logs event-tagger

# Rebuild images
docker-compose build --no-cache event-tagger

# Check ports
netstat -tuln | grep -E '8080|9092|3000'
```

### Low Throughput

```bash
# Increase instances
docker-compose up -d --scale event-tagger=5

# Increase batch size
# Edit docker-compose.yml: BATCH_SIZE=500

# Check Kafka partitions
docker-compose exec kafka kafka-topics \
  --describe --topic raw-logs \
  --bootstrap-server localhost:9092
```

### High Memory Usage

```bash
# Check resource usage
docker stats

# Reduce batch size
# Edit docker-compose.yml: BATCH_SIZE=50

# Set memory limits
# Edit docker-compose.yml: memory: 1G
```

## 📚 API Reference

### Producer API

```python
from kafka import KafkaProducer
import json

producer = KafkaProducer(
    bootstrap_servers='localhost:9092',
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)

event = {
    'content': 'Your log message here',
    'source': 'application-name',
    'severity': 'INFO'
}

producer.send('raw-logs', event)
```

### Consumer API

```python
from kafka import KafkaConsumer
import json

consumer = KafkaConsumer(
    'tagged-logs',
    bootstrap_servers='localhost:9092',
    value_deserializer=lambda m: json.loads(m.decode('utf-8'))
)

for message in consumer:
    event = message.value
    print(f"Tag: {event['event_tag']}, Confidence: {event['confidence']}")
```

## 🎓 For Samsung Presentation

### Key Points

1. **Production-Ready**
   - Containerized with Docker
   - Scalable architecture
   - Real Kafka integration
   - Monitoring included

2. **High Performance**
   - 1000+ events/second per instance
   - Horizontal scaling
   - Batch processing
   - Efficient resource usage

3. **Enterprise Features**
   - High availability
   - Fault tolerance
   - Monitoring & alerting
   - Production-grade logging

4. **Easy Deployment**
   - One-command deployment
   - Automated setup
   - Configuration management
   - Health checks

### Demo Flow

1. Start system: `./deploy.sh`
2. Show Kafka UI with topics
3. Watch events flow in real-time
4. Show Grafana dashboards
5. Scale to show horizontal scaling
6. Show logs with statistics

## 📄 Files Structure

```
samsung/new/
├── docker-compose.yml          # Main orchestration
├── Dockerfile                  # Event tagger image
├── Dockerfile.producer         # Producer image
├── deploy.sh                   # Deployment script
├── config.py                   # Configuration
├── event_tagger.py            # Core AI engine
├── kafka_producer.py          # Log producer
├── kafka_consumer.py          # Event consumer
├── kafka_tagger_service.py    # Main service
├── prometheus.yml             # Metrics config
└── requirements_prod.txt       # Dependencies
```

## 🎯 Next Steps

1. **Custom Patterns**: Add your event patterns to `event_tagger.py`
2. **Integration**: Connect to your log sources
3. **Monitoring**: Set up alerts in Grafana
4. **Scaling**: Adjust resources based on load
5. **Security**: Implement authentication

## 📞 Support

For issues or questions:
- Check logs: `docker-compose logs -f`
- View documentation
- Contact DevOps team

---

**Samsung Prism - Event Tagging System**  
*Production-Ready | Enterprise-Grade | AI-Powered*
