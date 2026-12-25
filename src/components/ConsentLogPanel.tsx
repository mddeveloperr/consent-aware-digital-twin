
import React, { useState, useEffect } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Shield, ExternalLink, Filter, ToggleLeft, ToggleRight, CheckCircle, XCircle, Clock, Copy, RefreshCw } from 'lucide-react';
import ConsentRevokeModal from './ConsentRevokeModal';
import { useToast } from '@/hooks/use-toast';
import { webSocketService, ConsentUpdate } from '../services/webSocketService';

interface ConsentEntry {
  id: string;
  appName: string;
  dataShared: string[];
  sharedOn: string;
  expiry: string;
  timestamp: string;
  txHash: string;
  blockchainTx: string;
  status: 'active' | 'revoked';
  emotionDetected?: string;
  confidenceScore?: number;
  consentDecision?: 'granted' | 'denied';
  analysisDetails?: string;
  data_type?: string;
  shared_with?: string;
  purpose?: string;
}

interface ConsentLogPanelProps {
  darkMode: boolean;
  userId?: string;
}

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5002';

const ConsentLogPanel: React.FC<ConsentLogPanelProps> = ({ darkMode, userId = 'user1' }) => {
  const [showRevoked, setShowRevoked] = useState(false);
  const [selectedConsent, setSelectedConsent] = useState<ConsentEntry | null>(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [recentDecisions, setRecentDecisions] = useState<ConsentEntry[]>([]);
  const [consentData, setConsentData] = useState<ConsentEntry[]>([]);
  const [expandedHash, setExpandedHash] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const { toast } = useToast();

  // Fetch consent data from backend
  const fetchConsentData = async () => {
    try {
      setLoading(true);
      setError(null);
      
      const response = await fetch(`${API_BASE_URL}/api/twins/${userId}/consent`);
      
      if (!response.ok) {
        throw new Error(`Failed to fetch consents: ${response.status}`);
      }
      
      const data = await response.json();
      
      // Check API response structure (works with our consent API)
      if (data.status === 'success' && data.data && data.data.consents) {
        const formattedConsents: ConsentEntry[] = data.data.consents.map((consent: any) => ({
          id: consent._id || consent.id || `consent_${Date.now()}_${Math.random()}`,
          appName: consent.app_name || consent.shared_with || 'Unknown App',
          dataShared: Array.isArray(consent.data_shared) ? consent.data_shared : [consent.data_shared || consent.data_type || 'Emotion Data'],
          sharedOn: consent.shared_on ? new Date(consent.shared_on).toISOString().split('T')[0] : new Date().toISOString().split('T')[0],
          expiry: consent.expiry ? new Date(consent.expiry).toISOString().split('T')[0] : new Date(Date.now() + 365 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
          timestamp: consent.shared_on || new Date().toISOString(),
          txHash: consent.blockchain_tx_id || consent.txHash || '',
          blockchainTx: consent.blockchain_tx_id || consent.txHash || '',
          status: consent.status === 'Active' ? 'active' : 'revoked',
          data_type: consent.data_shared || consent.data_type,
          shared_with: consent.app_name || consent.shared_with,
          purpose: consent.purpose,
          emotionDetected: consent.emotional_context,
          confidenceScore: consent.decision_confidence,
          consentDecision: 'granted'
        }));
        
        setConsentData(formattedConsents);
      } else {
        // If no consents found, set empty array
        setConsentData([]);
      }
    } catch (err: any) {
      console.error('Error fetching consent data:', err);
      setError(err.message);
      setConsentData([]); // Set empty array on error
    } finally {
      setLoading(false);
    }
  };

  // WebSocket integration for real-time consent updates
  useEffect(() => {
    if (userId) {
      const handleConsentUpdate = (data: ConsentUpdate) => {
        if (data.action === 'consent_decision' || data.action === 'grant' || data.action === 'revoke') {
          const newDecision: ConsentEntry = {
            id: `consent_${Date.now()}`,
            appName: 'Intelligent Consent System',
            dataShared: ['Emotion Data', 'Behavioral Analysis'],
            sharedOn: new Date().toISOString().split('T')[0],
            expiry: new Date(Date.now() + 365 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
            timestamp: new Date().toISOString(),
            txHash: (data as any).blockchain_tx || (data as any).blockchainTx || '',
            blockchainTx: (data as any).blockchain_tx || (data as any).blockchainTx || '',
            status: (data as any).decision === 'granted' || data.action === 'grant' ? 'active' : 'revoked',
            emotionDetected: (data as any).emotion_detected || (data as any).emotionDetected,
            confidenceScore: data.confidence,
            consentDecision: (data as any).decision || (data.action === 'grant' ? 'granted' : 'denied'),
            analysisDetails: (data as any).analysis_details || (data as any).analysisDetails
          };
          
          setRecentDecisions(prev => [newDecision, ...prev.slice(0, 9)]); // Keep last 10
          
          // Refresh consent data to get latest from backend
          fetchConsentData();
          
          toast({
            title: "Consent Decision Recorded",
            description: `${data.action === 'grant' ? 'Granted' : data.action === 'revoke' ? 'Revoked' : (data as any).decision} - ${(data as any).emotion_detected || 'N/A'}`,
            variant: data.action === 'grant' ? "default" : "destructive",
          });
        }
      };

      // Set up the callback
      webSocketService.onConsentUpdate = handleConsentUpdate;
      
      return () => {
        // Clean up the callback
        webSocketService.onConsentUpdate = undefined;
      };
    }
  }, [userId, toast]);

  // Fetch initial data
  useEffect(() => {
    if (userId) {
      fetchConsentData();
    }
  }, [userId]);

  const filteredData = showRevoked 
    ? consentData 
    : consentData.filter(entry => entry.status === 'active');

  const handleRevokeClick = (consent: ConsentEntry) => {
    setSelectedConsent(consent);
    setIsModalOpen(true);
  };

  const copyToClipboard = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      toast({
        title: "Copied to clipboard",
        description: "Transaction hash copied successfully",
      });
    } catch (err) {
      toast({
        title: "Copy failed",
        description: "Could not copy to clipboard",
        variant: "destructive",
      });
    }
  };

  const toggleHashExpansion = (txHash: string) => {
    setExpandedHash(expandedHash === txHash ? null : txHash);
  };

  const formatTxHash = (hash: string, isExpanded: boolean = false) => {
    if (!hash) return 'Pending...';
    if (isExpanded) return hash;
    return `${hash.substring(0, 16)}...`;
  };

  const ensureTxHashPrefix = (hash: string) => {
    if (!hash) return hash;
    return hash.startsWith('0x') ? hash : `0x${hash}`;
  };

  const formatTransactionTime = (timestamp: string | Date) => {
    if (!timestamp) return 'N/A';
    try {
      const date = new Date(timestamp);
      return date.toLocaleString('en-US', {
        month: 'short',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hour12: true
      });
    } catch (error) {
      return 'Invalid date';
    }
  };

  const handleRevokeConfirm = async () => {
    if (selectedConsent) {
      try {
        // Call backend API to revoke consent
        const response = await fetch(`${API_BASE_URL}/api/twins/${userId}/consents/${selectedConsent.id}`, {
          method: 'DELETE',
          headers: {
            'Content-Type': 'application/json',
          },
        });

        if (response.ok) {
          // Send real-time update via WebSocket if user is logged in
          if (userId && webSocketService.isConnected()) {
            console.log('Sending real-time consent update via WebSocket...');
            try {
              webSocketService.sendConsentUpdate({
                user_id: userId,
                action: 'revoke',
                status: 'revoked',
                data_retention_days: 0,
                allow_analytics: false,
                allow_sharing: false,
                timestamp: new Date().toISOString()
              });
            } catch (wsError) {
              console.warn('Failed to send WebSocket consent update:', wsError);
            }
          }

          toast({
            title: "Consent Revoked",
            description: `Successfully revoked consent for ${selectedConsent.appName}`,
          });
          
          // Refresh consent data
          fetchConsentData();
        } else {
          throw new Error('Failed to revoke consent');
        }
      } catch (error) {
        console.error('Error revoking consent:', error);
        toast({
          title: "Revocation Failed",
          description: "Failed to revoke consent. Please try again.",
          variant: "destructive",
        });
      }
      
      setIsModalOpen(false);
      setSelectedConsent(null);
    }
  };

  const getStatusColor = (status: string) => {
    return status === 'active' ? 'text-[#10B981] bg-green-50' : 'text-[#EF4444] bg-red-50';
  };

  if (loading) {
    return (
      <Card className={`p-6 transition-all duration-300 hover:shadow-lg ${
        darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-[#E5E7EB]'
      }`}>
        <div className="flex items-center justify-center py-8">
          <RefreshCw className="w-6 h-6 animate-spin mr-2" />
          <span className={darkMode ? 'text-gray-300' : 'text-gray-600'}>Loading consent data...</span>
        </div>
      </Card>
    );
  }

  return (
    <>
      <Card className={`p-6 transition-all duration-300 hover:shadow-lg ${
        darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-[#E5E7EB]'
      }`}>
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 bg-gradient-to-br from-[#10B981] to-[#22D3EE] rounded-lg flex items-center justify-center">
              <Shield className="w-5 h-5 text-white" />
            </div>
            <div>
              <h2 className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
                Consent Management & Blockchain Log
              </h2>
              <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
                Real-time data sharing permissions and blockchain compliance
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-3">
            <Button 
              variant="outline" 
              size="sm"
              onClick={fetchConsentData}
              disabled={loading}
            >
              <RefreshCw className={`w-4 h-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </Button>
            
            <div className="flex items-center space-x-2">
              <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
                Show Revoked
              </span>
              <Button 
                variant="ghost" 
                size="sm" 
                onClick={() => setShowRevoked(!showRevoked)}
                className="p-0"
              >
                {showRevoked ? (
                  <ToggleRight className="w-5 h-5 text-[#10B981]" />
                ) : (
                  <ToggleLeft className="w-5 h-5 text-gray-400" />
                )}
              </Button>
            </div>
          </div>
        </div>

        {error && (
          <div className="mb-4 p-4 bg-red-50 border border-red-200 rounded-lg">
            <p className="text-red-600 text-sm">Error: {error}</p>
            <Button 
              variant="outline" 
              size="sm" 
              onClick={fetchConsentData}
              className="mt-2"
            >
              Retry
            </Button>
          </div>
        )}

        {/* Recent Consent Decisions */}
        {recentDecisions.length > 0 && (
          <div className="mb-6">
            <h3 className={`text-md font-semibold mb-4 ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
              Recent Intelligent Consent Decisions
            </h3>
            <div className="grid gap-3">
              {recentDecisions.slice(0, 5).map((decision) => (
                <div
                  key={decision.id}
                  className={`p-4 rounded-lg border ${
                    darkMode ? 'bg-gray-700 border-gray-600' : 'bg-gray-50 border-gray-200'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center space-x-2">
                      {decision.consentDecision === 'granted' ? (
                        <CheckCircle className="w-5 h-5 text-green-500" />
                      ) : (
                        <XCircle className="w-5 h-5 text-red-500" />
                      )}
                      <span className={`font-medium ${
                        decision.consentDecision === 'granted' ? 'text-green-600' : 'text-red-600'
                      }`}>
                        {decision.consentDecision === 'granted' ? 'Consent Granted' : 'Consent Denied'}
                      </span>
                    </div>
                    <div className="flex items-center space-x-2">
                      <Clock className="w-4 h-4 text-gray-400" />
                      <span className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                        {new Date(decision.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                  </div>
                  
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className={`font-medium ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                        Emotion Detected:
                      </span>
                      <span className={`ml-2 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                        {decision.emotionDetected} ({Math.round((decision.confidenceScore || 0) * 100)}%)
                      </span>
                    </div>
                    <div>
                      <span className={`font-medium ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                        Analysis:
                      </span>
                      <span className={`ml-2 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                        {decision.analysisDetails || 'Automated decision'}
                      </span>
                    </div>
                  </div>
                  
                  {decision.txHash && (
                    <div className="mt-3 pt-3 border-t border-gray-300">
                      <div className="flex items-center justify-between">
                        <span className={`text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                          Blockchain Transaction:
                        </span>
                        <div className="flex items-center space-x-2">
                          <code className={`text-xs px-2 py-1 rounded ${
                            darkMode ? 'bg-gray-600 text-gray-300' : 'bg-gray-200 text-gray-700'
                          }`}>
                            {formatTxHash(decision.txHash, expandedHash === decision.txHash)}
                          </code>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => toggleHashExpansion(decision.txHash)}
                            className="p-1 h-6 w-6"
                          >
                            {expandedHash === decision.txHash ? '−' : '+'}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => copyToClipboard(decision.txHash)}
                            className="p-1 h-6 w-6"
                          >
                            <Copy className="w-3 h-3" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => window.open(`https://sepolia.etherscan.io/tx/${ensureTxHashPrefix(decision.txHash)}`, '_blank')}
                            className="p-1 h-6 w-6"
                            title="View on Sepolia Etherscan"
                          >
                            <ExternalLink className="w-3 h-3" />
                          </Button>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Data Table */}
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className={`border-b ${darkMode ? 'border-gray-700' : 'border-[#E5E7EB]'}`}>
                <th className={`text-left py-3 px-2 text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                  App Name
                </th>
                <th className={`text-left py-3 px-2 text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                  Data Shared
                </th>
                <th className={`text-left py-3 px-2 text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                  Shared On
                </th>
                <th className={`text-left py-3 px-2 text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                  Expiry
                </th>
                <th className={`text-left py-3 px-2 text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                  Status
                </th>
                <th className={`text-left py-3 px-2 text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                  Blockchain TX
                </th>
                <th className={`text-left py-3 px-2 text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                  Transaction Time
                </th>
                <th className={`text-left py-3 px-2 text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                  Action
                </th>
              </tr>
            </thead>
            <tbody>
              {filteredData.length === 0 ? (
                <tr>
                  <td colSpan={8} className={`py-8 px-2 text-center ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>
                    {consentData.length === 0 ? 'No consent records found' : 'No active consents found'}
                  </td>
                </tr>
              ) : (
                filteredData.map((entry) => (
                <tr 
                  key={entry.id}
                  className={`border-b transition-colors hover:bg-gray-50 dark:hover:bg-gray-700 ${
                    darkMode ? 'border-gray-700' : 'border-[#E5E7EB]'
                  }`}
                >
                  <td className={`py-4 px-2 font-medium ${darkMode ? 'text-white' : 'text-[#1F2937]'}`}>
                    {entry.appName}
                  </td>
                  <td className={`py-4 px-2 ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                    <div className="flex flex-wrap gap-1">
                      {entry.dataShared.slice(0, 2).map((data, idx) => (
                        <span 
                          key={idx}
                          className={`text-xs px-2 py-1 rounded-full ${
                            darkMode ? 'bg-gray-700 text-gray-300' : 'bg-gray-100 text-gray-600'
                          }`}
                        >
                          {data}
                        </span>
                      ))}
                      {entry.dataShared.length > 2 && (
                        <span className={`text-xs ${darkMode ? 'text-gray-400' : 'text-[#6B7280]'}`}>
                          +{entry.dataShared.length - 2} more
                        </span>
                      )}
                    </div>
                  </td>
                  <td className={`py-4 px-2 text-sm ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                    {entry.sharedOn}
                  </td>
                  <td className={`py-4 px-2 text-sm ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                    {entry.expiry}
                  </td>
                  <td className="py-4 px-2">
                    <span className={`text-xs px-2 py-1 rounded-full font-medium ${
                      entry.status === 'active' 
                        ? 'text-[#10B981] bg-green-50 dark:bg-green-900/20' 
                        : 'text-[#EF4444] bg-red-50 dark:bg-red-900/20'
                    }`}>
                      {entry.status.charAt(0).toUpperCase() + entry.status.slice(1)}
                    </span>
                  </td>
                  <td className={`py-4 px-2 ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                    <div className="flex items-center space-x-2">
                      <code className={`text-xs px-2 py-1 rounded ${
                        darkMode ? 'bg-gray-600 text-gray-300' : 'bg-gray-100 text-gray-700'
                      }`}>
                        {formatTxHash(entry.blockchainTx, expandedHash === entry.blockchainTx)}
                      </code>
                      {entry.blockchainTx && (
                        <>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => toggleHashExpansion(entry.blockchainTx)}
                            className="p-1 h-6 w-6"
                            title="Toggle full hash"
                          >
                            {expandedHash === entry.blockchainTx ? '−' : '+'}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => copyToClipboard(entry.blockchainTx)}
                            className="p-1 h-6 w-6"
                            title="Copy transaction hash"
                          >
                            <Copy className="w-3 h-3" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => window.open(`https://sepolia.etherscan.io/tx/${ensureTxHashPrefix(entry.blockchainTx)}`, '_blank')}
                            className="p-1 h-6 w-6"
                            title="View on Sepolia Etherscan"
                          >
                            <ExternalLink className="w-3 h-3" />
                          </Button>
                        </>
                      )}
                    </div>
                  </td>
                  <td className={`py-4 px-2 text-sm ${darkMode ? 'text-gray-300' : 'text-[#6B7280]'}`}>
                    {formatTransactionTime(entry.timestamp)}
                  </td>
                  <td className="py-4 px-2">
                    {entry.status === 'active' ? (
                      <Button 
                        variant="outline" 
                        size="sm"
                        onClick={() => handleRevokeClick(entry)}
                        className="text-[#EF4444] border-[#EF4444] hover:bg-red-50 dark:hover:bg-red-900/20"
                      >
                        Revoke
                      </Button>
                    ) : (
                      <span className={`text-xs ${darkMode ? 'text-gray-500' : 'text-[#6B7280]'}`}>
                        Revoked
                      </span>
                    )}
                  </td>
                </tr>
              ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <ConsentRevokeModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onConfirm={handleRevokeConfirm}
        consent={selectedConsent}
        darkMode={darkMode}
      />
    </>
  );
};

export default ConsentLogPanel;
