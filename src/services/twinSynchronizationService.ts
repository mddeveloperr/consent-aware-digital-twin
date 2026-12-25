/**
 * Twin Synchronization Service
 * 
 * Handles automatic synchronization between twin database and actual database
 * Provides mismatch detection and automatic sync capabilities
 */

const API_BASE_URL = `${import.meta.env.VITE_API_URL || 'http://localhost:5002'}/api`;

export interface FieldMismatch {
  field_name: string;
  actual_value: any;
  twin_value: any;
  severity: 'critical' | 'high' | 'medium' | 'low';
  description: string;
}

export interface RecordMismatch {
  record_id: string;
  record_type: string;
  mismatch_type: 'missing_record' | 'extra_record' | 'field_mismatch' | 'count_mismatch';
  severity: 'critical' | 'high' | 'medium' | 'low';
  description: string;
  detected_at: string;
  field_mismatches: FieldMismatch[];
  has_actual_record: boolean;
  has_twin_record: boolean;
}

export interface SyncSummary {
  total_actual_records: number;
  total_twin_records: number;
  total_mismatches: number;
  critical_mismatches: number;
  high_mismatches: number;
  records_match: boolean;
  count_difference: number;
  sync_needed: boolean;
  data_integrity_score: number;
}

export interface SyncReport {
  user_id: string;
  scan_timestamp: string;
  total_actual_records: number;
  total_twin_records: number;
  emotions_compared: number;
  summary: SyncSummary;
  recommendations: string[];
  mismatches: RecordMismatch[];
}

export interface SyncResult {
  user_id: string;
  sync_timestamp: string;
  records_synced: number;
  records_updated: number;
  records_deleted: number;
  success: boolean;
  errors: string[];
  api_endpoint: string;
  mismatch_types_filter?: string[];
}

export interface SynchronizerStatus {
  service: string;
  available: boolean;
  status: string;
  version: string;
  capabilities: {
    field_level_comparison: boolean;
    mismatch_highlighting: boolean;
    selective_sync: boolean;
    severity_levels: string[];
    mismatch_types: string[];
    supported_record_types: string[];
  };
  field_priorities: {
    critical_fields: string[];
    important_fields: string[];
    secondary_fields: string[];
  };
}

/**
 * Get synchronizer status and capabilities
 */
export const getSynchronizerStatus = async (): Promise<{success: boolean, data?: SynchronizerStatus, error?: string}> => {
  try {
    const response = await fetch(`${API_BASE_URL}/sync/enhanced/status`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    const result = await response.json();
    
    if (!response.ok) {
      throw new Error(result.error || `HTTP ${response.status}`);
    }

    return {
      success: true,
      data: result.data
    };
  } catch (error) {
    console.error('Error fetching synchronizer status:', error);
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    };
  }
};

/**
 * Compare twin data with actual database
 */
export const compareTwinData = async (userId: string, limit: number = 50): Promise<{success: boolean, data?: SyncReport, error?: string}> => {
  try {
    const response = await fetch(`${API_BASE_URL}/sync/enhanced/${encodeURIComponent(userId)}/compare?limit=${limit}`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    const result = await response.json();
    
    if (!response.ok) {
      throw new Error(result.error || `HTTP ${response.status}`);
    }

    return {
      success: true,
      data: result.data
    };
  } catch (error) {
    console.error('Error comparing twin data:', error);
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    };
  }
};

/**
 * Perform dry run sync (preview mode)
 */
export const previewSync = async (
  userId: string, 
  mismatchTypes?: string[]
): Promise<{success: boolean, data?: any, error?: string}> => {
  try {
    const requestBody = {
      dry_run: true,
      mismatch_types: mismatchTypes
    };

    const response = await fetch(`${API_BASE_URL}/sync/enhanced/${encodeURIComponent(userId)}/sync`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(requestBody)
    });

    const result = await response.json();
    
    if (!response.ok) {
      throw new Error(result.error || `HTTP ${response.status}`);
    }

    return {
      success: true,
      data: result.data
    };
  } catch (error) {
    console.error('Error previewing sync:', error);
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    };
  }
};

/**
 * Perform actual synchronization
 */
export const synchronizeTwinData = async (
  userId: string, 
  mismatchTypes?: string[]
): Promise<{success: boolean, data?: SyncResult, error?: string}> => {
  try {
    const requestBody = {
      dry_run: false,
      mismatch_types: mismatchTypes || ['missing_record', 'field_mismatch', 'extra_record']
    };

    const response = await fetch(`${API_BASE_URL}/sync/enhanced/${encodeURIComponent(userId)}/sync`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(requestBody)
    });

    const result = await response.json();
    
    if (!response.ok) {
      throw new Error(result.error || `HTTP ${response.status}`);
    }

    return {
      success: true,
      data: result.data
    };
  } catch (error) {
    console.error('Error synchronizing twin data:', error);
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    };
  }
};

/**
 * Auto-sync manager class for periodic synchronization
 */
export class AutoSyncManager {
  private intervalId: NodeJS.Timeout | null = null;
  private isRunning = false;
  private userId: string | null = null;
  private syncInterval = 60000; // 1 minute in milliseconds
  private onSyncComplete?: (report: SyncReport) => void;
  private onSyncError?: (error: string) => void;

  constructor(
    userId?: string,
    onSyncComplete?: (report: SyncReport) => void,
    onSyncError?: (error: string) => void
  ) {
    this.userId = userId || null;
    this.onSyncComplete = onSyncComplete;
    this.onSyncError = onSyncError;
  }

  /**
   * Start automatic synchronization
   */
  start(userId?: string): void {
    if (this.isRunning) {
      console.warn('Auto-sync is already running');
      return;
    }

    if (userId) {
      this.userId = userId;
    }

    if (!this.userId) {
      console.error('Cannot start auto-sync: no user ID provided');
      return;
    }

    console.log(`🔄 Starting auto-sync for user ${this.userId} (every ${this.syncInterval / 1000}s)`);
    
    this.isRunning = true;
    
    // Run initial sync immediately
    this.performSync();
    
    // Set up periodic sync
    this.intervalId = setInterval(() => {
      this.performSync();
    }, this.syncInterval);
  }

  /**
   * Stop automatic synchronization
   */
  stop(): void {
    if (!this.isRunning) {
      return;
    }

    console.log('⏹️ Stopping auto-sync');
    
    if (this.intervalId) {
      clearInterval(this.intervalId);
      this.intervalId = null;
    }
    
    this.isRunning = false;
  }

  /**
   * Update user ID for sync
   */
  setUserId(userId: string): void {
    const wasRunning = this.isRunning;
    
    if (wasRunning) {
      this.stop();
    }
    
    this.userId = userId;
    
    if (wasRunning) {
      this.start();
    }
  }

  /**
   * Set sync interval (in seconds)
   */
  setSyncInterval(seconds: number): void {
    this.syncInterval = seconds * 1000;
    
    if (this.isRunning) {
      // Restart with new interval
      this.stop();
      this.start();
    }
  }

  /**
   * Get current sync status
   */
  getStatus(): {running: boolean, userId: string | null, intervalSeconds: number} {
    return {
      running: this.isRunning,
      userId: this.userId,
      intervalSeconds: this.syncInterval / 1000
    };
  }

  /**
   * Perform sync operation
   */
  private async performSync(): Promise<void> {
    if (!this.userId) {
      return;
    }

    try {
      console.log(`🔍 Auto-sync: Checking sync status for user ${this.userId}`);
      
      // First compare to see if sync is needed
      const compareResult = await compareTwinData(this.userId, 20);
      
      if (!compareResult.success || !compareResult.data) {
        throw new Error(compareResult.error || 'Comparison failed');
      }

      const report = compareResult.data;
      
      console.log(`📊 Auto-sync: Found ${report.summary.total_mismatches} mismatches (Integrity: ${report.summary.data_integrity_score}%)`);
      
      // If mismatches found, just report them (don't auto-fix)
      if (report.summary.sync_needed && report.summary.total_mismatches > 0) {
        console.log(`⚠️ Auto-sync: Found ${report.summary.total_mismatches} mismatches - user action required`);
        console.log('🔄 Auto-sync: Mismatches detected but not auto-fixing (manual sync required)');
        
        // Just report the mismatches, don't fix automatically
        if (this.onSyncComplete) {
          this.onSyncComplete(report);
        }
      } else {
        console.log('✅ Auto-sync: No synchronization needed - databases are in sync');
        if (this.onSyncComplete) {
          this.onSyncComplete(report);
        }
      }
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : 'Unknown sync error';
      console.error('❌ Auto-sync error:', errorMsg);
      
      if (this.onSyncError) {
        this.onSyncError(errorMsg);
      }
    }
  }
}

// Export a singleton instance for global use
export const autoSyncManager = new AutoSyncManager();
