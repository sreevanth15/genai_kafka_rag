import google.generativeai as genai
from typing import List, Dict, Tuple
import json
import logging
from config.settings import settings

logger = logging.getLogger(__name__)

class GenAITagger:
    def __init__(self):
        try:
            if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY != "dummy_api_key_for_testing":
                genai.configure(api_key=settings.GEMINI_API_KEY)
                self.model = genai.GenerativeModel('gemini-1.5-flash')
                self.mock_mode = False
                logger.info("GenAI Tagger initialized with real API key ✅")
            else:
                logger.warning("⚠️ No valid GEMINI_API_KEY found, using mock mode")
                self.model = None
                self.mock_mode = True
                logger.info("GenAI Tagger initialized in mock mode ✅")
        except Exception as e:
            logger.error(f"Error initializing GenAI Tagger: {e}")
            self.model = None
            self.mock_mode = True
            logger.info("GenAI Tagger initialized in mock mode (fallback) ✅")

    def generate_tags_with_rag(self, event: Dict, rag_context: str) -> Tuple[List[str], str, float]:
        """Generate tags using RAG context"""
        if self.mock_mode:
            return self._generate_mock_tags(event)
            
        prompt = self._build_rag_prompt(event, rag_context)
        try:
            response = self.model.generate_content(prompt)
            result = self._parse_response(response.text)
            
            tags = result.get("tags", [])
            priority = result.get("priority", "medium")
            confidence = result.get("confidence", 0.7)
            
            logger.info(f"Generated tags for event {event['id']}: {tags}")
            return tags, priority, confidence
            
        except Exception as e:
            logger.error(f"Error generating tags: {e}")
            return ["error", "unclassified"], "low", 0.5

    def _generate_mock_tags(self, event: Dict) -> Tuple[List[str], str, float]:
        """Generate mock tags based on event content"""
        message = event.get('message', '').lower()
        source = event.get('source', '').lower()
        event_type = event.get('event_type', '').lower()
        
        logger.info(f"🤖 Mock tagging event: {event.get('id', 'unknown')}")
        
        # Simple rule-based tagging
        if ('security' in source or 'vulnerability' in message or 'sql injection' in message or 
            'fraud' in event_type or 'suspicious' in message):
            return ['security', 'critical', 'vulnerability'], 'high', 0.95
            
        elif ('backup' in source or 'backup' in event_type or 'failed' in message):
            return ['infrastructure', 'backup', 'failure'], 'medium', 0.85
            
        elif ('cache' in message or 'cdn' in source or 'performance' in message):
            return ['performance', 'cache', 'monitoring'], 'medium', 0.80
            
        elif ('kubernetes' in source or 'pod' in message or 'restart' in message):
            return ['kubernetes', 'infrastructure', 'restart'], 'medium', 0.75
            
        elif ('load_balancer' in source or 'health_check' in event_type):
            return ['load_balancer', 'health', 'monitoring'], 'medium', 0.70
            
        else:
            return ['general', 'monitoring'], 'low', 0.60

    def _build_rag_prompt(self, event: Dict, rag_context: str) -> str:
        """Build prompt with RAG context"""
        return f"""
You are an intelligent event tagging system. Your task is to analyze system events and assign appropriate tags and priority levels.

Current Event to Tag:
- Message: {event['message']}
- Source: {event['source']}
- Event Type: {event['event_type']}
- Metadata: {json.dumps(event.get('metadata', {}), indent=2)}

{rag_context}

Based on the current event and similar events from the knowledge base, provide:

1. **Tags**: 2-4 relevant tags (e.g., security, authentication, error, performance, business)
2. **Priority**: high/medium/low based on severity and business impact
3. **Confidence**: Your confidence level (0.0-1.0) in the tagging decision

Guidelines:
- Security events (failed logins, suspicious activity): high priority, tags like 'security', 'authentication', 'suspicious'
- Performance issues (timeouts, slow responses): medium-high priority, tags like 'performance', 'timeout', 'latency'
- Business events (payments, transactions): priority based on impact, tags like 'business', 'payment', 'transaction'
- System errors: medium priority, tags like 'error', 'system', 'monitoring'
- User activities: low-medium priority, tags like 'user', 'activity', 'engagement'

Respond in JSON format:
{{
    "tags": ["tag1", "tag2", "tag3"],
    "priority": "high|medium|low",
    "confidence": 0.95,
    "reasoning": "Brief explanation of your decision"
}}
"""

    def _parse_response(self, response_text: str) -> Dict:
        """Parse GenAI response"""
        try:
            # Clean response text
            response_text = response_text.strip()
            if response_text.startswith("```"):
                response_text = response_text[7:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            
            result = json.loads(response_text)
            return result

        except json.JSONDecodeError:
            # Fallback parsing
            logger.warning("Failed to parse JSON response, using fallback")
            return {
                "tags": ["unclassified"],
                "priority": "medium",
                "confidence": 0.5,
                "reasoning": "Failed to parse response"
            }
