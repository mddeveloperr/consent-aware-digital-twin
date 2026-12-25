
import React, { useState } from 'react';
import { Card } from '@/components/ui/card';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { ArrowDown, User, Brain, RefreshCw, CheckCircle, Database, BarChart3 } from 'lucide-react';

interface FlowStep {
  id: string;
  title: string;
  icon: React.ReactNode;
  color: string;
  description: string;
  technology: string;
  reason: string;
}

interface SystemFlowVisualizationProps {
  darkMode: boolean;
}

const SystemFlowVisualization: React.FC<SystemFlowVisualizationProps> = ({ darkMode }) => {
  const [activeStep, setActiveStep] = useState<string | null>(null);

  const flowSteps: FlowStep[] = [
    {
      id: 'login',
      title: 'User Login',
      icon: <User className="w-6 h-6" />,
      color: '#F8F9FA',
      description: 'User authenticates into the system',
      technology: 'OAuth 2.0, JWT Tokens',
      reason: 'Secure identity verification and session management'
    },
    {
      id: 'emotion',
      title: 'Emotion Detection (AI Model)',
      icon: <Brain className="w-6 h-6" />,
      color: '#007BFF',
      description: 'AI analyzes facial expressions and behavior patterns',
      technology: 'OpenCV, TensorFlow, Computer Vision APIs',
      reason: 'Real-time emotional state understanding for personalized experiences'
    },
    {
      id: 'twin',
      title: 'Digital Twin Update',
      icon: <RefreshCw className="w-6 h-6" />,
      color: '#6F42C1',
      description: 'Updates digital representation with device, emotion, and location data',
      technology: 'MongoDB, Real-time Data Sync',
      reason: 'Maintains accurate digital identity representation'
    },
    {
      id: 'consent',
      title: 'Consent Given or Revoked?',
      icon: <CheckCircle className="w-6 h-6" />,
      color: '#FFC107',
      description: 'Checks user consent status for data processing',
      technology: 'Privacy Management APIs',
      reason: 'Ensures GDPR compliance and user privacy control'
    },
    {
      id: 'blockchain',
      title: 'Consent Log to Ethereum Sepolia',
      icon: <Database className="w-6 h-6" />,
      color: '#28A745',
      description: 'Records consent decisions as testnet transactions',
      technology: 'Ethereum Sepolia testnet, Web3.py',
      reason: 'Provides immutable audit trail for compliance and transparency'
    },
    {
      id: 'dashboard',
      title: 'Dashboard Displays Data',
      icon: <BarChart3 className="w-6 h-6" />,
      color: '#DC3545',
      description: 'Presents history, consent logs, and emotional insights',
      technology: 'React, Real-time WebSockets',
      reason: 'User-friendly visualization of personal data and system activity'
    }
  ];

  return (
    <Card className={`p-6 transition-all duration-300 hover:shadow-lg ${
      darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-[#E5E7EB]'
    }`}>
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 bg-gradient-to-br from-[#007BFF] to-[#6F42C1] rounded-lg flex items-center justify-center">
            <BarChart3 className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
              System Flow Visualization
            </h2>
            <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
              How your consent-aware emotional digital twin works
            </p>
          </div>
        </div>
      </div>

      <div className="flex flex-col items-center space-y-4">
        <TooltipProvider>
          {flowSteps.map((step, index) => (
            <div key={step.id} className="flex flex-col items-center">
              {/* Flow Step */}
              <Tooltip>
                <TooltipTrigger asChild>
                  <div
                    className={`relative flex items-center justify-center w-20 h-20 rounded-xl cursor-pointer transition-all duration-300 hover:scale-105 ${
                      activeStep === step.id ? 'ring-4 ring-opacity-50' : ''
                    }`}
                    style={{ 
                      backgroundColor: step.color,
                      color: step.color === '#F8F9FA' ? '#1F2937' : 'white',
                      boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06)'
                    }}
                    onMouseEnter={() => setActiveStep(step.id)}
                    onMouseLeave={() => setActiveStep(null)}
                  >
                    {step.icon}
                    {/* Live sync animation for digital twin */}
                    {step.id === 'twin' && (
                      <div className="absolute -top-1 -right-1 w-3 h-3 bg-green-400 rounded-full animate-pulse" />
                    )}
                    {/* Anomaly flag for emotion detection */}
                    {step.id === 'emotion' && (
                      <div className="absolute -top-1 -right-1 w-3 h-3 bg-yellow-400 rounded-full animate-pulse" />
                    )}
                  </div>
                </TooltipTrigger>
                <TooltipContent side="right" className="max-w-xs">
                  <div className="space-y-2">
                    <h4 className="font-semibold">{step.title}</h4>
                    <p className="text-sm text-gray-600 dark:text-gray-300">{step.description}</p>
                    <div className="text-xs">
                      <p><strong>Technology:</strong> {step.technology}</p>
                      <p><strong>Purpose:</strong> {step.reason}</p>
                    </div>
                  </div>
                </TooltipContent>
              </Tooltip>

              {/* Step Label */}
              <div className={`mt-2 text-center max-w-24 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                <p className="text-xs font-medium leading-tight">{step.title}</p>
                {/* Timestamp for consent logs */}
                {step.id === 'blockchain' && (
                  <p className="text-xs text-gray-500 mt-1">
                    {new Date().toLocaleTimeString()}
                  </p>
                )}
              </div>

              {/* Arrow (except for last item) */}
              {index < flowSteps.length - 1 && (
                <ArrowDown 
                  className={`w-6 h-6 mt-4 ${darkMode ? 'text-gray-500' : 'text-gray-400'} animate-pulse`} 
                />
              )}
            </div>
          ))}
        </TooltipProvider>
      </div>

      {/* Legend */}
      <div className="mt-8 pt-6 border-t border-gray-200 dark:border-gray-700">
        <h3 className={`text-sm font-medium mb-3 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
          Color Legend
        </h3>
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 rounded" style={{ backgroundColor: '#007BFF' }}></div>
            <span className={darkMode ? 'text-gray-400' : 'text-gray-600'}>AI Processing</span>
          </div>
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 rounded" style={{ backgroundColor: '#6F42C1' }}></div>
            <span className={darkMode ? 'text-gray-400' : 'text-gray-600'}>Digital Twin</span>
          </div>
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 rounded" style={{ backgroundColor: '#FFC107' }}></div>
            <span className={darkMode ? 'text-gray-400' : 'text-gray-600'}>Consent Action</span>
          </div>
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 rounded" style={{ backgroundColor: '#28A745' }}></div>
            <span className={darkMode ? 'text-gray-400' : 'text-gray-600'}>Blockchain</span>
          </div>
        </div>
      </div>
    </Card>
  );
};

export default SystemFlowVisualization;
