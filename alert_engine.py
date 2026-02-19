"""
Alert Engine for Samsung Prism Event Tagging System
Monitors events and triggers alerts based on predefined rules
"""
import logging
from typing import List, Dict, Optional, Any
from collections import defaultdict, deque
from datetime import datetime, timedelta
import re

logger = logging.getLogger(__name__)


class AlertRule:
    """Base class for alert rules"""
    
    def __init__(self, rule_id: str, severity: str, description: str):
        self.rule_id = rule_id
        self.severity = severity  # 'critical', 'warning', 'info'
        self.description = description
        
    def evaluate(self, event: Dict[str, Any], context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Evaluate if event triggers this rule
        Returns alert dict if triggered, None otherwise
        """
        raise NotImplementedError


class FailedLoginSpikeRule(AlertRule):
    """Detect spike in failed login attempts"""
    
    def __init__(self, threshold: int = 5, window_minutes: int = 5):
        super().__init__(
            rule_id="failed_login_spike",
            severity="critical",
            description=f"More than {threshold} failed logins in {window_minutes} minutes"
        )
        self.threshold = threshold
        self.window_minutes = window_minutes
        
    def evaluate(self, event: Dict[str, Any], context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        # Check if this is a failed login
        tags = event.get('tags', [])
        if 'failed_login' not in tags and 'authentication_failed' not in tags:
            return None
        
        user_id = event.get('user_id')
        if not user_id:
            return None
        
        # Get failed login history for this user
        failed_logins = context.get('failed_logins', defaultdict(deque))
        user_failures = failed_logins[user_id]
        
        # Add current failure
        now = datetime.now()
        user_failures.append(now)
        
        # Remove old failures outside window
        cutoff = now - timedelta(minutes=self.window_minutes)
        while user_failures and user_failures[0] < cutoff:
            user_failures.popleft()
        
        # Check if threshold exceeded
        if len(user_failures) >= self.threshold:
            return {
                'event_id': event.get('event_id'),
                'alert_type': self.rule_id,
                'severity': self.severity,
                'message': f"User {user_id} had {len(user_failures)} failed login attempts in {self.window_minutes} minutes",
                'metadata': {
                    'user_id': user_id,
                    'attempt_count': len(user_failures),
                    'window_minutes': self.window_minutes
                }
            }
        
        return None


class GeoAnomalyRule(AlertRule):
    """Detect geographic anomalies in user activity"""
    
    def __init__(self):
        super().__init__(
            rule_id="geo_anomaly",
            severity="warning",
            description="User accessing from unusual location"
        )
        
    def evaluate(self, event: Dict[str, Any], context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        user_id = event.get('user_id')
        location = event.get('location')
        
        if not user_id or not location:
            return None
        
        # Track user locations
        user_locations = context.get('user_locations', defaultdict(set))
        known_locations = user_locations[user_id]
        
        # If this is a new location for the user
        if location not in known_locations:
            # Add to known locations
            known_locations.add(location)
            
            # Alert if user has previous locations (not first time user)
            if len(known_locations) > 1:
                return {
                    'event_id': event.get('event_id'),
                    'alert_type': self.rule_id,
                    'severity': self.severity,
                    'message': f"User {user_id} accessed from new location: {location}",
                    'metadata': {
                        'user_id': user_id,
                        'new_location': location,
                        'known_locations': list(known_locations)
                    }
                }
        
        return None


class UnusualDeviceRule(AlertRule):
    """Detect unusual device usage patterns"""
    
    def __init__(self):
        super().__init__(
            rule_id="unusual_device",
            severity="warning",
            description="User accessing from unusual device"
        )
        
    def evaluate(self, event: Dict[str, Any], context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        user_id = event.get('user_id')
        device = event.get('device')
        
        if not user_id or not device:
            return None
        
        # Track user devices
        user_devices = context.get('user_devices', defaultdict(set))
        known_devices = user_devices[user_id]
        
        # If this is a new device for the user
        if device not in known_devices:
            known_devices.add(device)
            
            # Alert if user has previous devices
            if len(known_devices) > 1:
                return {
                    'event_id': event.get('event_id'),
                    'alert_type': self.rule_id,
                    'severity': self.severity,
                    'message': f"User {user_id} accessed from new device: {device}",
                    'metadata': {
                        'user_id': user_id,
                        'new_device': device,
                        'known_devices': list(known_devices)
                    }
                }
        
        return None


class HighConfidenceErrorRule(AlertRule):
    """Detect errors tagged with high confidence"""
    
    def __init__(self, confidence_threshold: float = 0.9):
        super().__init__(
            rule_id="high_confidence_error",
            severity="info",
            description=f"Error event detected with confidence > {confidence_threshold}"
        )
        self.confidence_threshold = confidence_threshold
        
    def evaluate(self, event: Dict[str, Any], context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        tags = event.get('tags', [])
        confidence = event.get('confidence', 0)
        
        # Check if it's an error-related tag with high confidence
        error_tags = ['error', 'exception', 'failure', 'critical', 'fatal']
        has_error_tag = any(tag in error_tags for tag in tags)
        
        if has_error_tag and confidence >= self.confidence_threshold:
            return {
                'event_id': event.get('event_id'),
                'alert_type': self.rule_id,
                'severity': self.severity,
                'message': f"High-confidence error detected: {', '.join(tags)} ({confidence:.2%})",
                'metadata': {
                    'tags': tags,
                    'confidence': confidence,
                    'content_preview': event.get('content', '')[:200]
                }
            }
        
        return None


class SuspiciousActivityRule(AlertRule):
    """Detect suspicious patterns in event content"""
    
    SUSPICIOUS_PATTERNS = [
        r'sql\s+injection',
        r'xss\s+attack',
        r'unauthorized\s+access',
        r'privilege\s+escalation',
        r'malware',
        r'ransomware',
        r'brute\s+force',
        r'ddos',
        r'buffer\s+overflow'
    ]
    
    def __init__(self):
        super().__init__(
            rule_id="suspicious_activity",
            severity="critical",
            description="Suspicious activity pattern detected in event content"
        )
        self.patterns = [re.compile(p, re.IGNORECASE) for p in self.SUSPICIOUS_PATTERNS]
        
    def evaluate(self, event: Dict[str, Any], context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        content = event.get('content', '').lower()
        
        for pattern in self.patterns:
            match = pattern.search(content)
            if match:
                return {
                    'event_id': event.get('event_id'),
                    'alert_type': self.rule_id,
                    'severity': self.severity,
                    'message': f"Suspicious activity detected: {match.group()}",
                    'metadata': {
                        'pattern_matched': match.group(),
                        'content_preview': content[:200]
                    }
                }
        
        return None


class AlertEngine:
    """Main alert engine that evaluates events against rules"""
    
    def __init__(self, db=None):
        self.rules: List[AlertRule] = []
        self.context: Dict[str, Any] = {}
        self.db = db
        self.alert_count = 0
        
        # Initialize default rules
        self._init_default_rules()
        
        logger.info(f"Alert engine initialized with {len(self.rules)} rules")
    
    def _init_default_rules(self):
        """Initialize default alert rules"""
        self.rules = [
            FailedLoginSpikeRule(threshold=5, window_minutes=5),
            GeoAnomalyRule(),
            UnusualDeviceRule(),
            HighConfidenceErrorRule(confidence_threshold=0.9),
            SuspiciousActivityRule()
        ]
    
    def add_rule(self, rule: AlertRule):
        """Add a custom alert rule"""
        self.rules.append(rule)
        logger.info(f"Added rule: {rule.rule_id}")
    
    def evaluate_event(self, event: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Evaluate an event against all rules
        Returns list of triggered alerts
        """
        alerts = []
        
        for rule in self.rules:
            try:
                alert = rule.evaluate(event, self.context)
                if alert:
                    alert['timestamp'] = datetime.now().isoformat()
                    alerts.append(alert)
                    self.alert_count += 1
                    
                    logger.warning(f"Alert triggered: {alert['alert_type']} - {alert['message']}")
                    
                    # Save to database if available
                    if self.db:
                        try:
                            self.db.save_alert(
                                event_id=alert['event_id'],
                                alert_type=alert['alert_type'],
                                severity=alert['severity'],
                                message=alert['message']
                            )
                        except Exception as e:
                            logger.error(f"Failed to save alert to database: {e}")
                            
            except Exception as e:
                logger.error(f"Error evaluating rule {rule.rule_id}: {e}")
        
        return alerts
    
    def get_stats(self) -> Dict[str, Any]:
        """Get alert engine statistics"""
        return {
            'total_rules': len(self.rules),
            'total_alerts': self.alert_count,
            'rules': [
                {
                    'rule_id': rule.rule_id,
                    'severity': rule.severity,
                    'description': rule.description
                }
                for rule in self.rules
            ]
        }
    
    def reset_context(self):
        """Reset alert context (useful for testing)"""
        self.context = {}
        logger.info("Alert context reset")


# Example usage
if __name__ == "__main__":
    # Test the alert engine
    engine = AlertEngine()
    
    # Test event 1: Failed login
    event1 = {
        'event_id': 'test-001',
        'user_id': 'user123',
        'tags': ['failed_login'],
        'content': 'Login failed for user123'
    }
    
    # Simulate multiple failed logins
    for i in range(6):
        alerts = engine.evaluate_event(event1)
        if alerts:
            print(f"Alert triggered: {alerts[0]['message']}")
    
    # Test event 2: Geo anomaly
    event2 = {
        'event_id': 'test-002',
        'user_id': 'user456',
        'location': 'New York',
        'content': 'User login from New York'
    }
    
    event3 = {
        'event_id': 'test-003',
        'user_id': 'user456',
        'location': 'Tokyo',
        'content': 'User login from Tokyo'
    }
    
    engine.evaluate_event(event2)
    alerts = engine.evaluate_event(event3)
    if alerts:
        print(f"Alert triggered: {alerts[0]['message']}")
    
    print(f"\nEngine stats: {engine.get_stats()}")
