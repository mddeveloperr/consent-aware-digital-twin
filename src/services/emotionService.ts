/**
 * AI Service for Emotion Detection
 * 
 * This service integrates with the Python-based emotion detection model via REST API.
 * It sends captured images to a Flask backend that processes them through 
 * our trained CNN-based facial emotion recognition model.
 */

// Interface for emotion detection result
export interface EmotionResult {
  emotion: string;
  confidence: number;
  timestamp: string;
  source?: 'api' | 'fallback';
  processingTime?: number;
  facesDetected?: number;
  rawResponse?: any;
  error?: string;
}

// API base URL - Updated to use port 5002 for custom digital twin platform
const API_BASE_URL = `${import.meta.env.VITE_API_URL || 'http://localhost:5002'}/api`;

/**
 * Detects emotion from an image
 * @param imageData Base64 encoded image data
 * @param userId User ID for database storage (optional)
 * @param skipBackgroundConsent Skip automatic background consent analysis (optional)
 * @returns Promise with the detected emotion result
 */
export async function detectEmotion(imageData: string, userId?: string, skipBackgroundConsent?: boolean): Promise<EmotionResult> {
  try {
    console.log('detectEmotion service called');
    console.log('User ID:', userId);
    console.log('Sending image to emotion detection API...');
    console.log('Image data preview:', imageData.substring(0, 50) + '...');
    const requestStartTime = performance.now();
    
    // Prepare request body
    const requestBody: any = {
      image: imageData
    };
    
    // Add user_id if provided (enables database storage)
    if (userId) {
      requestBody.user_id = userId;
      console.log('Including user_id for database storage:', userId);
    } else {
      console.warn('No user_id provided - emotion will not be stored in database');
    }
    
    // Add flag to skip background consent analysis if frontend will handle it explicitly
    if (skipBackgroundConsent) {
      requestBody.skip_background_consent = true;
      console.log('Skipping background consent analysis - frontend will handle explicitly');
    }
    
    // Call the backend API
    const response = await fetch(`${API_BASE_URL}/emotion/analyze`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(requestBody)
    });
    
    const requestEndTime = performance.now();
    console.log(`API request took ${Math.round(requestEndTime - requestStartTime)}ms`);
    console.log('Response status:', response.status, response.statusText);
    
    // Check if response is ok
    if (!response.ok) {
      const errorText = await response.text();
      console.error('API error:', response.status, response.statusText, errorText);
      throw new Error(`API responded with status: ${response.status} - ${errorText}`);
    }
    
    const data = await response.json();
    console.log('API Response:', data);
    
    // Check if API returned an error
    if (data.status === 'error') {
      console.error('API returned error:', data.error || data.message);
      throw new Error(data.error || data.message || 'Unknown API error');
    }
    
    // Check the API response structure
    if (!data.data) {
      console.error('Invalid API response structure:', data);
      throw new Error('Invalid API response structure');
    }
    
    const resultData = data.data;
    
    // Return the result
    const result = {
      emotion: resultData.emotion,
      confidence: resultData.confidence,
      timestamp: new Date().toISOString(),
      source: 'api' as const,
      processingTime: resultData.processing_time,
      facesDetected: 1, // Since we got a result, assume 1 face was detected
      rawResponse: data
    };
    
    console.log('Returning result:', result);
    return result;
    
  } catch (error) {
    console.error('Error in detectEmotion service:', error);
    
    // Return a fallback response with more details
    return {
      emotion: 'Error',
      confidence: 0,
      timestamp: new Date().toISOString(),
      source: 'fallback' as const,
      error: error.message
    };
  }
}

/**
 * In a real implementation, this function would handle training or fine-tuning
 * the emotion detection model with new data
 * @param trainingData Array of labeled emotion data
 * @returns Promise indicating success
 */
export async function trainEmotionModel(
  trainingData: Array<{imageData: string, emotion: string}>
): Promise<boolean> {
  // This would be an API call to trigger model training on the backend
  console.log('Model training would happen with', trainingData.length, 'samples');
  return new Promise(resolve => {
    setTimeout(() => resolve(true), 3000);
  });
}

/**
 * Gets the model's current accuracy metrics
 * @returns Promise with the accuracy data
 */
export async function getModelAccuracy(): Promise<{
  accuracy: number, 
  samples: number, 
  lastTraining: string
}> {
  // This would fetch actual model metrics from the backend
  return {
    accuracy: 0.85, 
    samples: 50000,
    lastTraining: new Date().toISOString()
  };
}
