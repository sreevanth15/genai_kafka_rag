# 📰 News API Real-Time Setup Guide

## Quick Start (5 Minutes)

### Step 1: Get Your Free News API Key (2 minutes)

1. Visit: **https://newsapi.org/register**
2. Sign up with your email (free tier: 100 requests/day)
3. Verify your email
4. Copy your API key from the dashboard

**Free Tier Includes:**
- ✅ 100 requests per day
- ✅ 100 articles per request = 10,000 articles/day
- ✅ All news sources (80,000+ worldwide)
- ✅ 7 categories: business, technology, entertainment, health, science, sports, general

---

### Step 2: Configure Environment (1 minute)

Create `.env` file in your project root:

```bash
# In /Users/sreevanthsv/Desktop/samsung/new/
nano .env
```

Add your API key:

```bash
# News API Configuration
NEWS_API_KEY=your_api_key_here

# Optional: OpenAI API Key (for LLM tagging)
OPENAI_API_KEY=your_openai_key_here
```

**Or export directly:**
```bash
export NEWS_API_KEY="your_api_key_here"
```

---

### Step 3: Deploy (2 minutes)

```bash
cd /Users/sreevanthsv/Desktop/samsung/new

# Stop CSV-based producer (optional - can run both)
docker-compose stop log-producer

# Build and start news producer
docker-compose up -d --build news-producer

# Check if it's running
docker-compose ps news-producer
```

---

### Step 4: Watch Real-Time News Flowing!

**View Logs:**
```bash
# Watch news being ingested
docker-compose logs -f news-producer

# You should see:
# ✓ Connected to Kafka
# 📡 Fetching latest news...
# ✓ Sent: Breaking news about...
# ✓ Sent: New technology announcement...
```

**View on Dashboard:**
```bash
# Open dashboard
open http://localhost:8000

# You'll see:
# - Real-time news events appearing
# - Auto-tagged by AI (technology, business, etc.)
# - Categorized by level (INFO, WARNING, ERROR)
```

---

## 🎛️ Configuration Options

### Polling Interval

```yaml
# docker-compose.yml
environment:
  POLL_INTERVAL: 900  # Seconds (900 = 15 minutes)
```

**Recommendations:**
- **900s (15 min)** - Default, stays under API limit
- **600s (10 min)** - More frequent updates
- **1800s (30 min)** - Conservative usage

**API Limit Calculation:**
- 100 requests/day ÷ 24 hours = 4.17 requests/hour
- 3600 seconds/hour ÷ 4 requests = 900 seconds between requests ✅

### News Categories

```yaml
# docker-compose.yml
environment:
  NEWS_CATEGORIES: technology,business,science,health
```

**Available Categories:**
- `business` - Business news
- `technology` - Tech & startups
- `entertainment` - Entertainment & arts
- `health` - Health & medical
- `science` - Science & research
- `sports` - Sports news
- `general` - General news

**Example Configurations:**

**Tech Focus:**
```yaml
NEWS_CATEGORIES: technology,science,business
```

**General News:**
```yaml
NEWS_CATEGORIES: general,business,health
```

**All Categories:**
```yaml
NEWS_CATEGORIES: technology,business,science,health,sports,entertainment,general
```

---

## 📊 What You'll See

### Event Structure

Each news article becomes an event:

```json
{
  "LineId": "42",
  "Content": "OpenAI releases GPT-5. The new model shows significant improvements...",
  "message": "OpenAI releases GPT-5",
  "timestamp": "2026-02-19T14:30:00Z",
  "level": "INFO",
  "component": "news",
  "source": "TechCrunch",
  "author": "John Doe",
  "url": "https://techcrunch.com/...",
  "category": "news",
  "event_id": "42"
}
```

### Event Levels (Auto-Assigned)

- **INFO** - Regular news (95% of articles)
- **WARNING** - Breaking news, urgent alerts
- **ERROR** - Crisis, disaster, critical events

### Expected Throughput

**With default settings (15-min interval, 4 categories):**
- ~400 new articles per refresh
- ~100 unique articles (duplicates filtered)
- ~1.7 articles per minute
- ~2,400 articles per day

---

## 🎯 Usage Scenarios

### Scenario 1: Tech News Monitoring
```yaml
NEWS_CATEGORIES: technology,science
POLL_INTERVAL: 900
```
**Use case:** Monitor tech industry for emerging trends

### Scenario 2: Business Intelligence
```yaml
NEWS_CATEGORIES: business,technology,health
POLL_INTERVAL: 600
```
**Use case:** Market intelligence and competitive monitoring

### Scenario 3: General News Feed
```yaml
NEWS_CATEGORIES: general,business,health,technology
POLL_INTERVAL: 1800
```
**Use case:** Broad news coverage for demonstration

---

## 🔍 Monitoring & Verification

### Check Service Status

```bash
# Is it running?
docker-compose ps news-producer

# View recent logs
docker-compose logs --tail=50 news-producer

# Follow live logs
docker-compose logs -f news-producer
```

### Check Kafka Topics

```bash
# Via Kafka UI (in browser)
open http://localhost:8080

# Navigate to Topics > raw-logs
# You should see news events flowing in
```

### Check Dashboard

```bash
# Open dashboard
open http://localhost:8000

# Look for:
# - Component: "news" in the events
# - Source: "TechCrunch", "BBC", "CNN", etc.
# - Recent timestamps
```

### Check Database

```bash
# Connect to PostgreSQL
docker exec -it event-postgres psql -U admin -d event_tracking

# Query recent news events
SELECT 
    event_id,
    timestamp,
    level,
    source,
    substring(message, 1, 50) as headline
FROM raw_events 
WHERE component = 'news'
ORDER BY timestamp DESC
LIMIT 10;
```

---

## 🔄 Run Both CSV + News

**To run both demo CSV and real-time news:**

```yaml
# docker-compose.yml - Keep both services

  log-producer:
    # ... CSV producer config
    restart: unless-stopped

  news-producer:
    # ... News producer config
    restart: unless-stopped
```

**Start both:**
```bash
docker-compose up -d log-producer news-producer
```

**Benefits:**
- CSV gives immediate demo data
- News gives real-time streaming
- Best of both worlds!

---

## 🚨 Troubleshooting

### Error: "API Key not set"

**Problem:** Environment variable not loaded

**Solution:**
```bash
# Check if variable is set
docker-compose config | grep NEWS_API_KEY

# If empty, create .env file:
echo "NEWS_API_KEY=your_key_here" > .env

# Or export before running:
export NEWS_API_KEY="your_key_here"
docker-compose up -d news-producer
```

### Error: "API Error: Unauthorized"

**Problem:** Invalid API key

**Solution:**
1. Check your key at https://newsapi.org/account
2. Make sure you copied it correctly (no spaces)
3. Verify email is confirmed

### Error: "Request failed: Connection timeout"

**Problem:** Network/firewall blocking NewsAPI.org

**Solution:**
```bash
# Test connection
curl -I https://newsapi.org/v2/top-headlines?apiKey=YOUR_KEY

# If fails, check firewall/proxy settings
```

### No New Articles Appearing

**Problem:** All articles already seen

**Solution:**
```bash
# Restart to clear memory
docker-compose restart news-producer

# Or change categories to get fresh articles
```

---

## 📈 Scaling Up

### Increase Frequency (Within Free Tier)

```yaml
# Poll every 10 minutes instead of 15
POLL_INTERVAL: 600

# Fetch fewer categories to stay under limit
NEWS_CATEGORIES: technology,business
```

### Upgrade to Paid Plan

**Developer Plan ($449/month):**
- 250,000 requests/month
- Can poll every 10 seconds!
- Advanced features

**Visit:** https://newsapi.org/pricing

---

## ✅ Success Checklist

- [ ] Signed up at newsapi.org
- [ ] Got API key
- [ ] Created .env file with NEWS_API_KEY
- [ ] Updated docker-compose.yml (or kept as-is)
- [ ] Started news-producer: `docker-compose up -d news-producer`
- [ ] Checked logs: `docker-compose logs -f news-producer`
- [ ] Saw "✓ Connected to Kafka"
- [ ] Saw "✓ Sent: [article title]"
- [ ] Opened dashboard: http://localhost:8000
- [ ] Saw news events appearing
- [ ] Verified component = "news" in events

---

## 🎉 You're Live!

Your system is now ingesting **real-time breaking news** from 80,000+ sources worldwide!

**What's Happening:**
1. 📡 News API fetches latest headlines every 15 minutes
2. 🔄 Articles are converted to events
3. 📨 Events sent to Kafka (raw-logs topic)
4. 🤖 AI tags events automatically (E1-E20 patterns + RAG + LLM)
5. 📊 Dashboard displays real-time news feed
6. 💾 Events stored in PostgreSQL

**Next Steps:**
- Watch the dashboard for breaking news
- Check what categories get tagged as E9 (errors) - usually crisis news
- See RAG/LLM tag news articles with relevant categories
- Monitor trending topics in real-time

---

**Created:** February 19, 2026  
**Status:** Production Ready  
**API:** NewsAPI.org v2
