import React, { useState, useEffect } from 'react';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  BarChart3,
  TrendingUp,
  Users,
  CheckCircle,
  XCircle,
  AlertTriangle,
  RefreshCw,
  Download,
  Brain,
  Target,
  Activity
} from 'lucide-react';

interface AnalyticsData {
  overview: {
    total_decisions: number;
    total_users: number;
    grant_count: number;
    revoke_count: number;
    grant_percentage: number;
    revoke_percentage: number;
    average_confidence: number;
    average_trust_score: number;
  };
  by_emotion: {
    [emotion: string]: {
      total: number;
      grant: number;
      revoke: number;
      grant_percentage: number;
      revoke_percentage: number;
      average_confidence: number;
      average_trust_score: number;
    };
  };
  by_risk_level: {
    [risk: string]: {
      count: number;
      percentage: number;
    };
  };
  recent_decisions: Array<{
    user_id: string;
    decision: string;
    emotion: string;
    confidence: number;
    trust_score: number;
    stability_score?: number;
    trend?: number;
    risk_level: string;
    timestamp: string;
  }>;
  performance_metrics: {
    emotion_detection_accuracy: number;
    model_architecture: string;
    emotion_classes: number;
    total_training_samples: number;
    model_test_accuracy: number;
  };
  timestamp: string;
}

export default function ConsentAnalyticsDashboard() {
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(false);

  const fetchAnalytics = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await fetch(`${import.meta.env.VITE_API_URL || 'http://localhost:5002'}/api/consent/analytics/system`);
      const result = await response.json();
      
      if (result.status === 'success' && result.data) {
        setAnalytics(result.data);
      } else {
        setError(result.error || 'Failed to fetch analytics');
      }
    } catch (err) {
      setError('Network error: Unable to fetch analytics');
      console.error('Analytics fetch error:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAnalytics();
  }, []);

  useEffect(() => {
    if (autoRefresh) {
      const interval = setInterval(fetchAnalytics, 10000); // Refresh every 10 seconds
      return () => clearInterval(interval);
    }
  }, [autoRefresh]);

  const downloadReport = () => {
    if (!analytics) return;
    
    const reportData = JSON.stringify(analytics, null, 2);
    const blob = new Blob([reportData], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `consent-analytics-${new Date().toISOString().split('T')[0]}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const getEmotionIcon = (emotion: string) => {
    const icons: { [key: string]: string } = {
      happiness: '😊',
      neutral: '😐',
      surprise: '😲',
      sadness: '😢',
      anger: '😠',
      fear: '😨',
      disgust: '🤢',
      contempt: '😤'
    };
    return icons[emotion] || '🤔';
  };

  const getRiskColor = (risk: string) => {
    const colors: { [key: string]: string } = {
      low: 'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200',
      medium: 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200',
      high: 'bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200',
      critical: 'bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200'
    };
    return colors[risk] || 'bg-gray-100 text-gray-800';
  };

  if (loading && !analytics) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <Card className="border-red-200 bg-red-50 dark:border-red-800 dark:bg-red-950">
          <CardContent className="pt-6">
            <div className="flex items-center gap-2 text-red-800 dark:text-red-200">
              <AlertTriangle className="w-5 h-5" />
              <p>{error}</p>
            </div>
            <Button onClick={fetchAnalytics} className="mt-4" variant="outline">
              <RefreshCw className="w-4 h-4 mr-2" />
              Retry
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!analytics) return null;

  return (
    <div className="p-6 space-y-6 bg-gray-50 dark:bg-gray-900 min-h-screen">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900 dark:text-gray-100 flex items-center gap-2">
            <BarChart3 className="w-8 h-8 text-blue-600" />
            Smart Consent Analyzer - Research Analytics
          </h1>
          <p className="text-gray-600 dark:text-gray-400 mt-1">
            Comprehensive performance metrics and decision analysis
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant={autoRefresh ? 'default' : 'outline'}
            onClick={() => setAutoRefresh(!autoRefresh)}
          >
            <Activity className={`w-4 h-4 mr-2 ${autoRefresh ? 'animate-pulse' : ''}`} />
            {autoRefresh ? 'Auto-Refresh ON' : 'Auto-Refresh OFF'}
          </Button>
          <Button onClick={fetchAnalytics} variant="outline">
            <RefreshCw className="w-4 h-4 mr-2" />
            Refresh
          </Button>
          <Button onClick={downloadReport} variant="outline">
            <Download className="w-4 h-4 mr-2" />
            Download Report
          </Button>
        </div>
      </div>

      {/* Overview Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Decisions</CardDescription>
            <CardTitle className="text-3xl flex items-center gap-2">
              <Target className="w-6 h-6 text-blue-600" />
              {analytics.overview.total_decisions}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-gray-600 dark:text-gray-400">
              Across {analytics.overview.total_users} users
            </p>
          </CardContent>
        </Card>

        <Card className="border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950">
          <CardHeader className="pb-2">
            <CardDescription>Consent Granted</CardDescription>
            <CardTitle className="text-3xl flex items-center gap-2 text-green-700 dark:text-green-300">
              <CheckCircle className="w-6 h-6" />
              {analytics.overview.grant_count}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm font-semibold text-green-700 dark:text-green-300">
              {analytics.overview.grant_percentage}% of total
            </p>
          </CardContent>
        </Card>

        <Card className="border-red-200 bg-red-50 dark:border-red-800 dark:bg-red-950">
          <CardHeader className="pb-2">
            <CardDescription>Consent Revoked</CardDescription>
            <CardTitle className="text-3xl flex items-center gap-2 text-red-700 dark:text-red-300">
              <XCircle className="w-6 h-6" />
              {analytics.overview.revoke_count}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm font-semibold text-red-700 dark:text-red-300">
              {analytics.overview.revoke_percentage}% of total
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Average Trust Score</CardDescription>
            <CardTitle className="text-3xl flex items-center gap-2">
              <TrendingUp className="w-6 h-6 text-purple-600" />
              {analytics.overview.average_trust_score.toFixed(3)}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-gray-600 dark:text-gray-400">
              Confidence: {analytics.overview.average_confidence.toFixed(3)}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Model Performance */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Brain className="w-5 h-5 text-blue-600" />
            Emotion Detection Model Performance (Paper)
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div>
              <p className="text-sm text-gray-600 dark:text-gray-400">Architecture</p>
              <p className="text-lg font-semibold">{analytics.performance_metrics.model_architecture}</p>
            </div>
            <div>
              <p className="text-sm text-gray-600 dark:text-gray-400">Test Accuracy</p>
              <p className="text-lg font-semibold text-green-600">{analytics.performance_metrics.model_test_accuracy}%</p>
            </div>
            <div>
              <p className="text-sm text-gray-600 dark:text-gray-400">Emotion Classes</p>
              <p className="text-lg font-semibold">{analytics.performance_metrics.emotion_classes}</p>
            </div>
            <div>
              <p className="text-sm text-gray-600 dark:text-gray-400">Training Samples</p>
              <p className="text-lg font-semibold">{analytics.performance_metrics.total_training_samples.toLocaleString()}</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Emotion Breakdown */}
      <Card>
        <CardHeader>
          <CardTitle>Decisions by Emotion</CardTitle>
          <CardDescription>How different emotions influenced consent decisions</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {Object.entries(analytics.by_emotion)
              .sort((a, b) => b[1].total - a[1].total)
              .map(([emotion, stats]) => (
                <div key={emotion} className="border rounded-lg p-4">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <span className="text-2xl">{getEmotionIcon(emotion)}</span>
                      <span className="font-semibold capitalize">{emotion}</span>
                      <Badge variant="outline">{stats.total} decisions</Badge>
                    </div>
                    <div className="text-sm text-gray-600 dark:text-gray-400">
                      Trust: {stats.average_trust_score.toFixed(3)} | Confidence: {stats.average_confidence.toFixed(3)}
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <div className="flex-1 bg-gray-200 dark:bg-gray-700 rounded-full h-6 overflow-hidden">
                      <div
                        className="bg-green-500 h-full flex items-center justify-center text-xs font-semibold text-white"
                        style={{ width: `${stats.grant_percentage}%` }}
                      >
                        {stats.grant_percentage > 10 && `✓ ${stats.grant}` }
                      </div>
                    </div>
                    <div className="flex-1 bg-gray-200 dark:bg-gray-700 rounded-full h-6 overflow-hidden">
                      <div
                        className="bg-red-500 h-full flex items-center justify-center text-xs font-semibold text-white"
                        style={{ width: `${stats.revoke_percentage}%` }}
                      >
                        {stats.revoke_percentage > 10 && `✗ ${stats.revoke}`}
                      </div>
                    </div>
                  </div>
                  <div className="flex justify-between mt-1 text-xs text-gray-600 dark:text-gray-400">
                    <span>Grant: {stats.grant_percentage}%</span>
                    <span>Revoke: {stats.revoke_percentage}%</span>
                  </div>
                </div>
              ))}
          </div>
        </CardContent>
      </Card>

      {/* Risk Level Distribution */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-orange-600" />
            Risk Level Distribution
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {Object.entries(analytics.by_risk_level).map(([risk, stats]) => (
              <div key={risk} className="text-center">
                <Badge className={`${getRiskColor(risk)} text-sm px-3 py-1 mb-2`}>
                  {risk.toUpperCase()}
                </Badge>
                <p className="text-2xl font-bold">{stats.count}</p>
                <p className="text-sm text-gray-600 dark:text-gray-400">{stats.percentage}%</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Recent Decisions */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Decisions (Last 20)</CardTitle>
          <CardDescription>Live feed of Smart Consent Analyzer decisions</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {analytics.recent_decisions.map((decision, idx) => (
              <div
                key={idx}
                className={`flex items-center justify-between p-3 rounded-lg border ${
                  decision.decision === 'grant'
                    ? 'border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950'
                    : 'border-red-200 bg-red-50 dark:border-red-800 dark:bg-red-950'
                }`}
              >
                <div className="flex items-center gap-3">
                  <span className="text-2xl">{getEmotionIcon(decision.emotion)}</span>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold capitalize">{decision.emotion}</span>
                      {decision.decision === 'grant' ? (
                        <CheckCircle className="w-4 h-4 text-green-600" />
                      ) : (
                        <XCircle className="w-4 h-4 text-red-600" />
                      )}
                    </div>
                    <p className="text-xs text-gray-600 dark:text-gray-400">
                      User: {decision.user_id.substring(0, 8)}... | {new Date(decision.timestamp).toLocaleString()}
                    </p>
                  </div>
                </div>
                <div className="text-right">
                  <Badge className={getRiskColor(decision.risk_level)}>
                    {decision.risk_level}
                  </Badge>
                  <p className="text-xs mt-1 text-gray-600 dark:text-gray-400">
                    Trust: {decision.trust_score.toFixed(3)}
                  </p>
                  <p className="text-xs text-gray-600 dark:text-gray-400">
                    Stability: {decision.stability_score?.toFixed(2) ?? '–'} | Trend: {decision.trend?.toFixed(2) ?? '–'}/min
                  </p>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Footer */}
      <div className="text-center text-sm text-gray-500 dark:text-gray-400">
        Last updated: {new Date(analytics.timestamp).toLocaleString()}
      </div>
    </div>
  );
}
