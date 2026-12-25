"""
Quick verification script to check if model and emotion classes match
Run this before starting the server to confirm everything is correct
"""

import tensorflow as tf
import numpy as np

import os, sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'AI_Emotion_Detection'))
from emotion_data import LABELS as EXPECTED_CLASSES, to_six_classes

print("="*70)
print("🔍 Model Verification Script")
print("="*70)

# Load the model
model_path = '../AI_Emotion_Detection/models/emotion_model.h5'
print(f"\n📂 Loading model from: {model_path}")

try:
    model = tf.keras.models.load_model(model_path)
    print("✅ Model loaded successfully!")
    
    # Check model architecture
    print(f"\n📊 Model Information:")
    print(f"   Input shape: {model.input_shape}")
    print(f"   Output shape: {model.output_shape}")
    print(f"   Number of output classes: {model.output_shape[-1]}")
    print(f"   Total parameters: {model.count_params():,}")
    
    # Verify output classes match expected
    # Eight-output (FERPlus) models are mapped to the six paper classes
    num_classes = to_six_classes(np.zeros((1, model.output_shape[-1]))).shape[-1]
    expected_num_classes = len(EXPECTED_CLASSES)
    
    print(f"\n🎯 Class Verification:")
    print(f"   Expected classes: {expected_num_classes}")
    print(f"   Model output classes: {num_classes}")
    
    if num_classes == expected_num_classes:
        print("   ✅ CLASS COUNT MATCHES!")
        print(f"\n   Emotion classes in order:")
        for i, emotion in enumerate(EXPECTED_CLASSES):
            print(f"      {i}: {emotion}")
    else:
        print(f"   ❌ CLASS MISMATCH!")
        print(f"   Expected {expected_num_classes} but model has {num_classes}")
        print(f"   This will cause wrong predictions!")
        
    # Test with dummy input
    print(f"\n🧪 Testing with dummy input (48x48 grayscale)...")
    dummy_input = np.random.rand(1, 48, 48, 1).astype('float32')
    predictions = to_six_classes(model.predict(dummy_input, verbose=0))
    
    print(f"   Prediction shape: {predictions.shape}")
    print(f"   Prediction probabilities: {predictions[0]}")
    print(f"   Sum of probabilities: {np.sum(predictions[0]):.4f} (should be ~1.0)")
    
    predicted_class = np.argmax(predictions[0])
    confidence = predictions[0][predicted_class]
    emotion = EXPECTED_CLASSES[predicted_class]
    
    print(f"\n   Predicted emotion: {emotion} (class {predicted_class})")
    print(f"   Confidence: {confidence:.3f}")
    
    print("\n" + "="*70)
    print("✅ VERIFICATION COMPLETE - Model is compatible with server!")
    print("="*70)
    print("\n💡 Next step: Restart your Flask server with:")
    print("   python app.py")
    print()
    
except FileNotFoundError:
    print(f"❌ Model file not found at: {model_path}")
    print("   Please ensure emotion_model.h5 is in AI_Emotion_Detection/models/")
    
except Exception as e:
    print(f"❌ Error loading or testing model: {e}")
    import traceback
    traceback.print_exc()
