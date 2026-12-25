'use client';

import { emotionEmoji } from '@/lib/emotions';
import React, { useRef, useState, useEffect } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { useToast } from '@/hooks/use-toast';
import { Camera, Loader2, AlertCircle } from 'lucide-react';
import { detectEmotion } from '../services/emotionService';
import { webSocketService } from '../services/webSocketService';
import { saveEmotion } from '../services/emotionDataService';
import SmartConsentPopup from './SmartConsentPopup';

// Note: When implementing TensorFlow.js, uncomment these imports
// import * as tf from '@tensorflow/tfjs';
// import * as blazeface from '@tensorflow-models/blazeface';
// import * as faceLandmarksDetection from '@tensorflow-models/face-landmarks-detection';

interface EmotionDetectionProps {
  darkMode: boolean;
  onEmotionDetected?: (emotion: string, confidence: number) => void;
  userId?: string; // Add userId for WebSocket integration
}

// Common emotions for facial expression analysis
const emotions = ['Neutral'];

const EmotionDetection: React.FC<EmotionDetectionProps> = ({ darkMode, onEmotionDetected, userId }) => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [isCapturing, setIsCapturing] = useState(false);
  const [emotion, setEmotion] = useState<string | null>(null);
  const [confidence, setConfidence] = useState<number>(0);
  const [isLoading, setIsLoading] = useState(false);
  const [isTfReady, setIsTfReady] = useState(false);
  const [modelLoadError, setModelLoadError] = useState<string | null>(null);
  const [apiConnected, setApiConnected] = useState<boolean | null>(null);
  const [detectionSource, setDetectionSource] = useState<string | null>(null);
  const [processingTime, setProcessingTime] = useState<number | null>(null);
  const [facesDetected, setFacesDetected] = useState<number | null>(null);
  const [lastAnalysisTime, setLastAnalysisTime] = useState<string | null>(null);
  const [savedResultPath, setSavedResultPath] = useState<string | null>(null);
  
  // Smart Consent Popup States
  const [showConsentPopup, setShowConsentPopup] = useState(false);
  const [currentEmotionForConsent, setCurrentEmotionForConsent] = useState<{emotion: string, confidence: number, timestamp: string} | null>(null);
  const [consentCountdown, setConsentCountdown] = useState<number | null>(null);
  
  // For actual TensorFlow.js implementation:
  // const [faceDetector, setFaceDetector] = useState<any>(null);
  // const [emotionModel, setEmotionModel] = useState<any>(null);
  const { toast } = useToast();

  // Check if the Python API server is running
  useEffect(() => {
    // Check API health
    const checkApiHealth = async () => {
      try {
        const response = await fetch(`${import.meta.env.VITE_API_URL || 'http://localhost:5002'}/health`);
        if (response.ok) {
          const data = await response.json();
          // Check if emotion AI service is loaded
          const isModelLoaded = data.data?.services?.emotion_ai === 'loaded';
          setApiConnected(isModelLoaded);
          console.log('API Connection Status:', data);
          
          if (isModelLoaded) {
            toast({
              title: "AI Model Connected",
              description: "Emotion detection model is ready to use",
              variant: "default"
            });
          } else {
            toast({
              title: "Model Not Loaded",
              description: "The emotion model is not properly loaded on the server",
              variant: "destructive"
            });
          }
        } else {
          setApiConnected(false);
          throw new Error('API health check failed');
        }
      } catch (error) {
        console.error('Error connecting to AI API:', error);
        setApiConnected(false);
        toast({
          title: "Connection Error",
          description: "Could not connect to the emotion detection API. Using fallback mode.",
          variant: "destructive"
        });
      }
    };
    
    checkApiHealth();
  }, [toast]);
  
  // This would be used to load TensorFlow.js and models
  // useEffect(() => {
  //   const loadModels = async () => {
  //     try {
  //       // Load TensorFlow.js
  //       await tf.ready();
  //       
  //       // Load face detection model
  //       const blazefaceModel = await blazeface.load();
  //       setFaceDetector(blazefaceModel);
  //       
  //       // Load face landmarks model for better face alignment
  //       const landmarksModel = await faceLandmarksDetection.load(
  //         faceLandmarksDetection.SupportedPackages.mediapipeFacemesh
  //       );
  //       
  //       // Here you would load your custom emotion recognition model
  //       // const model = await tf.loadLayersModel('path/to/your/model.json');
  //       // setEmotionModel(model);
  //       
  //       setIsTfReady(true);
  //     } catch (error) {
  //       console.error('Error loading TensorFlow models:', error);
  //       setModelLoadError('Failed to load emotion detection models. Please check your connection and try again.');
  //     }
  //   };
  //   
  //   loadModels();
  // }, []);

  // Start webcam stream
  const startCapture = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ 
        video: { facingMode: 'user', width: 640, height: 480 } 
      });
      
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        setIsCapturing(true);
        toast({
          title: "Camera activated",
          description: "Your webcam is now active for emotion detection.",
        });
      }
    } catch (error) {
      console.error('Error accessing camera:', error);
      toast({
        title: "Camera access error",
        description: "Could not access your camera. Please ensure you've granted permission.",
        variant: "destructive"
      });
    }
  };

  // Stop webcam stream
  const stopCapture = () => {
    if (videoRef.current && videoRef.current.srcObject) {
      const tracks = (videoRef.current.srcObject as MediaStream).getTracks();
      tracks.forEach(track => track.stop());
      videoRef.current.srcObject = null;
      setIsCapturing(false);
      toast({
        title: "Camera deactivated",
        description: "Your webcam has been turned off.",
      });
    }
  };

  // Capture a frame from the webcam for emotion analysis
  const captureFrame = () => {
    console.log('captureFrame called');
    if (videoRef.current && canvasRef.current && isCapturing) {
      const video = videoRef.current;
      const canvas = canvasRef.current;
      const context = canvas.getContext('2d');
      
      console.log('Video dimensions:', video.videoWidth, 'x', video.videoHeight);
      console.log('Video ready state:', video.readyState);
      
      if (context && video.videoWidth > 0 && video.videoHeight > 0) {
        // Set canvas dimensions to match video
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        
        // Draw the current video frame to the canvas
        context.drawImage(video, 0, 0, canvas.width, canvas.height);
        
        // Get the image data as a base64 string
        const imageData = canvas.toDataURL('image/jpeg');
        console.log('Image data length:', imageData.length);
        console.log('Image data preview:', imageData.substring(0, 100));
        
        // Call the emotion detection service
        processEmotion(imageData);
      } else {
        console.error('Canvas context not available or video not ready');
        toast({
          title: "Camera Error",
          description: "Video stream is not ready. Please try again.",
          variant: "destructive"
        });
      }
    } else {
      console.error('Video, canvas, or capturing state not ready');
      console.log('videoRef.current:', !!videoRef.current);
      console.log('canvasRef.current:', !!canvasRef.current);
      console.log('isCapturing:', isCapturing);
    }
  };

  // Process the image and detect emotion
  const processEmotion = async (imageData: string) => {
    console.log('processEmotion called with image data length:', imageData.length);
    setIsLoading(true);
    
    try {
      console.log('Processing image for emotion detection...');
      const startTime = performance.now();
      
      // Validate image data
      if (!imageData || imageData.length < 100) {
        throw new Error('Invalid image data');
      }
      
      // Call our emotion detection service
      console.log('Calling detectEmotion service...');
      console.log('User ID for database storage:', userId);
      
      // Skip background consent analysis when user is logged in (frontend will handle explicitly)
      const skipBackgroundConsent = !!userId;
      const result = await detectEmotion(imageData, userId, skipBackgroundConsent);
      console.log('detectEmotion service returned:', result);
      
      const endTime = performance.now();
      console.log(`Total processing time (including API): ${Math.round(endTime - startTime)}ms`);
      console.log('Emotion detection result:', result);
      
      // Check if we got a valid result
      if (!result || !result.emotion) {
        throw new Error('Invalid response from emotion detection service');
      }
      
      // Update state with all the result data
      setEmotion(result.emotion);
      setConfidence(result.confidence);
      setDetectionSource(result.source || 'unknown');
      setProcessingTime(result.processingTime || null);
      setFacesDetected(result.facesDetected || null);
      setLastAnalysisTime(new Date().toLocaleTimeString());
      
      // Set the saved result path from server response
      if (result.rawResponse && result.rawResponse.saved_result_path) {
        setSavedResultPath(result.rawResponse.saved_result_path);
        console.log('Image saved on server as:', result.rawResponse.saved_result_path);
      }
      
      // Save to localStorage for persistence
      try {
        const savedResult = {
          emotion: result.emotion,
          confidence: result.confidence,
          source: result.source,
          processingTime: result.processingTime,
          facesDetected: result.facesDetected,
          savedResultPath: result.rawResponse?.saved_result_path
        };
        localStorage.setItem('lastEmotionResult', JSON.stringify(savedResult));
      } catch (storageError) {
        console.warn('Could not save to localStorage:', storageError);
      }
      
      if (onEmotionDetected) {
        onEmotionDetected(result.emotion, result.confidence);
      }
      
      // Send real-time update via WebSocket for UI updates (database save happens via API already)
      if (userId && webSocketService.isConnected()) {
        console.log('Sending real-time emotion update via WebSocket for UI...');
        try {
          // Send via WebSocket for real-time UI updates only
          webSocketService.sendEmotionUpdate({
            user_id: userId,
            emotion: result.emotion,
            confidence: result.confidence,
            timestamp: new Date().toISOString(),
            source: result.source || 'api',
            processing_time: result.processingTime || null,
            faces_detected: result.facesDetected || null,
            ui_update_only: true // Flag to indicate this is just for UI refresh
          });
        } catch (wsError) {
          console.warn('Failed to send WebSocket update:', wsError);
        }
      }
      
      // Show toast notification with source information
      const sourceLabel = result.source === 'api' ? 'AI model' : 'fallback system';
      
      toast({
        title: "Emotion Detected",
        description: `You appear to be ${result.emotion.toLowerCase()} (${Math.round(result.confidence * 100)}% confidence) - via ${sourceLabel}`,
      });

      // Trigger Smart Consent Analysis Popup after 5 seconds (if user is logged in)
      if (userId && result.emotion && result.confidence !== undefined) {
        console.log('🤖 Scheduling Smart Consent Analysis Popup in 5 seconds...');
        
        // Set emotion data for consent analysis
        const emotionForConsent = {
          emotion: result.emotion,
          confidence: result.confidence,
          timestamp: new Date().toISOString()
        };
        
        // Start countdown visual indicator
        setConsentCountdown(5);
        const countdownInterval = setInterval(() => {
          setConsentCountdown(prev => {
            if (prev === null || prev <= 1) {
              clearInterval(countdownInterval);
              return null;
            }
            return prev - 1;
          });
        }, 1000);
        
        // Show popup after 5 seconds delay to let user see the emotion result first
        setTimeout(() => {
          console.log('✨ Showing Smart Consent Popup after 5 second delay');
          setCurrentEmotionForConsent(emotionForConsent);
          setShowConsentPopup(true);
          setConsentCountdown(null); // Clear countdown when popup shows
          clearInterval(countdownInterval);
        }, 5000);
        
        console.log('⏰ Smart Consent Popup scheduled for emotion:', result.emotion);
      } else {
        console.log('ℹ️ Skipping consent analysis - no user ID or invalid emotion data');
      }
      
    } catch (error) {
      console.error('Error detecting emotion:', error);
      toast({
        title: "Detection failed",
        description: `Could not analyze your emotion: ${error.message}. Please try again.`,
        variant: "destructive"
      });
    } finally {
      setIsLoading(false);
    }
  };

  // Clean up function to stop camera when component unmounts
  // Load last emotion detection result from localStorage if available
  useEffect(() => {
    try {
      const savedResult = localStorage.getItem('lastEmotionResult');
      
      if (savedResult) {
        console.log('Found saved emotion detection result');
        
        const parsedResult = JSON.parse(savedResult);
        setEmotion(parsedResult.emotion);
        setConfidence(parsedResult.confidence);
        setDetectionSource(parsedResult.source || 'unknown');
        setProcessingTime(parsedResult.processingTime || null);
        setFacesDetected(parsedResult.facesDetected || null);
        setSavedResultPath(parsedResult.savedResultPath || null);
        setLastAnalysisTime('Previous session');
      }
    } catch (error) {
      console.warn('Error loading saved emotion data:', error);
    }
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (isCapturing) {
        stopCapture();
      }
    };
  }, [isCapturing]);

  // Handle Smart Consent Decision Complete
  const handleConsentDecisionComplete = async (decision: any) => {
    console.log('🎯 Smart Consent Decision:', decision);
    
    try {
      // Store consent decision in database via API
      const consentData = {
        user_id: userId,
        decision: decision.decision,
        confidence: decision.confidence,
        trust_score: decision.trust_score,
        risk_level: decision.risk_level,
        emotional_context: decision.emotional_context,
        reasoning: decision.reasoning,
        emotion_data: currentEmotionForConsent,
        timestamp: new Date().toISOString(),
        source: 'smart_consent_popup'
      };
      
      // Update database with consent decision
      const updateResponse = await fetch(`${import.meta.env.VITE_API_URL || 'http://localhost:5002'}/api/digital-twin/${userId}/analyze-consent`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          emotion_data: currentEmotionForConsent,
          context: consentData
        })
      });
      
      if (updateResponse.ok) {
        const updateResult = await updateResponse.json();
        console.log('✅ Consent decision stored in database:', updateResult);
        
        // Send real-time update via WebSocket
        if (webSocketService.isConnected()) {
          webSocketService.sendConsentUpdate({
            user_id: userId,
            action: decision.decision,
            status: decision.decision === 'grant' ? 'granted' : 'revoked',
            data_retention_days: 365,
            allow_analytics: decision.decision === 'grant',
            allow_sharing: decision.decision === 'grant',
            timestamp: new Date().toISOString(),
            emotional_context: decision.emotional_context,
            confidence: decision.confidence,
            trust_score: decision.trust_score
          });
        }
      } else {
        console.warn('Failed to store consent decision in database:', updateResponse.status);
      }
      
    } catch (error) {
      console.error('Error handling consent decision:', error);
    }
    
    // Show final notification
    const decisionEmoji = decision.decision === 'grant' ? '✅' : '❌';
    toast({
      title: `${decisionEmoji} Consent ${decision.decision.toUpperCase()}`,
      description: decision.recommendation,
      variant: decision.decision === 'grant' ? 'default' : 'destructive'
    });
  };

  // Handle Smart Consent Popup Close
  const handleConsentPopupClose = () => {
    setShowConsentPopup(false);
    setCurrentEmotionForConsent(null);
    setConsentCountdown(null); // Clear countdown when popup is closed
    console.log('🔒 Smart Consent Popup closed');
  };

  return (
    <Card className={`p-6 transition-all duration-300 ${
      darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-[#E5E7EB]'
    }`}>
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 bg-gradient-to-br from-[#EC4899] to-[#8B5CF6] rounded-lg flex items-center justify-center">
            <Camera className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
              Emotion Detection
            </h2>
            <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
              AI-powered CNN facial emotion analysis
            </p>
          </div>
        </div>
        
        {/* API Status Indicator */}
        {apiConnected !== null && (
          <div className={`flex items-center text-sm px-2 py-1 rounded-full ${
            apiConnected 
              ? 'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200' 
              : 'bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200'
          }`}>
            <div className={`w-2 h-2 rounded-full mr-2 ${
              apiConnected ? 'bg-green-600 dark:bg-green-400' : 'bg-red-600 dark:bg-red-400'
            }`}></div>
            <span>{apiConnected ? 'AI Model Connected' : 'Using Fallback Mode'}</span>
          </div>
        )}
      </div>

      {modelLoadError && (
        <div className="mb-4 p-3 bg-red-100 dark:bg-red-900 text-red-800 dark:text-red-200 rounded-md flex items-center">
          <AlertCircle className="mr-2 h-5 w-5" />
          <span>{modelLoadError}</span>
        </div>
      )}

      {/* Webcam and Canvas (Canvas is hidden) */}
      <div className="relative mb-6">
        <div className="aspect-video bg-gray-900 rounded-lg overflow-hidden">
          <video 
            ref={videoRef} 
            className="w-full h-full object-cover"
            autoPlay 
            muted 
            playsInline
          />
        </div>
        <canvas 
          ref={canvasRef} 
          className="hidden"
        />
        
        {!isCapturing && (
          <div className="absolute inset-0 flex items-center justify-center bg-black bg-opacity-70 rounded-lg">
            <div className="text-center p-4">
              <p className="text-white mb-4">Camera is currently off</p>
              <Button 
                onClick={startCapture}
                className="bg-gradient-to-r from-[#EC4899] to-[#8B5CF6] hover:opacity-90"
              >
                Start Camera
              </Button>
            </div>
          </div>
        )}
      </div>

      {/* Controls and Results */}
      <div className="space-y-4">
        {isCapturing && (
          <div className="flex space-x-4">
            <Button 
              onClick={captureFrame}
              className="flex-1 bg-gradient-to-r from-[#3B82F6] to-[#10B981]"
              disabled={isLoading}
            >
              {isLoading ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" /> 
                  Analyzing...
                </>
              ) : (
                'Detect Emotion'
              )}
            </Button>
            <Button 
              onClick={stopCapture}
              variant="outline"
              className={`border ${darkMode ? 'border-gray-600' : 'border-gray-300'}`}
            >
              Stop Camera
            </Button>
          </div>
        )}

        {emotion && (
          <div className={`p-4 rounded-lg border-2 border-green-500 ${darkMode ? 'bg-gray-700' : 'bg-green-50'} transition-all duration-500`}>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center space-x-3">
                <div className="text-4xl animate-pulse">{emotionEmoji(emotion)}</div>
                <div>
                  <div className={`text-lg font-medium ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
                    {emotion}
                  </div>
                  <div className="text-sm opacity-80">
                    Confidence: {Math.round(confidence * 100)}%
                  </div>
                </div>
              </div>
              <div className="h-8 w-8 rounded-full bg-gradient-to-br from-green-500 to-emerald-600 flex items-center justify-center animate-bounce">
                <span className="text-white text-xs font-bold">✓</span>
              </div>
            </div>
            
            {/* Additional detection details */}
            <div className="mt-3 space-y-1 text-sm opacity-80">
              <div>Source: {detectionSource === 'api' ? 'CNN Model (Server)' : detectionSource === 'fallback' ? 'Fallback System' : 'Unknown'}</div>
              {processingTime && <div>Processing time: {processingTime.toFixed(2)}s</div>}
              {facesDetected !== null && <div>Faces detected: {facesDetected}</div>}
              {lastAnalysisTime && <div>Analysis time: {lastAnalysisTime}</div>}
              {savedResultPath && (
                <div className="flex items-center space-x-2">
                  <span>Result saved on server:</span>
                  <code className={`px-1 py-0.5 text-xs rounded ${darkMode ? 'bg-gray-600' : 'bg-gray-200'}`}>
                    {savedResultPath}
                  </code>
                </div>
              )}
            </div>
            
            {/* Smart Consent Analysis Countdown */}
            {consentCountdown !== null && (
              <div className="mt-3 flex items-center space-x-2 text-sm text-purple-600 dark:text-purple-400">
                <div className="w-2 h-2 bg-purple-500 rounded-full animate-ping"></div>
                <span>🤖 Smart consent analysis in {consentCountdown} seconds...</span>
              </div>
            )}
            
            {/* Camera Status Indicator */}
            {isCapturing && (
              <div className="mt-3 flex items-center space-x-2 text-sm text-green-600 dark:text-green-400">
                <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                <span>Camera Active - Ready for next analysis</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Smart Consent Analysis Popup */}
      {showConsentPopup && currentEmotionForConsent && userId && (
        <SmartConsentPopup
          isVisible={showConsentPopup}
          darkMode={darkMode}
          userId={userId}
          emotionData={currentEmotionForConsent}
          onDecisionComplete={handleConsentDecisionComplete}
          onClose={handleConsentPopupClose}
        />
      )}
    </Card>
  );
};

export default EmotionDetection;
