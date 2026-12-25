"""
Real-time Emotion Detection using trained CNN model
This script captures video from webcam and predicts emotions in real-time
"""

import cv2
import numpy as np
import tensorflow as tf
from tensorflow.keras.models import load_model

from emotion_data import LABELS, to_six_classes
import time
import os

class RealTimeEmotionDetector:
    def __init__(self, model_path='models/emotion_model.h5'):
        """
        Initialize real-time emotion detector
        
        Args:
            model_path (str): Path to trained emotion model
        """
        self.model_path = model_path
        self.model = None
        self.emotion_labels = {i: name.capitalize() for i, name in enumerate(LABELS)}
        
        # Colors for emotion display (BGR format)
        self.emotion_colors = {
            'Anger': (0, 0, 255),      # Red
            'Fear': (255, 0, 255),     # Magenta
            'Happiness': (0, 255, 0),      # Green
            'Neutral': (128, 128, 128), # Gray
            'Sadness': (255, 0, 0),        # Blue
            'Surprise': (0, 165, 255)  # Orange
        }
        
        self.load_model()
        
    def load_model(self):
        """
        Load the trained emotion recognition model
        """
        try:
            print(f"Loading model from: {self.model_path}")
            self.model = load_model(self.model_path)
            print("Model loaded successfully!")
        except Exception as e:
            print(f"Error loading model: {e}")
            print("Please ensure the model file exists and is valid.")
            
    def preprocess_face(self, face_img, target_size=(48, 48)):
        """
        Preprocess face image for emotion prediction
        
        Args:
            face_img: Face image (numpy array)
            target_size: Target size for resizing
            
        Returns:
            Preprocessed image ready for prediction
        """
        # Convert to grayscale if needed
        if len(face_img.shape) == 3:
            face_img = cv2.cvtColor(face_img, cv2.COLOR_BGR2GRAY)
        
        # Resize to model input size
        face_img = cv2.resize(face_img, target_size)
        
        # Normalize pixel values
        face_img = face_img.astype('float32') / 255.0
        
        # Reshape for model input
        face_img = np.expand_dims(face_img, axis=0)
        face_img = np.expand_dims(face_img, axis=-1)
        
        return face_img
    
    def predict_emotion(self, face_img):
        """
        Predict emotion from face image
        
        Args:
            face_img: Preprocessed face image
            
        Returns:
            Tuple of (emotion_label, confidence)
        """
        if self.model is None:
            return "Model Not Loaded", 0.0
        
        try:
            # Get prediction
            prediction = to_six_classes(self.model.predict(face_img, verbose=0))
            
            # Get class with highest probability
            predicted_class = np.argmax(prediction[0])
            confidence = np.max(prediction[0])
            
            emotion = self.emotion_labels[predicted_class]
            
            return emotion, confidence
            
        except Exception as e:
            print(f"Error in prediction: {e}")
            return "Error", 0.0
    
    def detect_faces(self, frame):
        """
        Detect faces in the frame using OpenCV's Haar Cascade
        
        Args:
            frame: Input video frame
            
        Returns:
            List of face coordinates (x, y, w, h)
        """
        # Load face cascade classifier
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        
        # Convert to grayscale for face detection
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Detect faces
        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(30, 30)
        )
        
        return faces
    
    def draw_emotion_info(self, frame, x, y, w, h, emotion, confidence):
        """
        Draw emotion information on the frame
        
        Args:
            frame: Video frame
            x, y, w, h: Face bounding box coordinates
            emotion: Predicted emotion
            confidence: Prediction confidence
        """
        # Get color for emotion
        color = self.emotion_colors.get(emotion, (255, 255, 255))
        
        # Draw bounding box
        cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
        
        # Prepare text
        text = f"{emotion}: {confidence:.2f}"
        
        # Get text size for background rectangle
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.7
        thickness = 2
        (text_width, text_height), _ = cv2.getTextSize(text, font, font_scale, thickness)
        
        # Draw background rectangle for text
        cv2.rectangle(frame, (x, y - text_height - 10), (x + text_width, y), color, -1)
        
        # Draw text
        cv2.putText(frame, text, (x, y - 5), font, font_scale, (255, 255, 255), thickness)
    
    def run_webcam_detection(self):
        """
        Run real-time emotion detection using webcam
        """
        if self.model is None:
            print("No model loaded. Cannot start detection.")
            return
        
        print("Starting webcam emotion detection...")
        print("Press 'q' to quit, 's' to save screenshot")
        
        # Initialize webcam
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            print("Error: Cannot open webcam")
            return
        
        # Set webcam properties
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        frame_count = 0
        fps_start_time = time.time()
        
        while True:
            # Read frame from webcam
            ret, frame = cap.read()
            
            if not ret:
                print("Error: Cannot read frame")
                break
            
            # Flip frame horizontally for mirror effect
            frame = cv2.flip(frame, 1)
            
            # Detect faces
            faces = self.detect_faces(frame)
            
            # Process each detected face
            for (x, y, w, h) in faces:
                # Extract face region
                face_roi = frame[y:y+h, x:x+w]
                
                # Preprocess face for emotion prediction
                processed_face = self.preprocess_face(face_roi)
                
                # Predict emotion
                emotion, confidence = self.predict_emotion(processed_face)
                
                # Draw emotion information
                self.draw_emotion_info(frame, x, y, w, h, emotion, confidence)
            
            # Calculate and display FPS
            frame_count += 1
            if frame_count % 30 == 0:
                fps_end_time = time.time()
                fps = 30 / (fps_end_time - fps_start_time)
                fps_start_time = fps_end_time
                
            if 'fps' in locals():
                cv2.putText(frame, f"FPS: {fps:.1f}", (10, 30), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            
            # Display instructions
            cv2.putText(frame, "Press 'q' to quit, 's' to save", (10, frame.shape[0] - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            # Show frame
            cv2.imshow('Real-time Emotion Detection', frame)
            
            # Handle key presses
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('s'):
                # Save screenshot
                timestamp = int(time.time())
                filename = f"emotion_detection_{timestamp}.jpg"
                cv2.imwrite(filename, frame)
                print(f"Screenshot saved: {filename}")
        
        # Cleanup
        cap.release()
        cv2.destroyAllWindows()
        print("Webcam detection stopped.")
    
    def process_image(self, image_path, save_result=True):
        """
        Process a single image for emotion detection
        
        Args:
            image_path (str): Path to input image
            save_result (bool): Whether to save the result image
        """
        if self.model is None:
            print("No model loaded. Cannot process image.")
            return
        
        print(f"Processing image: {image_path}")
        
        # Load image
        frame = cv2.imread(image_path)
        if frame is None:
            print(f"Error: Cannot load image {image_path}")
            return
        
        # Detect faces
        faces = self.detect_faces(frame)
        
        if len(faces) == 0:
            print("No faces detected in the image.")
            return
        
        print(f"Detected {len(faces)} face(s)")
        
        # Process each detected face
        for i, (x, y, w, h) in enumerate(faces):
            # Extract face region
            face_roi = frame[y:y+h, x:x+w]
            
            # Preprocess face for emotion prediction
            processed_face = self.preprocess_face(face_roi)
            
            # Predict emotion
            emotion, confidence = self.predict_emotion(processed_face)
            
            print(f"Face {i+1}: {emotion} (confidence: {confidence:.3f})")
            
            # Draw emotion information
            self.draw_emotion_info(frame, x, y, w, h, emotion, confidence)
        
        # Display result
        cv2.imshow('Emotion Detection Result', frame)
        cv2.waitKey(0)
        cv2.destroyAllWindows()
        
        # Save result if requested
        if save_result:
            result_path = f"result_{os.path.basename(image_path)}"
            cv2.imwrite(result_path, frame)
            print(f"Result saved: {result_path}")


def main():
    """
    Main function to run emotion detection
    """
    print("=== Real-time Emotion Detection ===")
    
    # Initialize detector
    detector = RealTimeEmotionDetector(model_path='models/emotion_model.h5')
    
    print("\nChoose an option:")
    print("1. Real-time webcam detection")
    print("2. Process single image")
    print("3. Exit")
    
    while True:
        choice = input("\nEnter your choice (1-3): ").strip()
        
        if choice == '1':
            detector.run_webcam_detection()
        elif choice == '2':
            image_path = input("Enter image path: ").strip()
            if os.path.exists(image_path):
                detector.process_image(image_path)
            else:
                print("Image file not found!")
        elif choice == '3':
            print("Goodbye!")
            break
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")


if __name__ == "__main__":
    main()
