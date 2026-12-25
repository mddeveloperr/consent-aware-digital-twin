/**
 * Twin Sync Status Component
 * 
 * Shows synchronization status between twin and actual databases
 * Displays mismatches, data integrity score, and auto-sync status
 */

import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { 
  RefreshCw, 
  AlertTriangle, 
  CheckCircle, 
  Clock, 
  Database,
  Zap,
  TrendingUp,
  Settings,
  Info
} from 'lucide-react';
import { 
  compareTwinData, 
  synchronizeTwinData, 
  autoSyncManager,
  SyncReport,
  RecordMismatch 
} from '../services/twinSynchronizationService';

interface TwinSyncStatusProps {
  userId?: string;
  darkMode?: boolean;
  className?: string;
}

const TwinSyncStatus: React.FC<TwinSyncStatusProps> = ({ 
  userId, 
  darkMode = false, 
  className = '' 
}) => {
  const [syncReport, setSyncReport] = useState<SyncReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [autoSyncEnabled, setAutoSyncEnabled] = useState(false);
  const [lastSyncTime, setLastSyncTime] = useState<string>('');
  const [syncError, setSyncError] = useState<string>('');

  // Check sync status
  const checkSyncStatus = async () => {
    if (!userId) return;
    
    setLoading(true);
    setSyncError('');
    
    try {
      const result = await compareTwinData(userId, 20);
      
      if (result.success && result.data) {
        setSyncReport(result.data);
        setLastSyncTime(new Date().toLocaleTimeString());
      } else {
        setSyncError(result.error || 'Failed to check sync status');
      }
    } catch (error) {
      setSyncError(error instanceof Error ? error.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  // Perform manual sync
  const performManualSync = async () => {
    if (!userId) return;
    
    setLoading(true);
    setSyncError('');
    
    try {
      const result = await synchronizeTwinData(userId, ['missing_record', 'field_mismatch', 'extra_record']);
      
      if (result.success && result.data) {
        // Refresh sync status after successful sync
        await checkSyncStatus();
      } else {
        setSyncError(result.error || 'Sync failed');
      }
    } catch (error) {
      setSyncError(error instanceof Error ? error.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  // Toggle auto-sync
  const toggleAutoSync = () => {
    if (!userId) return;
    
    if (autoSyncEnabled) {
      autoSyncManager.stop();
      setAutoSyncEnabled(false);
    } else {
      autoSyncManager.start(userId);
      setAutoSyncEnabled(true);
    }
  };

  // Setup auto-sync callbacks
  useEffect(() => {
    if (!userId) return;

    // Configure auto-sync callbacks
    const onSyncComplete = (report: SyncReport) => {
      setSyncReport(report);
      setLastSyncTime(new Date().toLocaleTimeString());
      setSyncError('');
    };

    const onSyncError = (error: string) => {
      setSyncError(error);
    };

    // Update auto-sync manager
    autoSyncManager.setUserId(userId);
    autoSyncManager['onSyncComplete'] = onSyncComplete;
    autoSyncManager['onSyncError'] = onSyncError;

    // Initial sync check
    checkSyncStatus();

    // Check if auto-sync should start
    const status = autoSyncManager.getStatus();
    if (!status.running) {
      autoSyncManager.start(userId);
      setAutoSyncEnabled(true);
    }

    // Cleanup on unmount
    return () => {
      autoSyncManager.stop();
      setAutoSyncEnabled(false);
    };
  }, [userId]);

  // Get severity badge color
  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'critical': return 'bg-red-500 text-white';
      case 'high': return 'bg-orange-500 text-white';
      case 'medium': return 'bg-yellow-500 text-black';
      case 'low': return 'bg-blue-500 text-white';
      default: return 'bg-gray-500 text-white';
    }
  };

  // Get integrity score color
  const getIntegrityScoreColor = (score: number) => {
    if (score >= 90) return 'text-green-600';
    if (score >= 70) return 'text-yellow-600';
    return 'text-red-600';
  };

  if (!userId) {
    return (
      <Card className={`${className} ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}>
        <CardContent className="p-4">
          <div className="flex items-center justify-center text-gray-500">
            <Database className="w-5 h-5 mr-2" />
            <span>No user selected for sync monitoring</span>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className={`${className} ${darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'}`}>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <CardTitle className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            <Database className="w-5 h-5 inline mr-2" />
            Twin Sync Status
          </CardTitle>
          <div className="flex items-center space-x-2">
            <Button
              variant="outline"
              size="sm"
              onClick={toggleAutoSync}
              disabled={loading}
              className={`${autoSyncEnabled ? 'bg-green-100 border-green-300' : ''}`}
            >
              <Zap className={`w-4 h-4 mr-1 ${autoSyncEnabled ? 'text-green-600' : ''}`} />
              Auto
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={checkSyncStatus}
              disabled={loading}
            >
              {loading ? (
                <RefreshCw className="w-4 h-4 animate-spin" />
              ) : (
                <RefreshCw className="w-4 h-4" />
              )}
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {/* Error Display */}
        {syncError && (
          <div className="flex items-center p-3 bg-red-50 border border-red-200 rounded-md">
            <AlertTriangle className="w-4 h-4 text-red-500 mr-2" />
            <span className="text-sm text-red-700">{syncError}</span>
          </div>
        )}

        {/* Sync Status Overview */}
        {syncReport && (
          <>
            <div className="grid grid-cols-2 gap-4">
              {/* Data Integrity Score */}
              <div className="text-center">
                <div className={`text-2xl font-bold ${getIntegrityScoreColor(syncReport.summary.data_integrity_score)}`}>
                  {syncReport.summary.data_integrity_score}%
                </div>
                <div className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                  Data Integrity
                </div>
              </div>

              {/* Sync Status */}
              <div className="text-center">
                {syncReport.summary.records_match ? (
                  <div className="flex flex-col items-center">
                    <CheckCircle className="w-8 h-8 text-green-500 mb-1" />
                    <span className="text-sm text-green-600 font-medium">In Sync</span>
                  </div>
                ) : (
                  <div className="flex flex-col items-center">
                    <AlertTriangle className="w-8 h-8 text-orange-500 mb-1" />
                    <span className="text-sm text-orange-600 font-medium">
                      {syncReport.summary.total_mismatches} Issues
                    </span>
                  </div>
                )}
              </div>
            </div>

            {/* Record Counts */}
            <div className="grid grid-cols-3 gap-2 text-center">
              <div>
                <div className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  {syncReport.total_actual_records}
                </div>
                <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                  Actual DB
                </div>
              </div>
              <div>
                <div className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  {syncReport.total_twin_records}
                </div>
                <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                  Twin
                </div>
              </div>
              <div>
                <div className={`text-lg font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  {syncReport.emotions_compared}
                </div>
                <div className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                  Compared
                </div>
              </div>
            </div>

            {/* Mismatches by Severity */}
            {syncReport.summary.total_mismatches > 0 && (
              <div className="space-y-2">
                <div className={`text-sm font-medium ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                  Issues by Severity:
                </div>
                <div className="flex flex-wrap gap-2">
                  {syncReport.summary.critical_mismatches > 0 && (
                    <Badge className="bg-red-500 text-white">
                      Critical: {syncReport.summary.critical_mismatches}
                    </Badge>
                  )}
                  {syncReport.summary.high_mismatches > 0 && (
                    <Badge className="bg-orange-500 text-white">
                      High: {syncReport.summary.high_mismatches}
                    </Badge>
                  )}
                  {(syncReport.summary.total_mismatches - syncReport.summary.critical_mismatches - syncReport.summary.high_mismatches) > 0 && (
                    <Badge className="bg-yellow-500 text-black">
                      Other: {syncReport.summary.total_mismatches - syncReport.summary.critical_mismatches - syncReport.summary.high_mismatches}
                    </Badge>
                  )}
                </div>
              </div>
            )}

            {/* Sync Actions */}
            {syncReport.summary.sync_needed && (
              <div className="pt-2 border-t border-gray-200">
                <Button
                  onClick={performManualSync}
                  disabled={loading}
                  className="w-full"
                  variant="default"
                >
                  {loading ? (
                    <>
                      <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                      Synchronizing...
                    </>
                  ) : (
                    <>
                      <TrendingUp className="w-4 h-4 mr-2" />
                      Sync Now ({syncReport.summary.total_mismatches} issues)
                    </>
                  )}
                </Button>
              </div>
            )}

            {/* Last Sync Time */}
            {lastSyncTime && (
              <div className="flex items-center justify-center text-xs text-gray-500">
                <Clock className="w-3 h-3 mr-1" />
                Last checked: {lastSyncTime}
                {autoSyncEnabled && (
                  <span className="ml-2 text-green-600">
                    • Auto-sync ON
                  </span>
                )}
              </div>
            )}

            {/* Recommendations */}
            {syncReport.recommendations.length > 0 && (
              <div className="pt-2 border-t border-gray-200">
                <div className={`text-sm font-medium mb-2 ${darkMode ? 'text-gray-300' : 'text-gray-700'}`}>
                  <Info className="w-4 h-4 inline mr-1" />
                  Recommendations:
                </div>
                <div className="space-y-1">
                  {syncReport.recommendations.slice(0, 2).map((rec, index) => (
                    <div key={index} className={`text-xs ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                      • {rec}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}

        {/* Loading State */}
        {loading && !syncReport && (
          <div className="flex items-center justify-center py-8">
            <RefreshCw className="w-6 h-6 animate-spin mr-2" />
            <span className={darkMode ? 'text-gray-400' : 'text-gray-600'}>
              Checking sync status...
            </span>
          </div>
        )}
      </CardContent>
    </Card>
  );
};

export default TwinSyncStatus;
