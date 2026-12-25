#!/usr/bin/env python3
"""
Development Server Runner with Graceful Shutdown

This script wraps the Flask app for better nodemon integration
with proper signal handling and graceful shutdown.
"""

import signal
import sys
import os
import threading
import time
from datetime import datetime

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the main app
from app import app, logger, initialize_services, socketio

class GracefulKiller:
    """Handle graceful shutdown signals"""
    kill_now = threading.Event()
    
    def __init__(self):
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)
    
    def _handle_signal(self, signum, frame):
        logger.info(f"🛑 Received signal {signum}, shutting down gracefully...")
        self.kill_now.set()

def run_development_server():
    """Run the Flask app with development settings"""
    killer = GracefulKiller()
    
    logger.info("🚀 Starting Digital Twin Development Server...")
    logger.info(f"📅 Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("🔄 Nodemon will restart on file changes")
    logger.info("💡 Type 'rs' in nodemon to manually restart")
    
    try:
        initialize_services()
        socketio.run(
            app,
            host=os.getenv('SERVER_HOST', 'localhost'),
            port=int(os.getenv('SERVER_PORT', 5002)),
            debug=False,  # Don't use Flask's debug mode with nodemon
            use_reloader=False,  # Don't use Flask's reloader with nodemon
            allow_unsafe_werkzeug=True
        )
    except KeyboardInterrupt:
        logger.info("🛑 Keyboard interrupt received")
    except Exception as e:
        logger.error(f"❌ Server error: {e}")
    finally:
        logger.info("👋 Development server stopped")

if __name__ == "__main__":
    run_development_server()
