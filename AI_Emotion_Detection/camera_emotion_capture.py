"""
Single-shot Emotion Detection Camera
-----------------------------------
This script captures a single image from the camera and performs emotion detection.
"""

import cv2
import numpy as np
import tensorflow as tf
from tensorflow.keras.models import load_model

from emotion_data import LABELS, to_six_classes
import time
import os
import matplotlib.pyplot as plt

class CameraEmotionCapture:
    def __init__(self, model_path='models/emotion_model.h5'):
        """
        Initialize the camera emotion capture system
        
        Args:
            model_path (str): Path to the trained emotion model
        """
        self.model_path = model_path
        
        # Emotion labels
        self.emotion_labels = {i: name.capitalize() for i, name in enumerate(LABELS)}
        
        # Colors for visualization (BGR format)
        self.emotion_colors = {
            'Anger': (0, 0, 255),      # Red
            'Fear': (0, 255, 255),     # Yellow
            'Happiness': (0, 255, 0),      # Green
            'Neutral': (128, 128, 128), # Gray
            'Sadness': (255, 0, 0),        # Blue
            'Surprise': (255, 0, 255)  # Purple
        }
        
        # Load model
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
            self.model = None
    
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
            Tuple of (emotion_label, confidence, all_probabilities)
        """
        if self.model is None:
            return "Model Not Loaded", 0.0, []
        
        try:
            # Get prediction
            prediction = to_six_classes(self.model.predict(face_img, verbose=0))
            
            # Get class with highest probability
            predicted_class = np.argmax(prediction[0])
            confidence = float(np.max(prediction[0]))
            
            emotion = self.emotion_labels[predicted_class]
            
            # Return the emotion, confidence and all probabilities
            return emotion, confidence, prediction[0]
            
        except Exception as e:
            print(f"Error in prediction: {e}")
            return "Error", 0.0, []
    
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
    
    def capture_single_image(self, countdown=3, save_path=None):
        """
        Capture a single image from the webcam with countdown
        
        Args:
            countdown (int): Countdown time in seconds
            save_path (str): Path to save the captured image
            
        Returns:
            tuple: (captured image, result image with emotions, results dictionary)
        """
        # Initialize webcam
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            print("Error: Cannot open webcam")
            return None, None, {"error": "Cannot open webcam"}
        
        # Set webcam properties
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        # Show countdown
        for i in range(countdown, 0, -1):
            # Read frame
            ret, frame = cap.read()
            if not ret:
                print("Error: Cannot read frame")
                cap.release()
                return None, None, {"error": "Cannot read frame"}
            
            # Flip for mirror effect
            frame = cv2.flip(frame, 1)
            
            # Add countdown text
            cv2.putText(frame, f"Taking photo in: {i}", (20, 50),
                      cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)
            
            # Show frame
            cv2.imshow('Camera', frame)
            cv2.waitKey(1000)  # Wait 1 second
        
        # Take the actual photo
        ret, frame = cap.read()
        if not ret:
            print("Error: Cannot capture image")
            cap.release()
            cv2.destroyAllWindows()
            return None, None, {"error": "Cannot capture image"}
        
        # Flip for mirror effect
        frame = cv2.flip(frame, 1)
        
        # Show capture effect
        flash_frame = np.ones_like(frame) * 255
        cv2.imshow('Camera', flash_frame)
        cv2.waitKey(150)
        cv2.imshow('Camera', frame)
        cv2.waitKey(500)
        
        # Close the webcam
        cap.release()
        
        # Save original captured image if path provided
        original_frame = frame.copy()
        if save_path:
            directory = os.path.dirname(save_path)
            if directory and not os.path.exists(directory):
                os.makedirs(directory)
            cv2.imwrite(save_path, original_frame)
            print(f"Original image saved to: {save_path}")
        
        # Detect emotions
        results = self.analyze_image(frame)
        
        # Close windows
        cv2.destroyAllWindows()
        
        return original_frame, results["result_image"], results
    
    def analyze_image(self, image):
        """
        Analyze emotions in the given image
        
        Args:
            image: Input image
            
        Returns:
            dict: Analysis results
        """
        if self.model is None:
            return {"error": "Model not loaded"}
        
        # Make a copy for drawing
        result_image = image.copy()
        
        # Detect faces
        faces = self.detect_faces(image)
        
        results = {
            "faces_detected": len(faces),
            "face_results": [],
            "result_image": result_image
        }
        
        # Process each detected face
        for (x, y, w, h) in faces:
            # Extract face region
            face_roi = image[y:y+h, x:x+w]
            
            # Preprocess face for emotion prediction
            processed_face = self.preprocess_face(face_roi)
            
            # Predict emotion
            emotion, confidence, all_probs = self.predict_emotion(processed_face)
            
            # Add to results
            face_result = {
                "coordinates": (x, y, w, h),
                "emotion": emotion,
                "confidence": confidence,
                "probabilities": {
                    self.emotion_labels[i]: float(prob) 
                    for i, prob in enumerate(all_probs)
                }
            }
            results["face_results"].append(face_result)
            
            # Draw emotion information
            self.draw_emotion_info(result_image, x, y, w, h, emotion, confidence)
        
        # If no faces detected
        if len(faces) == 0:
            cv2.putText(result_image, "No faces detected", (20, 60),
                      cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        return results
    
    def display_results(self, original_image, result_image, results, save_result_path=None):
        """
        Display analysis results with matplotlib and save to file (without showing GUI window)
        
        Args:
            original_image: Original captured image
            result_image: Image with emotion annotations
            results: Results dictionary
            save_result_path: Path to save the result image
        """
        # Check if we have valid images
        if original_image is None or result_image is None:
            print("Error: No valid images to display")
            return
        
        # Only proceed if save_result_path is provided
        if not save_result_path:
            print("No save path provided, skipping visualization")
            return
            
        # Create a figure with subplots
        n_faces = len(results["face_results"])
        n_cols = min(n_faces, 3) if n_faces > 0 else 1
        n_rows = (n_faces + 2) // n_cols
        
        # Set matplotlib to not use X server (for server environments)
        import matplotlib
        matplotlib.use('Agg')  # Use the 'Agg' backend which doesn't require a GUI
        
        if n_faces > 0:
            fig = plt.figure(figsize=(15, 10))
            
            # Convert BGR to RGB for matplotlib
            original_rgb = cv2.cvtColor(original_image, cv2.COLOR_BGR2RGB)
            result_rgb = cv2.cvtColor(result_image, cv2.COLOR_BGR2RGB)
            
            # Original image
            plt.subplot(n_rows, n_cols, 1)
            plt.imshow(original_rgb)
            plt.title("Original Image")
            plt.axis('off')
            
            # Result image with annotations
            plt.subplot(n_rows, n_cols, 2)
            plt.imshow(result_rgb)
            plt.title("Emotion Detection")
            plt.axis('off')
            
            # Individual faces with emotion probabilities
            for i, face_result in enumerate(results["face_results"]):
                # Extract face coordinates
                x, y, w, h = face_result["coordinates"]
                
                # Extract face from original image
                face = original_image[y:y+h, x:x+w]
                face_rgb = cv2.cvtColor(face, cv2.COLOR_BGR2RGB)
                
                # Plot face
                plt.subplot(n_rows, n_cols, i + 3)
                plt.imshow(face_rgb)
                plt.title(f"Face {i+1}: {face_result['emotion']}")
                plt.axis('off')
                
                # Add bar chart for probabilities
                if i == 0:  # Just for the first face to save space
                    emotions = list(face_result["probabilities"].keys())
                    probs = list(face_result["probabilities"].values())
                    
                    # Create separate figure for probabilities chart
                    prob_fig = plt.figure(figsize=(10, 5))
                    bars = plt.bar(emotions, probs, color='skyblue')
                    plt.title(f"Emotion Probabilities for Face {i+1}")
                    plt.ylabel("Probability")
                    plt.ylim([0, 1])
                    
                    # Highlight the predicted emotion
                    predicted_idx = emotions.index(face_result["emotion"])
                    bars[predicted_idx].set_color('navy')
                    
                    # Add values on top of bars
                    for j, v in enumerate(probs):
                        plt.text(j, v + 0.02, f"{v:.2f}", ha='center')
                    
                    plt.xticks(rotation=45)
                    plt.tight_layout()
                    
                    # Save the probability chart
                    prob_path = save_result_path.replace('.', '_probs.')
                    prob_fig.savefig(prob_path)
                    print(f"Probability chart saved to: {prob_path}")
                    plt.close(prob_fig)
            
            plt.tight_layout()
            
            # Save the result visualization
            fig.savefig(save_result_path)
            print(f"Result visualization saved to: {save_result_path}")
            plt.close(fig)
        else:
            # Just save the images if no faces detected
            fig = plt.figure(figsize=(12, 5))
            
            plt.subplot(1, 2, 1)
            plt.imshow(cv2.cvtColor(original_image, cv2.COLOR_BGR2RGB))
            plt.title("Original Image")
            plt.axis('off')
            
            plt.subplot(1, 2, 2)
            plt.imshow(cv2.cvtColor(result_image, cv2.COLOR_BGR2RGB))
            plt.title("No Faces Detected")
            plt.axis('off')
            
            plt.tight_layout()
            
            # Save the result
            fig.savefig(save_result_path)
            print(f"Result saved to: {save_result_path}")
            plt.close(fig)


def main():
    """
    Main function
    """
    # Create a timestamp for unique filenames
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    
    # Paths for saving images
    original_path = f"captured_{timestamp}.jpg"
    result_path = f"emotion_result_{timestamp}.jpg"
    
    print("\n===== Single-shot Emotion Detection Camera =====")
    print("\nPreparing camera...")
    
    # Create emotion detector
    detector = CameraEmotionCapture()
    
    print("\nCamera ready! The image will be captured after a 3-second countdown.")
    print("Position yourself in front of the camera and press Enter to start countdown...")
    input()
    
    # Capture image with countdown
    original_image, result_image, results = detector.capture_single_image(
        countdown=3, save_path=original_path)
    
    if "error" in results:
        print(f"Error: {results['error']}")
        return
    
    # Print results
    n_faces = len(results["face_results"])
    print(f"\nDetected {n_faces} face(s)")
    
    for i, face in enumerate(results["face_results"]):
        print(f"\nFace {i+1}:")
        print(f"  Emotion: {face['emotion']}")
        print(f"  Confidence: {face['confidence']:.2f}")
        
        print("\n  All emotion probabilities:")
        for emotion, prob in face['probabilities'].items():
            print(f"    {emotion}: {prob:.4f}")
    
    # Display results
    detector.display_results(original_image, result_image, results, result_path)
    
    print("\nDone! Images saved:")
    print(f"  Original image: {original_path}")
    print(f"  Result image: {result_path}")


if __name__ == "__main__":
    main()
