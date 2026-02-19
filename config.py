"""
Production Configuration for Kafka Event Tagging System
"""

import os
from typing import Optional

class Config:
    """Production configuration"""
    
    # Kafka Configuration
    KAFKA_BOOTSTRAP_SERVERS = os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')
    INPUT_TOPIC = os.getenv('INPUT_TOPIC', 'raw-logs')
    OUTPUT_TOPIC = os.getenv('OUTPUT_TOPIC', 'tagged-logs')
    CONSUMER_GROUP_ID = os.getenv('CONSUMER_GROUP_ID', 'event-tagger-group')
    
    # Processing Configuration
    BATCH_SIZE = int(os.getenv('BATCH_SIZE', '100'))
    CONFIDENCE_THRESHOLD = float(os.getenv('CONFIDENCE_THRESHOLD', '0.7'))
    MAX_POLL_RECORDS = int(os.getenv('MAX_POLL_RECORDS', '500'))
    
    # Performance Configuration
    ENABLE_AUTO_COMMIT = os.getenv('ENABLE_AUTO_COMMIT', 'true').lower() == 'true'
    AUTO_COMMIT_INTERVAL_MS = int(os.getenv('AUTO_COMMIT_INTERVAL_MS', '5000'))
    SESSION_TIMEOUT_MS = int(os.getenv('SESSION_TIMEOUT_MS', '30000'))
    HEARTBEAT_INTERVAL_MS = int(os.getenv('HEARTBEAT_INTERVAL_MS', '10000'))
    
    # Logging Configuration
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Monitoring Configuration
    ENABLE_METRICS = os.getenv('ENABLE_METRICS', 'true').lower() == 'true'
    METRICS_PORT = int(os.getenv('METRICS_PORT', '8000'))
    STATS_INTERVAL = int(os.getenv('STATS_INTERVAL', '100'))
    
    # Retry Configuration
    MAX_RETRIES = int(os.getenv('MAX_RETRIES', '3'))
    RETRY_BACKOFF_MS = int(os.getenv('RETRY_BACKOFF_MS', '1000'))
    
    # Data Configuration
    DATA_FILE = os.getenv('DATA_FILE', 'HDFS_2k.log_structured.csv')
    
    @classmethod
    def validate(cls) -> bool:
        """Validate configuration"""
        required_fields = [
            'KAFKA_BOOTSTRAP_SERVERS',
            'INPUT_TOPIC',
            'OUTPUT_TOPIC'
        ]
        
        for field in required_fields:
            if not getattr(cls, field):
                raise ValueError(f"Missing required configuration: {field}")
        
        return True
    
    @classmethod
    def to_dict(cls) -> dict:
        """Convert configuration to dictionary"""
        return {
            key: value for key, value in cls.__dict__.items()
            if not key.startswith('_') and not callable(value)
        }
