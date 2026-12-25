import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Bell, Wifi, WifiOff, Activity, Shield, User, Radar, Scan, Zap, Eye, Cpu, Radio, Satellite, Target } from 'lucide-react';
import { webSocketService, EmotionUpdate, ConsentUpdate, TwinUpdate, SystemNotification } from '@/services/webSocketService';

interface RealTimeDashboardProps {
  userId: string;
}

export default function RealTimeDashboard({ userId }: RealTimeDashboardProps) {
  const [isConnected, setIsConnected] = useState(false);
  const [connectionStats, setConnectionStats] = useState({ active_connections: 0 });
  const [lastEmotion, setLastEmotion] = useState<EmotionUpdate | null>(null);
  const [lastConsent, setLastConsent] = useState<ConsentUpdate | null>(null);
  const [lastTwinUpdate, setLastTwinUpdate] = useState<TwinUpdate | null>(null);
  const [notifications, setNotifications] = useState<SystemNotification[]>([]);
  const [connectionHistory, setConnectionHistory] = useState<string[]>([]);

  useEffect(() => {
    if (!userId) return;

    // Setup WebSocket event handlers
    webSocketService.onConnectionChange = (connected: boolean) => {
      setIsConnected(connected);
      const timestamp = new Date().toLocaleTimeString();
      setConnectionHistory(prev => [...prev.slice(-4), 
        `${timestamp}: ${connected ? 'Connected' : 'Disconnected'}`
      ]);
    };

    webSocketService.onConnectionStats = (stats) => {
      setConnectionStats(stats);
    };

    webSocketService.onEmotionUpdate = (emotion: EmotionUpdate) => {
      setLastEmotion(emotion);
      // Show toast notification if needed
      console.log('New emotion detected:', emotion);
    };

    webSocketService.onConsentUpdate = (consent: ConsentUpdate) => {
      setLastConsent(consent);
      console.log('Consent updated:', consent);
    };

    webSocketService.onTwinUpdate = (twin: TwinUpdate) => {
      setLastTwinUpdate(twin);
      console.log('Digital twin updated:', twin);
    };

    webSocketService.onSystemNotification = (notification: SystemNotification) => {
      setNotifications(prev => [notification, ...prev.slice(0, 4)]); // Keep last 5
      console.log('System notification:', notification);
    };

    // Connect to WebSocket
    webSocketService.connect(userId);

    // Cleanup on unmount
    return () => {
      webSocketService.disconnect();
    };
  }, [userId]);

  const handleReconnect = () => {
    webSocketService.disconnect();
    webSocketService.connect(userId);
  };

  const handlePing = () => {
    webSocketService.ping();
  };

  const formatTimestamp = (timestamp: string) => {
    return new Date(timestamp).toLocaleTimeString();
  };

  const getNotificationColor = (level: string) => {
    const colors = {
      info: 'border-blue-200 bg-blue-50',
      warning: 'border-yellow-200 bg-yellow-50',
      error: 'border-red-200 bg-red-50'
    };
    return colors[level as keyof typeof colors] || 'border-gray-200 bg-gray-50';
  };

  return (
    <div className="space-y-6">
      {/* Add CSS animations directly in the component */}
      <style dangerouslySetInnerHTML={{
        __html: `
          @keyframes scan-pulse {
            0%, 100% { opacity: 0.4; transform: scale(1); }
            50% { opacity: 1; transform: scale(1.1); }
          }
          @keyframes rotate-scan {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
          }
          @keyframes sweep-scan {
            0%, 100% { transform: translateX(-100%); opacity: 0; }
            50% { transform: translateX(100%); opacity: 1; }
          }
          @keyframes pulse-glow {
            0%, 100% { box-shadow: 0 0 5px rgba(34, 197, 94, 0.3); }
            50% { box-shadow: 0 0 20px rgba(34, 197, 94, 0.8); }
          }
          .scan-pulse { animation: scan-pulse 2s infinite; }
          .rotate-scan { animation: rotate-scan 3s linear infinite; }
          .sweep-scan { animation: sweep-scan 4s infinite; }
          .pulse-glow { animation: pulse-glow 2.5s infinite; }
          .scanning-overlay {
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: linear-gradient(90deg, transparent, rgba(34, 197, 94, 0.2), transparent);
            animation: sweep-scan 3s infinite;
            pointer-events: none;
          }
        `
      }} />

      <Card className={`relative overflow-hidden ${isConnected ? 'pulse-glow' : ''}`}>
        {/* Scanning overlay when connected */}
        {isConnected && <div className="scanning-overlay" />}
        
        <CardHeader className="relative bg-gradient-to-r from-purple-900/10 via-blue-900/10 to-cyan-900/10 border-b border-purple-200/20">
          <CardTitle className="flex items-center justify-center gap-4 text-3xl font-bold mb-4">
            {isConnected ? (
              <div className="flex items-center gap-3">
                <div className="relative">
                  <Wifi className="h-8 w-8 text-emerald-400 scan-pulse drop-shadow-lg" />
                  <div className="absolute -inset-1 bg-emerald-400/20 rounded-full blur-sm"></div>
                </div>
                <Radar className="h-7 w-7 text-cyan-400 rotate-scan drop-shadow-lg" />
                <Satellite className="h-7 w-7 text-violet-400 scan-pulse drop-shadow-lg" />
              </div>
            ) : (
              <WifiOff className="h-8 w-8 text-red-400 drop-shadow-lg" />
            )}
            <span className="bg-gradient-to-r from-cyan-400 via-violet-400 to-purple-400 bg-clip-text text-transparent">
              🌌 Real-time Digital Twin Dashboard
            </span>
            {isConnected && (
              <div className="flex gap-2 ml-4">
                <Eye className="h-6 w-6 text-blue-400 rotate-scan drop-shadow-lg" />
                <Target className="h-6 w-6 text-purple-400 scan-pulse drop-shadow-lg" />
              </div>
            )}
          </CardTitle>
          
          <div className="text-center space-y-3">
            {isConnected ? (
              <div className="space-y-2">
                <p className="text-xl font-semibold bg-gradient-to-r from-emerald-400 to-cyan-400 bg-clip-text text-transparent flex items-center justify-center gap-2">
                  ✨ I'm your Digital Twin - mirroring your soul, understanding your heart, evolving with your dreams ✨
                </p>
                <div className="flex items-center justify-center gap-6 text-lg">
                  <div className="flex items-center gap-2 text-emerald-300">
                    <Activity className="h-5 w-5 scan-pulse" />
                    <span>🧠 Neural pathways synchronized</span>
                  </div>
                  <div className="flex items-center gap-2 text-cyan-300">
                    <Radio className="h-5 w-5 rotate-scan" />
                    <span>🌐 Connected to cosmic network</span>
                  </div>
                  <div className="flex items-center gap-2 text-purple-300">
                    <Zap className="h-5 w-5 scan-pulse" />
                    <span>🔮 Reading your essence</span>
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-xl text-gray-400 flex items-center justify-center gap-2">
                <Activity className="h-5 w-5" />
                🔌 Awakening your Digital Twin... preparing to sync with your consciousness
              </p>
            )}
          </div>
        </CardHeader>
        <CardContent className="relative">
          <div className="flex justify-center mb-8">
            <div className="relative">
              <Badge 
                variant={isConnected ? 'default' : 'destructive'} 
                className={`text-2xl px-8 py-4 font-bold ${
                  isConnected 
                    ? 'bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-600 hover:to-cyan-600 pulse-glow shadow-2xl' 
                    : 'bg-gradient-to-r from-red-500 to-orange-500'
                }`}
              >
                {isConnected ? (
                  <div className="flex items-center gap-3">
                    <div className="relative">
                      <div className="w-3 h-3 bg-white rounded-full animate-pulse"></div>
                      <div className="absolute inset-0 w-3 h-3 bg-white rounded-full animate-ping"></div>
                    </div>
                    <span>✨ Twin Active</span>
                    <div className="relative">
                      <div className="w-3 h-3 bg-white rounded-full animate-pulse"></div>
                      <div className="absolute inset-0 w-3 h-3 bg-white rounded-full animate-ping"></div>
                    </div>
                  </div>
                ) : (
                  '🔴 Twin Offline'
                )}
              </Badge>
              {isConnected && (
                <>
                  <div className="absolute -inset-2 bg-gradient-to-r from-emerald-400 to-cyan-400 rounded-lg blur-md opacity-30"></div>
                  <Radar className="absolute -top-3 -left-3 h-6 w-6 text-emerald-300 rotate-scan" />
                  <Scan className="absolute -top-3 -right-3 h-6 w-6 text-cyan-300 scan-pulse" />
                </>
              )}
            </div>
          </div>

          {isConnected && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
              <div className="flex flex-col items-center p-4 bg-gradient-to-br from-yellow-50 to-orange-50 dark:from-yellow-900/20 dark:to-orange-900/20 rounded-xl border border-yellow-200/50 dark:border-yellow-700/30">
                <Zap className="h-8 w-8 text-yellow-500 scan-pulse mb-2" />
                <span className="text-center font-medium text-yellow-700 dark:text-yellow-300">
                  🤖 Reading the whispers of your emotions
                </span>
              </div>
              <div className="flex flex-col items-center p-4 bg-gradient-to-br from-blue-50 to-cyan-50 dark:from-blue-900/20 dark:to-cyan-900/20 rounded-xl border border-blue-200/50 dark:border-blue-700/30">
                <Activity className="h-8 w-8 text-blue-500 rotate-scan mb-2" />
                <span className="text-center font-medium text-blue-700 dark:text-blue-300">
                  📊 Weaving patterns from your digital footprints
                </span>
              </div>
              <div className="flex flex-col items-center p-4 bg-gradient-to-br from-purple-50 to-pink-50 dark:from-purple-900/20 dark:to-pink-900/20 rounded-xl border border-purple-200/50 dark:border-purple-700/30">
                <Radio className="h-8 w-8 text-purple-500 scan-pulse mb-2" />
                <span className="text-center font-medium text-purple-700 dark:text-purple-300">
                  🔮 Glimpsing into your future desires
                </span>
              </div>
            </div>
          )}

          <div className="flex gap-4 justify-center">
            <Button 
              variant="outline" 
              size="lg" 
              onClick={handleReconnect}
              disabled={isConnected}
              className="flex items-center gap-2 px-6 py-3 bg-gradient-to-r from-cyan-50 to-blue-50 dark:from-cyan-900/20 dark:to-blue-900/20 border-cyan-200 dark:border-cyan-700 hover:from-cyan-100 hover:to-blue-100 transition-all duration-300"
            >
              <Satellite className="h-5 w-5 text-cyan-600" />
              🔄 Reconnect Twin
            </Button>
            <Button 
              variant="outline" 
              size="lg" 
              onClick={handlePing}
              disabled={!isConnected}
              className="flex items-center gap-2 px-6 py-3 bg-gradient-to-r from-purple-50 to-pink-50 dark:from-purple-900/20 dark:to-pink-900/20 border-purple-200 dark:border-purple-700 hover:from-purple-100 hover:to-pink-100 transition-all duration-300"
            >
              <Radio className="h-5 w-5 text-purple-600" />
              📡 Ping Neural Network
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Cards section removed */}

      {/* System Notifications */}
      {notifications.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Bell className="h-5 w-5" />
              System Notifications
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {notifications.map((notification, index) => (
                <div 
                  key={index} 
                  className={`p-3 rounded-lg border ${getNotificationColor(notification.level)}`}
                >
                  <div className="flex items-center gap-2 mb-1">
                    <Badge variant={notification.level === 'error' ? 'destructive' : 'default'}>
                      {notification.level}
                    </Badge>
                    <span className="font-medium">{notification.title}</span>
                  </div>
                  <p className="text-sm">{notification.message}</p>
                  <p className="text-xs text-muted-foreground mt-1">
                    {formatTimestamp(notification.timestamp)}
                  </p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

export { RealTimeDashboard };
