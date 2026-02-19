# 🎯 How to Add New Event Patterns

## Quick Guide: Adding Patterns in 3 Easy Steps

**Last Updated:** February 19, 2026  
**Current Version:** 2.0.0

---

## 📊 Current System Status

- **Documented Patterns:** E1-E20 (in PATTERN_DEFINITIONS.md)
- **Implemented Patterns:** E1-E20 (in event_tagger.py)
- **Capacity:** Unlimited patterns supported
- **Hot Reload:** Service restart required (~10 seconds)
- **System:** Production-ready with News API integration

---

## ⚡ Step-by-Step Guide

### **Step 1: Add Pattern to Code** ⏱️ 30 seconds

**File:** `event_tagger.py`  
**Location:** Lines 20-75 in the `self.patterns` dictionary

**What to do:**
1. Open [event_tagger.py](event_tagger.py)
2. Find the `self.patterns = {` section
3. Add your new pattern at the end (before the closing `}`)

**Format:**
```python
'E21': [
    (r'your regex pattern here', 'Short description'),
],
```

**Example 1 - Simple Pattern:**
```python
'E21': [
    (r'OutOfMemoryError|heap space', 'Memory error'),
],
```

**Example 2 - Multiple Matching Patterns for Same Event:**
```python
'E22': [
    (r'login failed|authentication failed|access denied', 'Auth failure'),
],
```

**Example 3 - Advanced Regex:**
```python
'E23': [
    (r'disk.*full|no space left|storage.*exceeded', 'Disk space issue'),
],
```

---

### **Step 2: Document the Pattern** ⏱️ 1-2 minutes (Optional but Recommended)

**File:** `PATTERN_DEFINITIONS.md` (update existing doc or add new section)

**Template:**
```markdown
## 🔴 **Pattern E21: [Event Name]**
**Pattern:** `your regex pattern`  
**Description:** Short description  
**What it means:** Detailed explanation of what this event indicates  
**Example:** `Sample log message that matches this pattern`  
**Severity:** INFO | WARNING | ERROR | CRITICAL  
**Business Impact:** What this means for operations/business
```

**Complete Example:**
```markdown
## 🔴 **Pattern E21: Memory Error**
**Pattern:** `OutOfMemoryError|heap space`  
**Description:** Out of memory error  
**What it means:** JVM ran out of heap memory, application may crash  
**Example:** `java.lang.OutOfMemoryError: Java heap space at com.hadoop.DataNode`  
**Severity:** **CRITICAL** 🔴  
**Business Impact:** **Service disruption imminent, immediate intervention required**

---
```

---

### **Step 3: Restart Service** ⏱️ ~10 seconds

**Restart Event Tagger:**
```bash
docker-compose restart event-tagger
```

**Or rebuild if you made other changes:**
```bash
docker-compose up -d --build event-tagger
```

**Verify the update:**
```bash
# Check service is running
docker-compose ps event-tagger

# View logs to see pattern loading
docker-compose logs --tail=20 event-tagger
```

**Verify Pattern is Active:**
```bash
# Check service logs
docker-compose logs -f kafka_rag_service

# You should see: "Loaded 21 event patterns" (or your new count)
```

---

## 🎨 Pattern Writing Best Practices

### 1. **Use Regex Wisely**
```python
# ✅ Good - Specific and efficient
'E21': [(r'OutOfMemoryError', 'Memory error')]

# ❌ Bad - Too generic, will match everything
'E21': [(r'.*', 'Generic error')]
```

### 2. **Use Alternation for Variations**
```python
# ✅ Good - One pattern handles multiple forms
'E22': [(r'connection timeout|socket timeout|read timeout', 'Timeout')]

# ❌ Bad - Multiple patterns for same thing
'E22': [(r'connection timeout', 'Timeout')]
'E23': [(r'socket timeout', 'Timeout')]
```

### 3. **Make Patterns Case-Insensitive Friendly**
```python
# System already uses re.IGNORECASE, so don't worry about case
'E21': [(r'error', 'Error')]  # Matches ERROR, Error, error
```

### 4. **Test Your Pattern First**
```python
import re

# Test pattern before adding
pattern = r'OutOfMemoryError'
test_log = "java.lang.OutOfMemoryError: Java heap space"
print(re.search(pattern, test_log))  # Should match
```

---

## 📚 Common Pattern Examples

### **Memory & Resource Patterns**
```python
'E21': [(r'OutOfMemoryError|heap space|memory exceeded', 'Memory error')],
'E22': [(r'too many open files|file descriptor|ulimit', 'File descriptor limit')],
'E23': [(r'disk.*full|no space left|storage.*exceeded', 'Disk full')],
'E24': [(r'CPU.*high|processor.*overload|load average.*high', 'CPU overload')],
```

### **Network Patterns**
```python
'E25': [(r'connection refused|cannot connect|unreachable', 'Connection failed')],
'E26': [(r'timeout|timed out|deadline exceeded', 'Timeout')],
'E27': [(r'network unreachable|host down|no route', 'Network issue')],
'E28': [(r'SSL.*error|certificate.*invalid|handshake.*failed', 'SSL/TLS error')],
```

### **Security Patterns**
```python
'E29': [(r'unauthorized|forbidden|access denied|permission denied', 'Access denied')],
'E30': [(r'authentication failed|invalid credentials|login failed', 'Auth failure')],
'E31': [(r'suspicious activity|potential breach|attack detected', 'Security threat')],
'E32': [(r'rate limit exceeded|too many requests|throttled', 'Rate limit')],
```

### **Database Patterns**
```python
'E33': [(r'deadlock detected|lock timeout|transaction.*failed', 'DB deadlock')],
'E34': [(r'connection pool exhausted|too many connections', 'DB pool exhausted')],
'E35': [(r'SQL.*exception|query.*failed|database.*error', 'SQL error')],
'E36': [(r'constraint.*violation|duplicate.*key|foreign key', 'DB constraint')],
```

### **Application Patterns**
```python
'E37': [(r'NullPointerException|null reference', 'Null pointer')],
'E38': [(r'configuration.*error|invalid.*property|missing.*config', 'Config error')],
'E39': [(r'service.*unavailable|endpoint.*down|health check.*failed', 'Service down')],
'E40': [(r'deprecated.*API|unsupported.*version|compatibility', 'Deprecation warning')],
```

---

## 🔄 Update RAG Embeddings (Advanced - Optional)

If you want the RAG system to learn about new patterns:

### Step 1: Update Vector Database
```python
# In rag_event_tagger.py or run separately
from sentence_transformers import SentenceTransformer

model = SentenceTransformer('all-MiniLM-L6-v2')
new_pattern_text = "OutOfMemoryError heap space memory exceeded"
embedding = model.encode(new_pattern_text)

# Add to Qdrant
qdrant_client.upsert(
    collection_name="event_patterns",
    points=[{
        "id": "E21",
        "vector": embedding.tolist(),
        "payload": {"tag": "E21", "description": "Memory error"}
    }]
)
```

### Step 2: Restart RAG Service
```bash
docker-compose restart kafka_rag_service
```

---

## 🧪 Testing Your New Pattern

### Quick Test Commands

**Test Pattern Locally:**
```python
# test_pattern.py
from event_tagger import EventTagger

tagger = EventTagger()
test_log = "OutOfMemoryError: Java heap space"
result = tagger.predict(test_log)
print(f"Tag: {result[0]}, Confidence: {result[1]}, Description: {result[2]}")
```

**Test in Dashboard:**
1. Go to http://localhost:8000
2. Look for events matching your new pattern
3. Verify the tag appears correctly
4. Check confidence score

**Test via Database:**
```sql
-- Connect to PostgreSQL
docker exec -it postgres psql -U sreevanth -d samsung_prism

-- Check if new pattern is being tagged
SELECT event_type, COUNT(*) 
FROM tagged_events 
WHERE event_type = 'E21' 
GROUP BY event_type;
```

---

## 📊 Monitoring Pattern Performance

### Check Pattern Usage Statistics

**Via Dashboard:**
- Tag distribution chart shows which patterns are used most
- Timeline shows when patterns are triggered

**Via API:**
```bash
curl http://localhost:8000/api/stats
```

**Via Database:**
```sql
SELECT 
    event_type,
    COUNT(*) as count,
    AVG(confidence) as avg_confidence,
    MIN(timestamp) as first_seen,
    MAX(timestamp) as last_seen
FROM tagged_events
WHERE event_type = 'E21'
GROUP BY event_type;
```

---

## 🚨 Common Issues & Solutions

### Issue 1: Pattern Not Matching
**Problem:** Added pattern but events still tagged as UNKNOWN  
**Solution:** 
- Check regex syntax with online regex tester (regex101.com)
- Verify pattern is in correct format: `(r'pattern', 'description')`
- Ensure service was restarted after adding pattern

### Issue 2: Pattern Too Broad
**Problem:** Pattern matches too many unrelated events  
**Solution:**
- Make pattern more specific
- Add more context to regex (e.g., surrounding words)
- Use word boundaries: `\b` 

### Issue 3: Service Won't Restart
**Problem:** Service crashes after adding pattern  
**Solution:**
- Check Python syntax (commas, brackets)
- Look at logs: `docker-compose logs kafka_rag_service`
- Verify regex is valid Python regex

---

## 🎯 Quick Reference: Add Pattern in Action

**Complete Example - Add "Database Connection Lost" Pattern:**

```python
# 1. Edit event_tagger.py (add after E20)
'E21': [
    (r'database.*connection.*lost|DB.*disconnected|connection.*closed', 
     'Database connection lost'),
],
```

```markdown
# 2. Edit PATTERN_DEFINITIONS_E1_E10.md (add at end)

## 🔌 **Pattern E21: Database Connection Lost**
**Pattern:** `database.*connection.*lost|DB.*disconnected|connection.*closed`  
**Description:** Database connection lost  
**What it means:** Application lost connection to database server  
**Example:** `ERROR: Database connection lost to 10.0.1.50:5432`  
**Severity:** **ERROR** ⚠️  
**Business Impact:** **Data operations failing, connectivity issue**
```

```bash
# 3. Restart service
docker-compose restart kafka_rag_service

# 4. Verify in logs
docker-compose logs -f kafka_rag_service | grep "Loaded.*patterns"
# Should show: "Loaded 21 event patterns"
```

---

## 🎓 Advanced: Bulk Pattern Import

If you have many patterns to add, you can create a separate file:

```python
# patterns_extended.py
EXTENDED_PATTERNS = {
    'E21': [(r'OutOfMemoryError', 'Memory error')],
    'E22': [(r'disk full', 'Disk full')],
    'E23': [(r'connection timeout', 'Timeout')],
    # ... add 50 more if needed
}

# Then in event_tagger.py
from patterns_extended import EXTENDED_PATTERNS
self.patterns.update(EXTENDED_PATTERNS)
```

---

## 📞 Need Help?

- **Check Logs:** `docker-compose logs kafka_rag_service`
- **Test Regex:** https://regex101.com (select Python flavor)
- **View Stats:** http://localhost:8000
- **Database Query:** Use pgAdmin or psql
- **Documentation:** See README.md and SYSTEM_OVERVIEW.md

---

## ✅ Summary Checklist

- [ ] Added pattern to event_tagger.py
- [ ] Pattern follows format: `'Exx': [(r'regex', 'description')]`
- [ ] Tested regex on regex101.com
- [ ] Documented pattern (optional)
- [ ] Restarted kafka_rag_service
- [ ] Verified in logs that pattern count increased
- [ ] Tested with sample event
- [ ] Checked dashboard for new tags

---

**🎉 That's it! You can now add unlimited patterns to your event tagging system in under 5 minutes!**

**Last Updated:** February 19, 2026  
**Easy Rating:** ⭐⭐⭐⭐⭐ (5/5 - Very Easy!)
