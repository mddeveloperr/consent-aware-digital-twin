'use client';

import React, { useState, useEffect } from 'react';
import { Card } from '@/components/ui/card';
import { useToast } from '@/hooks/use-toast';
import { 
  Brain, 
  Shield, 
  Database, 
  Zap, 
  CheckCircle, 
  XCircle, 
  AlertTriangle,
  Loader2,
  Sparkles,
  Eye,
  Heart
} from 'lucide-react';

interface ConsentDecision {
  decision: 'grant' | 'revoke';
  confidence: number;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  recommendation: string;
  emotional_context: string;
  trust_score: number;
  stability_score?: number;
  trend?: number;
  reasoning: string;
}

interface SmartConsentPopupProps {
  isVisible: boolean;
  darkMode: boolean;
  userId: string;
  emotionData: {
    emotion: string;
    confidence: number;
    timestamp: string;
  };
  onDecisionComplete: (decision: ConsentDecision) => void;
  onClose: () => void;
}

const SmartConsentPopup: React.FC<SmartConsentPopupProps> = ({
  isVisible,
  darkMode,
  userId,
  emotionData,
  onDecisionComplete,
  onClose
}) => {
  const [analysisStage, setAnalysisStage] = useState<'analyzing' | 'complete' | 'error'>('analyzing');
  const [currentStep, setCurrentStep] = useState(0);
  const [decision, setDecision] = useState<ConsentDecision | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { toast } = useToast();
  const [blockchainLogging, setBlockchainLogging] = useState(false);

  const analysisSteps = [
    {
      id: 'emotion_analysis',
      title: 'Analyzing Emotional State',
      description: `Processing ${emotionData.emotion} emotion with ${Math.round(emotionData.confidence * 100)}% confidence`,
      icon: <Brain className="w-6 h-6" />,
      color: 'text-purple-500',
      bgColor: 'bg-purple-100 dark:bg-purple-900/30',
      duration: 1200
    },
    {
      id: 'data_consistency',
      title: 'Checking Data Integrity',
      description: 'Verifying twin database vs actual database consistency',
      icon: <Database className="w-6 h-6" />,
      color: 'text-blue-500',
      bgColor: 'bg-blue-100 dark:bg-blue-900/30',
      duration: 1000
    },
    {
      id: 'trust_calculation',
      title: 'Computing Trust Score',
      description: 'Analyzing emotional patterns and behavioral history',
      icon: <Shield className="w-6 h-6" />,
      color: 'text-green-500',
      bgColor: 'bg-green-100 dark:bg-green-900/30',
      duration: 800
    },
    {
      id: 'final_decision',
      title: 'Making Smart Decision',
      description: 'AI-powered consent recommendation based on comprehensive analysis',
      icon: <Zap className="w-6 h-6" />,
      color: 'text-yellow-500',
      bgColor: 'bg-yellow-100 dark:bg-yellow-900/30',
      duration: 1000
    }
  ];

  useEffect(() => {
    if (isVisible) {
      startAnalysis();
    }
  }, [isVisible]);

  const startAnalysis = async () => {
    try {
      setAnalysisStage('analyzing');
      setCurrentStep(0);
      setError(null);

      // Animate through analysis steps
      for (let i = 0; i < analysisSteps.length; i++) {
        setCurrentStep(i);
        await new Promise(resolve => setTimeout(resolve, analysisSteps[i].duration));
      }

      // Call the Smart Consent Analyzer API
      const response = await fetch(`${import.meta.env.VITE_API_URL || 'http://localhost:5002'}/api/consent/analyze`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          user_id: userId,
          emotion_data: {
            emotion: emotionData.emotion,
            confidence: emotionData.confidence,
            timestamp: emotionData.timestamp,
            source: 'frontend_emotion_detection'
          },
          requester: 'smart_consent_popup'
        }),
      });

      if (!response.ok) {
        throw new Error(`Analysis failed: ${response.statusText}`);
      }

      const result = await response.json();
      
      // Check for successful response with correct structure
      if (result.status === 'success' && result.data) {
        const analysisData = result.data;
        setDecision(analysisData);
        setAnalysisStage('complete');
        
        // Log every decision (grant and revoke) without blocking the UI
        logToBlockchain(analysisData);
        
        // Show result for 3 seconds then auto-close
        setTimeout(() => {
          onDecisionComplete(analysisData);
          setTimeout(onClose, 500); // Small delay for smooth transition
        }, 3000);
      } else {
        throw new Error(result.error || 'Analysis failed');
      }

    } catch (error) {
      console.error('Smart consent analysis failed:', error);
      setError(error instanceof Error ? error.message : 'Analysis failed');
      setAnalysisStage('error');
      
      // Auto-close on error after 2 seconds
      setTimeout(() => {
        onClose();
      }, 2000);
    }
  };

  const logToBlockchain = async (analysisData: ConsentDecision) => {
    try {
      setBlockchainLogging(true);
      
      // Show blockchain logging toast
      toast({
        title: "🔗 Blockchain Logging",
        description: "Uploading consent to blockchain...",
        duration: 5000,
      });

      const response = await fetch(`${import.meta.env.VITE_API_URL || 'http://localhost:5002'}/api/blockchain/log`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          user_id: userId,
          decision: analysisData.decision,
          emotion_data: {
            emotion: emotionData.emotion,
            confidence: emotionData.confidence,
            timestamp: emotionData.timestamp
          },
          ai_confidence: analysisData.confidence,
          requester: 'smart_consent_popup'
        }),
      });

      if (response.ok) {
        const result = await response.json();
        if (result.status === 'success' && result.data) {
          // Show success toast with transaction hash
          toast({
            title: result.data.simulated ? "Simulated (no blockchain connection)" : "✅ Blockchain Success",
            description: `Transaction: ${result.data.blockchain_tx_hash?.substring(0, 10)}...`,
            duration: 8000,
          });
        } else {
          throw new Error(result.error || 'Blockchain logging failed');
        }
      } else {
        throw new Error(`Blockchain API error: ${response.statusText}`);
      }

    } catch (error) {
      console.error('Blockchain logging failed:', error);
      // Show error toast but don't block the UI
      toast({
        title: "⚠️ Blockchain Warning",
        description: "Failed to log to blockchain. Consent decision still recorded.",
        duration: 5000,
        variant: "destructive"
      });
    } finally {
      setBlockchainLogging(false);
    }
  };

  const getDecisionEmoji = (decision: string) => {
    return decision === 'grant' ? '✅' : '❌';
  };

  const getDecisionIcon = (decision: string) => {
    return decision === 'grant' ? (
      <CheckCircle className="w-12 h-12 text-green-500" />
    ) : (
      <XCircle className="w-12 h-12 text-red-500" />
    );
  };

  const getDecisionColor = (decision: string) => {
    return decision === 'grant' 
      ? 'from-green-500 to-emerald-600' 
      : 'from-red-500 to-rose-600';
  };

  const getRiskLevelColor = (riskLevel: string) => {
    switch (riskLevel) {
      case 'low': return 'text-green-600';
      case 'medium': return 'text-yellow-600';
      case 'high': return 'text-orange-600';
      case 'critical': return 'text-red-600';
      default: return 'text-gray-600';
    }
  };

  if (!isVisible) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-md">
      <Card className={`w-full max-w-2xl mx-4 p-8 transform transition-all duration-500 scale-105 shadow-2xl ${
        darkMode ? 'bg-gray-900 border-gray-700' : 'bg-white border-gray-200'
      }`}>
        
        {/* Header */}
        <div className="text-center mb-8">
          <div className="flex items-center justify-center space-x-3 mb-3">
            <Sparkles className="w-8 h-8 text-purple-500 animate-pulse" />
            <h2 className={`text-3xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
              Smart Consent Analyzer
            </h2>
            <Eye className="w-8 h-8 text-blue-500 animate-pulse" />
          </div>
          <p className={`text-lg ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            AI-powered emotion-based consent analysis
          </p>
        </div>

        {/* Analyzing Stage */}
        {analysisStage === 'analyzing' && (
          <div className="space-y-6">
            {/* Current Emotion Display */}
            <div className={`p-6 rounded-xl border-2 border-dashed ${
              darkMode ? 'border-gray-700 bg-gray-800' : 'border-gray-300 bg-gray-50'
            }`}>
              <div className="flex items-center justify-center space-x-4">
                <Heart className="w-8 h-8 text-red-500 animate-pulse" />
                <div className="text-center">
                  <div className={`text-2xl font-bold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    {emotionData.emotion}
                  </div>
                  <div className={`text-lg ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                    {Math.round(emotionData.confidence * 100)}% confidence
                  </div>
                </div>
              </div>
            </div>

            {/* Analysis Steps */}
            <div className="space-y-4">
              {analysisSteps.map((step, index) => (
                <div key={step.id} className={`flex items-center space-x-4 p-4 rounded-xl transition-all duration-300 ${
                  index === currentStep 
                    ? step.bgColor
                    : darkMode ? 'bg-gray-800' : 'bg-gray-50'
                }`}>
                  <div className={`flex-shrink-0 ${
                    index === currentStep ? step.color : 'text-gray-400'
                  }`}>
                    {index === currentStep ? (
                      <Loader2 className="w-8 h-8 animate-spin" />
                    ) : index < currentStep ? (
                      <CheckCircle className="w-8 h-8 text-green-500" />
                    ) : (
                      <div className="w-8 h-8 flex items-center justify-center">
                        {step.icon}
                      </div>
                    )}
                  </div>
                  <div className="flex-1">
                    <div className={`font-semibold text-lg ${
                      index === currentStep 
                        ? (darkMode ? 'text-white' : 'text-gray-900')
                        : 'text-gray-500'
                    }`}>
                      {step.title}
                    </div>
                    {index === currentStep && (
                      <div className={`text-sm mt-1 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                        {step.description}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>

            {/* Loading Progress */}
            <div className="mt-4">
              <div className={`w-full bg-gray-200 rounded-full h-2 ${darkMode ? 'bg-gray-700' : ''}`}>
                <div 
                  className="bg-gradient-to-r from-purple-500 to-blue-500 h-2 rounded-full transition-all duration-300"
                  style={{ width: `${((currentStep + 1) / analysisSteps.length) * 100}%` }}
                ></div>
              </div>
              <div className={`text-center text-xs mt-2 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                Step {currentStep + 1} of {analysisSteps.length}
              </div>
            </div>
          </div>
        )}

        {/* Complete Stage */}
        {analysisStage === 'complete' && decision && (
          <div className="text-center space-y-6">
            {/* Decision Icon with Animation */}
            <div className="flex justify-center">
              <div className={`relative animate-bounce`}>
                <div className="w-20 h-20 flex items-center justify-center">
                  {decision.decision === 'grant' ? (
                    <CheckCircle className="w-20 h-20 text-green-500" />
                  ) : (
                    <XCircle className="w-20 h-20 text-red-500" />
                  )}
                </div>
                <div className="absolute -top-3 -right-3 text-4xl animate-pulse">
                  {getDecisionEmoji(decision.decision)}
                </div>
              </div>
            </div>

            {/* Decision Title */}
            <div>
              <h3 className={`text-4xl font-bold mb-4 bg-gradient-to-r ${getDecisionColor(decision.decision)} bg-clip-text text-transparent`}>
                Consent {decision.decision.toUpperCase()}
              </h3>
              <div className={`inline-flex items-center px-6 py-3 rounded-full text-lg font-bold ${
                decision.decision === 'grant' 
                  ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
                  : 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400'
              }`}>
                {decision.decision === 'grant' ? '✅ Approved' : '❌ Denied'}
              </div>
            </div>

            {/* Decision Details */}
            <div className="space-y-5">
              <div className={`text-base p-5 rounded-xl ${darkMode ? 'bg-gray-800' : 'bg-gray-50'}`}>
                <div className={`font-semibold mb-2 text-lg ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  Recommendation:
                </div>
                <div className={`text-base ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                  {decision.recommendation}
                </div>
              </div>

              {/* Stats */}
              <div className="grid grid-cols-2 gap-4">
                <div className={`p-5 rounded-xl ${darkMode ? 'bg-gray-800' : 'bg-gray-50'}`}>
                  <div className={`font-semibold text-lg ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    Confidence
                  </div>
                  <div className="text-blue-600 font-bold text-2xl">
                    {Math.round(decision.confidence * 100)}%
                  </div>
                </div>
                <div className={`p-5 rounded-xl ${darkMode ? 'bg-gray-800' : 'bg-gray-50'}`}>
                  <div className={`font-semibold text-lg ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    Risk Level
                  </div>
                  <div className={`font-bold text-2xl capitalize ${getRiskLevelColor(decision.risk_level)}`}>
                    {decision.risk_level}
                  </div>
                </div>
              </div>

              <div className={`p-5 rounded-xl ${darkMode ? 'bg-gray-800' : 'bg-gray-50'}`}>
                <div className={`font-semibold mb-3 text-lg ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  Trust Score
                </div>
                <div className="flex items-center space-x-3">
                  <div className={`w-full bg-gray-200 rounded-full h-4 ${darkMode ? 'bg-gray-700' : ''}`}>
                    <div 
                      className={`h-4 rounded-full transition-all duration-300 ${
                        decision.trust_score > 0.7 ? 'bg-green-500' :
                        decision.trust_score > 0.4 ? 'bg-yellow-500' : 'bg-red-500'
                      }`}
                      style={{ width: `${decision.trust_score * 100}%` }}
                    ></div>
                  </div>
                  <span className="text-lg font-bold">
                    {Math.round(decision.trust_score * 100)}%
                  </span>
                </div>
                <div className={`mt-3 text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                  Stability: {decision.stability_score?.toFixed(2) ?? '–'} | Trend: {decision.trend?.toFixed(2) ?? '–'}/min
                </div>
              </div>
            </div>

            {/* Auto-close indicator */}
            <div className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-400'}`}>
              Closing automatically in a moment...
            </div>
          </div>
        )}

        {/* Error Stage */}
        {analysisStage === 'error' && (
          <div className="text-center space-y-4">
            <AlertTriangle className="w-12 h-12 text-red-500 mx-auto animate-pulse" />
            <div>
              <h3 className="text-lg font-semibold text-red-600 mb-2">
                Analysis Failed
              </h3>
              <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                {error || 'Something went wrong during the analysis'}
              </p>
            </div>
            <div className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-400'}`}>
              Closing automatically...
            </div>
          </div>
        )}
      </Card>
    </div>
  );
};

export default SmartConsentPopup;
