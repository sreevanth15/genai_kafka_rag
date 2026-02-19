"""
LLM-based Event Tagger for Samsung Prism
Uses OpenAI GPT models for intelligent event tagging
"""
import logging
import os
from typing import List, Dict, Optional
import json

logger = logging.getLogger(__name__)


class LLMEventTagger:
    """Event tagger using Large Language Models (OpenAI)"""
    
    # Predefined event categories for guidance
    EVENT_CATEGORIES = [
        "authentication", "authorization", "access_control", "data_access",
        "network_activity", "system_operations", "error", "security_event",
        "user_activity", "configuration_change", "performance"
    ]
    
    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-3.5-turbo"):
        """
        Initialize LLM tagger
        
        Args:
            api_key: OpenAI API key (or set OPENAI_API_KEY env var)
            model: Model to use (gpt-3.5-turbo, gpt-4, etc.)
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self.enabled = bool(self.api_key)
        
        if not self.enabled:
            logger.warning("OpenAI API key not provided. LLM tagging disabled.")
            logger.warning("Set OPENAI_API_KEY environment variable to enable.")
            return
        
        try:
            import openai
            self.client = openai.OpenAI(api_key=self.api_key)
            logger.info(f"LLM tagger initialized with model: {model}")
        except ImportError:
            logger.error("openai package not installed. Run: pip install openai")
            self.enabled = False
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}")
            self.enabled = False
    
    def _create_prompt(self, log_message: str) -> str:
        """Create prompt for LLM"""
        categories_str = ", ".join(self.EVENT_CATEGORIES)
        
        prompt = f"""You are an expert log analyzer for a security and monitoring system. Analyze the following log message and provide relevant tags.

Log Message:
{log_message}

Available Categories: {categories_str}

Task:
1. Identify the main event type and nature of this log message
2. Provide 1-5 relevant tags that best describe this event
3. Tags should be lowercase, underscore-separated (e.g., "failed_login", "network_error")
4. Focus on: security relevance, event type, severity, and user actions

Respond with ONLY a JSON object in this exact format:
{{
    "tags": ["tag1", "tag2", "tag3"],
    "confidence": 0.95,
    "reasoning": "Brief explanation of why these tags were chosen"
}}"""
        
        return prompt
    
    def predict(self, log_message: str) -> Dict[str, any]:
        """
        Predict tags for a log message using LLM
        
        Args:
            log_message: The log message to analyze
            
        Returns:
            Dict with 'tags', 'confidence', 'method', and 'reasoning'
        """
        if not self.enabled:
            logger.debug("LLM tagging disabled, returning empty result")
            return {
                'tags': [],
                'confidence': 0.0,
                'method': 'llm_disabled',
                'reasoning': 'OpenAI API key not configured'
            }
        
        try:
            prompt = self._create_prompt(log_message)
            
            # Call OpenAI API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a log analysis expert. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,  # Lower temperature for more consistent results
                max_tokens=200
            )
            
            # Parse response
            content = response.choices[0].message.content.strip()
            
            # Try to extract JSON from response
            try:
                # Remove markdown code blocks if present
                if content.startswith("```"):
                    content = content.split("```")[1]
                    if content.startswith("json"):
                        content = content[4:]
                    content = content.strip()
                
                result = json.loads(content)
                
                # Validate required fields
                if 'tags' not in result or not isinstance(result['tags'], list):
                    raise ValueError("Invalid tags format")
                
                # Ensure all tags are strings and lowercase
                result['tags'] = [str(tag).lower().replace(' ', '_') for tag in result['tags']]
                result['confidence'] = float(result.get('confidence', 0.8))
                result['method'] = 'llm'
                
                logger.debug(f"LLM tagged with: {result['tags']} (confidence: {result['confidence']})")
                
                return result
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse LLM response as JSON: {content}")
                return {
                    'tags': [],
                    'confidence': 0.0,
                    'method': 'llm_error',
                    'reasoning': f'JSON parse error: {str(e)}'
                }
                
        except Exception as e:
            logger.error(f"LLM tagging failed: {e}")
            return {
                'tags': [],
                'confidence': 0.0,
                'method': 'llm_error',
                'reasoning': str(e)
            }
    
    def batch_predict(self, log_messages: List[str]) -> List[Dict[str, any]]:
        """
        Predict tags for multiple log messages
        
        Args:
            log_messages: List of log messages
            
        Returns:
            List of prediction results
        """
        results = []
        for msg in log_messages:
            result = self.predict(msg)
            results.append(result)
        
        return results


class HybridEventTagger:
    """
    Hybrid tagger that combines RAG, LLM, and pattern-based approaches
    Priority: RAG -> LLM -> Pattern fallback
    """
    
    def __init__(self, rag_tagger=None, llm_tagger=None, pattern_tagger=None):
        """
        Initialize hybrid tagger
        
        Args:
            rag_tagger: RAG-based tagger instance
            llm_tagger: LLM tagger instance
            pattern_tagger: Pattern-based tagger instance
        """
        self.rag_tagger = rag_tagger
        self.llm_tagger = llm_tagger
        self.pattern_tagger = pattern_tagger
        
        self.stats = {
            'rag_used': 0,
            'llm_used': 0,
            'pattern_used': 0,
            'total_predictions': 0
        }
        
        logger.info("Hybrid tagger initialized")
    
    def predict(self, log_message: str, min_confidence: float = 0.7) -> Dict[str, any]:
        """
        Predict tags using hybrid approach
        
        Args:
            log_message: Log message to tag
            min_confidence: Minimum confidence threshold
            
        Returns:
            Prediction result with tags, confidence, and method
        """
        self.stats['total_predictions'] += 1
        
        # Try RAG first (vector similarity search)
        if self.rag_tagger:
            try:
                result = self.rag_tagger.predict(log_message)
                if result['confidence'] >= min_confidence:
                    self.stats['rag_used'] += 1
                    logger.debug(f"Using RAG prediction (confidence: {result['confidence']})")
                    return result
            except Exception as e:
                logger.error(f"RAG tagging failed: {e}")
        
        # Try LLM if RAG confidence is low
        if self.llm_tagger and self.llm_tagger.enabled:
            try:
                result = self.llm_tagger.predict(log_message)
                if result['tags'] and result['confidence'] >= min_confidence:
                    self.stats['llm_used'] += 1
                    logger.debug(f"Using LLM prediction (confidence: {result['confidence']})")
                    return result
            except Exception as e:
                logger.error(f"LLM tagging failed: {e}")
        
        # Fallback to pattern-based tagging
        if self.pattern_tagger:
            try:
                result = self.pattern_tagger.predict(log_message)
                self.stats['pattern_used'] += 1
                logger.debug(f"Using pattern prediction (confidence: {result['confidence']})")
                return result
            except Exception as e:
                logger.error(f"Pattern tagging failed: {e}")
        
        # No tagger available or all failed
        return {
            'tags': ['unclassified'],
            'confidence': 0.0,
            'method': 'none',
            'reasoning': 'All tagging methods failed or unavailable'
        }
    
    def get_stats(self) -> Dict[str, any]:
        """Get usage statistics"""
        stats = self.stats.copy()
        if stats['total_predictions'] > 0:
            stats['rag_percentage'] = (stats['rag_used'] / stats['total_predictions']) * 100
            stats['llm_percentage'] = (stats['llm_used'] / stats['total_predictions']) * 100
            stats['pattern_percentage'] = (stats['pattern_used'] / stats['total_predictions']) * 100
        return stats


# Example usage
if __name__ == "__main__":
    # Test LLM tagger
    llm_tagger = LLMEventTagger()
    
    test_messages = [
        "User john.doe failed to authenticate from IP 192.168.1.100",
        "Database connection pool exhausted, requests timing out",
        "Successfully processed payment transaction #12345 for $99.99"
    ]
    
    for msg in test_messages:
        result = llm_tagger.predict(msg)
        print(f"\nLog: {msg}")
        print(f"Tags: {result['tags']}")
        print(f"Confidence: {result['confidence']}")
        print(f"Reasoning: {result.get('reasoning', 'N/A')}")
