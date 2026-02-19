"""
Kafka Log Producer - Sends HDFS logs to Kafka topic
"""

import csv
import json
import time
import logging
from kafka import KafkaProducer
from kafka.errors import KafkaError
from config import Config

logging.basicConfig(
    level=getattr(logging, Config.LOG_LEVEL),
    format=Config.LOG_FORMAT
)
logger = logging.getLogger(__name__)


def create_producer():
    """Create Kafka producer"""
    return KafkaProducer(
        bootstrap_servers=Config.KAFKA_BOOTSTRAP_SERVERS,
        value_serializer=lambda v: json.dumps(v).encode('utf-8'),
        key_serializer=lambda k: k.encode('utf-8') if k else None,
        acks='all',
        retries=Config.MAX_RETRIES,
        max_in_flight_requests_per_connection=5
    )


def load_data(file_path):
    """Load log data from CSV"""
    events = []
    with open(file_path, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Keep field names as-is from CSV (LineId, Content, etc.)
            events.append(row)
    return events


def main():
    logger.info("Starting Kafka Log Producer")
    logger.info(f"Configuration: {Config.to_dict()}")
    
    # Connect to Kafka
    logger.info(f"Connecting to Kafka: {Config.KAFKA_BOOTSTRAP_SERVERS}")
    producer = create_producer()
    
    # Load data
    data_file = Config.DATA_FILE
    logger.info(f"Loading data from {data_file}")
    events = load_data(data_file)
    logger.info(f"Loaded {len(events)} events")
    
    # Send events
    sent = 0
    errors = 0
    start_time = time.time()
    
    try:
        for event in events:
            # Add metadata
            event_with_meta = {
                'LineId': event.get('LineId', ''),
                'Content': event.get('Content', ''),
                'content': event.get('Content', ''),  # Add lowercase version too
                'timestamp': event.get('Date', ''),
                'component': event.get('Component', 'HDFS'),
                'level': event.get('Level', 'INFO'),
                'event_id': event.get('LineId', ''),
                'message': event.get('Content', '')  # Alternative field name
            }
            
            try:
                # Send to Kafka
                future = producer.send(
                    Config.OUTPUT_TOPIC,
                    value=event_with_meta,
                    key=event.get('LineId', '')
                )
                future.get(timeout=10)
                sent += 1
                
                # Log progress
                if sent % Config.STATS_INTERVAL == 0:
                    elapsed = time.time() - start_time
                    rate = sent / elapsed if elapsed > 0 else 0
                    logger.info(f"Producer Stats - Sent: {sent}, Errors: {errors}, Rate: {rate:.2f} events/sec")
                
                # Rate limiting
                if hasattr(Config, 'RATE_LIMIT'):
                    time.sleep(1.0 / Config.RATE_LIMIT)
                    
            except KafkaError as e:
                logger.error(f"Failed to send event: {e}")
                errors += 1
        
        # Final stats
        elapsed = time.time() - start_time
        rate = sent / elapsed if elapsed > 0 else 0
        logger.info(f"Producer Stats - Sent: {sent}, Errors: {errors}, Rate: {rate:.2f} events/sec")
        logger.info("All events sent successfully")
        
    finally:
        producer.flush()
        producer.close()


if __name__ == "__main__":
    main()
