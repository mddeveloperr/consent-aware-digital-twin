#!/usr/bin/env python3
"""
Smart Consent Analyzer Analytics Generator

This script analyzes the Smart Consent Analyzer's performance and generates
a detailed analytics report similar to the AI emotion model's classification report.

Usage:
    python generate_consent_analyzer_analytics.py

Output:
    - Creates analytics/consent_analyzer_report.txt
    - Displays analytics in console
    - Generates performance metrics for research paper

Author: Digital Twin System
Date: January 2025
"""

import os
import sys
from datetime import datetime, timezone, timedelta
from collections import defaultdict, Counter
import statistics
import json

# Add the server directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from services.mongodb_service import MongoDBService


class ConsentAnalyzerAnalytics:
    """Generate comprehensive analytics for Smart Consent Analyzer performance"""
    
    def __init__(self):
        """Initialize the analytics generator"""
        self.mongodb_service = MongoDBService()
        self.analytics_dir = os.path.join(os.path.dirname(__file__), 'analytics')
        os.makedirs(self.analytics_dir, exist_ok=True)
        
        print("🔍 Smart Consent Analyzer Analytics Generator")
        print("=" * 60)
    
    def generate_comprehensive_report(self):
        """Generate comprehensive analytics report"""
        try:
            # Get all consent decisions
            decisions = self._get_all_consent_decisions()
            
            if not decisions:
                print("❌ No consent decisions found in database")
                return
            
            print(f"📊 Analyzing {len(decisions)} consent decisions...")
            
            # Generate analytics
            analytics = {
                'basic_metrics': self._calculate_basic_metrics(decisions),
                'decision_accuracy': self._calculate_decision_accuracy(decisions),
                'confidence_analysis': self._analyze_confidence_scores(decisions),
                'emotional_context_analysis': self._analyze_emotional_context(decisions),
                'risk_level_distribution': self._analyze_risk_levels(decisions),
                'temporal_analysis': self._analyze_temporal_patterns(decisions),
                'user_pattern_analysis': self._analyze_user_patterns(decisions),
                'decision_factors_analysis': self._analyze_decision_factors(decisions)
            }
            
            # Generate report
            self._generate_text_report(analytics, decisions)
            self._generate_json_report(analytics)
            
            # Display key metrics
            self._display_key_metrics(analytics)
            
            print(f"\n✅ Analytics report generated successfully!")
            print(f"📁 Report location: {self.analytics_dir}/")
            
        except Exception as e:
            print(f"❌ Failed to generate analytics: {e}")
            raise
    
    def _get_all_consent_decisions(self):
        """Get all consent decisions from database"""
        try:
            if not hasattr(self.mongodb_service, 'db'):
                raise Exception("MongoDB connection not available")
            
            consent_decisions = self.mongodb_service.db.consent_decisions
            decisions = list(consent_decisions.find({}).sort('timestamp', -1))
            
            return decisions
            
        except Exception as e:
            print(f"❌ Failed to retrieve consent decisions: {e}")
            return []
    
    def _calculate_basic_metrics(self, decisions):
        """Calculate basic metrics"""
        total_decisions = len(decisions)
        grant_count = sum(1 for d in decisions if d.get('decision') == 'grant')
        revoke_count = sum(1 for d in decisions if d.get('decision') == 'revoke')
        
        grant_rate = grant_count / total_decisions if total_decisions > 0 else 0
        revoke_rate = revoke_count / total_decisions if total_decisions > 0 else 0
        
        # Calculate average confidence
        confidences = [d.get('confidence', 0) for d in decisions if d.get('confidence') is not None]
        avg_confidence = statistics.mean(confidences) if confidences else 0
        
        return {
            'total_decisions': total_decisions,
            'grant_count': grant_count,
            'revoke_count': revoke_count,
            'grant_rate': grant_rate,
            'revoke_rate': revoke_rate,
            'average_confidence': avg_confidence,
            'confidence_std': statistics.stdev(confidences) if len(confidences) > 1 else 0,
            'date_range': self._get_date_range(decisions)
        }
    
    def _calculate_decision_accuracy(self, decisions):
        """Calculate decision accuracy based on various criteria"""
        # For this analysis, we'll define accuracy based on:
        # 1. Decisions that align with emotional context
        # 2. High confidence decisions that are consistent
        # 3. Risk assessment accuracy
        
        accurate_decisions = 0
        total_analyzed = 0
        
        for decision in decisions:
            emotion = decision.get('emotional_context', '').lower()
            decision_type = decision.get('decision')
            confidence = decision.get('confidence', 0)
            
            # Skip decisions without proper data
            if not emotion or not decision_type:
                continue
                
            total_analyzed += 1
            
            # Define accuracy criteria
            is_accurate = False
            
            # Positive emotions should generally lead to GRANT decisions
            if emotion in ['happiness', 'happy', 'neutral', 'surprise'] and decision_type == 'grant':
                is_accurate = True
            # Negative emotions should generally lead to REVOKE decisions
            elif emotion in ['anger', 'angry', 'sadness', 'sad', 'fear', 'disgust', 'contempt'] and decision_type == 'revoke':
                is_accurate = True
            # High confidence decisions with appropriate risk levels
            elif confidence > 0.7 and self._is_decision_risk_aligned(decision):
                is_accurate = True
            
            if is_accurate:
                accurate_decisions += 1
        
        accuracy = accurate_decisions / total_analyzed if total_analyzed > 0 else 0
        
        return {
            'overall_accuracy': accuracy,
            'accurate_decisions': accurate_decisions,
            'total_analyzed': total_analyzed,
            'accuracy_percentage': accuracy * 100
        }
    
    def _is_decision_risk_aligned(self, decision):
        """Check if decision aligns with risk level"""
        decision_type = decision.get('decision')
        risk_level = decision.get('risk_level', '').lower()
        
        # GRANT decisions should have low/medium risk
        if decision_type == 'grant' and risk_level in ['low', 'medium']:
            return True
        # REVOKE decisions should have medium/high risk
        elif decision_type == 'revoke' and risk_level in ['medium', 'high', 'critical']:
            return True
        
        return False
    
    def _analyze_confidence_scores(self, decisions):
        """Analyze confidence score distribution"""
        confidences = [d.get('confidence', 0) for d in decisions if d.get('confidence') is not None]
        
        if not confidences:
            return {}
        
        # Categorize by confidence ranges
        high_confidence = sum(1 for c in confidences if c >= 0.8)
        medium_confidence = sum(1 for c in confidences if 0.6 <= c < 0.8)
        low_confidence = sum(1 for c in confidences if c < 0.6)
        
        return {
            'min_confidence': min(confidences),
            'max_confidence': max(confidences),
            'mean_confidence': statistics.mean(confidences),
            'median_confidence': statistics.median(confidences),
            'confidence_std': statistics.stdev(confidences) if len(confidences) > 1 else 0,
            'high_confidence_count': high_confidence,
            'medium_confidence_count': medium_confidence,
            'low_confidence_count': low_confidence,
            'confidence_distribution': {
                'high': high_confidence / len(confidences),
                'medium': medium_confidence / len(confidences),
                'low': low_confidence / len(confidences)
            }
        }
    
    def _analyze_emotional_context(self, decisions):
        """Analyze decisions by emotional context"""
        emotion_stats = defaultdict(lambda: {'total': 0, 'grant': 0, 'revoke': 0, 'avg_confidence': []})
        
        for decision in decisions:
            emotion = decision.get('emotional_context', 'unknown').lower()
            decision_type = decision.get('decision')
            confidence = decision.get('confidence', 0)
            
            emotion_stats[emotion]['total'] += 1
            emotion_stats[emotion]['avg_confidence'].append(confidence)
            
            if decision_type == 'grant':
                emotion_stats[emotion]['grant'] += 1
            elif decision_type == 'revoke':
                emotion_stats[emotion]['revoke'] += 1
        
        # Calculate rates and averages
        for emotion in emotion_stats:
            stats = emotion_stats[emotion]
            total = stats['total']
            
            stats['grant_rate'] = stats['grant'] / total if total > 0 else 0
            stats['revoke_rate'] = stats['revoke'] / total if total > 0 else 0
            stats['avg_confidence'] = statistics.mean(stats['avg_confidence']) if stats['avg_confidence'] else 0
        
        return dict(emotion_stats)
    
    def _analyze_risk_levels(self, decisions):
        """Analyze risk level distribution"""
        risk_counts = Counter(d.get('risk_level', 'unknown') for d in decisions)
        total = len(decisions)
        
        risk_analysis = {}
        for risk_level, count in risk_counts.items():
            risk_analysis[risk_level] = {
                'count': count,
                'percentage': count / total if total > 0 else 0
            }
        
        return risk_analysis
    
    def _analyze_temporal_patterns(self, decisions):
        """Analyze temporal patterns in decisions"""
        if not decisions:
            return {}
        
        # Group by hour of day
        hourly_pattern = defaultdict(int)
        daily_pattern = defaultdict(int)
        
        for decision in decisions:
            timestamp = decision.get('timestamp')
            if timestamp:
                if isinstance(timestamp, str):
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                else:
                    dt = timestamp
                
                hourly_pattern[dt.hour] += 1
                daily_pattern[dt.strftime('%A')] += 1
        
        return {
            'hourly_distribution': dict(hourly_pattern),
            'daily_distribution': dict(daily_pattern),
            'peak_hour': max(hourly_pattern.items(), key=lambda x: x[1]) if hourly_pattern else None,
            'peak_day': max(daily_pattern.items(), key=lambda x: x[1]) if daily_pattern else None
        }
    
    def _analyze_user_patterns(self, decisions):
        """Analyze patterns by user"""
        user_stats = defaultdict(lambda: {'decisions': 0, 'grants': 0, 'revokes': 0})
        
        for decision in decisions:
            user_id = decision.get('user_id', 'unknown')
            decision_type = decision.get('decision')
            
            user_stats[user_id]['decisions'] += 1
            if decision_type == 'grant':
                user_stats[user_id]['grants'] += 1
            elif decision_type == 'revoke':
                user_stats[user_id]['revokes'] += 1
        
        # Calculate user behavior patterns
        total_users = len(user_stats)
        decisions_per_user = [stats['decisions'] for stats in user_stats.values()]
        avg_decisions_per_user = statistics.mean(decisions_per_user) if decisions_per_user else 0
        
        return {
            'total_users': total_users,
            'avg_decisions_per_user': avg_decisions_per_user,
            'most_active_user': max(user_stats.items(), key=lambda x: x[1]['decisions']) if user_stats else None,
            'user_behavior_summary': dict(user_stats)
        }
    
    def _analyze_decision_factors(self, decisions):
        """Analyze the key factors influencing decisions"""
        factor_analysis = {
            'emotional_impact': defaultdict(list),
            'consistency_impact': [],
            'risk_accuracy': defaultdict(int)
        }
        
        for decision in decisions:
            emotion = decision.get('emotional_context', '').lower()
            confidence = decision.get('confidence', 0)
            risk_level = decision.get('risk_level', '').lower()
            decision_type = decision.get('decision')
            
            # Analyze emotional impact on confidence
            if emotion:
                factor_analysis['emotional_impact'][emotion].append(confidence)
            
            # Track consistency scores if available in reasoning
            reasoning = decision.get('reasoning', '')
            if 'consistency:' in reasoning.lower():
                try:
                    # Extract consistency score from reasoning
                    parts = reasoning.split(';')
                    for part in parts:
                        if 'consistency:' in part.lower():
                            score = float(part.split(':')[1].strip())
                            factor_analysis['consistency_impact'].append(score)
                            break
                except:
                    pass
            
            # Track risk level accuracy
            factor_analysis['risk_accuracy'][risk_level] += 1
        
        # Calculate averages
        emotional_averages = {}
        for emotion, confidences in factor_analysis['emotional_impact'].items():
            emotional_averages[emotion] = statistics.mean(confidences) if confidences else 0
        
        avg_consistency = statistics.mean(factor_analysis['consistency_impact']) if factor_analysis['consistency_impact'] else 0
        
        return {
            'emotional_confidence_by_emotion': emotional_averages,
            'average_consistency_score': avg_consistency,
            'risk_level_distribution': dict(factor_analysis['risk_accuracy'])
        }
    
    def _get_date_range(self, decisions):
        """Get date range of decisions"""
        if not decisions:
            return None
        
        timestamps = []
        for decision in decisions:
            timestamp = decision.get('timestamp')
            if timestamp:
                if isinstance(timestamp, str):
                    timestamps.append(datetime.fromisoformat(timestamp.replace('Z', '+00:00')))
                else:
                    timestamps.append(timestamp)
        
        if not timestamps:
            return None
        
        return {
            'earliest': min(timestamps).isoformat(),
            'latest': max(timestamps).isoformat(),
            'span_days': (max(timestamps) - min(timestamps)).days
        }
    
    def _generate_text_report(self, analytics, decisions):
        """Generate detailed text report"""
        report_path = os.path.join(self.analytics_dir, 'consent_analyzer_report.txt')
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("SMART CONSENT ANALYZER - PERFORMANCE ANALYTICS REPORT\n")
            f.write("=" * 65 + "\n\n")
            
            # Basic Metrics
            basic = analytics['basic_metrics']
            f.write("BASIC PERFORMANCE METRICS\n")
            f.write("-" * 40 + "\n")
            f.write(f"Total Decisions Analyzed: {basic['total_decisions']}\n")
            f.write(f"Grant Decisions: {basic['grant_count']} ({basic['grant_rate']:.1%})\n")
            f.write(f"Revoke Decisions: {basic['revoke_count']} ({basic['revoke_rate']:.1%})\n")
            f.write(f"Average Confidence: {basic['average_confidence']:.4f}\n")
            f.write(f"Confidence Std Dev: {basic['confidence_std']:.4f}\n")
            if basic['date_range']:
                f.write(f"Analysis Period: {basic['date_range']['span_days']} days\n")
            f.write("\n")
            
            # Decision Accuracy
            accuracy = analytics['decision_accuracy']
            f.write("DECISION ACCURACY ANALYSIS\n")
            f.write("-" * 40 + "\n")
            f.write(f"Overall Accuracy: {accuracy['accuracy_percentage']:.2f}%\n")
            f.write(f"Accurate Decisions: {accuracy['accurate_decisions']}/{accuracy['total_analyzed']}\n")
            f.write("Accuracy calculated based on emotion-decision alignment\n")
            f.write("and confidence-risk level consistency.\n\n")
            
            # Confidence Analysis
            confidence = analytics['confidence_analysis']
            if confidence:
                f.write("CONFIDENCE SCORE ANALYSIS\n")
                f.write("-" * 40 + "\n")
                f.write(f"Mean Confidence: {confidence['mean_confidence']:.4f}\n")
                f.write(f"Median Confidence: {confidence['median_confidence']:.4f}\n")
                f.write(f"Min/Max Confidence: {confidence['min_confidence']:.4f} / {confidence['max_confidence']:.4f}\n")
                f.write(f"High Confidence (≥0.8): {confidence['high_confidence_count']} ({confidence['confidence_distribution']['high']:.1%})\n")
                f.write(f"Medium Confidence (0.6-0.8): {confidence['medium_confidence_count']} ({confidence['confidence_distribution']['medium']:.1%})\n")
                f.write(f"Low Confidence (<0.6): {confidence['low_confidence_count']} ({confidence['confidence_distribution']['low']:.1%})\n\n")
            
            # Emotional Context Analysis
            f.write("EMOTIONAL CONTEXT ANALYSIS\n")
            f.write("-" * 40 + "\n")
            f.write("Emotion        Count   Grant%  Revoke%  Avg Confidence\n")
            f.write("-" * 55 + "\n")
            
            emotional = analytics['emotional_context_analysis']
            for emotion, stats in emotional.items():
                f.write(f"{emotion:<12} {stats['total']:>6} {stats['grant_rate']:>7.1%} {stats['revoke_rate']:>8.1%} {stats['avg_confidence']:>13.3f}\n")
            f.write("\n")
            
            # Risk Level Distribution
            f.write("RISK LEVEL DISTRIBUTION\n")
            f.write("-" * 40 + "\n")
            risk_levels = analytics['risk_level_distribution']
            for risk_level, stats in risk_levels.items():
                f.write(f"{risk_level.capitalize()}: {stats['count']} ({stats['percentage']:.1%})\n")
            f.write("\n")
            
            # User Patterns
            user_patterns = analytics['user_pattern_analysis']
            f.write("USER BEHAVIOR PATTERNS\n")
            f.write("-" * 40 + "\n")
            f.write(f"Total Users: {user_patterns['total_users']}\n")
            f.write(f"Avg Decisions per User: {user_patterns['avg_decisions_per_user']:.1f}\n")
            if user_patterns['most_active_user']:
                most_active = user_patterns['most_active_user']
                f.write(f"Most Active User: {most_active[0]} ({most_active[1]['decisions']} decisions)\n")
            f.write("\n")
            
            # Summary for Research Paper
            f.write("RESEARCH PAPER SUMMARY STATISTICS\n")
            f.write("-" * 40 + "\n")
            f.write(f"• Smart Consent Analyzer Accuracy: {accuracy['accuracy_percentage']:.1f}%\n")
            f.write(f"• Average Decision Confidence: {basic['average_confidence']:.3f}\n")
            f.write(f"• Grant Rate: {basic['grant_rate']:.1%}\n")
            f.write(f"• High Confidence Decisions: {confidence.get('confidence_distribution', {}).get('high', 0):.1%}\n")
            f.write(f"• Total Decisions Analyzed: {basic['total_decisions']}\n")
            f.write(f"• Analysis Period: {basic['date_range']['span_days'] if basic['date_range'] else 'N/A'} days\n")
            
        print(f"📄 Text report saved: {report_path}")
    
    def _generate_json_report(self, analytics):
        """Generate JSON report for programmatic access"""
        report_path = os.path.join(self.analytics_dir, 'consent_analyzer_analytics.json')
        
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(analytics, f, indent=2, default=str)
        
        print(f"📊 JSON report saved: {report_path}")
    
    def _display_key_metrics(self, analytics):
        """Display key metrics in console"""
        print("\n" + "=" * 50)
        print("📈 KEY PERFORMANCE METRICS")
        print("=" * 50)
        
        basic = analytics['basic_metrics']
        accuracy = analytics['decision_accuracy']
        confidence = analytics['confidence_analysis']
        
        print(f"🎯 Decision Accuracy: {accuracy['accuracy_percentage']:.1f}%")
        print(f"🔍 Average Confidence: {basic['average_confidence']:.3f}")
        print(f"✅ Grant Rate: {basic['grant_rate']:.1%}")
        print(f"❌ Revoke Rate: {basic['revoke_rate']:.1%}")
        if confidence:
            print(f"🔥 High Confidence Rate: {confidence['confidence_distribution']['high']:.1%}")
        print(f"📊 Total Decisions: {basic['total_decisions']}")
        
        print("\n💡 Use these values in your research paper abstract!")


def main():
    """Main function to run analytics generation"""
    try:
        analyzer = ConsentAnalyzerAnalytics()
        analyzer.generate_comprehensive_report()
        
    except Exception as e:
        print(f"❌ Analytics generation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
