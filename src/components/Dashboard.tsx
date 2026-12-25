import React, { useState, useEffect } from 'react';
import Header from './Header';
import UserLogin from './UserLogin';
import EmotionLoginHistory from './EmotionLoginHistory';
import EmotionDetection from './EmotionDetection';
import DigitalTwinProfile from './DigitalTwinProfile';
import ConsentLogPanel from './ConsentLogPanel';
import ConsentOverviewSection from './ConsentOverviewSection';

import SystemFlowVisualization from './SystemFlowVisualization';
import RealTimeDashboard from './RealTimeDashboard';
import { useToast } from '@/hooks/use-toast';
import { useUserPersistence, useDarkModePersistence } from '@/hooks/useLocalStorage';
import { webSocketService } from '../services/webSocketService';
import { ensureDigitalTwin } from '../services/digitalTwinService';

const Dashboard = () => {
  const { darkMode, setDarkMode } = useDarkModePersistence();
  const { user, setUser, clearUser } = useUserPersistence();
  const { toast } = useToast();
  const [lastDetectedEmotion, setLastDetectedEmotion] = useState<{emotion: string, confidence: number} | null>(null);

  // Show welcome back message when user is restored from localStorage
  useEffect(() => {
    if (user) {
      console.log('User found in localStorage:', user);
      toast({
        title: "Welcome Back",
        description: `Restored session for ${user.name}`,
      });
    }
  }, []); // Only run on mount

  const handleLogin = async (userObj: { name: string }) => {
    setUser(userObj);
    
    // Save user to localStorage for persistence across page reloads (handled by hook)
    console.log('User logged in and saved to localStorage:', userObj);
    
    // Create/ensure Digital Twin exists in database
    console.log('Creating/ensuring Digital Twin for user:', userObj.name);
    try {
      const twinResult = await ensureDigitalTwin({
        user_id: userObj.name,
        name: userObj.name,
        email: `${userObj.name.toLowerCase().replace(/\s+/g, '.')}@digitaltwin.local`
      });
      
      if (twinResult.success) {
        console.log('Digital Twin ensured successfully:', twinResult.data);
        toast({
          title: "Digital Twin Ready",
          description: `Digital Twin created/updated for ${userObj.name}`,
        });
      } else {
        console.error('Failed to ensure Digital Twin:', twinResult.error);
        toast({
          title: "Digital Twin Warning",
          description: `Warning: ${twinResult.error}`,
          variant: "destructive"
        });
      }
    } catch (error) {
      console.error('Error creating Digital Twin:', error);
      toast({
        title: "Digital Twin Error",
        description: "Failed to create Digital Twin record",
        variant: "destructive"
      });
    }
    
    // Connect to WebSocket when user logs in (this will automatically handle sync)
    console.log('User logged in, connecting to WebSocket...');
    try {
      webSocketService.connect(userObj.name);
      
      // Set up sync status listener
      webSocketService.onSyncStatus = (syncStatus) => {
        console.log('Received sync status:', syncStatus);
        if (syncStatus.status === 'active') {
          toast({
            title: "Data Sync Active",
            description: syncStatus.message,
          });
        } else if (syncStatus.status === 'error') {
          toast({
            title: "Sync Error",
            description: syncStatus.message,
            variant: "destructive"
          });
        }
      };
      
      toast({
        title: "Connected to Real-time Updates",
        description: "You'll now receive live updates from your Digital Twin",
      });
    } catch (error) {
      console.warn('Failed to connect to WebSocket:', error);
      toast({
        title: "Real-time Connection Failed",
        description: "Dashboard will work without live updates",
        variant: "destructive"
      });
    }
  };

  const handleLogout = async () => {
    // Disconnect from WebSocket when user logs out (this will automatically handle sync logout)
    console.log('User logging out, disconnecting from WebSocket...');
    webSocketService.disconnect();
    clearUser(); // This will clear both state and localStorage
    
    toast({
      title: "Logged out",
      description: "Disconnected from real-time updates and data sync",
    });
  };

  // Cleanup WebSocket connection on component unmount
  useEffect(() => {
    return () => {
      webSocketService.disconnect();
    };
  }, []);

  const toggleDarkMode = () => {
    setDarkMode(!darkMode);
    toast({
      title: darkMode ? "Light mode enabled" : "Dark mode enabled",
      description: "Theme preference updated successfully",
    });
  };

  const handleEmotionDetected = (emotion: string, confidence: number) => {
    setLastDetectedEmotion({ emotion, confidence });
    // In a real application, this would update the user's Digital Twin
    console.log(`Emotion detected: ${emotion} with ${confidence * 100}% confidence`);
  };

  return (
    <div className={`min-h-screen transition-colors duration-300 ${darkMode ? 'dark bg-gray-900' : 'bg-[#F9FAFB]'}`}>
      <Header darkMode={darkMode} toggleDarkMode={toggleDarkMode} />
      

      <main className="container mx-auto px-4 py-6 space-y-6">
        {/* User Login Section */}
        <UserLogin user={user} onLogin={handleLogin} onLogout={handleLogout} />
        
        {/* Real-Time Dashboard - Only show when user is logged in */}
        {user && <RealTimeDashboard userId={user.name} />}
        
        {/* Emotion Detection Camera */}
        <EmotionDetection 
          darkMode={darkMode} 
          onEmotionDetected={handleEmotionDetected}
          userId={user?.name}
        />
        
        {/* Top Row - Emotion History & Digital Twin Profile */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <EmotionLoginHistory darkMode={darkMode} lastDetectedEmotion={lastDetectedEmotion} userId={user?.name} />
          <DigitalTwinProfile darkMode={darkMode} lastDetectedEmotion={lastDetectedEmotion} userId={user?.name} />
        </div>

    {/* Consent Overview & Actions Section */}
    {user && <ConsentOverviewSection userId={user.name} />}

    {/* Middle Row - Consent Log Panel (Full Width) */}
    <ConsentLogPanel darkMode={darkMode} userId={user?.name} />

        {/* System Flow Visualization */}
        <SystemFlowVisualization darkMode={darkMode} />


      </main>
    </div>
  );
};

export default Dashboard;
