#!/usr/bin/env python3
"""
Shadow Sync - Push focus events to OpenClaw server

Usage:
    python sync.py                    # Run once
    python sync.py --daemon           # Run continuously in background
    python sync.py --daemon --interval 30  # Run with custom interval (seconds)

The sync client:
- Reads events from local focus_events.db
- Tracks last-synced ID to avoid duplicates  
- POSTs events to OpenClaw server: POST /api/shadow-events
"""

import sqlite3
import json
import os
import sys
import time
import argparse
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

# Configuration
DB_PATH = Path(__file__).parent / "focus_events.db"
STATE_FILE = Path(__file__).parent / ".sync_state"
SERVER_URL = os.environ.get('OPENCLAW_SERVER_URL', 'http://100.99.62.126:3000')
API_ENDPOINT = f"{SERVER_URL}/api/shadow-events"
DEFAULT_INTERVAL = 10  # seconds between sync checks


def get_state():
    """Load last-synced ID from state file."""
    if STATE_FILE.exists():
        try:
            return int(STATE_FILE.read_text().strip())
        except (ValueError, IOError):
            return 0
    return 0


def save_state(last_id):
    """Save last-synced ID to state file."""
    STATE_FILE.write_text(str(last_id))


def get_pending_events(last_synced_id):
    """Get events from database newer than last_synced_id."""
    if not DB_PATH.exists():
        print(f"Database not found: {DB_PATH}")
        return []
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, timestamp, app, window_title, url, previous_app, previous_duration_ms
        FROM focus_events
        WHERE id > ?
        ORDER BY id ASC
    """, (last_synced_id,))
    
    rows = cursor.fetchall()
    conn.close()
    
    events = []
    for row in rows:
        events.append({
            "local_id": row[0],
            "timestamp": row[1],
            "app": row[2],
            "window_title": row[3],
            "url": row[4],
            "previous_app": row[5],
            "previous_duration_ms": row[6]
        })
    
    return events


def sync_events(api_endpoint=API_ENDPOINT):
    """Sync pending events to server."""
    last_synced_id = get_state()
    events = get_pending_events(last_synced_id)
    
    if not events:
        return 0
    
    print(f"Found {len(events)} events to sync (last synced: {last_synced_id})")
    
    # Prepare payload
    payload = json.dumps({"events": events}).encode('utf-8')
    
    # Create request
    req = urllib.request.Request(
        api_endpoint,
        data=payload,
        headers={
            'Content-Type': 'application/json'
        },
        method='POST'
    )
    
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            if response.status == 200:
                result = json.loads(response.read().decode('utf-8'))
                synced_count = result.get('synced', len(events))
                
                # Update state to highest synced ID
                if events:
                    new_last_id = events[-1]['local_id']
                    save_state(new_last_id)
                    print(f"Synced {synced_count} events, last_id now {new_last_id}")
                
                return synced_count
            else:
                print(f"Server returned status {response.status}")
                return 0
                
    except urllib.error.URLError as e:
        print(f"Network error: {e}")
        return 0
    except Exception as e:
        print(f"Sync error: {e}")
        return 0


def run_daemon(interval=DEFAULT_INTERVAL, api_endpoint=API_ENDPOINT):
    """Run sync in continuous mode."""
    print(f"Shadow sync daemon started (interval: {interval}s)")
    print(f"Server: {api_endpoint}")
    print(f"Press Ctrl+C to stop")
    
    while True:
        try:
            sync_events(api_endpoint)
        except KeyboardInterrupt:
            print("\nStopping daemon...")
            break
        except Exception as e:
            print(f"Daemon error: {e}")
        
        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description='Sync focus events to OpenClaw server')
    parser.add_argument('--daemon', '-d', action='store_true', help='Run as daemon (continuous sync)')
    parser.add_argument('--interval', '-i', type=int, default=DEFAULT_INTERVAL, 
                        help=f'Sync interval in seconds (default: {DEFAULT_INTERVAL})')
    parser.add_argument('--server', '-s', type=str, default=None,
                        help=f'OpenClaw server URL (default: {SERVER_URL})')
    
    args = parser.parse_args()
    
    # Update server URL if provided
    if args.server:
        server_url = args.server
    else:
        server_url = SERVER_URL
    
    api_endpoint = f"{server_url}/api/shadow-events"
    
    if args.daemon:
        run_daemon(args.interval, api_endpoint)
    else:
        count = sync_events(api_endpoint)
        if count > 0:
            print(f"Synced {count} events")
        else:
            print("No events to sync")


if __name__ == "__main__":
    main()
