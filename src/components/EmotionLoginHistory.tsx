'use client';

import { EMOTIONS, EMOTION_COLOR, Emotion, emotionEmoji, toEmotion } from '@/lib/emotions';
import React, { useEffect, useState } from 'react';
import { Card } from '@/components/ui/card';
import { Clock, User, Loader2 } from 'lucide-react';
import { webSocketService, EmotionUpdate } from '../services/webSocketService';
import { fetchEmotionHistory, EmotionRecord } from '../services/emotionDataService';

interface LoginEntry {
  id: string;
  timestamp: string;
  device: string;
  location: string;
  emotion: string;
  confidence: number;
  emoji: string;
  source?: string;
}

interface EmotionLoginHistoryProps {
  darkMode: boolean;
  lastDetectedEmotion?: {emotion: string, confidence: number} | null;
  userId?: string;
}

const label = (e: Emotion) => e.charAt(0).toUpperCase() + e.slice(1);
const EMPTY_STATS = EMOTIONS.map((e) => ({ emotion: label(e), count: 0, color: EMOTION_COLOR[e] }));

const EmotionLoginHistory: React.FC<EmotionLoginHistoryProps> = ({ darkMode, lastDetectedEmotion, userId }) => {
  const [loginHistory, setLoginHistory] = useState<LoginEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [emotionStats, setEmotionStats] = useState(EMPTY_STATS);

  // Convert database emotion records to login entries
  const convertEmotionToLoginEntry = (emotion: EmotionRecord): LoginEntry => {
    // Handle different timestamp formats and ensure we get a valid date
    let timestamp: Date;
    
    try {
      if (emotion.timestamp) {
        timestamp = new Date(emotion.timestamp);
        // Check if the parsed date is valid
        if (isNaN(timestamp.getTime())) {
          console.warn('Invalid timestamp received:', emotion.timestamp);
          timestamp = new Date(); // Use current time as fallback
        }
      } else {
        console.warn('No timestamp provided for emotion:', emotion);
        timestamp = new Date(); // Use current time as fallback
      }
    } catch (error) {
      console.error('Error parsing timestamp:', emotion.timestamp, error);
      timestamp = new Date(); // Use current time as fallback
    }
    
    const formattedDate = timestamp.toLocaleString('en-US', {
      month: 'short',
      day: 'numeric', 
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    });
    
    console.log('Converted timestamp:', emotion.timestamp, '->', formattedDate);
    
    // Determine device based on source, but avoid showing duplicate sources
    const getDeviceInfo = (source: string) => {
      switch (source) {
        case 'api':
        case 'model':
          return { device: 'Web Application', sourceLabel: 'api' };
        case 'real_time_update':
        case 'real_time_detection':
        case 'websocket':
          return { device: 'Emotion Detection System', sourceLabel: 'CNN Trained Model' };
        default:
          return { device: 'Emotion Detection System', sourceLabel: source || 'unknown' };
      }
    };
    
    const deviceInfo = getDeviceInfo(emotion.source || 'unknown');
    
    return {
      id: emotion._id,
      timestamp: formattedDate,
      device: deviceInfo.device,
      location: 'Current Location',
      emotion: emotion.emotion,
      confidence: emotion.confidence,
      emoji: emotionEmoji(emotion.emotion),
      source: deviceInfo.sourceLabel
    };
  };

  // Calculate emotion statistics
  const updateEmotionStats = (emotions: EmotionRecord[]) => {
    console.log('🔢 Calculating emotion statistics from', emotions.length, 'emotions');
    
    if (emotions.length === 0) {
      console.log('� No emotions to process, setting empty stats');
      setEmotionStats(EMPTY_STATS);
      return;
    }
    
    console.log('�📋 Emotions being counted:', emotions.map(e => `${e.emotion} (${Math.round(e.confidence * 100)}%) at ${e.timestamp} [${e.source}]`));
    
    const stats = Object.fromEntries(EMOTIONS.map((e) => [e, 0])) as Record<Emotion, number>;
    emotions.forEach((record) => {
      const name = toEmotion(record.emotion);
      if (name) stats[name]++;
      else console.warn('Unknown emotion type:', record.emotion);
    });

    setEmotionStats(EMOTIONS.map((e) => ({ emotion: label(e), count: stats[e], color: EMOTION_COLOR[e] })));
  };

  // Load initial emotion history from database
  useEffect(() => {
    const loadEmotionHistory = async () => {
      if (!userId) {
        setLoading(false);
        return;
      }

      try {
        setLoading(true);
        setError(null);

        console.log('Loading emotion history for user:', userId);
        
        // Fetch recent 20 emotions for display in the list
        const historyData = await fetchEmotionHistory(userId, 20);
        console.log('Fetched emotion history (for display):', historyData);

        // Fetch more emotions (last 100) for accurate statistics
        const statsData = await fetchEmotionHistory(userId, 100);
        console.log('Fetched emotion stats data (for statistics):', statsData);

        // Process display data (20 emotions)
        if (historyData.success && historyData.emotions && historyData.emotions.length > 0) {
          console.log('🔍 Raw database emotions (display):', historyData.emotions.map(e => ({
            emotion: e.emotion,
            confidence: e.confidence,
            timestamp: e.timestamp,
            source: e.source
          })));

          // Filter out duplicates from database results first (for display)
          const uniqueDisplayEmotions = historyData.emotions.filter((emotion, index, array) => {
            // Check if this exact emotion appears earlier in the array
            const isDuplicate = array.slice(0, index).some(prevEmotion => {
              const timeDiff = Math.abs(new Date(emotion.timestamp).getTime() - new Date(prevEmotion.timestamp).getTime());
              const confidenceDiff = Math.abs(emotion.confidence - prevEmotion.confidence);
              const isSameEmotion = emotion.emotion === prevEmotion.emotion;
              const isSameConfidence = confidenceDiff < 0.005; // Allow for slight floating point differences
              const isWithinTimeWindow = timeDiff < 3000; // Within 3 seconds
              
              if (isSameEmotion && isSameConfidence && isWithinTimeWindow) {
                console.log(`🚫 Display duplicate detected:`, {
                  current: `${emotion.emotion} (${Math.round(emotion.confidence * 100)}%) at ${emotion.timestamp} [${emotion.source}]`,
                  previous: `${prevEmotion.emotion} (${Math.round(prevEmotion.confidence * 100)}%) at ${prevEmotion.timestamp} [${prevEmotion.source}]`,
                  timeDiff: timeDiff + 'ms',
                  confidenceDiff: confidenceDiff
                });
                return true;
              }
              return false;
            });
            
            return !isDuplicate; // Keep only non-duplicates
          });
          
          console.log(`🔍 Display: Filtered duplicates: ${historyData.emotions.length} → ${uniqueDisplayEmotions.length} emotions`);
          
          const entries = uniqueDisplayEmotions.map(convertEmotionToLoginEntry);
          setLoginHistory(entries);
        } else {
          // No emotions found, use empty state
          setLoginHistory([]);
        }

        // Process statistics data (100 emotions) - separate from display data
        if (statsData.success && statsData.emotions && statsData.emotions.length > 0) {
          console.log('🔍 Raw database emotions (stats):', statsData.emotions.length, 'emotions');

          // Filter out duplicates from statistics data
          const uniqueStatsEmotions = statsData.emotions.filter((emotion, index, array) => {
            // Check if this exact emotion appears earlier in the array
            const isDuplicate = array.slice(0, index).some(prevEmotion => {
              const timeDiff = Math.abs(new Date(emotion.timestamp).getTime() - new Date(prevEmotion.timestamp).getTime());
              const confidenceDiff = Math.abs(emotion.confidence - prevEmotion.confidence);
              const isSameEmotion = emotion.emotion === prevEmotion.emotion;
              const isSameConfidence = confidenceDiff < 0.005; // Allow for slight floating point differences
              const isWithinTimeWindow = timeDiff < 3000; // Within 3 seconds
              
              return isSameEmotion && isSameConfidence && isWithinTimeWindow;
            });
            
            return !isDuplicate; // Keep only non-duplicates
          });
          
          console.log(`📊 Stats: Filtered duplicates: ${statsData.emotions.length} → ${uniqueStatsEmotions.length} emotions`);
          console.log('📊 Using 100 emotions for accurate statistics calculation');
          updateEmotionStats(uniqueStatsEmotions);
        } else {
          // No emotions for stats, use empty stats
          updateEmotionStats([]);
        }
      } catch (err) {
        console.error('Error loading emotion history:', err);
        setError('Failed to load emotion history');
        setLoginHistory([]);
      } finally {
        setLoading(false);
      }
    };

    loadEmotionHistory();
  }, [userId]);

  // WebSocket connection setup for real-time updates
  useEffect(() => {
    if (!userId) return;

    // Connect to WebSocket for this user
    webSocketService.connect(userId);

    const handleEmotionUpdate = (emotionData: EmotionUpdate) => {
      console.log('EmotionLoginHistory received real-time emotion update:', emotionData);
      
      // Create new emotion record from WebSocket data
      const newEmotionRecord: EmotionRecord = {
        _id: `ws_${Date.now()}`,
        user_id: userId,
        emotion: emotionData.emotion,
        confidence: emotionData.confidence,
        timestamp: emotionData.timestamp,
        source: 'real_time_update',
        context: emotionData.context || 'real_time_detection'
      };

      // Convert to login entry
      const newEntry = convertEmotionToLoginEntry(newEmotionRecord);

      // Check for duplicate entries (same emotion, confidence, within reasonable time window)
      // This catches duplicates from different sources (api vs websocket) with same data
      const isDuplicate = loginHistory.some(entry => {
        const timeDiff = Math.abs(new Date(newEntry.timestamp).getTime() - new Date(entry.timestamp).getTime());
        const confidenceDiff = Math.abs(entry.confidence - newEntry.confidence);
        return entry.emotion === newEntry.emotion && 
               confidenceDiff < 0.005 && // Same confidence (within 0.5%)
               timeDiff < 5000; // Within 5 seconds
      });

      if (isDuplicate) {
        console.log('🚫 Duplicate emotion detected via WebSocket, skipping update');
        console.log('New entry:', {
          emotion: newEntry.emotion,
          confidence: newEntry.confidence,
          timestamp: newEntry.timestamp,
          source: newEntry.source
        });
        return;
      }

      // Add to the top of the list
      setLoginHistory(prev => {
        const updated = [newEntry, ...prev.slice(0, 19)]; // Keep only last 20 entries
        return updated;
      });

      // Refresh emotion statistics after adding new emotion
      // We need to refetch from database to get accurate counts
      console.log('📊 Refreshing emotion statistics after WebSocket update');
      setTimeout(async () => {
        try {
          const refreshStatsData = await fetchEmotionHistory(userId, 100);
          if (refreshStatsData.success && refreshStatsData.emotions) {
            const uniqueStatsEmotions = refreshStatsData.emotions.filter((emotion, index, array) => {
              const isDuplicate = array.slice(0, index).some(prevEmotion => {
                const timeDiff = Math.abs(new Date(emotion.timestamp).getTime() - new Date(prevEmotion.timestamp).getTime());
                const confidenceDiff = Math.abs(emotion.confidence - prevEmotion.confidence);
                const isSameEmotion = emotion.emotion === prevEmotion.emotion;
                const isSameConfidence = confidenceDiff < 0.005;
                const isWithinTimeWindow = timeDiff < 3000;
                return isSameEmotion && isSameConfidence && isWithinTimeWindow;
              });
              return !isDuplicate;
            });
            console.log('📊 Refreshed stats after WebSocket update:', uniqueStatsEmotions.length, 'emotions');
            updateEmotionStats(uniqueStatsEmotions);
          }
        } catch (error) {
          console.error('Failed to refresh emotion statistics:', error);
        }
      }, 1000); // 1 second delay to allow database to be updated
    };

    // Set up WebSocket emotion listener
    webSocketService.onEmotionUpdate = handleEmotionUpdate;

    // Cleanup
    return () => {
      webSocketService.onEmotionUpdate = null;
    };
  }, [userId]);

  // Update login history when a new emotion is detected (prop updates)
  useEffect(() => {
    if (lastDetectedEmotion && userId) {
      console.log('EmotionLoginHistory received prop update:', lastDetectedEmotion);
      
      // Create new emotion record from prop data
      const newEmotionRecord: EmotionRecord = {
        _id: Date.now().toString(),
        user_id: userId,
        emotion: lastDetectedEmotion.emotion,
        confidence: lastDetectedEmotion.confidence,
        timestamp: new Date().toISOString(),
        source: 'real_time_detection',
        context: 'real_time_detection'
      };

      // Convert to login entry
      const newEntry = convertEmotionToLoginEntry(newEmotionRecord);

      // Check for duplicate entries before adding
      const isDuplicate = loginHistory.some(entry => {
        const timeDiff = Math.abs(new Date(newEntry.timestamp).getTime() - new Date(entry.timestamp).getTime());
        const confidenceDiff = Math.abs(entry.confidence - newEntry.confidence);
        return entry.emotion === newEntry.emotion && 
               confidenceDiff < 0.005 && // Same confidence (within 0.5%)
               timeDiff < 5000; // Within 5 seconds
      });

      if (isDuplicate) {
        console.log('🚫 Duplicate emotion detected via props, skipping update');
        console.log('New entry:', {
          emotion: newEntry.emotion,
          confidence: newEntry.confidence,
          timestamp: newEntry.timestamp,
          source: newEntry.source
        });
        return;
      }

      // Add to the top of the list
      setLoginHistory(prev => {
        const updated = [newEntry, ...prev.slice(0, 19)]; // Keep only last 20 entries
        return updated;
      });

      // Refresh emotion statistics after adding new emotion
      // We need to refetch from database to get accurate counts
      console.log('📊 Refreshing emotion statistics after prop update');
      setTimeout(async () => {
        try {
          const refreshStatsData = await fetchEmotionHistory(userId, 100);
          if (refreshStatsData.success && refreshStatsData.emotions) {
            const uniqueStatsEmotions = refreshStatsData.emotions.filter((emotion, index, array) => {
              const isDuplicate = array.slice(0, index).some(prevEmotion => {
                const timeDiff = Math.abs(new Date(emotion.timestamp).getTime() - new Date(prevEmotion.timestamp).getTime());
                const confidenceDiff = Math.abs(emotion.confidence - prevEmotion.confidence);
                const isSameEmotion = emotion.emotion === prevEmotion.emotion;
                const isSameConfidence = confidenceDiff < 0.005;
                const isWithinTimeWindow = timeDiff < 3000;
                return isSameEmotion && isSameConfidence && isWithinTimeWindow;
              });
              return !isDuplicate;
            });
            console.log('📊 Refreshed stats after prop update:', uniqueStatsEmotions.length, 'emotions');
            updateEmotionStats(uniqueStatsEmotions);
          }
        } catch (error) {
          console.error('Failed to refresh emotion statistics:', error);
        }
      }, 1000); // 1 second delay to allow database to be updated
    }
  }, [lastDetectedEmotion, userId]);

  const maxCount = Math.max(...emotionStats.map(stat => stat.count), 1);

  if (!userId) {
    return (
      <Card className={`p-6 transition-all duration-300 hover:shadow-lg ${
        darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-[#E5E7EB]'
      }`}>
        <div className="flex items-center justify-center h-32">
          <div className={`text-center ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
            <User className="w-8 h-8 mx-auto mb-2 opacity-50" />
            <p className="text-sm">Please log in to view emotion history</p>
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
          <div className="w-10 h-10 bg-gradient-to-br from-[#3B82F6] to-[#22D3EE] rounded-lg flex items-center justify-center">
            <Clock className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
              Emotion-Aware Login History
            </h2>
            <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
              Live emotion detection history
            </p>
          </div>
        </div>
        {loading && (
          <Loader2 className="w-4 h-4 animate-spin text-blue-500" />
        )}
        
        {/* Debug: Refresh button to test data accuracy */}
        <button 
          onClick={() => {
            console.log('🔄 Manual refresh triggered');
            setLoginHistory([]);
            setEmotionStats(EMPTY_STATS);
            window.location.reload();
          }}
          className={`px-2 py-1 text-xs rounded ${darkMode ? 'bg-gray-700 text-gray-300 hover:bg-gray-600' : 'bg-gray-200 text-gray-700 hover:bg-gray-300'}`}
        >
          🔄 Refresh Data
        </button>
      </div>

      {error && (
        <div className={`p-3 rounded-lg mb-4 ${
          darkMode ? 'bg-red-900 text-red-200' : 'bg-red-50 text-red-800'
        }`}>
          <p className="text-sm">{error}</p>
        </div>
      )}

      {/* Emotion Stats Bar Chart */}
      <div className="mb-6">
        <h3 className={`text-sm font-medium mb-3 ${darkMode ? 'text-gray-300' : 'text-[#1F2937]'}`}>
          Recent Emotion Summary
        </h3>
        {emotionStats.every(stat => stat.count === 0) ? (
          <div className={`text-center py-4 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
            <p className="text-sm">No emotion data available yet</p>
          </div>
        ) : (
          <div className="space-y-2">
            {emotionStats.map((stat) => (
              <div key={stat.emotion} className="flex items-center space-x-3">
                <div className="w-16 text-xs text-right">
                  {stat.emotion}
                </div>
                <div className="flex-1 bg-gray-200 dark:bg-gray-700 rounded-full h-2">
                  <div
                    className={`h-2 rounded-full transition-all duration-500 ${stat.color}`}
                    style={{ width: `${(stat.count / maxCount) * 100}%` }}
                  ></div>
                </div>
                <div className="w-8 text-xs text-right">
                  {stat.count}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Login History Timeline */}
      <div className="space-y-3">
        <h3 className={`text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#1F2937]'}`}>
          Recent Detections
        </h3>
        
        {loading ? (
          <div className="space-y-2">
            {[1, 2, 3].map((i) => (
              <div key={i} className={`p-3 rounded-lg animate-pulse ${
                darkMode ? 'bg-gray-700' : 'bg-gray-100'
              }`}>
                <div className="flex items-center space-x-3">
                  <div className="w-8 h-8 bg-gray-300 dark:bg-gray-600 rounded-full"></div>
                  <div className="flex-1">
                    <div className="w-32 h-4 bg-gray-300 dark:bg-gray-600 rounded mb-1"></div>
                    <div className="w-24 h-3 bg-gray-300 dark:bg-gray-600 rounded"></div>
                  </div>
                  <div className="w-16 h-3 bg-gray-300 dark:bg-gray-600 rounded"></div>
                </div>
              </div>
            ))}
          </div>
        ) : loginHistory.length === 0 ? (
          <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
            <Clock className="w-8 h-8 mx-auto mb-2 opacity-50" />
            <p className="text-sm mb-1">No emotion detections yet</p>
            <p className="text-xs">Use the emotion detection camera to start tracking</p>
          </div>
        ) : (
          <div className="space-y-2">
            {/* Show first 6 items normally */}
            {loginHistory.slice(0, 6).map((entry, index) => (
              <div
                key={entry.id}
                className={`p-3 rounded-lg border transition-all duration-200 hover:shadow-md ${
                  darkMode 
                    ? 'bg-gray-700 border-gray-600 hover:bg-gray-600' 
                    : 'bg-[#F9FAFB] border-[#E5E7EB] hover:bg-gray-50'
                } ${index === 0 ? 'ring-2 ring-blue-500 ring-opacity-20' : ''}`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    <div className="text-2xl">{entry.emoji}</div>
                    <div>
                      <div className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
                        {entry.emotion} ({Math.round(entry.confidence * 100)}%)
                      </div>
                      <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
                        {entry.device} • {entry.source}
                      </div>
                    </div>
                  </div>
                  <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
                    {new Date(entry.timestamp).toLocaleTimeString()}
                  </div>
                </div>
              </div>
            ))}
            
            {/* Show remaining items in scrollable container if more than 6 */}
            {loginHistory.length > 6 && (
              <div className="mt-3">
                <div className={`text-xs mb-2 flex items-center justify-between ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                  <span>Older detections ({loginHistory.length - 6} more)</span>
                  <span>Scroll to view</span>
                </div>
                <div className={`max-h-48 overflow-y-auto space-y-2 pr-2 scrollbar-thin scrollbar-thumb-gray-400 scrollbar-track-gray-200 dark:scrollbar-thumb-gray-600 dark:scrollbar-track-gray-800 ${
                  darkMode ? 'border-gray-700' : 'border-gray-200'
                } border rounded-lg p-2`}>
                  {loginHistory.slice(6).map((entry, index) => (
                    <div
                      key={entry.id}
                      className={`p-2 rounded-md border transition-all duration-200 hover:shadow-sm ${
                        darkMode 
                          ? 'bg-gray-800 border-gray-700 hover:bg-gray-700' 
                          : 'bg-white border-gray-100 hover:bg-gray-50'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-2">
                          <div className="text-lg">{entry.emoji}</div>
                          <div>
                            <div className={`text-xs font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                              {entry.emotion} ({Math.round(entry.confidence * 100)}%)
                            </div>
                            <div className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
                              {entry.device}
                            </div>
                          </div>
                        </div>
                        <div className={`text-xs ${darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
                          {new Date(entry.timestamp).toLocaleTimeString()}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </Card>
  );
};

export default EmotionLoginHistory;
