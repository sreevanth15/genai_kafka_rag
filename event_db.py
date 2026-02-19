"""
Database persistence layer for event tracking
"""
import psycopg2
from psycopg2.extras import Json, execute_values
import logging
from typing import Dict, List, Optional
from datetime import datetime
import time
import re

logger = logging.getLogger(__name__)

class EventDatabase:
    """Database handler for event persistence"""
    
    def __init__(self, host="postgres", port=5432, database="event_tracking", 
                 user="admin", password="admin123", max_retries=5):
        self.conn_params = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password
        }
        self.max_retries = max_retries
        self.conn = None
        self._connect()
    
    def _connect(self):
        """Establish database connection with retry logic"""
        for attempt in range(self.max_retries):
            try:
                self.conn = psycopg2.connect(**self.conn_params)
                self.conn.autocommit = False
                logger.info("✓ Connected to Postgres database")
                return
            except Exception as e:
                if attempt < self.max_retries - 1:
                    logger.warning(f"DB connection attempt {attempt + 1}/{self.max_retries} failed, retrying...")
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    logger.error(f"Failed to connect to database after {self.max_retries} attempts: {e}")
                    raise
    
    def _ensure_connection(self):
        """Ensure database connection is alive"""
        try:
            if self.conn.closed:
                self._connect()
        except Exception:
            self._connect()
    
    def save_event(self, event_data: Dict, tags: List[str], 
                   confidence: float, method: str, search_score: Optional[float] = None):
        """Save raw event and tagged event to database"""
        try:
            self._ensure_connection()
            cursor = self.conn.cursor()
            
            # Parse event data - handle multiple field name formats
            event_id = (event_data.get('event_id') or event_data.get('LineId') or 
                       event_data.get('line_id') or f"evt_{int(datetime.now().timestamp() * 1000)}")
            content = (event_data.get('Content') or event_data.get('content') or 
                      event_data.get('message') or '')
            
            # Extract fields
            user_id = self._extract_field(content, 'user')
            action_type = tags[0] if tags else (event_data.get('event_tag') or 'UNKNOWN')
            ip_address = self._extract_ip(content)
            location = self._extract_field(content, 'location')
            device = self._extract_field(content, 'device')
            
            # Save raw event
            cursor.execute("""
                INSERT INTO raw_events 
                (event_id, user_id, action_type, ip_address, location, device, content, raw_data)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (event_id) DO NOTHING
            """, (
                event_id,
                user_id,
                action_type,
                ip_address,
                location,
                device,
                content,
                Json(event_data)
            ))
            
            # Save tagged event
            cursor.execute("""
                INSERT INTO tagged_events 
                (event_id, tags, confidence, tagging_method, search_score)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                event_id,
                tags,
                confidence,
                method,
                search_score
            ))
            
            self.conn.commit()
            logger.debug(f"Saved event {event_id} to database")
            return event_id
            
        except Exception as e:
            logger.error(f"Failed to save event: {e}")
            if self.conn:
                self.conn.rollback()
            return None
    
    def save_alert(self, event_id: str, alert_type: str, severity: str, message: str):
        """Save alert to database"""
        try:
            self._ensure_connection()
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO alerts (event_id, alert_type, severity, message)
                VALUES (%s, %s, %s, %s)
            """, (event_id, alert_type, severity, message))
            self.conn.commit()
            logger.info(f"✓ Alert saved: [{severity}] {alert_type} - {message}")
        except Exception as e:
            logger.error(f"Failed to save alert: {e}")
            if self.conn:
                self.conn.rollback()
    
    def save_feedback(self, event_id: str, original_tag: str, corrected_tag: str, corrected_by: str = 'user'):
        """Save user feedback for tag correction"""
        try:
            self._ensure_connection()
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO feedback (event_id, original_tag, corrected_tag, corrected_by)
                VALUES (%s, %s, %s, %s)
            """, (event_id, original_tag, corrected_tag, corrected_by))
            self.conn.commit()
            logger.info(f"✓ Feedback saved: {original_tag} → {corrected_tag}")
        except Exception as e:
            logger.error(f"Failed to save feedback: {e}")
            if self.conn:
                self.conn.rollback()
    
    def get_recent_events(self, limit: int = 100):
        """Get recent events with tags"""
        try:
            self._ensure_connection()
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT 
                    r.event_id, r.user_id, r.action_type, r.ip_address,
                    r.location, r.device, r.content, r.timestamp,
                    t.tags, t.confidence, t.tagging_method, t.search_score
                FROM raw_events r
                LEFT JOIN tagged_events t ON r.event_id = t.event_id
                ORDER BY r.timestamp DESC
                LIMIT %s
            """, (limit,))
            return cursor.fetchall()
        except Exception as e:
            logger.error(f"Failed to get recent events: {e}")
            return []
    
    def get_stats(self):
        """Get event statistics"""
        try:
            self._ensure_connection()
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM event_stats")
            return cursor.fetchone()
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return None
    
    def get_tag_distribution(self):
        """Get tag distribution"""
        try:
            self._ensure_connection()
            cursor = self.conn.cursor()
            cursor.execute("SELECT * FROM tag_distribution")
            return cursor.fetchall()
        except Exception as e:
            logger.error(f"Failed to get tag distribution: {e}")
            return []
    
    def get_alerts(self, limit: int = 50, unresolved_only: bool = False):
        """Get recent alerts"""
        try:
            self._ensure_connection()
            cursor = self.conn.cursor()
            query = """
                SELECT id, event_id, alert_type, severity, message, timestamp, resolved
                FROM alerts
            """
            if unresolved_only:
                query += " WHERE resolved = FALSE"
            query += " ORDER BY timestamp DESC LIMIT %s"
            
            cursor.execute(query, (limit,))
            return cursor.fetchall()
        except Exception as e:
            logger.error(f"Failed to get alerts: {e}")
            return []
    
    def resolve_alert(self, alert_id: int):
        """Mark alert as resolved"""
        try:
            self._ensure_connection()
            cursor = self.conn.cursor()
            cursor.execute("""
                UPDATE alerts 
                SET resolved = TRUE, resolved_at = CURRENT_TIMESTAMP
                WHERE id = %s
            """, (alert_id,))
            self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to resolve alert: {e}")
            if self.conn:
                self.conn.rollback()
    
    @staticmethod
    def _extract_field(content: str, field: str) -> Optional[str]:
        """Extract field from log content"""
        patterns = {
            'user': r'(?:user[_-]?id?[:=]\s*)([a-zA-Z0-9_-]+)',
            'location': r'(?:location|country|city)[:=]\s*([a-zA-Z\s]+)',
            'device': r'(?:device|platform|os)[:=]\s*([a-zA-Z0-9\s]+)'
        }
        pattern = patterns.get(field, f"{field}[:=]\\s*([^,\\s]+)")
        match = re.search(pattern, content, re.IGNORECASE)
        return match.group(1).strip() if match else None
    
    @staticmethod
    def _extract_ip(content: str) -> Optional[str]:
        """Extract IP address from content"""
        ip_pattern = r'\b(?:\d{1,3}\.){3}\d{1,3}\b'
        match = re.search(ip_pattern, content)
        return match.group(0) if match else None
    
    def close(self):
        """Close database connection"""
        if self.conn and not self.conn.closed:
            self.conn.close()
            logger.info("Database connection closed")
