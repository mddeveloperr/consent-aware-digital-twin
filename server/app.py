"""
Unified Digital Twin Server

This server combines:
- AI Emotion Detection
- Digital Twin Management
- MongoDB Integration
- All API endpoints in one Flask application

Author: Digital Twin System
Date: July 28, 2025
"""

import os
import sys
import logging
from datetime import datetime, timezone, timedelta
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room, disconnect
from dotenv import load_dotenv
import traceback
from io import BytesIO

# Load environment variables
load_dotenv()

# Add current directory to path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import our modules
from services.emotion_service import EmotionDetectionService
from services.digital_twin_service import DigitalTwinService
from services.mongodb_service import MongoDBService
from services.custom_ditto_service import CustomDittoService  # Updated to use custom service
from services.digital_twin_primary_service import DigitalTwinPrimaryService  # NEW: Primary service
from services.unified_database_manager import UnifiedDatabaseManager
from services.enhanced_twin_synchronizer import EnhancedTwinSynchronizer  # NEW: Unified database manager
from services.websocket_service import websocket_service
from services.ethereum_blockchain import get_blockchain_service
from services.consent_credential import credential_hash
from services.consent_service import get_consent_manager
from utils import setup_logging, create_response, log_request, safe_execute

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY') or os.urandom(32)

# Configure CORS
cors_origins = os.getenv('CORS_ORIGINS', 'http://localhost:8080,http://localhost:8081,http://localhost:8082,http://localhost:3000').split(',')
CORS(app, origins=cors_origins)

# Initialize SocketIO with CORS support
socketio = SocketIO(app, 
                   cors_allowed_origins=cors_origins, 
                   async_mode='threading',
                   logger=False,
                   engineio_logger=False,
                   transports=['polling', 'websocket'])

# Setup logging
logger = setup_logging()

# Uploaded face images are only written to disk when explicitly enabled
SAVE_ANALYSIS_IMAGES = os.getenv('SAVE_ANALYSIS_IMAGES', 'false').lower() == 'true'

# Initialize services
mongodb_service = None
emotion_service = None
digital_twin_service = None
ditto_service = None
primary_service = None  # NEW: Primary service for digital twin-first architecture
unified_db_manager = None  # NEW: Unified database manager for both actual and twin databases
enhanced_synchronizer = None  # NEW: Enhanced synchronizer for detailed mismatch detection
blockchain_service = None
consent_manager = None
background_consent_analyzer = None  # NEW: Background consent analyzer for automatic emotion-based consent decisions

def initialize_services():
    """Initialize all services on startup"""
    global mongodb_service, unified_db_manager, emotion_service, digital_twin_service, ditto_service, primary_service, blockchain_service, consent_manager, background_consent_analyzer
    
    try:
        logger.info("Initializing Unified Digital Twin Server...")
        
        # Initialize MongoDB service (optional for testing)
        try:
            logger.info("Connecting to MongoDB...")
            mongodb_service = MongoDBService()
            logger.info("MongoDB service initialized successfully")
            
        except Exception as e:
            logger.warning(f"MongoDB connection failed, running without database: {e}")
            mongodb_service = None
            unified_db_manager = None
        
        # Initialize Unified Database Manager separately
        if mongodb_service:
            try:
                logger.info("Initializing Unified Database Manager...")
                unified_db_manager = UnifiedDatabaseManager(mongodb_service)
                logger.info("Unified Database Manager ready - Both databases will be managed together")
            except Exception as e:
                logger.error(f"Failed to initialize Unified Database Manager: {e}")
                unified_db_manager = None
        else:
            unified_db_manager = None
        
        # Initialize Enhanced Synchronizer
        if mongodb_service and unified_db_manager:
            try:
                logger.info("Initializing Enhanced Twin Synchronizer...")
                global enhanced_synchronizer
                enhanced_synchronizer = EnhancedTwinSynchronizer(mongodb_service, unified_db_manager)
                logger.info("✅ Enhanced Twin Synchronizer ready - Detailed mismatch detection available")
            except Exception as e:
                logger.error(f"Failed to initialize Enhanced Synchronizer: {e}")
                enhanced_synchronizer = None
        else:
            enhanced_synchronizer = None
        
        # Initialize Blockchain service
        try:
            logger.info("Initializing Ethereum Sepolia Blockchain service...")
            blockchain_service = get_blockchain_service()
            logger.info("Blockchain service initialized successfully")
        except Exception as e:
            logger.warning(f"Blockchain service failed to initialize: {e}")
            logger.info("Continuing without blockchain service...")
            blockchain_service = None
        
        # Initialize Consent Manager
        try:
            logger.info("Initializing Consent Management service...")
            consent_manager = get_consent_manager()
            logger.info("Consent Manager initialized successfully")
        except Exception as e:
            logger.warning(f"Consent Manager failed to initialize: {e}")
            logger.info("Continuing without consent manager...")
            consent_manager = None
        
        # Initialize Emotion Detection service
        logger.info("Loading AI Emotion Detection model...")
        emotion_service = EmotionDetectionService()
        
        # Initialize Digital Twin service
        logger.info("Starting Digital Twin service...")
        digital_twin_service = DigitalTwinService(mongodb_service) if mongodb_service else None
        
        # Initialize Custom Digital Twin Platform (replacing Eclipse Ditto)
        try:
            logger.info("Connecting to Custom Digital Twin Platform...")
            namespace = os.getenv('DITTO_NAMESPACE', 'consent.aware')
            if mongodb_service and mongodb_service.client:
                ditto_service = CustomDittoService(mongodb_service.client, namespace)
            else:
                ditto_service = CustomDittoService(None, namespace)
        except Exception as e:
            logger.warning(f"Custom platform connection failed: {e}")
            ditto_service = None
        
        # Configure SocketIO emitter for real-time updates
        if ditto_service:
            ditto_service.set_socketio_emitter(emit_to_user)
            logger.info("Real-time WebSocket updates enabled for Digital Twin service")
        
        # Initialize PRIMARY SERVICE (NEW: Digital Twin-First Architecture)
        # This replaces the old integration service with simplified architecture
        if ditto_service:
            logger.info("Initializing Digital Twin Primary Service (Digital Twin-First Architecture)...")
            primary_service = DigitalTwinPrimaryService(ditto_service, mongodb_service, blockchain_service)
            primary_service.start_background_sync()
            logger.info("Digital Twin Primary Service ready - Digital Twin is now authoritative source of truth")
            
        else:
            logger.warning("Digital Twin Primary Service not available (requires ditto_service)")
            primary_service = None
        
        # Initialize Background Consent Analyzer (if primary service is available)
        if primary_service:
            try:
                from services.background_consent_analyzer import initialize_background_consent_analyzer
                background_consent_analyzer = initialize_background_consent_analyzer(primary_service, socketio)
                logger.info("✅ Background Consent Analyzer initialized and started")
            except Exception as e:
                logger.warning(f"Background Consent Analyzer failed to initialize: {e}")
                logger.info("Continuing without background consent analysis...")
                background_consent_analyzer = None
        else:
            logger.warning("Background Consent Analyzer not available (requires primary_service)")
            background_consent_analyzer = None
        
        logger.info("Services initialized successfully!")
        return True
        
    except Exception as e:
        logger.error(f"Failed to initialize services: {e}")
        logger.error(traceback.format_exc())
        logger.info("Attempting to continue with limited functionality...")
        return True  # Continue even if some services fail

# Health Check Endpoints
@app.route('/health', methods=['GET'])
def health_check():
    """Server health check"""
    try:
        # Check all services
        mongodb_status = mongodb_service.health_check() if mongodb_service else False
        emotion_status = emotion_service.health_check() if emotion_service else False
        custom_ditto_status = ditto_service.health_check() if ditto_service else False
        primary_status = primary_service.health_check() if primary_service else {"healthy": False}
        unified_db_status = unified_db_manager.health_check() if unified_db_manager else {"unified_manager": False, "both_healthy": False}
        background_consent_status = background_consent_analyzer.get_status() if background_consent_analyzer else {"is_running": False}
        
        status = {
            "status": "healthy" if emotion_status and custom_ditto_status and primary_status.get("healthy") else "degraded",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "services": {
                "mongodb": "connected" if mongodb_status else "disconnected",
                "emotion_ai": "loaded" if emotion_status else "error",
                "digital_twin": "ready" if digital_twin_service else "error",
                "custom_ditto": "connected" if custom_ditto_status else "disconnected",
                "primary_service": "ready" if primary_status.get("healthy") else "error",
                "unified_database_manager": "ready" if unified_db_status.get("both_healthy") else "error",
                "enhanced_synchronizer": "ready" if enhanced_synchronizer else "error",
                "background_consent_analyzer": "running" if background_consent_status.get("is_running") else "stopped"
            },
            "server": {
                "port": os.getenv('SERVER_PORT', 5001),
                "host": os.getenv('SERVER_HOST', 'localhost'),
                "version": "1.0.0"
            }
        }
        
        return create_response(data=status)
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return create_response(error=f"Health check failed: {str(e)}", status_code=400)

@app.route('/api/system/status', methods=['GET'])
def system_status():
    """Detailed system status"""
    try:
        # Get MongoDB stats
        mongodb_stats = mongodb_service.get_stats() if mongodb_service else {}
        
        status = {
            "server_info": {
                "uptime": "Running",
                "environment": os.getenv('MONGODB_ENV', 'local'),
                "debug_mode": os.getenv('DEBUG_MODE', 'False') == 'True'
            },
            "database": mongodb_stats,
            "ai_model": {
                "status": "loaded" if emotion_service and emotion_service.health_check() else "error",
                "model_path": os.getenv('EMOTION_MODEL_PATH', 'AI_Emotion_Detection/models/emotion_model.h5')
            }
        }
        
        return create_response(data=status)
        
    except Exception as e:
        logger.error(f"System status failed: {e}")
        return create_response(error=f"System status failed: {str(e)}", status_code=400)

# Emotion Detection Endpoints
@app.route('/api/emotion/analyze', methods=['POST'])
def analyze_emotion():
    """Analyze emotion from uploaded image or base64 data and store in database"""
    try:
        if not emotion_service:
            return create_response(error="Emotion service not available", status_code=400)
        
        user_id = None
        
        # Check for JSON data with base64 image
        if request.is_json:
            data = request.get_json()
            user_id = data.get('user_id')  # Extract user_id for database storage
            
            if 'image' in data:
                # Handle base64 image data
                import base64
                from io import BytesIO
                
                try:
                    # Remove data URL prefix if present
                    image_data = data['image']
                    if image_data.startswith('data:'):
                        image_data = image_data.split(',')[1]
                    
                    # Decode base64
                    image_bytes = base64.b64decode(image_data)
                    
                    # Create a file-like object
                    image_file = BytesIO(image_bytes)
                    image_file.filename = 'uploaded_image.jpg'
                    
                    # Analyze emotion with result saving
                    result = emotion_service.analyze_emotion(image_file, save_results=SAVE_ANALYSIS_IMAGES)
                    
                    if result and result.get('error'):
                        return create_response(error=f"Emotion analysis failed: {result['error']}", status_code=422)
                    
                    if result:
                        # Ensure proper response format
                        response_data = {
                            'emotion': result.get('emotion'),
                            'confidence': result.get('confidence'),
                            'source': result.get('source', 'model'),
                            'timestamp': datetime.now(timezone.utc).isoformat(),
                            'result_image': result.get('result_image'),
                            'processing_time': result.get('processing_time'),
                            'faces_detected': result.get('faces_detected', 1)
                        }
                        
                        # Store in database for dashboard (REQUIRED for user data)
                        if user_id and unified_db_manager:
                            try:
                                emotion_data = {
                                    'emotion': response_data['emotion'],
                                    'confidence': response_data['confidence'],
                                    'timestamp': response_data['timestamp'],
                                    'source': response_data['source'],
                                    'faces_detected': response_data['faces_detected'],
                                    'processing_time': response_data['processing_time'],
                                    'detection_method': 'image_upload',
                                    'endpoint': '/detect'
                                }
                                
                                # Store in both databases using unified manager
                                logger.info(f"Storing emotion data in both databases for user {user_id}")
                                storage_result = unified_db_manager.add_emotion(user_id, emotion_data)
                                
                                if storage_result.get('success'):
                                    logger.info(f"✅ Emotion stored in both databases for user {user_id}")
                                    response_data['database_stored'] = True
                                    response_data['dual_storage'] = True
                                    response_data['actual_database'] = storage_result.get('actual_database', False)
                                    response_data['twin_database'] = storage_result.get('twin_database', False)
                                    response_data['storage_message'] = storage_result.get('message', 'Stored successfully')
                                else:
                                    logger.error(f"❌ Failed to store emotion in databases for user {user_id}")
                                    response_data['database_stored'] = False
                                    response_data['dual_storage'] = False
                                    response_data['actual_database'] = storage_result.get('actual_database', False)
                                    response_data['twin_database'] = storage_result.get('twin_database', False)
                                    response_data['database_error'] = storage_result.get('error', 'Database storage failed')
                                    response_data['storage_message'] = storage_result.get('message', 'Storage failed')
                                    
                                # Emit real-time update for dashboard
                                if 'socketio' in globals():
                                    socketio.emit('emotion_update', {
                                        'user_id': user_id,
                                        'emotion': emotion_data['emotion'],
                                        'confidence': emotion_data['confidence'],
                                        'timestamp': emotion_data['timestamp'],
                                        'dual_storage': response_data.get('dual_storage', False)
                                    }, room=f'user_{user_id}')
                                
                                # BACKGROUND CONSENT ANALYSIS TRIGGER (Non-intrusive)
                                # Only trigger if frontend is not handling explicit consent analysis
                                skip_background_consent = data.get('skip_background_consent', False)
                                if background_consent_analyzer and storage_result.get('success') and not skip_background_consent:
                                    try:
                                        # Queue for background analysis (non-blocking)
                                        background_consent_analyzer.queue_emotion_analysis(user_id, emotion_data)
                                        logger.debug(f"🤖 Queued background consent analysis for user {user_id} from API endpoint")
                                        
                                    except Exception as consent_error:
                                        # Non-critical error - don't break emotion processing
                                        logger.warning(f"Background consent analysis queuing failed: {consent_error}")
                                    
                            except Exception as e:
                                logger.error(f"Database storage exception for user {user_id}: {e}")
                                response_data['database_stored'] = False
                                response_data['dual_storage'] = False
                                response_data['database_stored'] = False
                                response_data['database_error'] = str(e)
                        else:
                            if not user_id:
                                logger.warning("No user_id provided - skipping database storage")
                                response_data['database_stored'] = False
                                response_data['database_error'] = "No user_id provided"
                            elif not mongodb_service:
                                logger.error("MongoDB service not available - cannot store in database")
                                response_data['database_stored'] = False
                                response_data['database_error'] = "MongoDB service not available"
                        
                        return create_response(data=response_data)
                    else:
                        return create_response(error="Failed to analyze emotion", status_code=400)
                        
                except Exception as e:
                    logger.error(f"Failed to decode base64 image: {e}")
                    return create_response(error="Invalid image data", status_code=400)
            else:
                return create_response(error="No image data provided in JSON", status_code=400)
        
        # Check for file upload
        elif 'image' in request.files:
            image_file = request.files['image']
            if image_file.filename == '':
                return create_response(error="No image selected", status_code=400)
            
            # Get user_id from form data
            user_id = request.form.get('user_id')
            
            # Analyze emotion
            result = emotion_service.analyze_emotion(image_file)
            
            if result and result.get('error'):
                return create_response(error=f"Emotion analysis failed: {result['error']}", status_code=422)
            
            if result:
                # Ensure proper response format
                response_data = {
                    'emotion': result.get('emotion'),
                    'confidence': result.get('confidence'),
                    'source': result.get('source', 'model'),
                    'timestamp': datetime.now(timezone.utc).isoformat(),
                    'result_image': result.get('result_image'),
                    'processing_time': result.get('processing_time'),
                    'faces_detected': result.get('faces_detected', 1)
                }
                
                # Store in database if user_id provided and primary service available
                if user_id and primary_service:
                    try:
                        emotion_data = {
                            'emotion': response_data['emotion'],
                            'confidence': response_data['confidence'],
                            'timestamp': response_data['timestamp'],
                            'source': response_data['source'],
                            'faces_detected': response_data['faces_detected'],
                            'processing_time': response_data['processing_time'],
                            'detection_method': 'file_upload',
                            'endpoint': '/detect-file'
                        }
                        
                        # Store in both databases using unified manager
                        if unified_db_manager:
                            logger.info(f"Storing emotion data in both databases for user {user_id}")
                            success = unified_db_manager.add_emotion(user_id, emotion_data)
                            
                            if success:
                                logger.info(f"✅ Emotion data stored successfully in both databases for user {user_id}")
                                response_data['database_stored'] = True
                                response_data['dual_storage'] = True
                            else:
                                logger.error(f"❌ Failed to store emotion data in databases for user {user_id}")
                                response_data['database_stored'] = False
                                response_data['dual_storage'] = False
                        else:
                            logger.warning(f"⚠️ Unified database manager not available for user {user_id}")
                            response_data['database_stored'] = False
                            response_data['dual_storage'] = False
                            
                        # Emit real-time update for dashboard
                        if 'socketio' in globals():
                            socketio.emit('emotion_update', {
                                'user_id': user_id,
                                'emotion': emotion_data['emotion'],
                                'confidence': emotion_data['confidence'],
                                'timestamp': emotion_data['timestamp'],
                                'dual_storage': response_data.get('dual_storage', False)
                            }, room=f'user_{user_id}')
                            
                    except Exception as e:
                        logger.error(f"Database storage exception for user {user_id}: {e}")
                        response_data['database_stored'] = False
                        response_data['dual_storage'] = False
                        response_data['database_error'] = str(e)
                else:
                    if not user_id:
                        logger.warning("No user_id provided - skipping database storage")
                        response_data['database_stored'] = False
                        response_data['database_error'] = "No user_id provided"
                    elif not mongodb_service:
                        logger.error("MongoDB service not available - cannot store in database")
                        response_data['database_stored'] = False
                        response_data['database_error'] = "MongoDB service not available"
                
                return create_response(data=response_data)
            else:
                return create_response(error="Failed to analyze emotion", status_code=400)
        else:
            return create_response(error="No image provided", status_code=400)
            
    except Exception as e:
        logger.error(f"Emotion analysis failed: {e}")
        return create_response(error=f"Emotion analysis failed: {str(e)}", status_code=400)

@app.route('/api/emotion/batch', methods=['POST'])
def batch_analyze_emotions():
    """Batch emotion analysis for multiple images"""
    try:
        if not emotion_service:
            return create_response(error="Emotion service not available", status_code=400)
        
        # Get uploaded files
        files = request.files.getlist('images')
        if not files:
            return create_response(error="No images provided", status_code=400)
        
        results = []
        for i, file in enumerate(files):
            if file.filename != '':
                result = emotion_service.analyze_emotion(file)
                if result:
                    result['index'] = i
                    results.append(result)
        
        return create_response({
            "batch_results": results,
            "total_processed": len(results),
            "total_submitted": len(files)
        })
        
    except Exception as e:
        logger.error(f"Batch emotion analysis failed: {e}")
        return create_response(error=f"Batch emotion analysis failed: {str(e)}", status_code=400)

# Digital Twin Endpoints
@app.route('/api/twins', methods=['POST'])
def create_twin():
    """Create a new digital twin"""
    try:
        if not digital_twin_service:
            return create_response(error="Digital Twin service not available", status_code=400)
        
        data = request.get_json()
        if not data:
            return create_response(error="No data provided", status_code=400)
        
        required_fields = ['user_id', 'username', 'email']
        for field in required_fields:
            if field not in data:
                return create_response(error=f"Missing required field: {field}", status_code=400)
        
        # Create twin using unified database manager for dual storage
        if unified_db_manager:
            user_data = {
                'user_id': data['user_id'],
                'username': data['username'],
                'email': data['email'],
                'metadata': data.get('metadata', {})
            }
            
            storage_result = unified_db_manager.create_user(user_data)
            
            if storage_result.get('success'):
                logger.info(f"✅ User created in both databases via /api/twins: {data['user_id']}")
                # The digital twin itself: consent stays revoked until a decision grants it
                if ditto_service and not ditto_service.get_thing(data['user_id']):
                    ditto_service.create_thing(data['user_id'], {
                        'name': data['username'], 'email': data['email'], 'consent_status': 'revoked'})
                return create_response({
                    "message": "Digital twin created successfully",
                    "user_id": data['user_id'],
                    "actual_database": storage_result.get('actual_database', False),
                    "twin_database": storage_result.get('twin_database', False),
                    "dual_storage": True,
                    "storage_message": storage_result.get('message', 'Created successfully')
                }, status_code=201)
            else:
                logger.error(f"❌ Failed to create user in databases via /api/twins: {data['user_id']}")
                return create_response(error=f"Failed to create digital twin: {storage_result.get('error', 'Unknown error')}", status_code=400)
        else:
            # Fallback to old method if unified manager not available
            twin = digital_twin_service.create_twin(
                user_id=data['user_id'],
                username=data['username'],
                email=data['email'],
                additional_metadata=data.get('metadata', {})
            )
            
            if twin:
                logger.warning(f"⚠️ User created in actual database only (unified manager not available): {data['user_id']}")
                return create_response({
                    "message": "Digital twin created successfully (actual database only)",
                    "twin": twin,
                    "dual_storage": False
                }, status_code=201)
            else:
                return create_response(error="Failed to create digital twin", status_code=400)
            
    except Exception as e:
        logger.error(f"Twin creation failed: {e}")
        return create_response(error=f"Twin creation failed: {str(e)}", status_code=400)

@app.route('/api/twins/<user_id>', methods=['GET'])
def get_twin(user_id):
    """Get digital twin by user ID"""
    try:
        if not digital_twin_service:
            return create_response(error="Digital Twin service not available", status_code=400)
        
        twin = digital_twin_service.get_twin(user_id)
        
        if twin:
            return create_response(data=twin)
        else:
            return create_response(error="Digital twin not found", status_code=404)
            
    except Exception as e:
        logger.error(f"Get twin failed: {e}")
        return create_response(error=f"Get twin failed: {str(e)}", status_code=400)

@app.route('/api/twins/<user_id>/emotions', methods=['POST'])
def add_emotion_record(user_id):
    """Add emotion record to digital twin using unified database manager"""
    try:
        if not unified_db_manager:
            return create_response(error="Unified database manager not available", status_code=400)
        
        data = request.get_json()
        if not data:
            return create_response(error="No emotion data provided", status_code=400)
        
        required_fields = ['emotion', 'confidence']
        for field in required_fields:
            if field not in data:
                return create_response(error=f"Missing required field: {field}", status_code=400)
        
        # Use unified database manager for dual database storage
        emotion_data = {
            'emotion': data['emotion'],
            'confidence': data['confidence'],
            'session_id': data.get('session_id'),
            'detection_method': data.get('detection_method', 'api'),
            'source': 'api_direct',
            'endpoint': '/api/twins/emotions'
        }
        
        success = unified_db_manager.add_emotion(user_id, emotion_data)
        
        if success:
            logger.info(f"✅ Emotion added to both databases for user {user_id}")
            return create_response({
                "message": f"Emotion record added successfully for user {user_id}",
                "emotion": data['emotion'],
                "confidence": data['confidence'],
                "dual_storage": True
            })
        else:
            logger.error(f"❌ Failed to add emotion to databases for user {user_id}")
            return create_response(error="Failed to add emotion record", status_code=400)
        
    except Exception as e:
        logger.error(f"Add emotion record failed: {e}")
        return create_response(error=f"Add emotion record failed: {str(e)}", status_code=400)

@app.route('/api/twins/<user_id>/emotions', methods=['GET'])
def get_emotion_history(user_id):
    """Get emotion history for user"""
    try:
        if not mongodb_service:
            return create_response(error="MongoDB service not available", status_code=400)
        
        # Get limit from query parameters (default 10)
        limit = int(request.args.get('limit', 10))
        
        # Get emotions from database
        emotions = mongodb_service.get_emotions(user_id, limit)
        
        return create_response(data={
            "emotions": emotions,
            "total": len(emotions),
            "user_id": user_id
        })
        
    except Exception as e:
        logger.error(f"Get emotion history failed: {e}")
        return create_response(error=f"Get emotion history failed: {str(e)}", status_code=400)

@app.route('/api/twins/<user_id>/dashboard', methods=['GET'])
def get_dashboard_data(user_id):
    """Get dashboard data for digital twin"""
    try:
        if not digital_twin_service:
            return create_response(error="Digital Twin service not available", status_code=400)
        
        dashboard_data = digital_twin_service.get_dashboard_data(user_id)
        
        if dashboard_data:
            return create_response(data={"data": dashboard_data})
        else:
            return create_response(error="Failed to get dashboard data", status_code=400)
            
    except Exception as e:
        logger.error(f"Get dashboard data failed: {e}")
        return create_response(error=f"Get dashboard data failed: {str(e)}", status_code=400)

@app.route('/api/twins/<user_id>/consent', methods=['GET'])
def get_consent_data(user_id):
    """Get consent data for user"""
    try:
        if not mongodb_service:
            return create_response(error="MongoDB service not available", status_code=400)
        
        # Get consent logs from database (direct query)
        consent_logs = list(
            mongodb_service.db.consent_logs.find(
                {"user_id": user_id}
            ).sort([("shared_on", -1)]).limit(50)
        )
        
        # Convert ObjectId to string for JSON serialization
        for log in consent_logs:
            if '_id' in log:
                log['_id'] = str(log['_id'])
        
        # Calculate summary statistics
        total_consents = len(consent_logs)
        active_consents = len([c for c in consent_logs if c.get('status', '').lower() == 'active'])
        revoked_consents = total_consents - active_consents
        
        # Get unique apps/services
        apps = set()
        for consent in consent_logs:
            if consent.get('service_name'):
                apps.add(consent['service_name'])
            elif consent.get('app_name'):
                apps.add(consent['app_name'])
            elif consent.get('requester'):
                apps.add(consent['requester'])
            else:
                apps.add('Unknown App')
        
        return create_response(data={
            "consents": consent_logs,
            "total_consents": total_consents,
            "active_consents": active_consents,
            "revoked_consents": revoked_consents,
            "total_apps": len(apps),
            "apps": list(apps),
            "user_id": user_id
        })
        
    except Exception as e:
        logger.error(f"Get consent data failed: {e}")
        return create_response(error=f"Get consent data failed: {str(e)}", status_code=400)

@app.route('/api/twins/<user_id>/analytics', methods=['GET'])
def get_analytics(user_id):
    """Get analytics for digital twin"""
    try:
        if not digital_twin_service:
            return create_response(error="Digital Twin service not available", status_code=400)
        
        analytics = digital_twin_service.get_analytics(user_id)
        
        if analytics:
            return create_response(data=analytics)
        else:
            return create_response(error="Failed to get analytics", status_code=400)
            
    except Exception as e:
        logger.error(f"Get analytics failed: {e}")
        return create_response(error=f"Get analytics failed: {str(e)}", status_code=400)

@app.route('/api/twins/<user_id>/consents', methods=['POST'])
def grant_consent(user_id):
    """Grant consent for data sharing using unified database manager"""
    try:
        if not unified_db_manager:
            return create_response(error="Unified database manager not available", status_code=400)
        
        data = request.get_json()
        if not data:
            return create_response(error="No consent data provided", status_code=400)
        
        required_fields = ['data_type', 'shared_with', 'purpose']
        for field in required_fields:
            if field not in data:
                return create_response(error=f"Missing required field: {field}", status_code=400)
        
        # Use unified database manager for dual database storage
        consent_data = {
            'data_type': data['data_type'],
            'shared_with': data['shared_with'],
            'purpose': data['purpose'],
            'duration_hours': data.get('duration_hours', 24),
            'source': 'api_consent',
            'endpoint': '/api/twins/consents'
        }
        
        consent_id = unified_db_manager.add_consent(user_id, consent_data)
        
        if consent_id:
            logger.info(f"✅ Consent added to both databases for user {user_id}: {consent_id}")
            return create_response({
                "message": "Consent granted successfully",
                "consent_id": consent_id,
                "dual_storage": True
            })
        else:
            logger.error(f"❌ Failed to add consent to databases for user {user_id}")
            return create_response(error="Failed to grant consent", status_code=400)
            
    except Exception as e:
        logger.error(f"Grant consent failed: {e}")
        return create_response(error=f"Grant consent failed: {str(e)}", status_code=400)

@app.route('/api/twins/<user_id>/consents', methods=['GET'])
def get_consents(user_id):
    """Get active consents for user - UPDATED to use Digital Twin Primary Service"""
    try:
        if not primary_service:
            return create_response(error="Digital Twin Primary Service not available", status_code=400)
        
        # Use new primary service with digital twin-first architecture
        result = primary_service.get_user_consents(user_id)
        
        if result.get('success'):
            return create_response({
                "consents": result.get('consents', []),
                "total": result.get('total', 0),
                "source": result.get('source', 'digital_twin_primary')
            })
        else:
            return create_response(error=result.get('error', 'Failed to get consents'), status_code=400)
        
    except Exception as e:
        logger.error(f"Get consents failed: {e}")
        return create_response(error=f"Get consents failed: {str(e)}", status_code=400)

# Custom Digital Twin Platform Endpoints  
@app.route('/api/ditto/health', methods=['GET'])
def ditto_health_check():
    """Check Custom Digital Twin Platform health"""
    try:
        if not ditto_service:
            return create_response(error="Custom Digital Twin Platform not available", status_code=503)
        
        is_healthy = ditto_service.health_check()
        stats = ditto_service.get_stats() if is_healthy else {}
        
        return create_response({
            "healthy": is_healthy,
            "platform": "Custom Digital Twin Platform",
            "backend": "MongoDB",
            "stats": stats
        })
        
    except Exception as e:
        logger.error(f"Custom platform health check failed: {e}")
        return create_response(error=f"Custom platform health check failed: {str(e)}", status_code=400)

@app.route('/api/ditto/things', methods=['POST'])
def create_ditto_thing():
    """Create digital twin in Ditto"""
    try:
        if not ditto_service:
            return create_response(error="Ditto service not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        required_fields = ['user_id']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        user_id = data['user_id']
        user_info = data.get('user_info', {})
        
        # Create thing in Ditto
        result = ditto_service.create_thing(user_id, user_info)
        
        logger.info(f"Created Ditto digital twin for user: {user_id}")
        return create_response(data=result)
        
    except Exception as e:
        logger.error(f"Failed to create Ditto thing: {e}")
        return create_response(error=f"Failed to create digital twin: {str(e)}", status_code=400)

@app.route('/api/ditto/things/<user_id>', methods=['GET'])
def get_ditto_thing(user_id):
    """Get digital twin from Ditto"""
    try:
        if not ditto_service:
            return create_response(error="Ditto service not available", status_code=503)
        
        thing = ditto_service.get_thing(user_id)
        
        if thing:
            return create_response(data=thing)
        else:
            return create_response(error="Digital twin not found", status_code=404)
            
    except Exception as e:
        logger.error(f"Failed to get Ditto thing: {e}")
        return create_response(error=f"Failed to get digital twin: {str(e)}", status_code=400)

@app.route('/api/ditto/things/<user_id>/emotion', methods=['PATCH'])
def update_ditto_emotion(user_id):
    """Update emotion in Ditto digital twin"""
    try:
        if not ditto_service:
            return create_response(error="Ditto service not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Emotion data required", status_code=400)
        
        required_fields = ['emotion', 'confidence']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        result = ditto_service.update_emotion(user_id, data)
        
        logger.info(f"Updated emotion in Ditto for user {user_id}: {data['emotion']} ({data['confidence']:.3f})")
        return create_response(data=result)
        
    except Exception as e:
        logger.error(f"Failed to update Ditto emotion: {e}")
        return create_response(error=f"Failed to update emotion: {str(e)}", status_code=400)

@app.route('/api/ditto/things/<user_id>/consent', methods=['PATCH'])
def update_ditto_consent(user_id):
    """Update consent status in Ditto"""
    try:
        if not ditto_service:
            return create_response(error="Ditto service not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Consent data required", status_code=400)
        
        consent_status = data.get('consent_status')
        if consent_status not in ['granted', 'revoked']:
            return create_response(error="consent_status must be 'granted' or 'revoked'", status_code=400)
        
        result = ditto_service.update_consent(user_id, consent_status)
        
        logger.info(f"Updated consent in Ditto for user {user_id}: {consent_status}")
        return create_response(data=result)
        
    except Exception as e:
        logger.error(f"Failed to update Ditto consent: {e}")
        return create_response(error=f"Failed to update consent: {str(e)}", status_code=400)

@app.route('/api/ditto/things/<user_id>/stats', methods=['GET'])
def get_ditto_emotion_stats(user_id):
    """Get emotion statistics from Ditto"""
    try:
        if not ditto_service:
            return create_response(error="Ditto service not available", status_code=503)
        
        stats = ditto_service.get_emotion_statistics(user_id)
        
        return create_response(data=stats)
        
    except Exception as e:
        logger.error(f"Failed to get Ditto emotion stats: {e}")
        return create_response(error=f"Failed to get emotion statistics: {str(e)}", status_code=400)

@app.route('/api/ditto/search', methods=['GET'])
def search_ditto_things():
    """Search digital twins in Ditto"""
    try:
        if not ditto_service:
            return create_response(error="Ditto service not available", status_code=503)
        
        filter_query = request.args.get('filter')
        limit = int(request.args.get('limit', 25))
        
        things = ditto_service.search_things(filter_query, limit)
        
        return create_response({
            "things": things,
            "count": len(things),
            "filter": filter_query
        })
        
    except Exception as e:
        logger.error(f"Failed to search Ditto things: {e}")
        return create_response(error=f"Failed to search digital twins: {str(e)}", status_code=400)

@app.route('/api/ditto/things/<user_id>', methods=['DELETE'])
def delete_ditto_thing(user_id):
    """Delete digital twin from Ditto"""
    try:
        if not ditto_service:
            return create_response(error="Ditto service not available", status_code=503)
        
        success = ditto_service.delete_thing(user_id)
        
        if success:
            logger.info(f"Deleted Ditto digital twin for user: {user_id}")
            return create_response({"message": f"Digital twin deleted for user {user_id}"})
        else:
            return create_response(error="Failed to delete digital twin", status_code=400)
            
    except Exception as e:
        logger.error(f"Failed to delete Ditto thing: {e}")
        return create_response(error=f"Failed to delete digital twin: {str(e)}", status_code=400)

# Enhanced emotion analysis with Ditto integration
@app.route('/api/emotion/analyze-with-ditto', methods=['POST'])
def analyze_emotion_with_ditto():
    """Analyze emotion and update both MongoDB and Ditto"""
    try:
        if not emotion_service:
            return create_response(error="Emotion service not available", status_code=400)
        
        # Get user_id from request
        user_id = request.get_json().get('user_id') if request.is_json else request.form.get('user_id')
        
        if not user_id:
            return create_response(error="user_id is required", status_code=400)
        
        # Analyze emotion using existing logic
        if request.is_json:
            data = request.get_json()
            if 'image' in data:
                import base64
                
                try:
                    image_data = data['image']
                    if image_data.startswith('data:image'):
                        image_data = image_data.split(',')[1]
                    
                    image_bytes = base64.b64decode(image_data)
                    result = emotion_service.analyze_emotion(BytesIO(image_bytes))
                    
                except Exception as e:
                    return create_response(error=f"Invalid image data: {str(e)}", status_code=400)
            else:
                return create_response(error="Image data required", status_code=400)
        else:
            if 'image' not in request.files:
                return create_response(error="No image file provided", status_code=400)
            
            file = request.files['image']
            if file.filename == '':
                return create_response(error="No image file selected", status_code=400)
            
            if file and file.filename.lower().endswith(('.png', '.jpg', '.jpeg')):
                image_bytes = file.read()
                result = emotion_service.analyze_emotion(BytesIO(image_bytes))
            else:
                return create_response(error="Invalid file type", status_code=400)
        
        # Update Ditto if available and result is successful
        if ditto_service and result and not result.get('error'):
            try:
                emotion_data = {
                    'emotion': result['emotion'],
                    'confidence': result['confidence'],
                    'image_path': result.get('image_path', ''),
                    'detection_count': 1
                }
                ditto_service.update_emotion_data(user_id, emotion_data)
                result['ditto_updated'] = True
            except Exception as e:
                logger.error(f"Failed to update Ditto: {e}")
                result['ditto_updated'] = False
                result['ditto_error'] = str(e)
        
        return create_response(data=result)
        
    except Exception as e:
        logger.error(f"Emotion analysis with Ditto failed: {e}")
        logger.error(traceback.format_exc())
        return create_response(error=f"Emotion analysis failed: {str(e)}", status_code=400)


@app.route('/api/sync/timing', methods=['GET'])
def get_sync_timing():
    """
    Get synchronization timing information for dashboard display
    Shows last scan time and next scan time
    """
    try:
        if not enhanced_synchronizer:
            return create_response(error="Enhanced synchronizer not available", status_code=503)
        
        timing_info = enhanced_synchronizer.get_sync_status()
        
        # Format for dashboard display
        dashboard_timing = {
            'last_scan_time': timing_info.get('last_comparison_time', 'Never'),
            'next_scan_time': 'On-demand (manual sync)',
            'scan_interval': 'Manual trigger only',
            'seconds_until_next': 0,
            'sync_active': timing_info.get('is_comparing', False),
            'users_logged_in': 0,  # Enhanced synchronizer doesn't track login state
            'current_user': None,
            'timestamp': timing_info.get('status_timestamp'),
            'total_comparisons': timing_info.get('total_comparisons', 0),
            'mismatches_detected': timing_info.get('mismatches_detected', 0)
        }
        
        return create_response(data=dashboard_timing)
        
    except Exception as e:
        logger.error(f"Sync timing endpoint error: {e}")
        return create_response(error=f"Failed to get sync timing: {str(e)}", status_code=500)

@app.route('/api/sync/status', methods=['GET'])
def get_sync_status():
    """Get data synchronization status"""
    try:
        if not enhanced_synchronizer:
            return create_response(error="Enhanced synchronizer not available", status_code=503)
        
        sync_status = enhanced_synchronizer.get_sync_status()
        
        response_data = {
            'synchronization_status': sync_status,
            'overall_health': 'good' if sync_status.get('total_mismatches', 0) == 0 else 'issues_detected'
        }
        
        return create_response(data=response_data)
        
    except Exception as e:
        logger.error(f"Sync status check failed: {e}")
        return create_response(error=f"Sync status check failed: {str(e)}", status_code=400)

# Force Data Synchronization Endpoint (Legacy - use /api/sync/enhanced/compare and /api/sync/enhanced/sync instead)
@app.route('/api/sync/force', methods=['POST'])
def force_sync():
    """Force immediate data synchronization - redirects to enhanced sync"""
    try:
        if not enhanced_synchronizer:
            return create_response(error="Enhanced synchronizer not available", status_code=503)
        
        # Use enhanced synchronizer for comparison
        comparison_result = enhanced_synchronizer.compare_databases()
        
        response_data = {
            'message': 'Data comparison completed - use /api/sync/enhanced/sync to fix mismatches',
            'sync_timestamp': datetime.now(timezone.utc).isoformat(),
            'comparison_result': comparison_result,
            'redirect_note': 'For actual synchronization, use POST /api/sync/enhanced/sync'
        }
        
        logger.info("🔄 Manual data comparison completed via legacy endpoint")
        return create_response(data=response_data)
        
    except Exception as e:
        logger.error(f"Manual sync failed: {e}")
        return create_response(error=f"Manual sync failed: {str(e)}", status_code=400)

# NEW - Get User's Local Copy Endpoint


# Error handlers
# Integrated Digital Twin Endpoints (New)
@app.route('/api/dt/users', methods=['POST'])
def create_integrated_digital_twin():
    """Create a complete digital twin using unified database manager"""
    try:
        if not unified_db_manager:
            return create_response(error="Unified database manager not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        required_fields = ['userId', 'name', 'email']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        # Create user in both databases using unified manager
        user_data = {
            'name': data['name'],
            'email': data['email'],
            'userId': data['userId'],
            'source': 'api_dt_users',
            'endpoint': '/api/dt/users'
        }
        
        storage_result = unified_db_manager.create_user(user_data)
        
        if storage_result.get('success'):
            logger.info(f"✅ Created user in both databases: {data['userId']}")
            return create_response({
                "success": True,
                "message": f"Digital twin created successfully for user {data['userId']}",
                "userId": data['userId'],
                "actual_database": storage_result.get('actual_database', False),
                "twin_database": storage_result.get('twin_database', False),
                "dual_storage": True,
                "storage_message": storage_result.get('message', 'Created successfully')
            })
        else:
            logger.error(f"❌ Failed to create user in databases: {data['userId']}")
            return create_response(error=f"Failed to create digital twin: {storage_result.get('error', 'Unknown error')}", status_code=400)
        
    except Exception as e:
        logger.error(f"Failed to create integrated digital twin: {e}")
        return create_response(error=f"Failed to create digital twin: {str(e)}", status_code=400)

@app.route('/api/dt/users/<user_id>/emotions', methods=['POST'])
def process_integrated_emotion(user_id):
    """Process emotion detection using unified database manager"""
    try:
        if not unified_db_manager:
            return create_response(error="Unified database manager not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        required_fields = ['emotion', 'confidence']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        # Process emotion using unified database manager
        emotion_data = {
            'emotion': data['emotion'],
            'confidence': data['confidence'],
            'session_id': data.get('session_id'),
            'detection_method': data.get('detection_method', 'integrated'),
            'source': 'api_dt_emotions',
            'endpoint': '/api/dt/users/emotions'
        }
        
        success = unified_db_manager.add_emotion(user_id, emotion_data)
        
        if success:
            logger.info(f"✅ Processed emotion for user {user_id} in both databases: {data.get('emotion')}")
            return create_response({
                "success": True,
                "message": f"Emotion processed successfully for user {user_id}",
                "emotion": data['emotion'],
                "confidence": data['confidence'],
                "dual_storage": True
            })
        else:
            logger.error(f"❌ Failed to process emotion for user {user_id}")
            return create_response(error="Failed to process emotion", status_code=400)
        
    except Exception as e:
        logger.error(f"Failed to process emotion: {e}")
        return create_response(error=f"Failed to process emotion: {str(e)}", status_code=400)

@app.route('/api/dt/users/<user_id>/consents', methods=['POST'])
def grant_integrated_consent(user_id):
    """Grant consent using unified database manager"""
    try:
        if not unified_db_manager:
            return create_response(error="Unified database manager not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        required_fields = ['appId', 'dataTypes']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        # Grant consent using unified database manager
        consent_data = {
            'appId': data['appId'],
            'dataTypes': data['dataTypes'],
            'purpose': data.get('purpose', 'data_sharing'),
            'duration_hours': data.get('duration_hours', 24),
            'source': 'api_dt_consents',
            'endpoint': '/api/dt/users/consents'
        }
        
        consent_id = unified_db_manager.add_consent(user_id, consent_data)
        
        if consent_id:
            logger.info(f"✅ Granted consent for user {user_id} to app {data.get('appId')} in both databases")
            return create_response({
                "success": True,
                "message": f"Consent granted successfully for user {user_id}",
                "consent_id": consent_id,
                "appId": data['appId'],
                "dual_storage": True
            })
        else:
            logger.error(f"❌ Failed to grant consent for user {user_id}")
            return create_response(error="Failed to grant consent", status_code=400)
        
    except Exception as e:
        logger.error(f"Failed to grant consent: {e}")
        return create_response(error=f"Failed to grant consent: {str(e)}", status_code=400)


# WebSocket Event Handlers
@socketio.on('connect')
def handle_connect(auth):
    """Handle WebSocket connection and create local data copy"""
    try:
        user_id = request.args.get('user_id')
        if not user_id:
            logger.warning("WebSocket connection attempt without user_id")
            disconnect()
            return False
        
        # Join user-specific room
        join_room(f"user_{user_id}")
        
        logger.info(f"User {user_id} connected via WebSocket")
        
        
        # Send welcome message
        emit('connected', {
            'message': 'Connected to Digital Twin real-time service',
            'user_id': user_id,
            'timestamp': datetime.now(timezone.utc).isoformat()
        })
        
        # Send current connection count
        emit('connection_stats', {
            'active_connections': len(socketio.server.manager.rooms.get(f"user_{user_id}", {}))
        })
        
        return True
        
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")
        disconnect()
        return False

@socketio.on('disconnect')
def handle_disconnect():
    """Handle WebSocket disconnection and user logout"""
    try:
        user_id = request.args.get('user_id')
        if user_id:
            leave_room(f"user_{user_id}")
            logger.info(f"User {user_id} disconnected from WebSocket")
            
        
    except Exception as e:
        logger.error(f"WebSocket disconnection error: {e}")

@socketio.on('ping')
def handle_ping(data):
    """Handle ping/pong for connection health"""
    try:
        user_id = data.get('user_id') if data else request.args.get('user_id')
        emit('pong', {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'user_id': user_id
        })
    except Exception as e:
        logger.error(f"WebSocket ping error: {e}")

@socketio.on('emotion_update')
def handle_emotion_update(data):
    """Handle real-time emotion updates from frontend"""
    try:
        user_id = data.get('user_id')
        emotion = data.get('emotion')
        confidence = data.get('confidence')
        
        if not user_id or not emotion or confidence is None:
            logger.error(f"Invalid emotion update data: {data}")
            return
        
        logger.info(f"Broadcasting real-time emotion update for user {user_id}: {emotion} ({confidence})")
        
        # Only broadcast the update to connected clients - DO NOT store in database
        # (Database storage should only happen once via the API call)
        timestamp = data.get('timestamp', datetime.now(timezone.utc).isoformat())
        
        # Broadcast the update to the user's room for real-time UI updates
        emit('twin_update', {
            'update_type': 'emotion',
            'user_id': user_id,
            'emotion': emotion,
            'confidence': confidence,
            'timestamp': timestamp,
            'source': data.get('source', 'websocket'),
            'processing_time': data.get('processing_time'),
            'faces_detected': data.get('faces_detected', 1),
            'status': 'broadcasted'
        }, room=f"user_{user_id}")
        
        logger.info(f"Emotion update broadcasted for user {user_id}")
        
        # BACKGROUND CONSENT ANALYSIS TRIGGER (Non-intrusive)
        # Only trigger if this is not a UI-only update (frontend handling explicit consent)
        ui_update_only = data.get('ui_update_only', False)
        if background_consent_analyzer and user_id and emotion and confidence is not None and not ui_update_only:
            try:
                emotion_data_for_analysis = {
                    'emotion': emotion,
                    'confidence': confidence,
                    'timestamp': timestamp,
                    'source': data.get('source', 'websocket'),
                    'detection_method': 'websocket_emotion_update',
                    'faces_detected': data.get('faces_detected', 1)
                }
                
                # Queue for background analysis (non-blocking)
                background_consent_analyzer.queue_emotion_analysis(user_id, emotion_data_for_analysis)
                logger.debug(f"🤖 Queued background consent analysis for user {user_id}")
                
            except Exception as consent_error:
                # Non-critical error - don't break emotion processing
                logger.warning(f"Background consent analysis queuing failed: {consent_error}")
            
    except Exception as e:
        logger.error(f"WebSocket emotion_update error: {e}")

def emit_to_user(user_id: str, event: str, data: dict):
    """Helper function to emit events to specific user"""
    try:
        socketio.emit(event, data, room=f"user_{user_id}")
        logger.debug(f"Emitted {event} to user {user_id}")
    except Exception as e:
        logger.error(f"Failed to emit {event} to user {user_id}: {e}")

# ================================
# BLOCKCHAIN & CONSENT API ENDPOINTS
# ================================

@app.route('/api/blockchain/status', methods=['GET'])
def blockchain_status():
    """Get blockchain service status"""
    try:
        if not blockchain_service:
            return create_response(error="Blockchain service not available", status_code=503)
        
        return create_response(data=blockchain_service.get_status())
        
    except Exception as e:
        logger.error(f"Failed to get blockchain status: {e}")
        return create_response(error=f"Failed to get blockchain status: {str(e)}", status_code=400)

@app.route('/api/blockchain/consent', methods=['POST'])
def blockchain_consent():
    """Record consent decision using Digital Twin Primary Service"""
    try:
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        # Validate required fields
        required_fields = ['user_id', 'emotion']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        if not primary_service:
            return create_response(error="Digital Twin Primary Service not available", status_code=400)
        
        user_id = data['user_id']
        emotion_data = {
            'emotion': data['emotion'],
            'confidence': data.get('confidence', 0.0)
        }
        
        logger.info(f"Recording blockchain consent for user {user_id} with emotion: {emotion_data['emotion']}")
        
        # Use Primary Service for consent analysis and storage
        context = {
            'requester': data.get('requester', 'EmotionDetection'),
            'source': 'blockchain_consent_endpoint'
        }
        
        analysis_result = primary_service.analyze_consent_with_context(
            user_id=user_id,
            emotion_data=emotion_data,
            context=context
        )
        
        if analysis_result.get('success') or analysis_result.get('decision'):
            # Format blockchain response
            blockchain_response = {
                'success': True,
                'user_id': user_id,
                'emotion': emotion_data['emotion'],
                'confidence': emotion_data['confidence'],
                'decision': analysis_result.get('decision', 'unknown'),
                'ai_confidence': analysis_result.get('confidence', 0.0),
                'trust_score': analysis_result.get('trust_score', 0.0),
                'blockchain_tx_id': analysis_result.get('blockchain_tx_hash'),
                'consent_id': analysis_result.get('consent_id'),
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'message': f"Consent decision recorded: {analysis_result.get('decision', 'unknown')}",
                'twin_updated': analysis_result.get('twin_updated', False),
                'architecture': 'digital_twin_primary'
            }
            
            logger.info(f"Blockchain consent recorded successfully for user {user_id}")
            return create_response(data=blockchain_response)
        else:
            error_msg = analysis_result.get('error', 'Consent analysis failed')
            logger.error(f"Consent analysis failed for user {user_id}: {error_msg}")
            return create_response(error=error_msg, status_code=500)
        
    except Exception as e:
        logger.error(f"Blockchain consent recording failed: {e}")
        return create_response(error=f"Blockchain consent recording failed: {str(e)}", status_code=500)

@app.route('/api/blockchain/log', methods=['POST'])
def log_to_blockchain():
    """Log a consent decision to blockchain (separate from analysis)"""
    try:
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        # Validate required fields
        required_fields = ['user_id', 'decision', 'emotion_data']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        if not blockchain_service:
            return create_response(error="Blockchain service not available", status_code=503)
        
        user_id = data['user_id']
        decision = data['decision']
        emotion_data = data['emotion_data']
        requester = data.get('requester', 'smart_consent_popup')
        
        action = str(decision).lower()
        if action not in ('grant', 'revoke'):
            return create_response(error="decision must be 'grant' or 'revoke'", status_code=400)
        is_grant = action == 'grant'
        
        logger.info(f"🔗 Logging {action} decision to blockchain")
        
        # The on-chain record holds the credential's hash; the credential itself stays off-chain
        score = data.get('ai_confidence', 0.0)
        credential = blockchain_service.issue_credential(
            user_id, action, score, emotion_data.get('emotion'), requester)
        
        # Log to blockchain
        blockchain_result = blockchain_service.log_consent_transaction(
            action=action,
            user_id=user_id,
            requester=requester,
            data_type="emotion_data",
            purpose="smart_consent_analysis",
            metadata={
                "emotion": emotion_data.get('emotion'),
                "confidence": emotion_data.get('confidence'),
                "score": score,
                "hash": credential_hash(credential) if credential else None
            }
        )
        
        if blockchain_result.success:
            # Save consent log to database for dashboard display
            if mongodb_service:
                consent_log = {
                    "user_id": user_id,
                    "app_name": "Smart Consent Analyzer",
                    "data_shared": "Emotion Data",
                    "shared_on": datetime.now(timezone.utc),
                    "expiry": datetime.now(timezone.utc) + timedelta(hours=24) if is_grant else None,
                    "status": "Active" if is_grant else "Revoked",
                    "simulated": blockchain_result.simulated,
                    "blockchain_tx_id": blockchain_result.transaction_hash,
                    "etherscan_url": blockchain_result.etherscan_url,
                    "decision_confidence": data.get('ai_confidence', 0.0),
                    "emotional_context": emotion_data.get('emotion'),
                    "requester": requester,
                    "credential": credential,
                    "purpose": "AI-powered consent based on emotional state"
                }
                
                try:
                    consent_logs_collection = mongodb_service.db.consent_logs
                    log_result = consent_logs_collection.insert_one(consent_log)
                    logger.info(f"📝 Consent log saved to database with ID: {log_result.inserted_id}")
                except Exception as db_error:
                    logger.error(f"Failed to save consent log to database: {db_error}")
            
            response_data = {
                'success': True,
                'blockchain_logged': not blockchain_result.simulated,
                'simulated': blockchain_result.simulated,
                'blockchain_tx_hash': blockchain_result.transaction_hash,
                'etherscan_url': blockchain_result.etherscan_url,
                'credential': credential,
                'message': 'Simulated only - no blockchain connection' if blockchain_result.simulated else 'Consent successfully logged to blockchain',
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
            
            logger.info(f"✅ Blockchain transaction successful: {blockchain_result.transaction_hash}")
            return create_response(data=response_data)
        else:
            logger.warning(f"⚠️ Blockchain transaction failed: {blockchain_result.error}")
            return create_response(error=f"Blockchain logging failed: {blockchain_result.error}", status_code=500)
            
    except Exception as e:
        logger.error(f"Blockchain logging error: {e}")
        return create_response(error=f"Blockchain logging failed: {str(e)}", status_code=500)

@app.route('/api/credentials/verify', methods=['POST'])
def verify_consent_credential():
    """Check that this server signed a consent credential and that it is unchanged"""
    if not blockchain_service:
        return create_response(error="Blockchain service not available", status_code=503)
    credential = request.get_json(silent=True)
    if not isinstance(credential, dict) or 'proof' not in credential:
        return create_response(error="A credential with a proof is required", status_code=400)
    return create_response(data={'valid': blockchain_service.verify_credential(credential),
                                 'hash': credential_hash(credential)})

@app.route('/api/consent/request', methods=['POST'])
def request_blockchain_consent():
    """Create a new consent request"""
    try:
        if not consent_manager:
            return create_response(error="Consent manager not available", status_code=503)
        data = request.get_json() or {}
        missing = [f for f in ('user_id', 'requester', 'data_type', 'purpose') if not data.get(f)]
        if missing:
            return create_response(error=f"Missing required fields: {missing}", status_code=400)
        req = consent_manager.request_consent(
            data['user_id'], data['requester'], data['data_type'], data['purpose'], data.get('duration', '24h'))
        return create_response(data={'request_id': req.request_id, 'status': req.status, 'timestamp': req.timestamp})
    except Exception as e:
        logger.error(f"Failed to create consent request: {e}")
        return create_response(error="Failed to create consent request", status_code=400)

@app.route('/api/consent/grant', methods=['POST'])
@log_request
def grant_blockchain_consent():
    """Grant or deny a consent request"""
    try:
        if not consent_manager:
            return create_response(error="Consent manager not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        required_fields = ['request_id', 'decision']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        result = consent_manager.grant_consent(
            request_id=data['request_id'],
            user_decision=data['decision']
        )
        
        if result['success']:
            logger.info(f"Consent decision processed: {data['request_id']} - {result['status']}")
            
            # Get the request to emit user-specific update
            consent_request = consent_manager.consent_requests.get(data['request_id'])
            if consent_request:
                socketio.emit('consent_decision', {
                    'request_id': data['request_id'],
                    'status': result['status'],
                    'blockchain_tx_id': result.get('blockchain_tx_id'),
                    'consent_id': result.get('consent_id'),
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }, room=f"user_{consent_request.user_id}")
        
        return create_response(data=result)
        
    except Exception as e:
        logger.error(f"Failed to process consent decision: {e}")
        return create_response(error=f"Failed to process consent decision: {str(e)}", status_code=400)

@app.route('/api/consent/analyze', methods=['POST'])
@log_request
def analyze_intelligent_consent():
    """Analyze consent decision using Primary Service"""
    try:
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        required_fields = ['user_id', 'emotion_data']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        if not primary_service:
            return create_response(error="Digital Twin Primary Service not available", status_code=400)
        
        user_id = data['user_id']
        emotion_data = data['emotion_data']
        requester = data.get('requester', 'system')
        
        logger.info(f"Starting intelligent consent analysis for user {user_id}")
        
        # Use Primary Service for analysis
        context = {
            'requester': requester,
            'source': 'analyze_intelligent_consent_endpoint'
        }
        
        analysis_result = primary_service.analyze_consent_with_context(
            user_id=user_id,
            emotion_data=emotion_data,
            context=context
        )
        
        logger.info(f"Consent analysis completed: {analysis_result.get('decision')} (confidence: {analysis_result.get('confidence')})")
        
        return create_response(data=analysis_result)
        
    except Exception as e:
        logger.error(f"Intelligent consent analysis failed: {e}")
        return create_response(error=f"Failed to analyze consent: {str(e)}", status_code=500)

# Background Consent Analyzer Status Endpoints
@app.route('/api/consent/background/status', methods=['GET'])
def get_background_consent_status():
    """Get status of the background consent analyzer"""
    try:
        if not background_consent_analyzer:
            return create_response(error="Background consent analyzer not available", status_code=503)
        
        status = background_consent_analyzer.get_status()
        return create_response(data=status)
        
    except Exception as e:
        logger.error(f"Failed to get background consent status: {e}")
        return create_response(error=f"Failed to get status: {str(e)}", status_code=500)

@app.route('/api/consent/background/decisions', methods=['GET'])
@app.route('/api/consent/background/decisions/<user_id>', methods=['GET'])
def get_background_consent_decisions(user_id=None):
    """Get recent background consent decisions, optionally filtered by user"""
    try:
        if not background_consent_analyzer:
            return create_response(error="Background consent analyzer not available", status_code=503)
        
        decisions = background_consent_analyzer.get_recent_decisions(user_id)
        
        response_data = {
            'user_id_filter': user_id,
            'decisions_count': len(decisions),
            'decisions': decisions
        }
        
        return create_response(data=response_data)
        
    except Exception as e:
        logger.error(f"Failed to get background consent decisions: {e}")
        return create_response(error=f"Failed to get decisions: {str(e)}", status_code=500)

@app.route('/api/consent/revoke', methods=['POST'])
@log_request
def revoke_blockchain_consent():
    """Revoke previously granted consent"""
    try:
        if not consent_manager:
            return create_response(error="Consent manager not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        required_fields = ['consent_id']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        result = consent_manager.revoke_consent(
            consent_id=data['consent_id'],
            reason=data.get('reason', 'user_requested')
        )
        
        if result['success']:
            logger.info(f"Consent revoked: {data['consent_id']}")
            
            # Get the consent record to emit user-specific update
            consent_record = consent_manager.active_consents.get(data['consent_id'])
            if consent_record:
                socketio.emit('consent_revoked', {
                    'consent_id': data['consent_id'],
                    'revocation_tx_id': result.get('revocation_tx_id'),
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }, room=f"user_{consent_record.user_id}")
        
        return create_response(data=result)
        
    except Exception as e:
        logger.error(f"Failed to revoke consent: {e}")
        return create_response(error=f"Failed to revoke consent: {str(e)}", status_code=400)

@app.route('/api/consent/analytics/system', methods=['GET'])
def get_system_consent_analytics():
    """Get comprehensive Smart Consent Analyzer analytics for research/paper"""
    try:
        if not mongodb_service or not hasattr(mongodb_service, 'db'):
            return create_response(error="Database not available", status_code=503)
        
        db = mongodb_service.db
        
        # Get all consent decisions
        consent_decisions = db.consent_decisions
        all_decisions = list(consent_decisions.find({}).sort('timestamp', -1))
        
        # Initialize analytics
        analytics = {
            'overview': {
                'total_decisions': len(all_decisions),
                'total_users': len(set(d.get('user_id') for d in all_decisions if d.get('user_id'))),
                'grant_count': sum(1 for d in all_decisions if d.get('decision') == 'grant'),
                'revoke_count': sum(1 for d in all_decisions if d.get('decision') == 'revoke'),
                'grant_percentage': 0.0,
                'revoke_percentage': 0.0,
                'average_confidence': 0.0,
                'average_trust_score': 0.0
            },
            'by_emotion': {},
            'by_risk_level': {},
            'recent_decisions': [],
            'performance_metrics': {},
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        if len(all_decisions) == 0:
            return create_response(data=analytics)
        
        # Calculate percentages
        total = analytics['overview']['total_decisions']
        analytics['overview']['grant_percentage'] = round((analytics['overview']['grant_count'] / total) * 100, 2)
        analytics['overview']['revoke_percentage'] = round((analytics['overview']['revoke_count'] / total) * 100, 2)
        
        # Calculate averages
        confidences = [d.get('confidence', 0) for d in all_decisions if d.get('confidence') is not None]
        trust_scores = [d.get('trust_score', 0) for d in all_decisions if d.get('trust_score') is not None]
        
        if confidences:
            analytics['overview']['average_confidence'] = round(sum(confidences) / len(confidences), 3)
        if trust_scores:
            analytics['overview']['average_trust_score'] = round(sum(trust_scores) / len(trust_scores), 3)
        
        # Emotion breakdown
        emotion_stats = {}
        for decision in all_decisions:
            emotion = decision.get('emotional_context', 'unknown')
            if emotion not in emotion_stats:
                emotion_stats[emotion] = {
                    'total': 0,
                    'grant': 0,
                    'revoke': 0,
                    'confidences': [],
                    'trust_scores': []
                }
            
            emotion_stats[emotion]['total'] += 1
            if decision.get('decision') == 'grant':
                emotion_stats[emotion]['grant'] += 1
            else:
                emotion_stats[emotion]['revoke'] += 1
            
            if decision.get('confidence'):
                emotion_stats[emotion]['confidences'].append(decision['confidence'])
            if decision.get('trust_score'):
                emotion_stats[emotion]['trust_scores'].append(decision['trust_score'])
        
        # Calculate emotion averages
        for emotion, stats in emotion_stats.items():
            stats['grant_percentage'] = round((stats['grant'] / stats['total']) * 100, 2)
            stats['revoke_percentage'] = round((stats['revoke'] / stats['total']) * 100, 2)
            stats['average_confidence'] = round(sum(stats['confidences']) / len(stats['confidences']), 3) if stats['confidences'] else 0
            stats['average_trust_score'] = round(sum(stats['trust_scores']) / len(stats['trust_scores']), 3) if stats['trust_scores'] else 0
            # Remove raw arrays to reduce response size
            del stats['confidences']
            del stats['trust_scores']
        
        analytics['by_emotion'] = emotion_stats
        
        # Risk level breakdown
        risk_stats = {}
        for decision in all_decisions:
            risk = decision.get('risk_level', 'unknown')
            if risk not in risk_stats:
                risk_stats[risk] = {'count': 0, 'percentage': 0}
            risk_stats[risk]['count'] += 1
        
        for risk, stats in risk_stats.items():
            stats['percentage'] = round((stats['count'] / total) * 100, 2)
        
        analytics['by_risk_level'] = risk_stats
        
        # Recent decisions (last 20)
        recent = all_decisions[:20]
        analytics['recent_decisions'] = [{
            'user_id': d.get('user_id'),
            'decision': d.get('decision'),
            'emotion': d.get('emotional_context'),
            'confidence': d.get('confidence'),
            'trust_score': d.get('trust_score'),
            'stability_score': d.get('stability_score'),
            'trend': d.get('trend'),
            'risk_level': d.get('risk_level'),
            'timestamp': d.get('timestamp').isoformat() if hasattr(d.get('timestamp'), 'isoformat') else str(d.get('timestamp'))
        } for d in recent]
        
        # Performance metrics
        analytics['performance_metrics'] = {
            # Paper's 6-class model: AI_Emotion_Detection/paper_run/training_summary.txt
            'emotion_detection_accuracy': 88.07,
            'model_architecture': 'Custom CNN (FER2013)',
            'emotion_classes': 6,
            'total_training_samples': 35605,
            'model_test_accuracy': 88.07
        }
        
        return create_response(data=analytics)
        
    except Exception as e:
        logger.error(f"Failed to get consent analytics: {e}")
        import traceback
        traceback.print_exc()
        return create_response(error=f"Failed to get analytics: {str(e)}", status_code=500)

@app.route('/api/consent/verify', methods=['POST'])
@log_request
def verify_blockchain_consent():
    """Verify if valid consent exists for data access"""
    try:
        if not consent_manager:
            return create_response(error="Consent manager not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        required_fields = ['user_id', 'data_type', 'requester']
        missing_fields = []
        for field in required_fields:
            if field not in data or data[field] is None:
                missing_fields.append(field)
        
        if missing_fields:
            return create_response(error=f"Missing required fields: {missing_fields}", status_code=400)
        
        result = consent_manager.verify_consent(
            user_id=data['user_id'],
            data_type=data['data_type'],
            requester=data['requester']
        )
        
        if result['valid']:
            logger.info(f"Consent verified for {data['user_id']} - {data['data_type']}")
            
            # Emit data access notification
            socketio.emit('data_accessed', {
                'data_type': data['data_type'],
                'accessed_by': data['requester'],
                'access_tx_id': result.get('access_tx_id'),
                'timestamp': datetime.now(timezone.utc).isoformat()
            }, room=f"user_{data['user_id']}")
        
        return create_response(data=result)
        
    except Exception as e:
        logger.error(f"Failed to verify consent: {e}")
        return create_response(error=f"Failed to verify consent: {str(e)}", status_code=400)

@app.route('/api/consent/user/<user_id>', methods=['GET'])
@log_request
def get_blockchain_user_consents(user_id):
    """Get all consent records for a user"""
    try:
        if not consent_manager:
            return create_response(error="Consent manager not available", status_code=503)
        
        consents = consent_manager.get_user_consents(user_id)
        
        logger.info(f"Retrieved {len(consents)} consent records for user {user_id}")
        
        return create_response(data={
            'user_id': user_id,
            'consents': consents,
            'total_count': len(consents)
        })
        
    except Exception as e:
        logger.error(f"Failed to get user consents: {e}")
        return create_response(error=f"Failed to get user consents: {str(e)}", status_code=400)

@app.route('/api/analytics/consent/<user_id>', methods=['GET'])
@log_request
def get_consent_analytics(user_id):
    """Get consent analytics for a user"""
    try:
        if not consent_manager:
            return create_response(error="Consent manager not available", status_code=503)
        
        consents = consent_manager.get_user_consents(user_id)
        
        # Calculate analytics
        total_consents = len(consents)
        active_consents = len([c for c in consents if c['status'] == 'granted'])
        revoked_consents = len([c for c in consents if c['status'] == 'revoked'])
        expired_consents = len([c for c in consents if c['status'] == 'expired'])
        
        # Data type breakdown
        data_types = {}
        services = {}
        
        for consent in consents:
            data_type = consent['data_type']
            service = consent['granted_to']
            
            data_types[data_type] = data_types.get(data_type, 0) + 1
            services[service] = services.get(service, 0) + 1
        
        analytics = {
            'user_id': user_id,
            'summary': {
                'total_consents': total_consents,
                'active_consents': active_consents,
                'revoked_consents': revoked_consents,
                'expired_consents': expired_consents
            },
            'breakdown': {
                'by_data_type': data_types,
                'by_service': services
            },
            'compliance_score': (active_consents / max(total_consents, 1)) * 100
        }
        
        return create_response(data=analytics)
        
    except Exception as e:
        logger.error(f"Failed to get consent analytics: {e}")
        return create_response(error=f"Failed to get consent analytics: {str(e)}", status_code=400)

# ================================
# END BLOCKCHAIN & CONSENT ENDPOINTS
# ================================

# Error Handlers
@app.errorhandler(404)
def not_found(error):
    return create_response(error="Endpoint not found", status_code=404)

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return create_response(error="Internal server error", status_code=500)

def main():
    """Main function to run the server"""
    # Initialize services
    if not initialize_services():
        logger.error("Failed to initialize services. Exiting...")
        sys.exit(1)
    
    # Get server configuration
    host = os.getenv('SERVER_HOST', 'localhost')
    port = int(os.getenv('SERVER_PORT', 5002))  # Default to 5002, not 5001
    debug = os.getenv('DEBUG_MODE', 'False').lower() == 'true'
    
    logger.info(f"Starting Unified Digital Twin Server with WebSocket on {host}:{port}")
    logger.info(f"CORS enabled for: {cors_origins}")
    logger.info(f"Debug mode: {debug}")
    logger.info(f"WebSocket support: Enabled")
    
    try:
        # Use SocketIO to run the server with WebSocket support
        socketio.run(app, host=host, port=port, debug=debug, use_reloader=False, allow_unsafe_werkzeug=host in ('localhost', '127.0.0.1'))
    except Exception as e:
        logger.error(f"Server startup failed: {e}")
        sys.exit(1)

# ===========================
# NEW UNIFIED API ENDPOINTS  
# Digital Twin-First Architecture
# ===========================

@app.route('/api/digital-twin/<user_id>/emotions', methods=['POST'])
def store_emotion_data_unified(user_id):
    """Store emotion data using Digital Twin-First architecture"""
    try:
        if not primary_service:
            return create_response(error="Primary service not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        result = primary_service.store_emotion_data(user_id, data)
        
        if result.get('success'):
            logger.info(f"✅ Emotion data stored via primary service for user {user_id}")
            return create_response(data=result)
        else:
            return create_response(error=result.get('error', 'Failed to store emotion data'), status_code=400)
            
    except Exception as e:
        logger.error(f"Unified emotion storage failed: {e}")
        return create_response(error=f"Emotion storage failed: {str(e)}", status_code=500)

@app.route('/api/digital-twin/<user_id>/emotions', methods=['GET'])
def get_emotion_data_unified(user_id):
    """Get emotion data from Digital Twin (authoritative source)"""
    try:
        if not primary_service:
            return create_response(error="Primary service not available", status_code=503)
        
        limit = request.args.get('limit', 50, type=int)
        result = primary_service.get_user_emotions(user_id, limit)
        
        if result.get('success'):
            return create_response(data=result)
        else:
            return create_response(error=result.get('error', 'Failed to get emotions'), status_code=400)
            
    except Exception as e:
        logger.error(f"Unified emotion retrieval failed: {e}")
        return create_response(error=f"Emotion retrieval failed: {str(e)}", status_code=500)

@app.route('/api/digital-twin/<user_id>/consents', methods=['POST'])
def store_consent_decision_unified(user_id):
    """Store consent decision using Digital Twin-First architecture with blockchain"""
    try:
        if not primary_service:
            return create_response(error="Primary service not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        result = primary_service.store_consent_decision(user_id, data)
        
        if result.get('success'):
            logger.info(f"✅ Consent decision stored via primary service for user {user_id}")
            
            # Emit real-time update to frontend
            if 'socketio' in globals():
                socketio.emit('consent_update', {
                    'user_id': user_id,
                    'consent_data': result.get('twin_state', {}),
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }, room=f'user_{user_id}')
            
            return create_response(data=result)
        else:
            return create_response(error=result.get('error', 'Failed to store consent'), status_code=400)
            
    except Exception as e:
        logger.error(f"Unified consent storage failed: {e}")
        return create_response(error=f"Consent storage failed: {str(e)}", status_code=500)

@app.route('/api/digital-twin/<user_id>/consents', methods=['GET'])
def get_consent_data_unified(user_id):
    """Get consent data from Digital Twin (authoritative source)"""
    try:
        if not primary_service:
            return create_response(error="Primary service not available", status_code=503)
        
        limit = request.args.get('limit', 50, type=int)
        result = primary_service.get_user_consents(user_id, limit)
        
        if result.get('success'):
            return create_response(data=result)
        else:
            return create_response(error=result.get('error', 'Failed to get consents'), status_code=400)
            
    except Exception as e:
        logger.error(f"Unified consent retrieval failed: {e}")
        return create_response(error=f"Consent retrieval failed: {str(e)}", status_code=500)

@app.route('/api/digital-twin/<user_id>/analyze-consent', methods=['POST'])
def analyze_consent_unified(user_id):
    """Analyze consent decision using Digital Twin context"""
    try:
        if not primary_service:
            return create_response(error="Primary service not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="Request body required", status_code=400)
        
        emotion_data = data.get('emotion_data', {})
        context = data.get('context', {})
        
        result = primary_service.analyze_consent_with_context(user_id, emotion_data, context)
        
        if result.get('success'):
            logger.info(f"✅ Consent analysis completed via primary service for user {user_id}")
            
            # Emit real-time update to frontend
            if 'socketio' in globals():
                socketio.emit('consent_analysis', {
                    'user_id': user_id,
                    'analysis_result': result,
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }, room=f'user_{user_id}')
            
            return create_response(data=result)
        else:
            return create_response(error=result.get('error', 'Failed to analyze consent'), status_code=400)
            
    except Exception as e:
        logger.error(f"Unified consent analysis failed: {e}")
        return create_response(error=f"Consent analysis failed: {str(e)}", status_code=500)

@app.route('/api/digital-twin/<user_id>/dashboard', methods=['GET'])
def get_dashboard_data_unified(user_id):
    """Get complete dashboard data from Digital Twin (authoritative source)"""
    try:
        if not primary_service:
            return create_response(error="Primary service not available", status_code=503)
        
        result = primary_service.get_user_twin_state(user_id)
        
        if result.get('success'):
            twin_data = result.get('data', {})
            
            # Format for dashboard
            dashboard_data = {
                'user_id': user_id,
                'last_emotion': twin_data.get('last_emotion', {}),
                'consent_status': twin_data.get('consent_status', {}),
                'session_info': twin_data.get('session_info', {}),
                'twin_metadata': twin_data.get('twin_metadata', {}),
                'data_source': 'digital_twin_authoritative'
            }
            
            return create_response(data=dashboard_data)
        else:
            return create_response(error=result.get('error', 'Failed to get dashboard data'), status_code=400)
            
    except Exception as e:
        logger.error(f"Unified dashboard data retrieval failed: {e}")
        return create_response(error=f"Dashboard data retrieval failed: {str(e)}", status_code=500)

@app.route('/api/digital-twin/<user_id>', methods=['POST'])
def create_user_twin_unified(user_id):
    """Create a new digital twin for user"""
    try:
        if not primary_service:
            return create_response(error="Primary service not available", status_code=503)
        
        data = request.get_json()
        if not data:
            data = {}
        
        result = primary_service.create_user_twin(user_id, data)
        
        if result.get('success'):
            logger.info(f"✅ Digital twin created via primary service for user {user_id}")
            return create_response(data=result)
        else:
            return create_response(error=result.get('error', 'Failed to create twin'), status_code=400)
            
    except Exception as e:
        logger.error(f"Unified twin creation failed: {e}")
        return create_response(error=f"Twin creation failed: {str(e)}", status_code=500)

@app.route('/api/digital-twin/health', methods=['GET'])
def digital_twin_primary_health():
    """Health check for Digital Twin Primary Service"""
    try:
        if not primary_service:
            return create_response(error="Primary service not available", status_code=503)
        
        result = primary_service.health_check()
        return create_response(data=result)
        
    except Exception as e:
        logger.error(f"Primary service health check failed: {e}")
        return create_response(error=f"Health check failed: {str(e)}", status_code=500)

# ===========================
# TWIN DATA ROUTES
# Digital Twin-specific data storage and comparison
# ===========================

@app.route('/api/twindata/<user_id>/emotions', methods=['GET'])
def get_twindata_emotions(user_id):
    """Get emotions data specifically from Twin Data storage"""
    try:
        limit = int(request.args.get('limit', 20))
        
        if not mongodb_service:
            return create_response(error="MongoDB service not available", status_code=503)
        
        # Get data from Twin Data storage (separate collections)
        twin_emotions = mongodb_service.get_twin_emotions(user_id, limit)
        
        return create_response(data={
            "emotions": twin_emotions,
            "total": len(twin_emotions),
            "user_id": user_id,
            "source": "twin_data_storage",
            "storage_type": "twin_emotions_data collection"
        })
        
    except Exception as e:
        logger.error(f"Failed to get twin data emotions: {e}")
        return create_response(error=f"Failed to get twin data emotions: {str(e)}", status_code=500)

@app.route('/api/twindata/<user_id>/emotions', methods=['POST'])
def store_twindata_emotion(user_id):
    """Store emotion data specifically in Twin Data storage"""
    try:
        if not mongodb_service:
            return create_response(error="MongoDB service not available", status_code=503)
        
        data = request.get_json()
        if not data:
            return create_response(error="No data provided", status_code=400)
        
        # Store in twin data storage
        result = mongodb_service.add_twin_emotion_record(user_id, data)
        
        if result:
            return create_response(data={
                "success": True,
                "message": "Emotion stored in twin data storage",
                "user_id": user_id,
                "emotion": data.get('emotion'),
                "confidence": data.get('confidence'),
                "storage_type": "twin_emotions_data collection"
            })
        else:
            return create_response(error="Failed to store emotion in twin data storage", status_code=500)
        
    except Exception as e:
        logger.error(f"Failed to store twin data emotion: {e}")
        return create_response(error=f"Failed to store twin data emotion: {str(e)}", status_code=500)

@app.route('/api/twindata/<user_id>/compare', methods=['GET'])
def compare_twindata_with_database(user_id):
    """Compare Twin Data storage with regular Database data"""
    try:
        limit = int(request.args.get('limit', 20))
        
        if not mongodb_service:
            return create_response(error="MongoDB service not available", status_code=503)
        
        # Use the built-in comparison method
        comparison = mongodb_service.compare_twin_with_database(user_id, limit)
        
        if not comparison:
            return create_response(error="Failed to perform comparison", status_code=500)
        
        # Add recommendations
        comp_data = comparison.get("comparison", {})
        if comp_data.get("twin_count", 0) == 0 and comp_data.get("database_count", 0) > 0:
            comparison["recommendation"] = "Twin data storage is empty. Consider migrating data from database to twin storage."
        elif comp_data.get("database_count", 0) == 0 and comp_data.get("twin_count", 0) > 0:
            comparison["recommendation"] = "Database is empty. Consider migrating data from twin storage to database."
        elif comp_data.get("emotions_match", False):
            comparison["recommendation"] = "Data counts match between twin storage and database."
        else:
            difference = comp_data.get("difference", 0)
            if difference > 0:
                comparison["recommendation"] = f"Database has {difference} more emotions than twin storage. Consider syncing twin storage."
            else:
                comparison["recommendation"] = f"Twin storage has {abs(difference)} more emotions than database. Consider syncing database."
        
        return create_response(data=comparison)
        
    except Exception as e:
        logger.error(f"Failed to compare twin data with database: {e}")
        return create_response(error=f"Comparison failed: {str(e)}", status_code=500)

@app.route('/api/twindata/<user_id>/sync', methods=['POST'])
def sync_twindata_with_database(user_id):
    """Synchronize Twin Data storage with regular Database"""
    try:
        direction = request.json.get('direction', 'database_to_twin')  # or 'twin_to_database'
        
        if not mongodb_service:
            return create_response(error="MongoDB service not available", status_code=503)
        
        sync_result = {
            "user_id": user_id,
            "direction": direction,
            "synced_emotions": 0,
            "errors": [],
            "success": False
        }
        
        if direction == 'database_to_twin':
            # Copy data from regular database to twin data storage
            db_emotions = mongodb_service.get_emotions(user_id, 100)  # Get more for full sync
            
            for emotion in db_emotions:
                try:
                    # Format emotion data for twin storage
                    emotion_data = {
                        'emotion': emotion.get('emotion'),
                        'confidence': emotion.get('confidence'),
                        'timestamp': emotion.get('timestamp'),
                        'source': emotion.get('source', 'database_sync'),
                        'context': emotion.get('context', 'database_migration'),
                        'session_id': emotion.get('session_id'),
                        'detection_method': emotion.get('detection_method', 'migrated_from_database'),
                        'processing_time': emotion.get('processing_time'),
                        'faces_detected': emotion.get('faces_detected')
                    }
                    
                    # Store in twin data storage
                    result = mongodb_service.add_twin_emotion_record(user_id, emotion_data)
                    if result:
                        sync_result["synced_emotions"] += 1
                    else:
                        sync_result["errors"].append(f"Failed to sync emotion: {emotion.get('emotion')}")
                        
                except Exception as e:
                    sync_result["errors"].append(f"Error syncing emotion {emotion.get('_id', 'unknown')}: {str(e)}")
            
            sync_result["success"] = sync_result["synced_emotions"] > 0
            sync_result["message"] = f"Synced {sync_result['synced_emotions']} emotions from database to twin data storage"
            
        elif direction == 'twin_to_database':
            # Copy data from twin data storage to regular database
            twin_emotions = mongodb_service.get_twin_emotions(user_id, 100)
            
            for emotion in twin_emotions:
                try:
                    # Format emotion data for regular database
                    emotion_data = {
                        'emotion': emotion.get('emotion'),
                        'confidence': emotion.get('confidence'),
                        'timestamp': emotion.get('timestamp'),
                        'source': emotion.get('source', 'twin_sync'),
                        'context': emotion.get('context', 'twin_migration'),
                        'session_id': emotion.get('session_id'),
                        'detection_method': emotion.get('detection_method', 'migrated_from_twin'),
                        'processing_time': emotion.get('processing_time'),
                        'faces_detected': emotion.get('faces_detected')
                    }
                    
                    # Store in regular database
                    result = mongodb_service.add_emotion_record(user_id, emotion_data)
                    if result:
                        sync_result["synced_emotions"] += 1
                    else:
                        sync_result["errors"].append(f"Failed to sync emotion: {emotion.get('emotion')}")
                        
                except Exception as e:
                    sync_result["errors"].append(f"Error syncing emotion from twin: {str(e)}")
            
            sync_result["success"] = sync_result["synced_emotions"] > 0
            sync_result["message"] = f"Synced {sync_result['synced_emotions']} emotions from twin data storage to database"
        
        else:
            return create_response(error="Invalid sync direction. Use 'database_to_twin' or 'twin_to_database'", status_code=400)
        
        return create_response(data=sync_result)
        
    except Exception as e:
        logger.error(f"Failed to sync twin data: {e}")
        return create_response(error=f"Sync failed: {str(e)}", status_code=500)

@app.route('/api/twindata/<user_id>/status', methods=['GET'])
def get_twindata_status(user_id):
    """Get status of Digital Twin data storage"""
    try:
        status = {
            "user_id": user_id,
            "digital_twin_platform": {
                "available": False,
                "connected": False,
                "has_data": False,
                "service_name": "CustomDittoService"
            },
            "mongodb_database": {
                "available": False,
                "connected": False,
                "has_data": False,
                "service_name": "MongoDBService"
            },
            "primary_service": {
                "available": False,
                "ready": False,
                "service_name": "DigitalTwinPrimaryService"
            }
        }
        
        # Check Digital Twin Platform
        if ditto_service:
            status["digital_twin_platform"]["available"] = True
            status["digital_twin_platform"]["connected"] = ditto_service.connected
            
            # Check if user has data
            try:
                twin_data = ditto_service.get_thing_data(user_id)
                status["digital_twin_platform"]["has_data"] = bool(twin_data)
            except:
                status["digital_twin_platform"]["has_data"] = False
        
        # Check MongoDB Database
        if mongodb_service:
            status["mongodb_database"]["available"] = True
            status["mongodb_database"]["connected"] = mongodb_service.health_check()
            
            # Check if user has data
            try:
                emotions = mongodb_service.get_emotions(user_id, 1)
                status["mongodb_database"]["has_data"] = len(emotions) > 0
            except:
                status["mongodb_database"]["has_data"] = False
        
        # Check Primary Service
        if primary_service:
            status["primary_service"]["available"] = True
            try:
                health = primary_service.health_check()
                status["primary_service"]["ready"] = health.get("status") == "healthy"
            except:
                status["primary_service"]["ready"] = False
        
        return create_response(data=status)
        
    except Exception as e:
        logger.error(f"Failed to get twin data status: {e}")
        return create_response(error=f"Status check failed: {str(e)}", status_code=500)

# ===========================
# END NEW UNIFIED ENDPOINTS
# ===========================

# ===========================
# ENHANCED SYNCHRONIZATION APIs
# ===========================

@app.route('/api/sync/enhanced/<user_id>/compare', methods=['GET'])
def enhanced_compare_twin_data(user_id):
    """
    Enhanced comparison with detailed field-level mismatch detection
    GET /api/sync/enhanced/{user_id}/compare?limit=50
    """
    try:
        if not enhanced_synchronizer:
            return create_response(error="Enhanced synchronizer not available", status_code=503)
        
        limit = int(request.args.get('limit', 50))
        
        # Perform detailed comparison
        sync_report = enhanced_synchronizer.compare_user_data(user_id, limit)
        
        # Convert to serializable format
        report_data = {
            'user_id': sync_report.user_id,
            'scan_timestamp': sync_report.scan_timestamp,
            'total_actual_records': sync_report.total_actual_records,
            'total_twin_records': sync_report.total_twin_records,
            'emotions_compared': sync_report.emotions_compared,
            'summary': sync_report.summary,
            'recommendations': sync_report.recommendations,
            'mismatches': []
        }
        
        # Convert mismatches to dict format
        for mismatch in sync_report.mismatches_found:
            mismatch_data = {
                'record_id': mismatch.record_id,
                'record_type': mismatch.record_type,
                'mismatch_type': mismatch.mismatch_type.value,
                'severity': mismatch.severity.value,
                'description': mismatch.description,
                'detected_at': mismatch.detected_at,
                'field_mismatches': [
                    {
                        'field_name': fm.field_name,
                        'actual_value': fm.actual_value,
                        'twin_value': fm.twin_value,
                        'severity': fm.severity.value,
                        'description': fm.description
                    }
                    for fm in mismatch.field_mismatches
                ],
                'has_actual_record': mismatch.actual_record is not None,
                'has_twin_record': mismatch.twin_record is not None
            }
            report_data['mismatches'].append(mismatch_data)
        
        logger.info(f"✅ Enhanced comparison completed for user {user_id}: {len(report_data['mismatches'])} mismatches")
        return create_response(data=report_data)
        
    except Exception as e:
        logger.error(f"Enhanced comparison failed: {e}")
        return create_response(error=f"Enhanced comparison failed: {str(e)}", status_code=500)

@app.route('/api/sync/enhanced/<user_id>/sync', methods=['POST'])
def enhanced_sync_twin_data(user_id):
    """
    Enhanced synchronization API to sync twin data according to actual database
    POST /api/sync/enhanced/{user_id}/sync
    
    Body:
    {
        "mismatch_types": ["missing_record", "field_mismatch"],  // optional filter
        "fields_to_sync": ["emotion", "confidence", "timestamp"],  // optional field filter
        "dry_run": false  // optional preview mode
    }
    """
    try:
        if not enhanced_synchronizer:
            return create_response(error="Enhanced synchronizer not available", status_code=503)
        
        data = request.get_json() or {}
        mismatch_types = data.get('mismatch_types')  # Filter by mismatch types
        dry_run = data.get('dry_run', False)
        
        if dry_run:
            # Just return what would be synced
            report = enhanced_synchronizer.compare_user_data(user_id)
            
            # Filter mismatches if specified
            mismatches_to_sync = report.mismatches_found
            if mismatch_types:
                mismatches_to_sync = [m for m in mismatches_to_sync if m.mismatch_type.value in mismatch_types]
            
            preview_data = {
                'user_id': user_id,
                'dry_run': True,
                'would_sync_count': len(mismatches_to_sync),
                'would_sync_records': [m.record_id for m in mismatches_to_sync],
                'mismatch_types_filter': mismatch_types,
                'recommendations': report.recommendations
            }
            
            return create_response(data=preview_data)
        
        else:
            # Perform actual sync
            sync_results = enhanced_synchronizer.sync_twin_to_actual(user_id, mismatch_types)
            
            # Add extra metadata
            sync_results['api_endpoint'] = '/api/sync/enhanced/sync'
            sync_results['mismatch_types_filter'] = mismatch_types
            
            if sync_results['success']:
                logger.info(f"✅ Enhanced sync completed for user {user_id}: {sync_results['records_synced']} synced")
            else:
                logger.warning(f"⚠️ Enhanced sync completed with errors for user {user_id}: {len(sync_results['errors'])} errors")
            
            return create_response(data=sync_results)
        
    except Exception as e:
        logger.error(f"Enhanced sync failed: {e}")
        return create_response(error=f"Enhanced sync failed: {str(e)}", status_code=500)

@app.route('/api/sync/enhanced/status', methods=['GET'])
def enhanced_synchronizer_status():
    """Get enhanced synchronizer status and capabilities"""
    try:
        if not enhanced_synchronizer:
            return create_response(error="Enhanced synchronizer not available", status_code=503)
        
        status_data = {
            'service': 'EnhancedTwinSynchronizer',
            'available': True,
            'capabilities': {
                'field_level_comparison': True,
                'mismatch_highlighting': True,
                'selective_sync': True,
                'severity_levels': ['critical', 'high', 'medium', 'low'],
                'mismatch_types': ['missing_record', 'extra_record', 'field_mismatch', 'count_mismatch'],
                'supported_record_types': ['emotion', 'user', 'consent']
            },
            'field_priorities': {
                'critical_fields': enhanced_synchronizer.critical_fields,
                'important_fields': enhanced_synchronizer.important_fields,
                'secondary_fields': enhanced_synchronizer.secondary_fields
            },
            'status': 'ready',
            'version': '1.0.0'
        }
        
        return create_response(data=status_data)
        
    except Exception as e:
        logger.error(f"Enhanced synchronizer status check failed: {e}")
        return create_response(error=f"Status check failed: {str(e)}", status_code=500)

if __name__ == '__main__':
    main()
