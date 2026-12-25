/**
 * Emotion Data Service
 * Handles API calls for emotion history and consent data
 */

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5002';

export interface EmotionRecord {
  _id: string;
  user_id: string;
  emotion: string;
  confidence: number;
  timestamp: string;
  source: string;
  context?: string;
  session_id?: string;
  processing_time?: number;
  faces_detected?: number;
}

export interface ConsentRecord {
  _id: string;
  user_id: string;
  action: string;
  status: string;
  data_retention_days: number;
  allow_analytics: boolean;
  allow_sharing: boolean;
  timestamp: string;
  consent_type?: string;
  service_name?: string;
  app_name?: string;
  is_active: boolean;
}

export interface EmotionHistoryResponse {
  success: boolean;
  emotions: EmotionRecord[];
  total: number;
  user_id: string;
  error?: string;
}

export interface ConsentDataResponse {
  success: boolean;
  consents: ConsentRecord[];
  total_consents: number;
  active_consents: number;
  revoked_consents: number;
  total_apps: number;
  apps: string[];
  user_id: string;
  error?: string;
}

export interface DashboardDataResponse {
  success: boolean;
  data: any;
  error?: string;
}

/**
 * Save emotion data to the database
 */
export const saveEmotion = async (userId: string, emotionData: {
  emotion: string;
  confidence: number;
  timestamp?: string;
  source?: string;
  context?: string;
  processing_time?: number;
  faces_detected?: number;
}): Promise<{ success: boolean; error?: string }> => {
  try {
    const response = await fetch(`${API_BASE_URL}/api/dt/users/${userId}/emotions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        emotion: emotionData.emotion,
        confidence: emotionData.confidence,
        context: emotionData.context || 'real_time_detection',
        timestamp: emotionData.timestamp || new Date().toISOString(),
        source: emotionData.source || 'api',
        processing_time: emotionData.processing_time,
        faces_detected: emotionData.faces_detected,
      }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();
    console.log('Saved emotion to database:', data);

    return {
      success: data.success || data.status === 'success' || true,
    };
  } catch (error) {
    console.error('Error saving emotion to database:', error);
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error',
    };
  }
};

/**
 * Fetch emotion history for a user
 */
export const fetchEmotionHistory = async (userId: string, limit: number = 10): Promise<EmotionHistoryResponse> => {
  try {
    const response = await fetch(`${API_BASE_URL}/api/twins/${userId}/emotions?limit=${limit}`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();
    console.log('Fetched emotion history:', data);

    return {
      success: data.status === 'success' || data.success || true,
      emotions: data.data?.emotions || data.emotions || [],
      total: data.data?.total || data.total || data.count || 0,
      user_id: userId,
    };
  } catch (error) {
    console.error('Error fetching emotion history:', error);
    return {
      success: false,
      emotions: [],
      total: 0,
      user_id: userId,
      error: error instanceof Error ? error.message : 'Unknown error',
    };
  }
};

/**
 * Fetch consent data for a user
 */
export const fetchConsentData = async (userId: string): Promise<ConsentDataResponse> => {
  try {
    const response = await fetch(`${API_BASE_URL}/api/twins/${userId}/consent`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();
    console.log('Fetched consent data:', data);

    return {
      success: data.status === 'success' || data.success || true,
      consents: data.data?.consents || data.consents || [],
      total_consents: data.data?.total_consents || data.total_consents || 0,
      active_consents: data.data?.active_consents || data.active_consents || 0,
      revoked_consents: data.data?.revoked_consents || data.revoked_consents || 0,
      total_apps: data.data?.total_apps || data.total_apps || 0,
      apps: data.data?.apps || data.apps || [],
      user_id: userId,
    };
  } catch (error) {
    console.error('Error fetching consent data:', error);
    return {
      success: false,
      consents: [],
      total_consents: 0,
      active_consents: 0,
      revoked_consents: 0,
      total_apps: 0,
      apps: [],
      user_id: userId,
      error: error instanceof Error ? error.message : 'Unknown error',
    };
  }
};

/**
 * Fetch dashboard data for a user
 */
export const fetchDashboardData = async (userId: string): Promise<DashboardDataResponse> => {
  try {
    const response = await fetch(`${API_BASE_URL}/api/twins/${userId}/dashboard`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();
    console.log('Fetched dashboard data:', data);

    return {
      success: data.success || true,
      data: data.data || {},
    };
  } catch (error) {
    console.error('Error fetching dashboard data:', error);
    return {
      success: false,
      data: {},
      error: error instanceof Error ? error.message : 'Unknown error',
    };
  }
};
