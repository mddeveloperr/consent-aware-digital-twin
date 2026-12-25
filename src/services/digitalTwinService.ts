/**
 * Digital Twin API Service
 * Handles all API calls related to Digital Twin operations
 */

const API_BASE_URL = `${import.meta.env.VITE_API_URL || 'http://localhost:5002'}/api`;

export interface DigitalTwinData {
  user_id: string;
  name: string;
  email?: string;
  attributes?: {
    [key: string]: any;
  };
}

export interface DigitalTwinResponse {
  success: boolean;
  data?: any;
  error?: string;
  message?: string;
}

/**
 * Create a new Digital Twin
 */
export const createDigitalTwin = async (userData: {
  user_id: string;
  name: string;
  email?: string;
}): Promise<DigitalTwinResponse> => {
  try {
    console.log('Creating Digital Twin for user:', userData);
    
    const response = await fetch(`${API_BASE_URL}/twins`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        user_id: userData.user_id,
        username: userData.name,  // Server expects 'username', not 'name'
        email: userData.email || `${userData.user_id}@digitaltwin.local`,
        metadata: {
          created_at: new Date().toISOString(),
          login_count: 1,
          last_emotion: null,
          mood_score: 0.5,
          privacy_score: 85
        }
      }),
    });

    const data = await response.json();
    
    if (!response.ok) {
      throw new Error(data.error || `HTTP ${response.status}`);
    }

    console.log('Digital Twin created successfully:', data);
    return {
      success: true,
      data: data.data,
      message: data.message || 'Digital Twin created successfully'
    };
  } catch (error) {
    console.error('Error creating Digital Twin:', error);
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    };
  }
};

/**
 * Get Digital Twin by user ID
 */
export const getDigitalTwin = async (userId: string): Promise<DigitalTwinResponse> => {
  try {
    console.log('Fetching Digital Twin for user:', userId);
    
    const response = await fetch(`${API_BASE_URL}/twins/${encodeURIComponent(userId)}`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    const data = await response.json();
    
    if (!response.ok) {
      throw new Error(data.error || `HTTP ${response.status}`);
    }

    console.log('Digital Twin fetched successfully:', data);
    return {
      success: true,
      data: data.data
    };
  } catch (error) {
    console.error('Error fetching Digital Twin:', error);
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    };
  }
};

/**
 * Get Digital Twin dashboard data
 */
export const getDashboardData = async (userId: string): Promise<DigitalTwinResponse> => {
  try {
    console.log('Fetching dashboard data for user:', userId);
    
    const response = await fetch(`${API_BASE_URL}/twins/${encodeURIComponent(userId)}/dashboard`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    const data = await response.json();
    
    if (!response.ok) {
      throw new Error(data.error || `HTTP ${response.status}`);
    }

    console.log('Dashboard data fetched successfully:', data);
    return {
      success: true,
      data: data.data
    };
  } catch (error) {
    console.error('Error fetching dashboard data:', error);
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    };
  }
};

/**
 * Create or update Digital Twin on login
 * This ensures every user has a digital twin record
 */
export const ensureDigitalTwin = async (userData: {
  user_id: string;
  name: string;
  email?: string;
}): Promise<DigitalTwinResponse> => {
  try {
    // First try to get existing Digital Twin
    const existingTwin = await getDigitalTwin(userData.user_id);
    
    if (existingTwin.success && existingTwin.data) {
      console.log('Digital Twin already exists for user:', userData.user_id);
      return existingTwin;
    }
    
    // If doesn't exist, create new one
    console.log('Digital Twin not found, creating new one for user:', userData.user_id);
    return await createDigitalTwin(userData);
    
  } catch (error) {
    console.error('Error ensuring Digital Twin:', error);
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error'
    };
  }
};

export default {
  createDigitalTwin,
  getDigitalTwin,
  getDashboardData,
  ensureDigitalTwin
};
