/**
 * WebSocket Service for Real-time Digital Twin Updates
 * Connects to the Flask-SocketIO backend for live updates
 */

import { io, Socket } from 'socket.io-client';

export interface EmotionUpdate {
  emotion: string;
  confidence: number;
  timestamp: string;
  context?: string;
  source?: string;
  processing_time?: number;
  faces_detected?: number;
  ui_update_only?: boolean;
}

export interface ConsentUpdate {
  action: string;
  status: string;
  data_retention_days: number;
  allow_analytics: boolean;
  allow_sharing: boolean;
  timestamp: string;
  emotional_context?: any;
  confidence?: number;
  trust_score?: number;
}

export interface TwinUpdate {
  update_type: string;
  changed_features: string[];
  attributes: any;
  timestamp: string;
}

export interface SystemNotification {
  level: 'info' | 'warning' | 'error';
  title: string;
  message: string;
  action_required: boolean;
  timestamp: string;
}

export interface ConnectionStats {
  active_connections: number;
}

export interface SyncStatus {
  status: 'active' | 'error' | 'inactive';
  message: string;
  emotions_copied?: number;
  twin_exists?: boolean;
  error?: string;
}

class WebSocketService {
  private socket: Socket | null = null;
  private userId: string | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;
  
  // Event callbacks
  public onEmotionUpdate?: (emotion: EmotionUpdate) => void;
  public onConsentUpdate?: (consent: ConsentUpdate) => void;
  public onTwinUpdate?: (twin: TwinUpdate) => void;
  public onSystemNotification?: (notification: SystemNotification) => void;
  public onConnectionChange?: (connected: boolean) => void;
  public onConnectionStats?: (stats: ConnectionStats) => void;
  public onSyncStatus?: (status: SyncStatus) => void;

  /**
   * Connect to WebSocket server for a specific user
   */
  connect(userId: string): void {
    if (this.socket?.connected && this.userId === userId) {
      console.log('Already connected to WebSocket for user:', userId);
      return;
    }

    this.disconnect(); // Disconnect any existing connection
    this.userId = userId;

    console.log('Connecting to WebSocket for user:', userId);

    // Create socket connection with user_id parameter
    this.socket = io(`${import.meta.env.VITE_API_URL || 'http://localhost:5002'}`, {
      query: { user_id: userId },
      transports: ['websocket', 'polling'], // Try websocket first, fallback to polling
      upgrade: true,
      reconnection: true,
      reconnectionAttempts: this.maxReconnectAttempts,
      reconnectionDelay: this.reconnectDelay,
      timeout: 30000, // Increase timeout
      forceNew: true, // Force a new connection
      autoConnect: true,
      rememberUpgrade: false, // Don't remember the transport upgrade
    });

    this.setupEventListeners();
  }

  /**
   * Disconnect from WebSocket server
   */
  disconnect(): void {
    if (this.socket) {
      console.log('Disconnecting from WebSocket');
      this.socket.disconnect();
      this.socket = null;
      this.userId = null;
      this.reconnectAttempts = 0;
    }
  }

  /**
   * Check if WebSocket is connected
   */
  isConnected(): boolean {
    return this.socket?.connected || false;
  }

  /**
   * Send ping to server to check connection health
   */
  ping(): void {
    if (this.socket?.connected) {
      this.socket.emit('ping', { user_id: this.userId });
    }
  }

  /**
   * Send emotion update to server for real-time broadcasting
   */
  sendEmotionUpdate(emotionData: {
    user_id: string;
    emotion: string;
    confidence: number;
    timestamp: string;
    source?: string;
    processing_time?: number | null;
    faces_detected?: number | null;
    ui_update_only?: boolean;
  }): void {
    if (this.socket?.connected) {
      console.log('Sending emotion update:', emotionData);
      this.socket.emit('emotion_update', emotionData);
    } else {
      console.warn('WebSocket not connected, cannot send emotion update');
    }
  }

  /**
   * Send consent update to server for real-time broadcasting
   */
  sendConsentUpdate(consentData: {
    user_id: string;
    action: string;
    status: string;
    data_retention_days: number;
    allow_analytics: boolean;
    allow_sharing: boolean;
    timestamp: string;
    emotional_context?: any;
    confidence?: number;
    trust_score?: number;
  }): void {
    if (this.socket?.connected) {
      console.log('Sending consent update:', consentData);
      this.socket.emit('consent_update', consentData);
    } else {
      console.warn('WebSocket not connected, cannot send consent update');
    }
  }

  /**
   * Setup event listeners for WebSocket events
   */
  private setupEventListeners(): void {
    if (!this.socket) return;

    // Connection events
    this.socket.on('connect', () => {
      console.log('Connected to Digital Twin WebSocket server');
      this.reconnectAttempts = 0;
      this.onConnectionChange?.(true);
    });

    this.socket.on('disconnect', (reason) => {
      console.log('Disconnected from WebSocket server:', reason);
      this.onConnectionChange?.(false);
    });

    this.socket.on('connect_error', (error) => {
      console.error('WebSocket connection error:', error);
      this.reconnectAttempts++;
      
      if (this.reconnectAttempts >= this.maxReconnectAttempts) {
        console.error('Max reconnection attempts reached');
        this.onConnectionChange?.(false);
      }
    });

    // Welcome message
    this.socket.on('connected', (data) => {
      console.log('WebSocket welcome message:', data);
    });

    // Ping/Pong for connection health
    this.socket.on('pong', (data) => {
      console.log('WebSocket pong received:', data);
    });

    // Connection stats
    this.socket.on('connection_stats', (stats: ConnectionStats) => {
      this.onConnectionStats?.(stats);
    });

    // Real-time digital twin updates
    this.socket.on('emotion_update', (data: EmotionUpdate) => {
      console.log('Emotion update received:', data);
      this.onEmotionUpdate?.(data);
    });

    this.socket.on('consent_update', (data: ConsentUpdate) => {
      console.log('Consent update received:', data);
      this.onConsentUpdate?.(data);
    });

    this.socket.on('twin_update', (data: TwinUpdate) => {
      console.log('Twin update received:', data);
      this.onTwinUpdate?.(data);
    });

    this.socket.on('system_notification', (data: SystemNotification) => {
      console.log('System notification received:', data);
      this.onSystemNotification?.(data);
    });

    this.socket.on('sync_status', (data: SyncStatus) => {
      console.log('Sync status received:', data);
      this.onSyncStatus?.(data);
    });
  }
}

// Export singleton instance
export const webSocketService = new WebSocketService();
export default WebSocketService;
