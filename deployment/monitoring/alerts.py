import smtplib
import requests
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import logging
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart

class AlertSystem:
    """Comprehensive alerting system for trading operations"""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.alert_history = []
        
        # Alert thresholds
        self.thresholds = {
            "drawdown": -0.05,  # 5% drawdown
            "leverage": 2.0,    # 2x leverage
            "position_size": 0.1,  # 10% per position
            "broker_disconnect": 1,  # Any broker disconnect
            "system_error": 1,  # Any system error
            "performance_drop": -0.03,  # 3% performance drop
            "var_breach": -0.02,  # 2% VaR breach
        }
    
    def check_system_alerts(self, system_status: Dict) -> List[Dict]:
        """Check for system-wide alerts"""
        alerts = []
        
        # Broker connectivity alerts
        broker_alerts = self._check_broker_connectivity(system_status)
        alerts.extend(broker_alerts)
        
        # Performance alerts
        performance_alerts = self._check_performance_metrics(system_status)
        alerts.extend(performance_alerts)
        
        # Risk alerts
        risk_alerts = self._check_risk_metrics(system_status)
        alerts.extend(risk_alerts)
        
        # System health alerts
        health_alerts = self._check_system_health(system_status)
        alerts.extend(health_alerts)
        
        # Log and send alerts
        for alert in alerts:
            self._process_alert(alert)
        
        return alerts
    
    def _check_broker_connectivity(self, system_status: Dict) -> List[Dict]:
        """Check broker connectivity alerts"""
        alerts = []
        broker_status = system_status.get('broker_connectivity', {})
        
        for broker_name, status in broker_status.items():
            if not status.get('connected', False):
                alert = {
                    "type": "broker_disconnect",
                    "severity": "HIGH",
                    "broker": broker_name,
                    "message": f"Broker {broker_name} is disconnected",
                    "timestamp": datetime.now(),
                    "action_required": True
                }
                alerts.append(alert)
        
        return alerts
    
    def _check_performance_metrics(self, system_status: Dict) -> List[Dict]:
        """Check performance-based alerts"""
        alerts = []
        portfolio_metrics = system_status.get('portfolio_metrics', {})
        
        # Drawdown alert
        current_drawdown = portfolio_metrics.get('current_drawdown', 0)
        if current_drawdown < self.thresholds['drawdown']:
            alert = {
                "type": "drawdown",
                "severity": "HIGH",
                "metric": "drawdown",
                "current_value": current_drawdown,
                "threshold": self.thresholds['drawdown'],
                "message": f"Portfolio drawdown exceeded: {current_drawdown:.2%}",
                "timestamp": datetime.now(),
                "action_required": True
            }
            alerts.append(alert)
        
        # Performance drop alert
        daily_pnl = portfolio_metrics.get('daily_pnl', 0)
        if daily_pnl < self.thresholds['performance_drop']:
            alert = {
                "type": "performance_drop",
                "severity": "MEDIUM",
                "metric": "daily_pnl",
                "current_value": daily_pnl,
                "threshold": self.thresholds['performance_drop'],
                "message": f"Significant daily loss: {daily_pnl:.2%}",
                "timestamp": datetime.now(),
                "action_required": False
            }
            alerts.append(alert)
        
        return alerts
    
    def _check_risk_metrics(self, system_status: Dict) -> List[Dict]:
        """Check risk metric alerts"""
        alerts = []
        risk_metrics = system_status.get('risk_metrics', {})
        
        # Leverage alert
        leverage = risk_metrics.get('leverage', 0)
        if leverage > self.thresholds['leverage']:
            alert = {
                "type": "leverage",
                "severity": "HIGH",
                "metric": "leverage",
                "current_value": leverage,
                "threshold": self.thresholds['leverage'],
                "message": f"Leverage exceeded: {leverage:.2f}x",
                "timestamp": datetime.now(),
                "action_required": True
            }
            alerts.append(alert)
        
        # VaR breach alert
        var_95 = risk_metrics.get('var_95', 0)
        if var_95 < self.thresholds['var_breach']:
            alert = {
                "type": "var_breach",
                "severity": "MEDIUM",
                "metric": "var_95",
                "current_value": var_95,
                "threshold": self.thresholds['var_breach'],
                "message": f"VaR breach: {var_95:.2%}",
                "timestamp": datetime.now(),
                "action_required": False
            }
            alerts.append(alert)
        
        return alerts
    
    def _check_system_health(self, system_status: Dict) -> List[Dict]:
        """Check system health alerts"""
        alerts = []
        system_health = system_status.get('system_status', {})
        
        # Data streaming alert
        if not system_health.get('data_streaming', False):
            alert = {
                "type": "data_streaming",
                "severity": "HIGH",
                "message": "Real-time data streaming is stopped",
                "timestamp": datetime.now(),
                "action_required": True
            }
            alerts.append(alert)
        
        # Low trading activity alert
        total_trades = system_health.get('total_trades', 0)
        if total_trades == 0:
            alert = {
                "type": "trading_activity",
                "severity": "LOW",
                "message": "No trading activity detected",
                "timestamp": datetime.now(),
                "action_required": False
            }
            alerts.append(alert)
        
        return alerts
    
    def _process_alert(self, alert: Dict):
        """Process and send alert"""
        # Store in history
        self.alert_history.append(alert)
        
        # Keep only last 1000 alerts
        if len(self.alert_history) > 1000:
            self.alert_history = self.alert_history[-500:]
        
        # Log alert
        self.logger.warning(f"ALERT: {alert['type']} - {alert['message']}")
        
        # Send notifications based on severity
        if alert['severity'] == 'HIGH':
            self._send_high_severity_alert(alert)
        elif alert['severity'] == 'MEDIUM':
            self._send_medium_severity_alert(alert)
        
        # For critical alerts, potentially stop trading
        if alert.get('action_required', False) and alert['severity'] == 'HIGH':
            self._handle_critical_alert(alert)
    
    def _send_high_severity_alert(self, alert: Dict):
        """Send high severity alert notifications"""
        try:
            # Email notification
            self._send_email_alert(alert)
            
            # SMS notification (if configured)
            self._send_sms_alert(alert)
            
            # Webhook notification
            self._send_webhook_alert(alert)
            
        except Exception as e:
            self.logger.error(f"Failed to send high severity alert: {e}")
    
    def _send_medium_severity_alert(self, alert: Dict):
        """Send medium severity alert notifications"""
        try:
            # Email notification only
            self._send_email_alert(alert)
            
        except Exception as e:
            self.logger.error(f"Failed to send medium severity alert: {e}")
    
    def _send_email_alert(self, alert: Dict):
        """Send email alert"""
        # This would integrate with an email service
        # For now, just log
        self.logger.info(f"EMAIL ALERT: {alert['message']}")
    
    def _send_sms_alert(self, alert: Dict):
        """Send SMS alert"""
        # This would integrate with an SMS service
        # For now, just log
        self.logger.info(f"SMS ALERT: {alert['message']}")
    
    def _send_webhook_alert(self, alert: Dict):
        """Send webhook alert"""
        # This would send to external monitoring systems
        # For now, just log
        self.logger.info(f"WEBHOOK ALERT: {alert['message']}")
    
    def _handle_critical_alert(self, alert: Dict):
        """Handle critical alerts that require immediate action"""
        alert_type = alert['type']
        
        if alert_type == 'broker_disconnect':
            self._handle_broker_disconnect(alert)
        elif alert_type == 'drawdown':
            self._handle_drawdown_alert(alert)
        elif alert_type == 'leverage':
            self._handle_leverage_alert(alert)
    
    def _handle_broker_disconnect(self, alert: Dict):
        """Handle broker disconnect alert"""
        broker_name = alert['broker']
        self.logger.critical(f"Critical broker disconnect: {broker_name}")
        
        # In a real system, this would trigger reconnection attempts
        # or switch to backup brokers
    
    def _handle_drawdown_alert(self, alert: Dict):
        """Handle drawdown alert"""
        current_drawdown = alert['current_value']
        self.logger.critical(f"Critical drawdown: {current_drawdown:.2%}")
        
        # Potential actions:
        # - Reduce position sizes
        # - Increase hedging
        # - Stop trading temporarily
    
    def _handle_leverage_alert(self, alert: Dict):
        """Handle leverage alert"""
        current_leverage = alert['current_value']
        self.logger.critical(f"Critical leverage: {current_leverage:.2f}x")
        
        # Potential actions:
        # - Force position reduction
        # - Stop new trades
        # - Increase margin requirements
    
    def get_alert_summary(self, hours: int = 24) -> Dict:
        """Get alert summary for specified period"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        recent_alerts = [a for a in self.alert_history if a['timestamp'] > cutoff_time]
        
        summary = {
            "period_hours": hours,
            "total_alerts": len(recent_alerts),
            "by_severity": {
                "HIGH": len([a for a in recent_alerts if a['severity'] == 'HIGH']),
                "MEDIUM": len([a for a in recent_alerts if a['severity'] == 'MEDIUM']),
                "LOW": len([a for a in recent_alerts if a['severity'] == 'LOW'])
            },
            "by_type": {},
            "recent_alerts": recent_alerts[-10:]  # Last 10 alerts
        }
        
        # Count by type
        for alert in recent_alerts:
            alert_type = alert['type']
            if alert_type not in summary['by_type']:
                summary['by_type'][alert_type] = 0
            summary['by_type'][alert_type] += 1
        
        return summary
    
    def generate_alert_report(self) -> Dict:
        """Generate comprehensive alert report"""
        summary_24h = self.get_alert_summary(24)
        summary_7d = self.get_alert_summary(168)  # 7 days
        
        return {
            "timestamp": datetime.now(),
            "alert_thresholds": self.thresholds,
            "last_24_hours": summary_24h,
            "last_7_days": summary_7d,
            "trend_analysis": self._analyze_alert_trends(),
            "recommendations": self._generate_alert_recommendations(summary_24h, summary_7d)
        }
    
    def _analyze_alert_trends(self) -> Dict:
        """Analyze alert trends over time"""
        if len(self.alert_history) < 10:
            return {"status": "Insufficient data for trend analysis"}
        
        # Simple trend analysis
        recent_alerts = self.alert_history[-100:]  # Last 100 alerts
        high_severity_count = len([a for a in recent_alerts if a['severity'] == 'HIGH'])
        
        trend = "stable"
        if high_severity_count > 10:
            trend = "increasing"
        elif high_severity_count < 3:
            trend = "decreasing"
        
        return {
            "trend": trend,
            "high_severity_frequency": high_severity_count / len(recent_alerts) if recent_alerts else 0,
            "most_common_alert_type": self._get_most_common_alert_type(recent_alerts)
        }
    
    def _get_most_common_alert_type(self, alerts: List[Dict]) -> str:
        """Get most common alert type"""
        if not alerts:
            return "none"
        
        type_counts = {}
        for alert in alerts:
            alert_type = alert['type']
            type_counts[alert_type] = type_counts.get(alert_type, 0) + 1
        
        return max(type_counts, key=type_counts.get)
    
    def _generate_alert_recommendations(self, summary_24h: Dict, summary_7d: Dict) -> List[str]:
        """Generate recommendations based on alert patterns"""
        recommendations = []
        
        # High frequency of alerts
        total_24h = summary_24h['total_alerts']
        if total_24h > 20:
            recommendations.append("High alert frequency - review system stability and thresholds")
        
        # Specific alert type patterns
        alert_types = summary_24h['by_type']
        if alert_types.get('broker_disconnect', 0) > 3:
            recommendations.append("Frequent broker disconnects - check network connectivity and broker status")
        
        if alert_types.get('drawdown', 0) > 2:
            recommendations.append("Multiple drawdown alerts - review risk management strategy")
        
        # Severity distribution
        severity_dist = summary_24h['by_severity']
        if severity_dist['HIGH'] > 5:
            recommendations.append("High number of critical alerts - immediate attention required")
        
        return recommendations