"""
Utility functions for Digital Twin Server
"""

import os
import logging
from datetime import datetime, timezone
from functools import wraps
from flask import jsonify, request

def setup_logging():
    """Setup logging configuration for the server"""
    log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
    
    logging.basicConfig(
        level=getattr(logging, log_level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('server.log', mode='a')
        ]
    )
    
    # Reduce noise from some libraries
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('tensorflow').setLevel(logging.ERROR)
    
    return logging.getLogger(__name__)

def create_response(data=None, message=None, status_code=200, error=None):
    """Create standardized API response"""
    response_data = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'status': 'success' if status_code < 400 else 'error'
    }
    
    if data is not None:
        response_data['data'] = data
    
    if message:
        response_data['message'] = message
    
    if error:
        response_data['error'] = error
        response_data['status'] = 'error'
    
    return jsonify(response_data), status_code

def log_request(f):
    """Decorator to log API requests"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        logger = logging.getLogger(__name__)
        
        # Log request
        logger.info(f"📥 {request.method} {request.path} - {request.remote_addr}")
        
        # Execute function
        result = f(*args, **kwargs)
        
        # Log response
        if isinstance(result, tuple):
            status_code = result[1] if len(result) > 1 else 200
        else:
            status_code = 200
            
        logger.info(f"📤 {request.method} {request.path} - {status_code}")
        
        return result
    
    return decorated_function

def safe_execute(f):
    """Decorator for safe execution with error handling"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        logger = logging.getLogger(__name__)
        
        try:
            return f(*args, **kwargs)
        except Exception as e:
            logger.error(f"❌ Error in {f.__name__}: {e}")
            return create_response(
                error="Internal server error",
                status_code=500
            )
    
    return decorated_function

def format_datetime(dt):
    """Format datetime object to ISO string"""
    if isinstance(dt, datetime):
        return dt.isoformat()
    return dt

def parse_datetime(dt_string):
    """Parse ISO datetime string"""
    try:
        return datetime.fromisoformat(dt_string.replace('Z', '+00:00'))
    except (ValueError, AttributeError):
        return None

def sanitize_user_id(user_id):
    """Sanitize user ID for database operations"""
    if not user_id or not isinstance(user_id, str):
        return None
    
    # Remove any potential harmful characters
    sanitized = ''.join(c for c in user_id if c.isalnum() or c in '-_.')
    
    # Ensure reasonable length
    if len(sanitized) < 3 or len(sanitized) > 50:
        return None
    
    return sanitized

def validate_emotion(emotion):
    """Validate emotion string"""
    valid_emotions = [
        'anger', 'fear', 'happiness', 'neutral', 'sadness', 'surprise'
    ]
    
    if not emotion or not isinstance(emotion, str):
        return False
    
    return emotion.lower() in valid_emotions

def calculate_confidence_level(confidence):
    """Calculate confidence level category"""
    if confidence >= 0.8:
        return 'high'
    elif confidence >= 0.6:
        return 'medium'
    elif confidence >= 0.4:
        return 'low'
    else:
        return 'very_low'

def get_environment_info():
    """Get environment information"""
    return {
        'environment': os.getenv('ENVIRONMENT', 'development'),
        'debug_mode': os.getenv('DEBUG', 'False').lower() == 'true',
        'database_type': 'MongoDB Atlas',
        'server_version': '1.0.0',
        'python_version': os.sys.version.split()[0]
    }
