"""
RAG-based Event Tagger with Vector Database
Uses semantic search and retrieval-augmented generation for intelligent event tagging
"""

import json
import logging
import numpy as np
from typing import Dict, List, Tuple, Optional
from datetime import datetime
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RAGEventTagger:
    """RAG-based event tagger using vector embeddings and semantic search"""
    
    def __init__(self, qdrant_host: str = "localhost", qdrant_port: int = 6333):
        self.qdrant_client = QdrantClient(host=qdrant_host, port=qdrant_port)
        self.collection_name = "event_patterns"
        self.embedding_model = None
        self.stats = {
            'total_processed': 0,
            'successful_tags': 0,
            'rag_tags': 0,
            'pattern_tags': 0,
            'unknown_tags': 0,
            'tag_distribution': {}
        }
        
        # Event pattern definitions
        self.event_patterns = {
            'E1': {'desc': 'Block allocation', 'keywords': ['allocate', 'BLOCK* NameSystem.allocate']},
            'E2': {'desc': 'Block deletion', 'keywords': ['delete', 'BLOCK* NameSystem.delete']},
            'E3': {'desc': 'Block allocation failed', 'keywords': ['allocation', 'failed', 'IOException']},
            'E4': {'desc': 'Receiving block', 'keywords': ['Receiving block', 'src:', 'dest:']},
            'E5': {'desc': 'Received block', 'keywords': ['Received block', 'of size', 'from']},
            'E6': {'desc': 'BlockMap updated', 'keywords': ['BLOCK* NameSystem.addStoredBlock', 'blockMap updated']},
            'E7': {'desc': 'Verification succeeded', 'keywords': ['Verification succeeded', 'blk_']},
            'E8': {'desc': 'Serve exception', 'keywords': ['Served block', 'to', 'exception']},
            'E9': {'desc': 'IOException', 'keywords': ['IOException', 'Error reading', 'Connection']},
            'E10': {'desc': 'PacketResponder terminating', 'keywords': ['PacketResponder', 'terminating']},
            'E11': {'desc': 'DataNode registration', 'keywords': ['DataNode', 'registration', 'STARTUP_MSG']},
            'E12': {'desc': 'Block report', 'keywords': ['Block report', 'Processing report']},
            'E13': {'desc': 'Replication', 'keywords': ['Replication', 'replicate', 'under-replicated']},
            'E14': {'desc': 'Heartbeat', 'keywords': ['Heartbeat', 'DatanodeDescriptor']},
            'E15': {'desc': 'Error processing', 'keywords': ['Error', 'processing', 'Exception in']},
            'E16': {'desc': 'Block received', 'keywords': ['Block received', 'addBlock']},
            'E17': {'desc': 'Write operation', 'keywords': ['write', 'Writing block', 'writeBlock']},
            'E18': {'desc': 'Read operation', 'keywords': ['read', 'Reading block', 'readBlock']},
            'E19': {'desc': 'Checksum', 'keywords': ['checksum', 'Checksum verification']},
            'E20': {'desc': 'Network operation', 'keywords': ['socket', 'connection', 'network']}
        }
        
        logger.info("Initializing RAG Event Tagger...")
        self._initialize()
    
    def _initialize(self):
        """Initialize embedding model and vector database"""
        try:
            # Load lightweight embedding model
            logger.info("Loading embedding model...")
            self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
            
            # Create collection if not exists
            collections = self.qdrant_client.get_collections().collections
            if not any(c.name == self.collection_name for c in collections):
                logger.info(f"Creating collection: {self.collection_name}")
                self.qdrant_client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=384, distance=Distance.COSINE)
                )
                self._populate_vector_db()
            else:
                logger.info(f"Collection {self.collection_name} already exists")
            
            logger.info("✓ RAG Event Tagger initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize RAG tagger: {e}")
            raise
    
    def _populate_vector_db(self):
        """Populate vector database with event pattern embeddings"""
        logger.info("Populating vector database with event patterns...")
        
        points = []
        for tag, pattern_info in self.event_patterns.items():
            # Create text representations
            texts = [
                f"{pattern_info['desc']}",
                f"{' '.join(pattern_info['keywords'])}",
                f"{tag}: {pattern_info['desc']} - {' '.join(pattern_info['keywords'])}"
            ]
            
            for idx, text in enumerate(texts):
                # Generate embedding
                embedding = self.embedding_model.encode(text).tolist()
                
                # Create point
                point = PointStruct(
                    id=f"{tag}_{idx}",
                    vector=embedding,
                    payload={
                        'tag': tag,
                        'description': pattern_info['desc'],
                        'keywords': pattern_info['keywords'],
                        'text': text
                    }
                )
                points.append(point)
        
        # Upload points
        self.qdrant_client.upsert(
            collection_name=self.collection_name,
            points=points
        )
        
        logger.info(f"✓ Uploaded {len(points)} event pattern embeddings to vector DB")
    
    def _semantic_search(self, content: str, top_k: int = 3) -> List[Dict]:
        """Perform semantic search in vector database"""
        try:
            # Generate query embedding
            query_vector = self.embedding_model.encode(content).tolist()
            
            # Search in Qdrant - using query_points for v1.7+
            search_result = self.qdrant_client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                limit=top_k
            )
            
            return [
                {
                    'tag': hit.payload['tag'],
                    'description': hit.payload['description'],
                    'score': hit.score,
                    'keywords': hit.payload['keywords']
                }
                for hit in search_result.points
            ]
            
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return []
    
    def predict(self, content: str) -> Tuple[str, float, str]:
        """
        Predict event tag using RAG approach
        Returns: (tag, confidence, description)
        """
        # First, try semantic search (RAG approach)
        results = self._semantic_search(content, top_k=3)
        
        if results and results[0]['score'] > 0.6:
            # High confidence from semantic search
            tag = results[0]['tag']
            confidence = results[0]['score']
            description = results[0]['description']
            self.stats['rag_tags'] += 1
            return (tag, confidence, description)
        
        # Fallback to pattern matching
        content_lower = content.lower()
        best_match = None
        best_score = 0
        
        for tag, pattern_info in self.event_patterns.items():
            score = sum(1 for kw in pattern_info['keywords'] if kw.lower() in content_lower)
            if score > best_score:
                best_score = score
                best_match = (tag, 0.95, pattern_info['desc'])
        
        if best_match:
            self.stats['pattern_tags'] += 1
            return best_match
        
        # Unknown event
        return ('UNKNOWN', 0.5, 'Unknown event type')
    
    def tag_event(self, event: Dict) -> Dict:
        """Tag a single event with RAG"""
        content = event.get('content', '')
        tag, confidence, description = self.predict(content)
        
        # Update statistics
        self.stats['total_processed'] += 1
        if tag != 'UNKNOWN':
            self.stats['successful_tags'] += 1
        else:
            self.stats['unknown_tags'] += 1
        
        self.stats['tag_distribution'][tag] = self.stats['tag_distribution'].get(tag, 0) + 1
        
        # Enrich event with tagging metadata
        tagged_event = event.copy()
        tagged_event.update({
            'event_tag': tag,
            'confidence': confidence,
            'description': description,
            'high_confidence': confidence >= 0.7,
            'tagged_at': datetime.utcnow().isoformat()
        })
        
        return tagged_event
    
    def get_statistics(self) -> Dict:
        """Get tagging statistics"""
        return {
            'total_processed': self.stats['total_processed'],
            'successful_tags': self.stats['successful_tags'],
            'rag_tags': self.stats['rag_tags'],
            'pattern_tags': self.stats['pattern_tags'],
            'unknown_tags': self.stats['unknown_tags'],
            'tag_distribution': self.stats['tag_distribution'],
            'success_rate': round(self.stats['successful_tags'] / max(self.stats['total_processed'], 1) * 100, 2)
        }
    
    def print_statistics(self):
        """Print formatted statistics"""
        stats = self.get_statistics()
        print("\n" + "="*70)
        print("RAG EVENT TAGGING STATISTICS")
        print("="*70)
        print(f"Total Processed: {stats['total_processed']}")
        print(f"Successfully Tagged: {stats['successful_tags']} ({stats['success_rate']}%)")
        print(f"  - RAG-based: {stats['rag_tags']}")
        print(f"  - Pattern-based: {stats['pattern_tags']}")
        print(f"Unknown: {stats['unknown_tags']}")
        print("\nTag Distribution:")
        for tag, count in sorted(stats['tag_distribution'].items(), key=lambda x: x[1], reverse=True):
            pct = count / max(stats['total_processed'], 1) * 100
            print(f"  {tag:8s}: {count:4d} ({pct:5.1f}%)")
        print("="*70)


if __name__ == "__main__":
    # Test the RAG tagger
    print("Testing RAG Event Tagger...")
    
    try:
        tagger = RAGEventTagger()
        
        test_events = [
            {'content': 'PacketResponder 1 for block blk_123 terminating'},
            {'content': 'BLOCK* NameSystem.addStoredBlock: blockMap updated'},
            {'content': 'Received block blk_456 of size 67108864 from /10.1.1.1'},
            {'content': 'Verification succeeded for blk_789'},
            {'content': 'IOException during block transfer'},
        ]
        
        print(f"\nProcessing {len(test_events)} test events...\n")
        
        for event in test_events:
            result = tagger.tag_event(event)
            print(f"[{result['event_tag']:7s}] {result['confidence']:.2f} | {event['content'][:60]}...")
        
        tagger.print_statistics()
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
