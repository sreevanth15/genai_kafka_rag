# 🔴 Real-Time Log Ingestion Guide

## From CSV File to Live Log Streaming

**Current Status:** Using static CSV file (HDFS_2k.log_structured.csv) for demo  
**Goal:** Switch to real-time log ingestion from live sources  
**Difficulty:** Easy to Moderate (depends on source)

---

## 📊 Current Setup vs Real-Time

| Aspect | Current (CSV) | Real-Time |
|--------|---------------|-----------|
| **Source** | Static file (2,000 events) | Live log streams |
| **Refresh** | Manual re-run | Continuous streaming |
| **Latency** | N/A | Seconds to milliseconds |
| **Use Case** | Demo, Testing, Training | Production monitoring |
| **Data Flow** | Batch processing | Stream processing |

---

## 🎯 Real-Time Ingestion Options

### Option 1: Tail Log Files (Easiest) ⭐ Recommended
**Best for:** Server logs, application logs, system logs  
**Time to implement:** 15 minutes  
**Example sources:**
- `/var/log/syslog`
- `/var/log/apache2/access.log`
- `/opt/app/logs/application.log`
- Docker container logs

### Option 2: Syslog Listener
**Best for:** Network devices, multiple servers  
**Time to implement:** 30 minutes  
**Port:** UDP 514 or TCP 514

### Option 3: HTTP/REST API Endpoint
**Best for:** Application logs, webhooks, custom integrations  
**Time to implement:** 20 minutes  
**Endpoint:** POST /api/logs

### Option 4: Watch Directory for New Files
**Best for:** Batch files, rotating logs, exports  
**Time to implement:** 20 minutes  
**Example:** Monitor `/logs/incoming/` folder

### Option 5: Integration Adapters
**Best for:** Enterprise environments  
**Time to implement:** 1-2 hours  
**Tools:** Filebeat, Fluentd, Logstash, Splunk forwarder

---

## 🚀 Implementation Guide

---

## **Option 1: Tail Log Files** (Recommended for Quick Start)

### Step 1: Create Real-Time Producer

Create `kafka_producer_realtime.py`:

```python
"""
Real-Time Kafka Log Producer - Tails log files and streams to Kafka
"""

import json
import time
import logging
import re
from kafka import KafkaProducer
from kafka.errors import KafkaError
from config import Config
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class LogTailer:
    """Tail log files and send to Kafka in real-time"""
    
    def __init__(self, log_files, producer):
        self.log_files = log_files if isinstance(log_files, list) else [log_files]
        self.producer = producer
        self.file_positions = {}
        self.event_counter = 0
        
    def tail_file(self, file_path):
        """Tail a single log file"""
        file_path = Path(file_path)
        
        if not file_path.exists():
            logger.warning(f"Log file does not exist: {file_path}")
            return
        
        # Open file and seek to end (or last known position)
        with open(file_path, 'r') as f:
            # If we've seen this file before, resume from last position
            if str(file_path) in self.file_positions:
                f.seek(self.file_positions[str(file_path)])
            else:
                # For new file, go to end
                f.seek(0, 2)  # Seek to end
                
            while True:
                line = f.readline()
                
                if line:
                    # Process new line
                    self.process_log_line(line, file_path)
                    self.file_positions[str(file_path)] = f.tell()
                else:
                    # No new lines, wait a bit
                    time.sleep(0.1)
                    
                    # Check if file was rotated
                    if not file_path.exists():
                        logger.info(f"File rotated: {file_path}")
                        break
    
    def process_log_line(self, line, source_file):
        """Parse and send log line to Kafka"""
        line = line.strip()
        if not line:
            return
        
        # Extract log components (customize based on your log format)
        event = self.parse_log_line(line, source_file)
        
        # Send to Kafka
        try:
            self.producer.send(
                Config.OUTPUT_TOPIC,
                value=event,
                key=str(self.event_counter)
            )
            self.event_counter += 1
            
            if self.event_counter % 100 == 0:
                logger.info(f"Sent {self.event_counter} events to Kafka")
                
        except KafkaError as e:
            logger.error(f"Failed to send event: {e}")
    
    def parse_log_line(self, line, source_file):
        """Parse log line into structured event"""
        # Example: Parse standard log format
        # Customize this based on your log format
        
        # Try to extract timestamp, level, message
        timestamp_match = re.match(r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})', line)
        level_match = re.search(r'\b(DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)\b', line, re.IGNORECASE)
        
        event = {
            'LineId': str(self.event_counter),
            'Content': line,
            'content': line,
            'message': line,
            'timestamp': timestamp_match.group(1) if timestamp_match else time.strftime('%Y-%m-%d %H:%M:%S'),
            'level': level_match.group(1).upper() if level_match else 'INFO',
            'source_file': str(source_file),
            'component': source_file.stem,
            'event_id': str(self.event_counter)
        }
        
        return event
    
    def run(self):
        """Start tailing all log files"""
        logger.info(f"Starting real-time log tailer for {len(self.log_files)} files")
        
        import threading
        threads = []
        
        for log_file in self.log_files:
            thread = threading.Thread(target=self.tail_file, args=(log_file,))
            thread.daemon = True
            thread.start()
            threads.append(thread)
            logger.info(f"Tailing: {log_file}")
        
        # Keep main thread alive
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Shutting down...")


def create_producer():
    """Create Kafka producer"""
    return KafkaProducer(
        bootstrap_servers=Config.KAFKA_BOOTSTRAP_SERVERS,
        value_serializer=lambda v: json.dumps(v).encode('utf-8'),
        key_serializer=lambda k: k.encode('utf-8') if k else None,
        acks='all',
        retries=Config.MAX_RETRIES
    )


def main():
    logger.info("Starting Real-Time Kafka Log Producer")
    
    # Connect to Kafka
    producer = create_producer()
    
    # Configure log files to tail
    log_files = [
        '/var/log/syslog',                    # System logs
        '/var/log/apache2/access.log',        # Apache logs
        '/opt/app/logs/application.log',      # Custom app logs
        # Add your log files here
    ]
    
    # Or use environment variable
    import os
    if os.getenv('LOG_FILES'):
        log_files = os.getenv('LOG_FILES').split(',')
    
    # Start tailer
    tailer = LogTailer(log_files, producer)
    tailer.run()


if __name__ == "__main__":
    main()
```

### Step 2: Update Docker Compose

```yaml
# Add to docker-compose.yml
  kafka_producer_realtime:
    build:
      context: .
      dockerfile: Dockerfile.producer
    container_name: kafka_producer_realtime
    environment:
      - KAFKA_BOOTSTRAP_SERVERS=kafka:29092
      - OUTPUT_TOPIC=raw-logs
      - LOG_FILES=/logs/app.log,/logs/system.log
    volumes:
      - /var/log:/logs:ro  # Mount host logs (read-only)
    command: python kafka_producer_realtime.py
    depends_on:
      - kafka
    restart: unless-stopped
```

### Step 3: Deploy

```bash
# Stop CSV-based producer
docker-compose stop kafka_producer

# Start real-time producer
docker-compose up -d kafka_producer_realtime

# Check logs
docker-compose logs -f kafka_producer_realtime
```

---

## **Option 2: Syslog Listener**

### Implementation

Create `kafka_producer_syslog.py`:

```python
"""
Syslog Listener - Receives logs via syslog protocol and sends to Kafka
"""

import json
import logging
import socketserver
from kafka import KafkaProducer
from config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SyslogHandler(socketserver.BaseRequestHandler):
    """Handle incoming syslog messages"""
    
    def __init__(self, *args, producer=None, **kwargs):
        self.producer = producer
        self.counter = 0
        super().__init__(*args, **kwargs)
    
    def handle(self):
        """Process syslog message"""
        data = self.request[0].strip()
        
        try:
            message = data.decode('utf-8')
            logger.debug(f"Received: {message[:100]}")
            
            # Parse syslog format (RFC 3164 or RFC 5424)
            event = self.parse_syslog(message)
            
            # Send to Kafka
            self.producer.send(
                Config.OUTPUT_TOPIC,
                value=event,
                key=str(self.counter)
            )
            self.counter += 1
            
            if self.counter % 100 == 0:
                logger.info(f"Processed {self.counter} syslog messages")
                
        except Exception as e:
            logger.error(f"Error processing syslog: {e}")
    
    def parse_syslog(self, message):
        """Parse syslog message"""
        import re
        
        # Simple parser (customize for your format)
        parts = message.split(' ', 5)
        
        event = {
            'LineId': str(self.counter),
            'Content': message,
            'content': message,
            'message': parts[-1] if len(parts) > 5 else message,
            'timestamp': ' '.join(parts[:3]) if len(parts) >= 3 else '',
            'hostname': parts[3] if len(parts) >= 4 else 'unknown',
            'component': parts[4] if len(parts) >= 5 else 'syslog',
            'level': 'INFO',
            'event_id': str(self.counter)
        }
        
        return event


def main():
    logger.info("Starting Syslog Listener")
    
    # Create Kafka producer
    producer = KafkaProducer(
        bootstrap_servers=Config.KAFKA_BOOTSTRAP_SERVERS,
        value_serializer=lambda v: json.dumps(v).encode('utf-8')
    )
    
    # Create handler with producer
    handler_class = lambda *args, **kwargs: SyslogHandler(*args, producer=producer, **kwargs)
    
    # Start UDP server on port 514
    HOST, PORT = "0.0.0.0", 514
    
    try:
        server = socketserver.UDPServer((HOST, PORT), handler_class)
        logger.info(f"Syslog listener started on {HOST}:{PORT}")
        server.serve_forever()
    except PermissionError:
        logger.error("Port 514 requires root. Try port 5514 instead.")
        PORT = 5514
        server = socketserver.UDPServer((HOST, PORT), handler_class)
        logger.info(f"Syslog listener started on {HOST}:{PORT}")
        server.serve_forever()


if __name__ == "__main__":
    main()
```

---

## **Option 3: HTTP REST API**

### Implementation

Create `kafka_producer_http.py`:

```python
"""
HTTP API Log Receiver - Accept logs via REST API and send to Kafka
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from kafka import KafkaProducer
from config import Config
import json
import logging
from typing import Optional, List

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Log Ingestion API")

# Kafka producer
producer = KafkaProducer(
    bootstrap_servers=Config.KAFKA_BOOTSTRAP_SERVERS,
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)

counter = 0


class LogEntry(BaseModel):
    """Log entry model"""
    message: str
    level: Optional[str] = "INFO"
    component: Optional[str] = "api"
    timestamp: Optional[str] = None
    metadata: Optional[dict] = {}


@app.post("/api/logs")
async def ingest_log(log: LogEntry):
    """Ingest a single log entry"""
    global counter
    
    try:
        event = {
            'LineId': str(counter),
            'Content': log.message,
            'content': log.message,
            'message': log.message,
            'level': log.level,
            'component': log.component,
            'timestamp': log.timestamp or '',
            'event_id': str(counter),
            **log.metadata
        }
        
        producer.send(Config.OUTPUT_TOPIC, value=event, key=str(counter))
        counter += 1
        
        return {"status": "success", "event_id": counter - 1}
        
    except Exception as e:
        logger.error(f"Failed to ingest log: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/logs/batch")
async def ingest_logs_batch(logs: List[LogEntry]):
    """Ingest multiple log entries"""
    global counter
    
    try:
        for log in logs:
            event = {
                'LineId': str(counter),
                'Content': log.message,
                'content': log.message,
                'message': log.message,
                'level': log.level,
                'component': log.component,
                'timestamp': log.timestamp or '',
                'event_id': str(counter),
                **log.metadata
            }
            
            producer.send(Config.OUTPUT_TOPIC, value=event, key=str(counter))
            counter += 1
        
        return {"status": "success", "count": len(logs)}
        
    except Exception as e:
        logger.error(f"Failed to ingest logs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health():
    """Health check"""
    return {"status": "healthy", "events_ingested": counter}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
```

**Usage:**
```bash
# Send single log
curl -X POST http://localhost:8001/api/logs \
  -H "Content-Type: application/json" \
  -d '{"message": "User login failed", "level": "ERROR", "component": "auth"}'

# Send batch
curl -X POST http://localhost:8001/api/logs/batch \
  -H "Content-Type: application/json" \
  -d '[
    {"message": "Log 1", "level": "INFO"},
    {"message": "Log 2", "level": "ERROR"}
  ]'
```

---

## **Option 4: Watch Directory**

### Implementation

Create `kafka_producer_directory_watch.py`:

```python
"""
Directory Watcher - Monitor directory for new log files
"""

import json
import time
import logging
from kafka import KafkaProducer
from config import Config
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LogFileHandler(FileSystemEventHandler):
    """Handle new log files"""
    
    def __init__(self, producer):
        self.producer = producer
        self.counter = 0
    
    def on_created(self, event):
        """Process new file"""
        if event.is_directory:
            return
        
        file_path = Path(event.src_path)
        
        # Only process log files
        if file_path.suffix not in ['.log', '.txt']:
            return
        
        logger.info(f"New file detected: {file_path}")
        self.process_file(file_path)
    
    def on_modified(self, event):
        """Process modified file"""
        if event.is_directory:
            return
        
        file_path = Path(event.src_path)
        
        if file_path.suffix in ['.log', '.txt']:
            self.process_file(file_path)
    
    def process_file(self, file_path):
        """Read and send file contents"""
        try:
            with open(file_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        event = {
                            'LineId': str(self.counter),
                            'Content': line,
                            'content': line,
                            'message': line,
                            'source_file': str(file_path),
                            'component': file_path.stem,
                            'level': 'INFO',
                            'event_id': str(self.counter)
                        }
                        
                        self.producer.send(
                            Config.OUTPUT_TOPIC,
                            value=event,
                            key=str(self.counter)
                        )
                        self.counter += 1
            
            logger.info(f"Processed {file_path}: {self.counter} events")
            
        except Exception as e:
            logger.error(f"Error processing {file_path}: {e}")


def main():
    logger.info("Starting Directory Watcher")
    
    # Create producer
    producer = KafkaProducer(
        bootstrap_servers=Config.KAFKA_BOOTSTRAP_SERVERS,
        value_serializer=lambda v: json.dumps(v).encode('utf-8')
    )
    
    # Watch directory
    watch_dir = "/logs/incoming"  # Configure this
    
    event_handler = LogFileHandler(producer)
    observer = Observer()
    observer.schedule(event_handler, watch_dir, recursive=True)
    observer.start()
    
    logger.info(f"Watching directory: {watch_dir}")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    
    observer.join()


if __name__ == "__main__":
    main()
```

---

## **Option 5: Filebeat Integration** (Enterprise)

### Filebeat Configuration

Create `filebeat.yml`:

```yaml
filebeat.inputs:
  - type: log
    enabled: true
    paths:
      - /var/log/*.log
      - /opt/app/logs/*.log
    fields:
      log_type: application
      environment: production

output.kafka:
  hosts: ["localhost:9092"]
  topic: "raw-logs"
  partition.round_robin:
    reachable_only: false
  required_acks: 1
  compression: gzip
  max_message_bytes: 1000000
```

### Docker Compose for Filebeat

```yaml
  filebeat:
    image: docker.elastic.co/beats/filebeat:8.11.0
    container_name: filebeat
    user: root
    volumes:
      - ./filebeat.yml:/usr/share/filebeat/filebeat.yml:ro
      - /var/log:/var/log:ro
    command: filebeat -e -strict.perms=false
    depends_on:
      - kafka
```

---

## 🔄 Switching from CSV to Real-Time

### Quick Switch (No Code Changes)

**Option A: Replace CSV with Live Stream**
```bash
# Stop current producer
docker-compose stop kafka_producer

# Start real-time producer
docker-compose up -d kafka_producer_realtime
```

**Option B: Run Both (Demo + Real-Time)**
```bash
# Keep CSV producer for testing
# Add real-time producer for production monitoring
docker-compose up -d kafka_producer kafka_producer_realtime
```

---

## 📊 Testing Real-Time Ingestion

### Test 1: Generate Fake Logs
```bash
# Create test log
while true; do
  echo "$(date '+%Y-%m-%d %H:%M:%S') INFO Test message $(( RANDOM % 1000 ))" >> /tmp/test.log
  sleep 1
done
```

### Test 2: Send via HTTP API
```bash
# Send test log
curl -X POST http://localhost:8001/api/logs \
  -H "Content-Type: application/json" \
  -d '{"message": "Test real-time ingestion", "level": "INFO"}'
```

### Test 3: Check Dashboard
```bash
# Open dashboard
open http://localhost:8000

# Should see new events coming in real-time
```

---

## 🎯 Recommended Setup for Production

```yaml
# docker-compose.yml - Production Real-Time Setup

  # HTTP API for application logs
  log_api:
    build: .
    container_name: log_api
    command: python kafka_producer_http.py
    ports:
      - "8001:8001"
    environment:
      - KAFKA_BOOTSTRAP_SERVERS=kafka:29092
    depends_on:
      - kafka

  # File tailer for system logs
  log_tailer:
    build: .
    container_name: log_tailer
    command: python kafka_producer_realtime.py
    environment:
      - KAFKA_BOOTSTRAP_SERVERS=kafka:29092
      - LOG_FILES=/logs/system.log,/logs/app.log
    volumes:
      - /var/log:/logs:ro
    depends_on:
      - kafka

  # Syslog listener for network devices
  syslog_listener:
    build: .
    container_name: syslog_listener
    command: python kafka_producer_syslog.py
    ports:
      - "5514:5514/udp"
    environment:
      - KAFKA_BOOTSTRAP_SERVERS=kafka:29092
    depends_on:
      - kafka
```

---

## ✅ Quick Start: Enable Real-Time Now

**To get started with real-time in 5 minutes:**

Would you like me to:
1. ✅ Create the real-time producer files
2. ✅ Update docker-compose.yml
3. ✅ Add all necessary code
4. ✅ Deploy and test

Just let me know which option you prefer (I recommend Option 1: Log Tailer for easiest start)!

---

**Last Updated:** February 19, 2026  
**Status:** Ready to implement real-time ingestion
