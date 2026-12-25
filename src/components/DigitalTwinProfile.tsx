'use client';

import { toEmotion } from '@/lib/emotions';
import React, { useState, useEffect } from 'react';
import { Card } from '@/components/ui/card';
import { User, Clock, Check, TrendingUp, Loader2 } from 'lucide-react';
import { webSocketService, EmotionUpdate, ConsentUpdate } from '../services/webSocketService';
import { fetchConsentData, fetchEmotionHistory } from '../services/emotionDataService';
import TwinSyncStatus from './TwinSyncStatus';

interface DigitalTwinProfileProps {
  darkMode: boolean;
  lastDetectedEmotion?: {emotion: string, confidence: number} | null;
  userId?: string;
}

interface ProfileData {
  fullName: string;
  userId: string;
  lastLogin: string;
  averageMood: string;
  moodScore: number;
  activeConsents: number;
  revokedConsents: number;
  dataSharedApps: number;
  currentEmotion?: string;
  currentEmotionConfidence?: number;
}

const DigitalTwinProfile: React.FC<DigitalTwinProfileProps> = ({ darkMode, lastDetectedEmotion, userId }) => {
  const [profileData, setProfileData] = useState<ProfileData>({
    fullName: userId || 'Anonymous User',
    userId: userId || 'DT-2024-ANON',
    lastLogin: new Date().toISOString(), // Use ISO string for consistent parsing
    averageMood: 'Neutral',
    moodScore: 0.5,
    activeConsents: 0,
    revokedConsents: 0,
    dataSharedApps: 0
  });
  
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Calculate mood from emotion history
  const calculateMoodFromEmotions = (emotions: any[]) => {
    console.log('🎭 Calculating mood from emotions:', emotions.length, 'emotions');
    console.log('🎭 Emotions for mood calculation:', emotions.map(e => `${e.emotion} (${Math.round(e.confidence * 100)}%)`));
    
    if (emotions.length === 0) {
      console.log('🎭 No emotions found, defaulting to Neutral');
      return { averageMood: 'Neutral', moodScore: 0.5 };
    }

    let totalPositive = 0;
    let totalNegative = 0;
    let totalNeutral = 0;

    emotions.forEach(emotion => {
      const emotionName = toEmotion(emotion.emotion) ?? '';
      if (['happiness', 'surprise'].includes(emotionName)) {
        totalPositive += emotion.confidence;
        console.log(`🎭 ➕ Positive: ${emotion.emotion} (${emotion.confidence}) - Total positive now: ${totalPositive}`);
      } else if (['sadness', 'anger', 'fear'].includes(emotionName)) {
        totalNegative += emotion.confidence;
        console.log(`🎭 ➖ Negative: ${emotion.emotion} (${emotion.confidence}) - Total negative now: ${totalNegative}`);
      } else {
        totalNeutral += emotion.confidence;
        console.log(`🎭 ⚪ Neutral: ${emotion.emotion} (${emotion.confidence}) - Total neutral now: ${totalNeutral}`);
      }
    });

    const total = totalPositive + totalNegative + totalNeutral;
    if (total === 0) {
      console.log('🎭 Total confidence is 0, defaulting to Neutral');
      return { averageMood: 'Neutral', moodScore: 0.5 };
    }

    const positiveRatio = totalPositive / total;
    const negativeRatio = totalNegative / total;
    const neutralRatio = totalNeutral / total;

    console.log('🎭 Mood calculation results:');
    console.log(`   Total Positive: ${totalPositive.toFixed(3)}`);
    console.log(`   Total Negative: ${totalNegative.toFixed(3)}`);
    console.log(`   Total Neutral: ${totalNeutral.toFixed(3)}`);
    console.log(`   Total: ${total.toFixed(3)}`);
    console.log(`   Positive Ratio: ${positiveRatio.toFixed(3)} (${Math.round(positiveRatio * 100)}%)`);
    console.log(`   Negative Ratio: ${negativeRatio.toFixed(3)} (${Math.round(negativeRatio * 100)}%)`);
    console.log(`   Neutral Ratio: ${neutralRatio.toFixed(3)} (${Math.round(neutralRatio * 100)}%)`);

    let averageMood = 'Neutral';
    let moodScore = 0.5;

    if (positiveRatio > negativeRatio && positiveRatio > 0.4) {
      averageMood = 'Positive';
      moodScore = Math.min(0.6 + (positiveRatio * 0.4), 1.0);
      console.log(`🎭 ✅ Result: ${averageMood} (${Math.round(moodScore * 100)}%) - Positive dominates`);
    } else if (negativeRatio > positiveRatio && negativeRatio > 0.4) {
      averageMood = 'Negative';
      moodScore = Math.max(0.4 - (negativeRatio * 0.4), 0.0);
      console.log(`🎭 ❌ Result: ${averageMood} (${Math.round(moodScore * 100)}%) - Negative dominates`);
    } else {
      averageMood = 'Neutral';
      moodScore = 0.5;
      console.log(`🎭 ⚪ Result: ${averageMood} (${Math.round(moodScore * 100)}%) - Balanced or insufficient data`);
    }

    return { averageMood, moodScore };
  };

  // Load initial profile data
  useEffect(() => {
    const loadProfileData = async () => {
      if (!userId) {
        setLoading(false);
        return;
      }

      try {
        setLoading(true);
        setError(null);

        console.log('Loading profile data for user:', userId);

        // Load emotion history to calculate mood
        const emotionHistory = await fetchEmotionHistory(userId, 20);
        const { averageMood, moodScore } = calculateMoodFromEmotions(emotionHistory.emotions);

        // Load consent data
        let activeConsents = 0;
        let revokedConsents = 0;
        let dataSharedApps = 0;

        try {
          const consentData = await fetchConsentData(userId);
          console.log('Consent data:', consentData);
          
          if (consentData && consentData.consents) {
            activeConsents = consentData.consents.filter((c: any) => c.is_active).length;
            revokedConsents = consentData.consents.filter((c: any) => !c.is_active).length;
            dataSharedApps = consentData.total_apps || 0;
          }
        } catch (consentError) {
          console.warn('Failed to load consent data:', consentError);
          // Continue with default values
        }

        // Get latest emotion if available
        let currentEmotion = undefined;
        let currentEmotionConfidence = undefined;
        if (emotionHistory.emotions.length > 0) {
          const latest = emotionHistory.emotions[0];
          currentEmotion = latest.emotion;
          currentEmotionConfidence = latest.confidence;
        }

        setProfileData({
          fullName: userId,
          userId: `DT-2024-${userId.toUpperCase()}`,
          lastLogin: new Date().toISOString(), // Use ISO string for consistent parsing
          averageMood,
          moodScore,
          activeConsents,
          revokedConsents,
          dataSharedApps,
          currentEmotion,
          currentEmotionConfidence
        });

      } catch (err) {
        console.error('Error loading profile data:', err);
        setError('Failed to load profile data');
      } finally {
        setLoading(false);
      }
    };

    loadProfileData();
  }, [userId]);

  // WebSocket real-time emotion updates
  useEffect(() => {
    if (!userId) return;

    const handleTwinUpdate = (twinData: any) => {
      console.log('DigitalTwinProfile received real-time twin update:', twinData);
      
      // Only handle emotion updates
      if (twinData.update_type !== 'emotion') {
        return;
      }
      
      setProfileData(prev => {
        // Update current emotion
        const updated = {
          ...prev,
          currentEmotion: twinData.emotion,
          currentEmotionConfidence: twinData.confidence,
          lastLogin: new Date().toLocaleString()
        };

        // Adjust mood score based on new emotion
        const emotionName = toEmotion(twinData.emotion) ?? '';
        let moodAdjustment = 0;

        if (['happiness', 'surprise'].includes(emotionName)) {
          moodAdjustment = 0.05;
          updated.averageMood = 'Positive';
        } else if (['sadness', 'anger', 'fear'].includes(emotionName)) {
          moodAdjustment = -0.05;
          updated.averageMood = 'Negative';
        } else {
          moodAdjustment = 0;
          updated.averageMood = 'Neutral';
        }

        updated.moodScore = Math.max(0, Math.min(1, prev.moodScore + moodAdjustment));

        return updated;
      });
    };

    const handleConsentUpdate = (consentData: ConsentUpdate) => {
      console.log('DigitalTwinProfile received real-time consent update:', consentData);
      
      setProfileData(prev => ({
        ...prev,
        activeConsents: consentData.status === 'granted' ? prev.activeConsents + 1 : Math.max(0, prev.activeConsents - 1),
        revokedConsents: consentData.status === 'revoked' ? prev.revokedConsents + 1 : prev.revokedConsents
      }));
    };

    // Set up WebSocket listeners
    webSocketService.onTwinUpdate = handleTwinUpdate;
    webSocketService.onConsentUpdate = handleConsentUpdate;

    // Cleanup
    return () => {
      webSocketService.onTwinUpdate = undefined;
      webSocketService.onConsentUpdate = undefined;
    };
  }, [userId]);

  // Update the profile when a new emotion is detected (fallback for prop updates)
  useEffect(() => {
    if (lastDetectedEmotion && userId) {
      console.log('DigitalTwinProfile received prop update:', lastDetectedEmotion);
      
      setProfileData(prev => ({
        ...prev,
        currentEmotion: lastDetectedEmotion.emotion,
        currentEmotionConfidence: lastDetectedEmotion.confidence,
        lastLogin: new Date().toLocaleString()
      }));
    }
  }, [lastDetectedEmotion, userId]);

  const getMoodColor = (score: number) => {
    if (score >= 0.8) return 'text-[#10B981]';
    if (score >= 0.6) return 'text-[#22D3EE]';
    if (score >= 0.4) return 'text-[#3B82F6]';
    return 'text-[#EF4444]';
  };

  const getMoodEmoji = (score: number) => {
    if (score >= 0.8) return '😊';
    if (score >= 0.6) return '😌';
    if (score >= 0.4) return '😐';
    return '😟';
  };

  if (!userId) {
    return (
      <Card className={`p-6 transition-all duration-300 hover:shadow-lg ${
        darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-[#E5E7EB]'
      }`}>
        <div className="flex items-center justify-center h-32">
          <div className={`text-center ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
            <User className="w-8 h-8 mx-auto mb-2 opacity-50" />
            <p className="text-sm">Please log in to view your Digital Twin profile</p>
          </div>
        </div>
      </Card>
    );
  }

  return (
    <Card className={`p-6 transition-all duration-300 hover:shadow-lg ${
      darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-[#E5E7EB]'
    }`}>
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 bg-gradient-to-br from-[#22D3EE] to-[#3B82F6] rounded-lg flex items-center justify-center">
            <User className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
              Digital Twin Profile
            </h2>
            <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
              Identity & live mood analytics
            </p>
          </div>
        </div>
        <div className="text-4xl animate-pulse">
          {loading ? '⏳' : getMoodEmoji(profileData.moodScore)}
        </div>
        {loading && (
          <Loader2 className="w-4 h-4 animate-spin text-blue-500 ml-2" />
        )}
      </div>

      {error && (
        <div className={`p-3 rounded-lg mb-4 ${
          darkMode ? 'bg-red-900 text-red-200' : 'bg-red-50 text-red-800'
        }`}>
          <p className="text-sm">{error}</p>
        </div>
      )}

      {/* Profile Information */}
      <div className="space-y-4 mb-6">
        <div className="flex justify-between items-center">
          <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
            Full Name
          </span>
          <span className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
            {profileData.fullName}
          </span>
        </div>
        
        <div className="flex justify-between items-center">
          <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
            User ID
          </span>
          <span className={`text-xs font-mono ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'} bg-gray-100 dark:bg-gray-700 px-2 py-1 rounded`}>
            {profileData.userId}
          </span>
        </div>

        <div className="flex justify-between items-center">
          <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
            Last Login
          </span>
          <div className="flex items-center space-x-1">
            <Clock className="w-3 h-3" />
            <span className={`text-sm ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
              {(() => {
                try {
                  const date = new Date(profileData.lastLogin);
                  return isNaN(date.getTime()) ? 'Just now' : date.toLocaleTimeString();
                } catch {
                  return 'Just now';
                }
              })()}
            </span>
          </div>
        </div>
        
        {(profileData.currentEmotion || lastDetectedEmotion) && (
          <div className="flex justify-between items-center">
            <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
              Current Emotion
            </span>
            <span className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
              {profileData.currentEmotion || lastDetectedEmotion?.emotion} ({Math.round((profileData.currentEmotionConfidence || lastDetectedEmotion?.confidence || 0) * 100)}%)
            </span>
          </div>
        )}
      </div>

      {/* Mood Analytics */}
      <div className={`p-4 rounded-lg mb-4 ${
        darkMode ? 'bg-gray-700' : 'bg-gradient-to-r from-blue-50 to-cyan-50'
      }`}>
        <div className="flex items-center justify-between mb-2">
          <span className={`text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#1F2937]'}`}>
            Average Mood Trend
          </span>
          <TrendingUp className="w-4 h-4 text-[#10B981]" />
        </div>
        <div className="flex items-center space-x-3">
          <div className="flex-1">
            <div className={`text-lg font-bold ${getMoodColor(profileData.moodScore)}`}>
              {profileData.averageMood}
            </div>
            <div className="w-full bg-gray-200 dark:bg-gray-600 rounded-full h-2 mt-1">
              <div
                className="bg-gradient-to-r from-[#10B981] to-[#22D3EE] h-2 rounded-full transition-all duration-500"
                style={{ width: `${profileData.moodScore * 100}%` }}
              ></div>
            </div>
          </div>
          <div className={`text-sm font-medium ${getMoodColor(profileData.moodScore)}`}>
            {Math.round(profileData.moodScore * 100)}%
          </div>
        </div>
      </div>

      {/* Consent Summary */}
      <div className="grid grid-cols-3 gap-3 mb-4">
        <div className={`text-center p-3 rounded-lg ${
          darkMode ? 'bg-gray-700' : 'bg-[#F9FAFB]'
        }`}>
          <div className="text-lg font-bold text-[#10B981]">
            {loading ? '...' : profileData.activeConsents}
          </div>
          <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
            Active Consents
          </div>
        </div>
        
        <div className={`text-center p-3 rounded-lg ${
          darkMode ? 'bg-gray-700' : 'bg-[#F9FAFB]'
        }`}>
          <div className="text-lg font-bold text-[#EF4444]">
            {loading ? '...' : profileData.revokedConsents}
          </div>
          <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
            Revoked
          </div>
        </div>

        <div className={`text-center p-3 rounded-lg ${
          darkMode ? 'bg-gray-700' : 'bg-[#F9FAFB]'
        }`}>
          <div className="text-lg font-bold text-[#3B82F6]">
            {loading ? '...' : profileData.dataSharedApps}
          </div>
          <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
            Connected Apps
          </div>
        </div>
      </div>

      {/* Twin Synchronization Status */}
      <TwinSyncStatus 
        userId={userId} 
        darkMode={darkMode}
        className="mt-4"
      />
    </Card>
  );
};

export default DigitalTwinProfile;
