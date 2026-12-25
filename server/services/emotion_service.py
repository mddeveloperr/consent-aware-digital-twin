"""
Emotion Detection Service for Digital Twin Server
Simple and clean approach using TensorFlow
"""

import os
import logging
import numpy as np
import cv2
from PIL import Image
import base64
from io import BytesIO
import random
import json
import sys
from typing import Dict, Optional

sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'AI_Emotion_Detection'))
from emotion_data import LABELS, to_six_classes

# Set matplotlib backend before importing to avoid Tkinter threading issues
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend

try:
    import tensorflow as tf
    TENSORFLOW_AVAILABLE = True
except ImportError:
    TENSORFLOW_AVAILABLE = False
    tf = None

class EmotionDetectionService:
    """Simple emotion detection service using trained model only"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.model = None
        self.model_loaded = False
        # The six classes of the paper. Eight-output (FERPlus) models are mapped to them.
        self.emotions = LABELS
        
        # Initialize face detection
        try:
            self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        except:
            self.face_cascade = None
            
        self._load_model()
    
    def _load_model(self):
        """Load emotion detection model"""
        if not TENSORFLOW_AVAILABLE:
            self.logger.error("TensorFlow not available - cannot load model")
            return
            
        model_path = os.getenv('EMOTION_MODEL_PATH', 'AI_Emotion_Detection/models/emotion_model.h5')
        
        # Try different paths
        possible_paths = [
            model_path,
            os.path.join('..', model_path),
            os.path.join('..', '..', model_path)
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                try:
                    self.logger.info(f"Loading model from: {path}")
                    self.model = tf.keras.models.load_model(path)
                    self.model_loaded = True
                    self.logger.info("Model loaded successfully!")
                    self.logger.info(f"Model input shape: {self.model.input_shape}")
                    return
                except Exception as e:
                    self.logger.warning(f"Failed to load model from {path}: {e}")
                    continue
        
        self.logger.error("No emotion model found - emotion detection will not work")
    
    def _preprocess_image(self, image_array):
        """Preprocess image for model"""
        try:
            # Convert to grayscale
            if len(image_array.shape) == 3:
                gray = cv2.cvtColor(image_array, cv2.COLOR_RGB2GRAY)
            else:
                gray = image_array
            
            # Detect face if possible
            if self.face_cascade is not None:
                faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
                if len(faces) > 0:
                    x, y, w, h = faces[0]
                    gray = gray[y:y+h, x:x+w]
            
            # Resize and normalize
            resized = cv2.resize(gray, (48, 48))
            normalized = resized.astype('float32') / 255.0
            reshaped = np.expand_dims(np.expand_dims(normalized, axis=0), axis=-1)
            
            return reshaped
        except Exception as e:
            self.logger.error(f"Preprocessing error: {e}")
            raise
    
    def detect_emotion(self, image_data: str) -> Dict:
        """Detect emotion from base64 image using trained model only"""
        try:
            # Decode image
            image_bytes = base64.b64decode(image_data)
            image = Image.open(BytesIO(image_bytes)).convert('RGB')
            image_array = np.array(image)
            
            if not self.model_loaded or self.model is None:
                raise Exception("Emotion model not loaded - cannot detect emotions")
            
            # Use trained model
            processed = self._preprocess_image(image_array)
            predictions = to_six_classes(self.model.predict(processed, verbose=0))
            emotion_idx = np.argmax(predictions[0])
            emotion = self.emotions[emotion_idx]
            confidence = float(predictions[0][emotion_idx])
            
            result = {
                'emotion': emotion,
                'confidence': round(confidence, 3),
                'source': 'CNN Trained Model',
                'probabilities': {e: round(float(p), 4) for e, p in zip(self.emotions, predictions[0])}
            }
            
            self.logger.info(f"Detected: {result['emotion']} ({result['confidence']})")
            return result
            
        except Exception as e:
            self.logger.error(f"Detection failed: {e}")
            return {
                # 'unknown' is never treated as a positive state, so it cannot grant consent
                'emotion': 'unknown',
                'confidence': 0.0,
                'source': 'error_fallback',
                'error': str(e)
            }
    
    def analyze_emotion(self, image_data, save_results=False, filename="emotion_analysis"):
        """Analyze emotion from image data - wrapper for backward compatibility"""
        try:
            # If image_data is a file object, read it
            if hasattr(image_data, 'read'):
                image_content = image_data.read()
                # Convert to base64 for detect_emotion method
                import base64
                image_data_b64 = base64.b64encode(image_content).decode('utf-8')
                
                # Also keep the raw image for saving results
                from PIL import Image
                from io import BytesIO
                image = Image.open(BytesIO(image_content))
                image_array = np.array(image)
            else:
                # If it's already base64, decode it for saving
                import base64
                image_bytes = base64.b64decode(image_data)
                image = Image.open(BytesIO(image_bytes))
                image_array = np.array(image)
                image_data_b64 = image_data
            
            # Call the main detection method
            result = self.detect_emotion(image_data_b64)
            
            # Save results if requested
            if save_results and result and 'error' not in result:
                try:
                    result_path = self._save_results(
                        image_array, 
                        result['emotion'], 
                        result['confidence'], 
                        filename,
                        result.get('probabilities')
                    )
                    if result_path:
                        result['result_image'] = result_path
                        self.logger.info(f"Results saved to: {result_path}")
                except Exception as save_error:
                    self.logger.warning(f"Failed to save results: {save_error}")
            
            return result
            
        except Exception as e:
            self.logger.error(f"Analysis failed: {e}")
            return {
                # 'unknown' is never treated as a positive state, so it cannot grant consent
                'emotion': 'unknown',
                'confidence': 0.0,
                'source': 'error_fallback',
                'error': str(e)
            }
    
    def _save_results(self, image_array: np.ndarray, emotion: str, confidence: float, filename: str = "emotion_result", probabilities: Optional[Dict] = None) -> Optional[str]:
        """Save emotion detection results with visualization"""
        try:
            from datetime import datetime
            
            # Create unique filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # milliseconds
            unique_filename = f"{filename}_{emotion}_{confidence:.3f}_{timestamp}"
            
            self.logger.info(f"Starting to save results for {unique_filename}")
            
            # Import matplotlib here to avoid issues if not available
            try:
                import matplotlib.pyplot as plt
                self.logger.info("Matplotlib imported successfully")
            except ImportError:
                self.logger.warning("Matplotlib not available, skipping result saving")
                return None
            
            # Create results directory
            results_dir = os.path.join(os.path.dirname(__file__), '..', 'results')
            self.logger.info(f"Results directory: {results_dir}")
            
            if not os.path.exists(results_dir):
                os.makedirs(results_dir)
                self.logger.info("Created results directory")
            
            # Create figure with subplots
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
            
            # Display original image
            if len(image_array.shape) == 3:
                ax1.imshow(image_array)
            else:
                ax1.imshow(image_array, cmap='gray')
            ax1.set_title('Original Image')
            ax1.axis('off')
            
            # Create emotion bar chart with actual model predictions
            emotions = self.emotions
            
            # Plot the model's actual softmax output
            confidences = [(probabilities or {}).get(e, 0.0) for e in emotions]
            
            colors = ['red' if conf == max(confidences) else 'lightblue' for conf in confidences]
            bars = ax2.bar(emotions, confidences, color=colors)
            ax2.set_title(f'Emotion: {emotion} ({confidence:.3f}) - {timestamp}')
            ax2.set_ylabel('Confidence')
            ax2.set_ylim(0, 1)
            
            # Rotate x-axis labels for better readability
            plt.setp(ax2.get_xticklabels(), rotation=45, ha='right')
            
            # Add confidence values on top of bars
            for bar, conf in zip(bars, confidences):
                height = bar.get_height()
                ax2.text(bar.get_x() + bar.get_width()/2., height + 0.01,
                        f'{conf:.3f}', ha='center', va='bottom', fontsize=8)
            
            # Save the combined result with unique filename
            result_image_path = os.path.join(results_dir, f"{unique_filename}.png")
            self.logger.info(f"Saving combined result to: {result_image_path}")
            
            plt.tight_layout()
            plt.savefig(result_image_path, dpi=150, bbox_inches='tight')
            plt.close()  # Important: close the figure to free memory
            
            self.logger.info(f"Combined result saved successfully: {result_image_path}")
            return result_image_path
            
        except Exception as e:
            self.logger.error(f"Error saving results: {e}")
            return None
    
    def get_model_info(self):
        """Get model information"""
        return {
            'model_loaded': self.model_loaded,
            'tensorflow_available': TENSORFLOW_AVAILABLE,
            'emotions': self.emotions
        }
    
    def health_check(self):
        """Check if the emotion detection service is healthy"""
        try:
            return self.model_loaded
        except Exception as e:
            self.logger.error(f"Health check failed: {e}")
            return False
