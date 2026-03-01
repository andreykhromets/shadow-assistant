#!/usr/bin/env python3
"""
Focus Tracker - Windows Focus Event Logger
Captures window/app focus changes with timestamps and stores in SQLite.

Usage:
    python focus_tracker.py              # Normal mode (Windows only)
    python focus_tracker.py --mock       # Test mode with mock data (Linux/Windows)

Auto-start on Windows:
    - Place in Startup folder: %APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup
    - Or use Task Scheduler with trigger "At logon"
    - For hidden execution: use pythonw.exe instead of python.exe
"""

import sqlite3
import time
import os
import sys
import json
import threading
from datetime import datetime
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler

# Try importing Windows-specific modules; fallback to mock mode on Linux
try:
    import win32gui
    import win32process
    import psutil
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False
    print("Warning: win32gui/psutil not available. Use --mock for testing.")


# Configuration
DB_PATH = Path(__file__).parent / "focus_events.db"
POLL_INTERVAL_MS = 200  # Poll every 200ms
LOG_FILE = Path(__file__).parent / "focus_tracker.log"


def setup_database():
    """Create SQLite database and table if they don't exist."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS focus_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            app TEXT NOT NULL,
            window_title TEXT,
            url TEXT,
            previous_app TEXT,
            previous_duration_ms INTEGER
        )
    """)
    conn.commit()
    return conn


def get_foreground_window_info():
    """Get current foreground window info using win32gui."""
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None
        
        # Get window title
        window_title = win32gui.GetWindowText(hwnd)
        
        # Get process ID and name
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        
        try:
            process = psutil.Process(pid)
            app_name = process.name()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            app_name = "unknown"
        
        # Try to get browser URL (Chrome, Edge, Firefox)
        url = get_browser_url(app_name, hwnd)
        
        return {
            "app": app_name,
            "window_title": window_title,
            "url": url,
            "pid": pid
        }
    except Exception as e:
        log(f"Error getting window info: {e}")
        return None


def get_browser_url(app_name, hwnd):
    """Attempt to get browser URL from Chrome/Edge/Firefox."""
    browser_exes = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe"}
    
    if app_name.lower() not in browser_exes:
        return None
    
    try:
        # Try to get URL from browser's address bar via accessibility
        # This is a simplified approach - real implementation would use
        # browser-specific APIs or UI automation
        import win32gui
        
        # Get window class name
        class_name = win32gui.GetClassName(hwnd)
        
        # For Chrome/Edge, try to find the address bar
        # This is a best-effort approach
        if app_name.lower() in {"chrome.exe", "msedge.exe", "brave.exe"}:
            # Try to get active tab URL via COM (simplified)
            # Full implementation would use selenium-wire or browser APIs
            pass
        
        return None  # Return None for now - URL extraction needs more work
    except Exception:
        return None


def log(message):
    """Write to log file."""
    timestamp = datetime.now().isoformat()
    log_entry = f"[{timestamp}] {message}\n"
    with open(LOG_FILE, "a") as f:
        f.write(log_entry)


# HTTP Server for browser extension to send tab events
class TabEventHandler(BaseHTTPRequestHandler):
    """Handle POST requests from browser extension."""
    
    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)
        try:
            data = json.loads(post_data.decode('utf-8'))
            # Insert browser tab event into DB
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO focus_events (timestamp, app, window_title, url, previous_app, previous_duration_ms)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                data.get('timestamp', datetime.now().isoformat()),
                'browser',
                data.get('title', ''),
                data.get('url', ''),
                None,
                0
            ))
            conn.commit()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"status": "ok"}')
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            log(f"Error handling tab event: {e}")
    
    def log_message(self, format, *args):
        pass  # Suppress HTTP server logs


def start_http_server(port=7789):
    """Start HTTP server in a separate thread for browser extension."""
    server = HTTPServer(('0.0.0.0', port), TabEventHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    log(f"HTTP server started on port {port}")
    return server


def cleanup_old_records(conn, days=30):
    """Remove records older than specified days."""
    cursor = conn.cursor()
    cursor.execute("""
        DELETE FROM focus_events 
        WHERE timestamp < datetime('now', '-' || ? || ' days')
    """, (days,))
    deleted = cursor.rowcount
    if deleted > 0:
        conn.commit()
        log(f"Cleaned up {deleted} old records")
    return deleted


def record_focus_event(conn, app, window_title, url, previous_app, previous_duration_ms):
    """Record a focus change event to the database."""
    timestamp = datetime.now().isoformat()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO focus_events (timestamp, app, window_title, url, previous_app, previous_duration_ms)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (timestamp, app, window_title, url, previous_app, previous_duration_ms))
    conn.commit()
    log(f"Focus changed: {previous_app} -> {app} ({previous_duration_ms}ms)")


def run_focus_tracker():
    """Main tracking loop."""
    global conn
    conn = setup_database()
    
    # Start HTTP server for browser extension
    http_server = start_http_server(7789)
    print(f"HTTP server running on port 7789")
    
    previous_app = None
    previous_start_time = time.time()
    event_count = 0
    
    log("Focus tracker started")
    print(f"Focus tracker running... Database: {DB_PATH}")
    print("Press Ctrl+C to stop")
    
    try:
        while True:
            if HAS_WIN32:
                window_info = get_foreground_window_info()
                
                if window_info:
                    current_app = window_info["app"]
                    
                    if current_app != previous_app:
                        # Calculate duration on previous app
                        if previous_app:
                            previous_duration_ms = int((time.time() - previous_start_time) * 1000)
                        else:
                            previous_duration_ms = 0
                        
                        # Record the focus change
                        record_focus_event(
                            conn,
                            current_app,
                            window_info["window_title"],
                            window_info["url"],
                            previous_app,
                            previous_duration_ms
                        )
                        
                        # Update tracking state
                        previous_app = current_app
                        previous_start_time = time.time()
            else:
                log("Windows modules not available - running in mock mode")
                break
            
            time.sleep(POLL_INTERVAL_MS / 1000.0)
            
            # Periodic cleanup every 1000 events
            event_count += 1
            if event_count >= 1000:
                cleanup_old_records(conn)
                event_count = 0
            
    except KeyboardInterrupt:
        log("Focus tracker stopped by user")
        print("\nStopped.")
    finally:
        conn.close()


def run_mock_mode():
    """Run with mock data for testing on Linux/non-Windows systems."""
    conn = setup_database()
    
    mock_events = [
        {"app": "chrome.exe", "window_title": "YouTube", "url": "https://youtube.com"},
        {"app": "Code.exe", "window_title": "focus_tracker.py - Visual Studio Code", "url": None},
        {"app": "chrome.exe", "window_title": "Gmail", "url": "https://mail.google.com"},
        {"app": "slack.exe", "window_title": "Slack - General", "url": None},
        {"app": "chrome.exe", "window_title": "Google Search", "url": "https://google.com"},
    ]
    
    print("Running in mock mode - generating test events...")
    log("Focus tracker started in mock mode")
    
    previous_app = None
    previous_start = time.time()
    
    for i, event in enumerate(mock_events):
        # Simulate time passing
        time.sleep(0.3)
        
        current_app = event["app"]
        if previous_app:
            duration = int((time.time() - previous_start) * 1000)
        else:
            duration = 0
        
        record_focus_event(
            conn,
            current_app,
            event["window_title"],
            event["url"],
            previous_app,
            duration
        )
        
        print(f"  Mock event {i+1}: {previous_app} -> {current_app}")
        previous_app = current_app
        previous_start = time.time()
    
    # Show final database contents
    cursor = conn.cursor()
    cursor.execute("SELECT id, timestamp, app, window_title, previous_app, previous_duration_ms FROM focus_events")
    rows = cursor.fetchall()
    
    print(f"\nDatabase contains {len(rows)} events:")
    for row in rows:
        print(f"  {row}")
    
    conn.close()
    log("Mock mode completed")
    print(f"\nDone. Database saved to: {DB_PATH}")


def main():
    """Entry point."""
    if "--mock" in sys.argv or not HAS_WIN32:
        run_mock_mode()
    else:
        run_focus_tracker()


if __name__ == "__main__":
    main()
