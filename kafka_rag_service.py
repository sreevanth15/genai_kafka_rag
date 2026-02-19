"""
Production Kafka RAG Event Tagging Service
Main service with RAG capabilities for semantic event tagging
"""

import json
import time
import logging
import signal
import os
from datetime import datetime
from typing import Dict, List
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError
from rag_event_tagger import RAGEventTagger
from llm_tagger import LLMEventTagger, HybridEventTagger
from alert_engine import AlertEngine
from event_db import EventDatabase
from config import Config

logging.basicConfig(
    level=getattr(logging, Config.LOG_LEVEL),
    format=Config.LOG_FORMAT
)
logger = logging.getLogger(__name__)


class KafkaRAGService:
    """Production Kafka service with RAG-based event tagging"""
    
    def __init__(self):
        self.running = True
        self.use_rag = os.getenv('USE_RAG', 'false').lower() == 'true'
        self.use_llm = os.getenv('USE_LLM', 'false').lower() == 'true'
        
        # Initialize database
        try:
            self.db = EventDatabase()
            logger.info("Database connection initialized")
        except Exception as e:
            logger.warning(f"Database initialization failed: {e}. Continuing without DB.")
            self.db = None
        
        # Initialize alert engine
        self.alert_engine = AlertEngine(db=self.db)
        
        # Initialize tagger
        self.tagger = self._create_tagger()
        
        self.consumer = self._create_consumer()
        self.producer = self._create_producer()
        self.batch = []
        
        self.stats = {
            'processed': 0,
            'tagged': 0,
            'errors': 0,
            'alerts_triggered': 0,
            'start_time': time.time()
        }
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _create_tagger(self):
        """Create appropriate tagger based on configuration"""
        if self.use_llm:
            logger.info("Initializing Hybrid tagger (RAG + LLM + Pattern)...")
            qdrant_host = os.getenv('QDRANT_HOST', 'localhost')
            qdrant_port = int(os.getenv('QDRANT_PORT', '6333'))
            
            # Import pattern tagger
            from event_tagger import EventTagger
            pattern_tagger = EventTagger()
            
            # Create RAG tagger
            rag_tagger = RAGEventTagger(qdrant_host=qdrant_host, qdrant_port=qdrant_port)
            
            # Create LLM tagger
            llm_tagger = LLMEventTagger()
            
            # Return hybrid tagger
            return HybridEventTagger(
                rag_tagger=rag_tagger,
                llm_tagger=llm_tagger,
                pattern_tagger=pattern_tagger
            )
        elif self.use_rag:
            logger.info("Initializing RAG-based tagger...")
            qdrant_host = os.getenv('QDRANT_HOST', 'localhost')
            qdrant_port = int(os.getenv('QDRANT_PORT', '6333'))
            return RAGEventTagger(qdrant_host=qdrant_host, qdrant_port=qdrant_port)
        else:
            logger.info("Initializing pattern-based tagger...")
            from event_tagger import EventTagger
            return EventTagger()
    
    def _create_consumer(self) -> KafkaConsumer:
        """Create Kafka consumer"""
        logger.info(f"Creating consumer for topic: {Config.INPUT_TOPIC}")
        
        return KafkaConsumer(
            Config.INPUT_TOPIC,
            bootstrap_servers=Config.KAFKA_BOOTSTRAP_SERVERS,
            group_id=Config.CONSUMER_GROUP_ID,
            auto_offset_reset='earliest',
            enable_auto_commit=Config.ENABLE_AUTO_COMMIT,
            auto_commit_interval_ms=Config.AUTO_COMMIT_INTERVAL_MS,
            session_timeout_ms=Config.SESSION_TIMEOUT_MS,
            heartbeat_interval_ms=Config.HEARTBEAT_INTERVAL_MS,
            max_poll_records=Config.MAX_POLL_RECORDS,
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
            consumer_timeout_ms=1000
        )
    
    def _create_producer(self) -> KafkaProducer:
        """Create Kafka producer"""
        logger.info(f"Creating producer for topic: {Config.OUTPUT_TOPIC}")
        
        return KafkaProducer(
            bootstrap_servers=Config.KAFKA_BOOTSTRAP_SERVERS,
            value_serializer=lambda v: json.dumps(v).encode('utf-8'),
            key_serializer=lambda k: k.encode('utf-8') if k else None,
            acks='all',
            retries=Config.MAX_RETRIES,
            max_in_flight_requests_per_connection=5,
            compression_type='gzip',
            batch_size=16384,
            linger_ms=10,
            retry_backoff_ms=Config.RETRY_BACKOFF_MS
        )
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, shutting down gracefully...")
        self.running = False
    
    def process_batch(self, events: List[Dict]):
        """Process a batch of events"""
        tagged_events = []
        
        for event in events:
            try:
                # Tag the event
                if self.use_llm:
                    # Use hybrid tagger
                    prediction = self.tagger.predict(event.get('Content', ''))
                    tagged_event = event.copy()
                    tagged_event['tags'] = prediction['tags']
                    tagged_event['confidence'] = prediction['confidence']
                    tagged_event['tagging_method'] = prediction['method']
                else:
                    # Use RAG or Pattern tagger
                    tagged_event = self.tagger.tag_event(event)
                
                if tagged_event:
                    # Add processing metadata
                    tagged_event['processing_time'] = datetime.utcnow().isoformat()
                    tagged_event['use_rag'] = self.use_rag
                    tagged_event['use_llm'] = self.use_llm
                    tagged_events.append(tagged_event)
                    self.stats['tagged'] += 1
                    
                    # Save to database if available
                    if self.db:
                        try:
                            # Extract tags - handle both 'tags' list and 'event_tag' string
                            tags = tagged_event.get('tags', [])
                            if not tags:
                                # Fallback to event_tag field
                                event_tag = tagged_event.get('event_tag')
                                if event_tag:
                                    tags = [event_tag] if isinstance(event_tag, str) else event_tag
                            
                            if not isinstance(tags, list):
                                tags = [tags] if tags else []
                            
                            confidence = tagged_event.get('confidence', 0.0)
                            method = tagged_event.get('tagging_method') or tagged_event.get('method', 'pattern')
                            search_score = tagged_event.get('search_score')
                            
                            self.db.save_event(
                                event_data=tagged_event,
                                tags=tags,
                                confidence=confidence,
                                method=method,
                                search_score=search_score
                            )
                        except Exception as db_error:
                            logger.error(f"Failed to save event to DB: {db_error}")
                    
                    # Check for alerts
                    alerts = self.alert_engine.evaluate_event(tagged_event)
                    if alerts:
                        self.stats['alerts_triggered'] += len(alerts)
                        logger.warning(f"Triggered {len(alerts)} alerts for event")
                
                self.stats['processed'] += 1
                
            except Exception as e:
                logger.error(f"Error tagging event: {e}")
                self.stats['errors'] += 1
        
        return tagged_events
    
    def publish_events(self, events: List[Dict]):
        """Publish tagged events to output topic"""
        for event in events:
            try:
                # Use original line_id as key for partitioning
                key = str(event.get('line_id', ''))
                
                future = self.producer.send(
                    Config.OUTPUT_TOPIC,
                    value=event,
                    key=key
                )
                
                # Wait for critical events
                if event.get('event_tag') in ['E9', 'E15']:
                    future.get(timeout=10)
                
            except KafkaError as e:
                logger.error(f"Failed to publish event: {e}")
                self.stats['errors'] += 1
    
    def run(self):
        """Main processing loop"""
        mode = []
        if self.use_llm:
            mode.append("HYBRID (RAG+LLM+Pattern)")
        elif self.use_rag:
            mode.append("RAG-BASED")
        else:
            mode.append("PATTERN-BASED")
        
        logger.info("="*80)
        logger.info(f"KAFKA EVENT TAGGING SERVICE - {' '.join(mode)}")
        logger.info("="*80)
        logger.info(f"Input Topic: {Config.INPUT_TOPIC}")
        logger.info(f"Output Topic: {Config.OUTPUT_TOPIC}")
        logger.info(f"Batch Size: {Config.BATCH_SIZE}")
        logger.info(f"RAG Enabled: {self.use_rag}")
        logger.info(f"LLM Enabled: {self.use_llm}")
        logger.info(f"Database: {'Connected' if self.db else 'Disabled'}")
        logger.info(f"Alerts: {len(self.alert_engine.rules)} rules active")
        logger.info("="*80)
        
        try:
            while self.running:
                try:
                    # Poll for messages
                    for message in self.consumer:
                        if not self.running:
                            break
                        
                        event = message.value
                        self.batch.append(event)
                        
                        # Process batch when full
                        if len(self.batch) >= Config.BATCH_SIZE:
                            tagged_events = self.process_batch(self.batch)
                            self.publish_events(tagged_events)
                            self.batch = []
                            
                            # Log statistics
                            if self.stats['processed'] % Config.STATS_INTERVAL == 0:
                                self._log_stats()
                
                except StopIteration:
                    # Consumer timeout
                    if self.batch:
                        # Process remaining events
                        tagged_events = self.process_batch(self.batch)
                        self.publish_events(tagged_events)
                        self.batch = []
                    
                    time.sleep(0.1)
                    continue
        
        except Exception as e:
            logger.error(f"Service error: {e}")
        finally:
            self.close()
    
    def _log_stats(self):
        """Log service statistics"""
        elapsed = time.time() - self.stats['start_time']
        rate = self.stats['processed'] / elapsed if elapsed > 0 else 0
        
        logger.info(
            f"Service Stats - "
            f"Processed: {self.stats['processed']}, "
            f"Tagged: {self.stats['tagged']}, "
            f"Errors: {self.stats['errors']}, "
            f"Alerts: {self.stats['alerts_triggered']}, "
            f"Rate: {rate:.2f} events/sec"
        )
        
        # Log tagger statistics
        if hasattr(self.tagger, 'get_statistics'):
            tagger_stats = self.tagger.get_statistics()
            logger.info(f"Tagger Stats - {tagger_stats}")
        elif hasattr(self.tagger, 'get_stats'):
            tagger_stats = self.tagger.get_stats()
            logger.info(f"Tagger Stats - {tagger_stats}")
        
        # Log alert engine stats
        alert_stats = self.alert_engine.get_stats()
        logger.info(f"Alert Stats - {alert_stats}")
    
    def close(self):
        """Close service"""
        logger.info("Closing service...")
        
        # Process any remaining events
        if self.batch:
            tagged_events = self.process_batch(self.batch)
            self.publish_events(tagged_events)
        
        # Close database
        if self.db:
            self.db.close()
        
        # Close connections
        if self.producer:
            self.producer.flush()
            self.producer.close()
        
        if self.consumer:
            self.consumer.close()
        
        self._log_stats()
        
        if hasattr(self.tagger, 'print_statistics'):
            self.tagger.print_statistics()


def main():
    """Main entry point"""
    Config.validate()
    
    service = KafkaRAGService()
    service.run()


if __name__ == "__main__":
    main()
