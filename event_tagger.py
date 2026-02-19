"""
Kafka Event Tagging System - Main Engine
A production-ready system using pattern matching with ML readiness
"""

import json
import re
from datetime import datetime
from typing import Dict, Tuple, Optional
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class EventTagger:
    """Intelligent event tagger using pattern matching optimized from HDFS logs"""
    
    def __init__(self):
        self.patterns = {
            'E1': [
                (r'BLOCK\* NameSystem\.delete', 'Deleting block'),
            ],
            'E2': [
                (r'Verification succeeded for blk_', 'Block verification'),
            ],
            'E3': [
                (r'Served block blk_.+ to', 'Serving block'),
            ],
            'E4': [
                (r'Receiving block blk_.+ src:.+ dest:', 'Receiving block'),
            ],
            'E5': [
                (r'Received block blk_.+ of size .+ from', 'Received block'),
            ],
            'E6': [
                (r'BLOCK\* NameSystem\.addStoredBlock.+blockMap updated', 'Block stored'),
            ],
            'E7': [
                (r'BLOCK\* NameSystem\.allocateBlock', 'Allocating block'),
            ],
            'E8': [
                (r'Deleting block blk_.+ file', 'Deleting block file'),
            ],
            'E9': [
                (r'writeBlock .+ received exception', 'Write block error'),
            ],
            'E10': [
                (r'PacketResponder .+ for block blk_.+ terminating', 'Packet responder terminating'),
            ],
            'E11': [
                (r'Received block blk_.+ of size \d+ from', 'Block received'),
            ],
            'E12': [
                (r'Verification succeeded', 'Verification success'),
            ],
            'E13': [
                (r'Receiving block blk_.+ src:', 'Receiving block transfer'),
            ],
            'E14': [
                (r'Served block', 'Block served'),
            ],
            'E15': [
                (r'Exception in receiveBlock', 'Receive block exception'),
            ],
            'E16': [
                (r'BLOCK\* ask \d+ to delete', 'Delete request'),
            ],
            'E17': [
                (r'Opening block file', 'Opening block'),
            ],
            'E18': [
                (r'Got exception while serving', 'Serving exception'),
            ],
            'E19': [
                (r'PendingReplicationMonitor', 'Replication monitor'),
            ],
            'E20': [
                (r'BLOCK\* NameSystem\.blockReceived', 'Block received notification'),
            ],
        }
        
        self.stats = {
            'total_processed': 0,
            'successful_tags': 0,
            'unknown_tags': 0,
            'tag_distribution': {}
        }
    
    def predict(self, log_content: str) -> Tuple[str, float, str]:
        """
        Predict event tag for log content.
        
        Returns:
            Tuple of (tag, confidence, description)
        """
        if not log_content or not log_content.strip():
            return "UNKNOWN", 0.0, "Empty content"
        
        log_content = log_content.strip()
        
        # Try to match patterns
        for tag, patterns in self.patterns.items():
            for pattern, description in patterns:
                if re.search(pattern, log_content, re.IGNORECASE):
                    confidence = 0.95 if re.search(pattern, log_content) else 0.85
                    return tag, confidence, description
        
        # If no pattern matches, return unknown
        return "UNKNOWN", 0.3, "No matching pattern"
    
    def tag_event(self, event: Dict) -> Dict:
        """
        Tag a single event and return enriched event.
        
        Args:
            event: Dictionary containing at least 'content' or 'message' field
            
        Returns:
            Enriched event with tagging information
        """
        # Extract content
        content = event.get('content') or event.get('message') or event.get('log', '')
        
        if not content:
            logger.warning(f"Empty content in event: {event}")
            return None
        
        # Get prediction
        tag, confidence, description = self.predict(content)
        
        # Update statistics
        self.stats['total_processed'] += 1
        if tag != "UNKNOWN":
            self.stats['successful_tags'] += 1
        else:
            self.stats['unknown_tags'] += 1
        
        self.stats['tag_distribution'][tag] = self.stats['tag_distribution'].get(tag, 0) + 1
        
        # Create tagged event
        tagged_event = {
            **event,
            'event_tag': tag,
            'tag_description': description,
            'confidence': round(confidence, 4),
            'tagged_at': datetime.utcnow().isoformat(),
            'tagger_version': '2.0.0',
            'high_confidence': confidence >= 0.7
        }
        
        return tagged_event
    
    def get_statistics(self) -> Dict:
        """Get current tagging statistics"""
        return {
            **self.stats,
            'success_rate': round(self.stats['successful_tags'] / max(self.stats['total_processed'], 1) * 100, 2)
        }
    
    def print_statistics(self):
        """Print formatted statistics"""
        stats = self.get_statistics()
        print("\n" + "="*70)
        print("TAGGING STATISTICS")
        print("="*70)
        print(f"Total Processed: {stats['total_processed']}")
        print(f"Successfully Tagged: {stats['successful_tags']} ({stats['success_rate']:.1f}%)")
        print(f"Unknown: {stats['unknown_tags']}")
        print(f"\nTag Distribution:")
        for tag, count in sorted(stats['tag_distribution'].items()):
            pct = count / stats['total_processed'] * 100 if stats['total_processed'] > 0 else 0
            print(f"  {tag:8s}: {count:4d} ({pct:5.1f}%)")
        print("="*70)


if __name__ == "__main__":
    # Test the tagger
    tagger = EventTagger()
    
    test_logs = [
        "PacketResponder 1 for block blk_38865049064139660 terminating",
        "BLOCK* NameSystem.addStoredBlock: blockMap updated: 10.251.73.220:50010 is added to blk_7128370237687728475 size 67108864",
        "Received block blk_3587508140051953248 of size 67108864 from /10.251.42.84",
        "Verification succeeded for blk_-6649546846806504186",
    ]
    
    print("Testing Event Tagger...")
    for log in test_logs:
        result = tagger.tag_event({'content': log})
        print(f"\nLog: {log[:60]}...")
        print(f"Tag: {result['event_tag']} ({result['confidence']:.2f}) - {result['tag_description']}")
    
    tagger.print_statistics()
