"""
News API Real-Time Producer - Streams breaking news to Kafka
Get your free API key at: https://newsapi.org
"""

import requests
import json
import time
import logging
from datetime import datetime
from kafka import KafkaProducer
from kafka.errors import KafkaError
from config import Config
import os

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class NewsAPIProducer:
    """Real-time news producer for Kafka"""
    
    def __init__(self, api_key, producer):
        self.api_key = api_key
        self.producer = producer
        self.counter = 0
        self.seen_articles = set()
        
        # News API endpoints
        self.top_headlines_url = "https://newsapi.org/v2/top-headlines"
        self.everything_url = "https://newsapi.org/v2/everything"
        
        logger.info("News API Producer initialized")
    
    def fetch_top_headlines(self, country='us', category=None, page_size=100):
        """Fetch top headlines"""
        try:
            params = {
                'apiKey': self.api_key,
                'country': country,
                'pageSize': page_size
            }
            
            if category:
                params['category'] = category
            
            response = requests.get(self.top_headlines_url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('status') == 'ok':
                return data.get('articles', [])
            else:
                logger.error(f"API Error: {data.get('message')}")
                return []
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {e}")
            return []
    
    def fetch_by_keywords(self, keywords, language='en', page_size=100):
        """Fetch news by keywords"""
        try:
            params = {
                'apiKey': self.api_key,
                'q': keywords,
                'language': language,
                'pageSize': page_size,
                'sortBy': 'publishedAt'
            }
            
            response = requests.get(self.everything_url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('status') == 'ok':
                return data.get('articles', [])
            else:
                logger.error(f"API Error: {data.get('message')}")
                return []
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {e}")
            return []
    
    def process_article(self, article):
        """Convert news article to event format"""
        article_url = article.get('url', '')
        
        # Skip if already seen
        if article_url in self.seen_articles:
            return None
        
        # Mark as seen
        self.seen_articles.add(article_url)
        
        # Extract information
        title = article.get('title', 'No title')
        description = article.get('description', '')
        content = article.get('content', '')
        source = article.get('source', {}).get('name', 'Unknown')
        author = article.get('author', 'Unknown')
        published_at = article.get('publishedAt', '')
        
        # Create full content
        full_content = f"{title}. {description}"
        if content:
            full_content += f" {content}"
        
        # Determine event level based on content
        level = 'INFO'
        if any(word in full_content.lower() for word in ['breaking', 'urgent', 'alert', 'emergency']):
            level = 'WARNING'
        elif any(word in full_content.lower() for word in ['crisis', 'disaster', 'critical']):
            level = 'ERROR'
        
        # Create event
        event = {
            'LineId': str(self.counter),
            'Content': full_content,
            'content': full_content,
            'message': title,
            'timestamp': published_at or datetime.now().isoformat(),
            'level': level,
            'component': 'news',
            'source': source,
            'author': author,
            'url': article_url,
            'category': 'news',
            'event_id': str(self.counter)
        }
        
        self.counter += 1
        return event
    
    def send_to_kafka(self, event):
        """Send event to Kafka"""
        try:
            future = self.producer.send(
                Config.OUTPUT_TOPIC,
                value=event,
                key=event['LineId']
            )
            future.get(timeout=10)
            return True
        except KafkaError as e:
            logger.error(f"Failed to send to Kafka: {e}")
            return False
    
    def run(self, poll_interval=900, categories=None):
        """
        Start streaming news to Kafka
        
        Args:
            poll_interval: Seconds between API calls (default 900 = 15 minutes)
            categories: List of categories to fetch (business, technology, etc.)
        """
        logger.info(f"🚀 Starting News API stream (polling every {poll_interval}s)")
        logger.info(f"📰 Sending news events to Kafka topic: {Config.OUTPUT_TOPIC}")
        
        if not categories:
            categories = ['general']
        
        start_time = time.time()
        total_sent = 0
        
        try:
            while True:
                logger.info("📡 Fetching latest news...")
                
                all_articles = []
                
                # Fetch from each category
                for category in categories:
                    logger.info(f"  Fetching {category} news...")
                    articles = self.fetch_top_headlines(category=category, page_size=100)
                    all_articles.extend(articles)
                    logger.info(f"  Found {len(articles)} articles in {category}")
                
                # Process and send articles
                new_articles = 0
                for article in all_articles:
                    event = self.process_article(article)
                    
                    if event:
                        if self.send_to_kafka(event):
                            new_articles += 1
                            total_sent += 1
                            
                            # Log sample articles
                            if new_articles <= 5:
                                logger.info(f"✓ Sent: {event['message'][:80]}...")
                
                # Stats
                elapsed = time.time() - start_time
                rate = total_sent / elapsed if elapsed > 0 else 0
                
                logger.info(f"📊 Stats - New: {new_articles}, Total: {total_sent}, Rate: {rate:.2f}/sec")
                logger.info(f"💤 Sleeping {poll_interval}s until next fetch...")
                
                # Wait before next poll
                time.sleep(poll_interval)
                
        except KeyboardInterrupt:
            logger.info("\n🛑 Stopping News API stream...")
            logger.info(f"📊 Final Stats - Total sent: {total_sent}")
            self.producer.flush()
            self.producer.close()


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


def main():
    logger.info("=" * 70)
    logger.info("📰 News API Real-Time Kafka Producer")
    logger.info("=" * 70)
    
    # Get API key from environment
    api_key = os.getenv('NEWS_API_KEY')
    
    if not api_key:
        logger.error("❌ NEWS_API_KEY environment variable not set!")
        logger.info("\n📝 To get your free API key:")
        logger.info("   1. Visit: https://newsapi.org/register")
        logger.info("   2. Sign up (free tier: 100 requests/day)")
        logger.info("   3. Copy your API key")
        logger.info("   4. Set environment variable: export NEWS_API_KEY='your_key'")
        logger.info("\n   Or pass it in docker-compose.yml:")
        logger.info("   environment:")
        logger.info("     - NEWS_API_KEY=your_api_key_here")
        return
    
    logger.info(f"✓ API Key configured")
    logger.info(f"✓ Kafka: {Config.KAFKA_BOOTSTRAP_SERVERS}")
    logger.info(f"✓ Topic: {Config.OUTPUT_TOPIC}")
    
    # Get configuration
    poll_interval = int(os.getenv('POLL_INTERVAL', '900'))  # 15 minutes default
    categories = os.getenv('NEWS_CATEGORIES', 'technology,business,science').split(',')
    
    logger.info(f"✓ Categories: {', '.join(categories)}")
    logger.info(f"✓ Poll interval: {poll_interval}s ({poll_interval/60:.1f} minutes)")
    
    # Create producer
    logger.info("\n🔌 Connecting to Kafka...")
    producer = create_producer()
    logger.info("✓ Connected to Kafka")
    
    # Start news stream
    logger.info("\n" + "=" * 70)
    news_producer = NewsAPIProducer(api_key, producer)
    news_producer.run(poll_interval=poll_interval, categories=categories)


if __name__ == "__main__":
    main()
