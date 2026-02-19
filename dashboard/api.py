"""
Samsung Prism Event Tagging Dashboard API
Real-time event monitoring and analytics
"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import List, Dict, Optional
import json
from datetime import datetime, timedelta
import logging
import os

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Samsung Prism Event Dashboard API",
    description="Real-time event tagging and monitoring system",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database connection
def get_db():
    """Get database connection"""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=os.getenv("POSTGRES_PORT", 5432),
        database=os.getenv("POSTGRES_DB", "event_tracking"),
        user=os.getenv("POSTGRES_USER", "admin"),
        password=os.getenv("POSTGRES_PASSWORD", "admin123"),
        cursor_factory=RealDictCursor
    )

@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve dashboard HTML"""
    try:
        with open('/app/dashboard.html', 'r') as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Dashboard HTML not found</h1>", status_code=404)

@app.get("/api/health")
def health_check():
    """Health check endpoint"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.close()
        conn.close()
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {str(e)}")

@app.get("/api/events")
def get_events(
    limit: int = Query(100, ge=1, le=1000),
    tag: Optional[str] = None,
    user_id: Optional[str] = None
):
    """Get recent events with optional filtering"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        query = """
            SELECT 
                r.event_id,
                r.user_id,
                r.action_type,
                r.ip_address,
                r.location,
                r.device,
                r.content,
                r.timestamp,
                t.tags,
                t.confidence,
                t.tagging_method,
                t.search_score
            FROM raw_events r
            LEFT JOIN tagged_events t ON r.event_id = t.event_id
            WHERE 1=1
        """
        params = []
        
        if tag:
            query += " AND %s = ANY(t.tags)"
            params.append(tag)
        
        if user_id:
            query += " AND r.user_id = %s"
            params.append(user_id)
        
        query += " ORDER BY r.timestamp DESC LIMIT %s"
        params.append(limit)
        
        cursor.execute(query, params)
        events = cursor.fetchall()
        
        # Convert timestamps to ISO format
        for event in events:
            if event['timestamp']:
                event['timestamp'] = event['timestamp'].isoformat()
        
        cursor.close()
        conn.close()
        
        return {"count": len(events), "events": events}
        
    except Exception as e:
        logger.error(f"Failed to get events: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/stats")
def get_statistics():
    """Get comprehensive event statistics"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        # Basic stats
        cursor.execute("SELECT * FROM event_stats")
        basic_stats = cursor.fetchone()
        
        # Tag distribution
        cursor.execute("""
            SELECT unnest(tags) as tag, COUNT(*) as count, tagging_method
            FROM tagged_events
            GROUP BY tag, tagging_method
            ORDER BY count DESC
        """)
        tag_data = cursor.fetchall()
        tag_dist = {}
        for row in tag_data:
            if row['tag'] not in tag_dist:
                tag_dist[row['tag']] = {'count': 0, 'methods': {}}
            tag_dist[row['tag']]['count'] += row['count']
            tag_dist[row['tag']]['methods'][row['tagging_method']] = row['count']
        
        # Events per hour timeline
        cursor.execute("""
            SELECT 
                date_trunc('hour', timestamp) as hour,
                COUNT(*) as count
            FROM raw_events
            WHERE timestamp > NOW() - INTERVAL '24 hours'
            GROUP BY hour
            ORDER BY hour
        """)
        timeline = [
            {'hour': row['hour'].isoformat(), 'count': row['count']}
            for row in cursor.fetchall()
        ]
        
        # Method distribution
        cursor.execute("""
            SELECT tagging_method, COUNT(*) as count,
                   ROUND(AVG(confidence)::numeric, 2) as avg_confidence
            FROM tagged_events
            GROUP BY tagging_method
        """)
        methods = {row['tagging_method']: {
            'count': row['count'],
            'avg_confidence': float(row['avg_confidence']) if row['avg_confidence'] else 0
        } for row in cursor.fetchall()}
        
        # Recent activity rate (events per minute)
        cursor.execute("""
            SELECT COUNT(*) as recent_count
            FROM raw_events
            WHERE timestamp > NOW() - INTERVAL '5 minutes'
        """)
        recent_count = cursor.fetchone()['recent_count']
        events_per_min = recent_count / 5.0
        
        cursor.close()
        conn.close()
        
        return {
            "total_events": basic_stats['total_events'] if basic_stats else 0,
            "unique_users": basic_stats['unique_users'] if basic_stats else 0,
            "event_types": basic_stats['event_types'] if basic_stats else 0,
            "last_event_time": basic_stats['last_event_time'].isoformat() if basic_stats and basic_stats['last_event_time'] else None,
            "tag_distribution": tag_dist,
            "timeline": timeline,
            "methods": methods,
            "events_per_minute": round(events_per_min, 2)
        }
        
    except Exception as e:
        logger.error(f"Failed to get statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/alerts")
def get_alerts(
    limit: int = Query(50, ge=1, le=200),
    unresolved_only: bool = False
):
    """Get alerts"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        query = """
            SELECT 
                id, event_id, alert_type, severity, 
                message, timestamp, resolved, resolved_at
            FROM alerts
        """
        if unresolved_only:
            query += " WHERE resolved = FALSE"
        query += " ORDER BY timestamp DESC LIMIT %s"
        
        cursor.execute(query, (limit,))
        alerts = cursor.fetchall()
        
        for alert in alerts:
            alert['timestamp'] = alert['timestamp'].isoformat()
            if alert['resolved_at']:
                alert['resolved_at'] = alert['resolved_at'].isoformat()
        
        cursor.close()
        conn.close()
        
        return {"count": len(alerts), "alerts": alerts}
        
    except Exception as e:
        logger.error(f"Failed to get alerts: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int):
    """Resolve an alert"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE alerts 
            SET resolved = TRUE, resolved_at = CURRENT_TIMESTAMP
            WHERE id = %s
            RETURNING id
        """, (alert_id,))
        
        result = cursor.fetchone()
        if not result:
            raise HTTPException(status_code=404, detail="Alert not found")
        
        conn.commit()
        cursor.close()
        conn.close()
        
        return {"message": f"Alert {alert_id} resolved successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to resolve alert: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/feedback")
def submit_feedback(
    event_id: str,
    original_tag: str,
    corrected_tag: str,
    corrected_by: str = "user"
):
    """Submit tag correction feedback"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO feedback (event_id, original_tag, corrected_tag, corrected_by)
            VALUES (%s, %s, %s, %s)
            RETURNING id
        """, (event_id, original_tag, corrected_tag, corrected_by))
        
        result = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        return {
            "message": "Feedback recorded successfully",
            "feedback_id": result['id']
        }
        
    except Exception as e:
        logger.error(f"Failed to submit feedback: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/search")
def search_events(
    query: str = Query(..., min_length=1),
    limit: int = Query(100, ge=1, le=500)
):
    """Search events by content"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                r.event_id, r.user_id, r.action_type, 
                r.content, r.timestamp,
                t.tags, t.confidence
            FROM raw_events r
            LEFT JOIN tagged_events t ON r.event_id = t.event_id
            WHERE r.content ILIKE %s
            ORDER BY r.timestamp DESC
            LIMIT %s
        """, (f"%{query}%", limit))
        
        events = cursor.fetchall()
        
        for event in events:
            if event['timestamp']:
                event['timestamp'] = event['timestamp'].isoformat()
        
        cursor.close()
        conn.close()
        
        return {"count": len(events), "events": events}
        
    except Exception as e:
        logger.error(f"Failed to search events: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
