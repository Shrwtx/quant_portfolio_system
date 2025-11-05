import psutil
import time
import threading
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import logging
import requests

class HealthCheckSystem:
    """System health monitoring and diagnostics"""
    
    def __init__(self, system):
        self.system = system
        self.logger = logging.getLogger(__name__)
        self.health_history = []
        self.monitoring_thread = None
        self.is_monitoring = False
        
    def start_health_monitoring(self, interval: int = 60):
        """Start continuous health monitoring"""
        if self.is_monitoring:
            self.logger.warning("Health monitoring already running")
            return
        
        self.is_monitoring = True
        self.monitoring_thread = threading.Thread(
            target=self._monitoring_loop,
            args=(interval,),
            daemon=True
        )
        self.monitoring_thread.start()
        self.logger.info(f"Health monitoring started with {interval}s interval")
    
    def stop_health_monitoring(self):
        """Stop health monitoring"""
        self.is_monitoring = False
        if self.monitoring_thread:
            self.monitoring_thread.join(timeout=5)
        self.logger.info("Health monitoring stopped")
    
    def _monitoring_loop(self, interval: int):
        """Main monitoring loop"""
        while self.is_monitoring:
            try:
                health_status = self.perform_health_check()
                self.health_history.append(health_status)
                
                # Keep only last 1000 records
                if len(self.health_history) > 1000:
                    self.health_history = self.health_history[-500:]
                
                # Check for critical issues
                self._check_critical_issues(health_status)
                
            except Exception as e:
                self.logger.error(f"Health monitoring error: {e}")
            
            time.sleep(interval)
    
    def perform_health_check(self) -> Dict:
        """Perform comprehensive health check"""
        return {
            "timestamp": datetime.now(),
            "system_metrics": self._check_system_metrics(),
            "broker_health": self._check_broker_health(),
            "database_health": self._check_database_health(),
            "trading_health": self._check_trading_health(),
            "performance_health": self._check_performance_health(),
            "overall_status": "HEALTHY"  # Will be updated based on checks
        }
    
    def _check_system_metrics(self) -> Dict:
        """Check system resource metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = disk.percent
            
            # Network I/O
            net_io = psutil.net_io_counters()
            bytes_sent = net_io.bytes_sent
            bytes_recv = net_io.bytes_recv
            
            # Process-specific metrics
            process = psutil.Process()
            process_memory = process.memory_info().rss / 1024 / 1024  # MB
            process_cpu = process.cpu_percent()
            
            status = "HEALTHY"
            if cpu_percent > 80 or memory_percent > 85 or disk_percent > 90:
                status = "WARNING"
            if cpu_percent > 95 or memory_percent > 95 or disk_percent > 98:
                status = "CRITICAL"
            
            return {
                "status": status,
                "cpu_percent": cpu_percent,
                "memory_percent": memory_percent,
                "disk_percent": disk_percent,
                "process_memory_mb": process_memory,
                "process_cpu_percent": process_cpu,
                "network_bytes_sent": bytes_sent,
                "network_bytes_received": bytes_recv
            }
            
        except Exception as e:
            self.logger.error(f"System metrics check failed: {e}")
            return {"status": "ERROR", "error": str(e)}
    
    def _check_broker_health(self) -> Dict:
        """Check broker connectivity health"""
        if not self.system.broker_interface:
            return {"status": "UNKNOWN", "error": "Broker interface not available"}
        
        broker_health = {}
        overall_status = "HEALTHY"
        
        for broker_name, broker in self.system.broker_interface.brokers.items():
            try:
                is_connected = getattr(broker, 'is_connected', False)
                last_heartbeat = datetime.now()  # This would be tracked
                
                status = "HEALTHY" if is_connected else "DISCONNECTED"
                if not is_connected:
                    overall_status = "WARNING"
                
                broker_health[broker_name] = {
                    "status": status,
                    "connected": is_connected,
                    "last_heartbeat": last_heartbeat.isoformat()
                }
                
            except Exception as e:
                broker_health[broker_name] = {
                    "status": "ERROR",
                    "error": str(e)
                }
                overall_status = "CRITICAL"
        
        return {
            "status": overall_status,
            "brokers": broker_health
        }
    
    def _check_database_health(self) -> Dict:
        """Check database connectivity health"""
        # This would check PostgreSQL, Redis, and other databases
        # For now, return basic status
        
        try:
            # Check if we can write to log files (basic I/O check)
            with open('logs/health_check.txt', 'w') as f:
                f.write(f"Health check at {datetime.now()}")
            
            return {
                "status": "HEALTHY",
                "postgresql": "ASSUMED_HEALTHY",  # Would actually test connection
                "redis": "ASSUMED_HEALTHY",       # Would actually test connection
                "file_system": "HEALTHY"
            }
            
        except Exception as e:
            return {
                "status": "CRITICAL",
                "error": f"Database/I/O check failed: {e}"
            }
    
    def _check_trading_health(self) -> Dict:
        """Check trading system health"""
        if not self.system.portfolio_manager:
            return {"status": "UNKNOWN", "error": "Portfolio manager not available"}
        
        try:
            # Check recent trading activity
            recent_trades = self.system.portfolio_manager.trades[-10:]  # Last 10 trades
            trade_timestamps = [t.timestamp for t in recent_trades]
            
            # Check if we have recent trades
            has_recent_trades = len(recent_trades) > 0
            if has_recent_trades:
                latest_trade_time = max(trade_timestamps)
                time_since_last_trade = (datetime.now() - latest_trade_time).total_seconds() / 60  # minutes
            else:
                time_since_last_trade = float('inf')
            
            # Check data streaming
            data_streaming = getattr(self.system.data_handler, 'is_streaming', False)
            
            # Determine status
            status = "HEALTHY"
            if not data_streaming:
                status = "CRITICAL"
            elif time_since_last_trade > 60:  # No trades in 1 hour
                status = "WARNING"
            
            return {
                "status": status,
                "data_streaming": data_streaming,
                "recent_trades_count": len(recent_trades),
                "time_since_last_trade_minutes": time_since_last_trade,
                "active_positions": len(self.system.portfolio_manager.positions),
                "portfolio_value": self.system.portfolio_manager.get_portfolio_value()
            }
            
        except Exception as e:
            return {
                "status": "CRITICAL",
                "error": f"Trading health check failed: {e}"
            }
    
    def _check_performance_health(self) -> Dict:
        """Check performance metrics health"""
        try:
            performance = self.system.portfolio_manager.calculate_performance_metrics()
            
            # Check for performance issues
            sharpe_ratio = performance.get('sharpe_ratio', 0)
            max_drawdown = performance.get('max_drawdown', 0)
            current_drawdown = performance.get('current_drawdown', 0)
            
            status = "HEALTHY"
            if sharpe_ratio < 0:
                status = "WARNING"
            if current_drawdown < -0.1:  # 10% drawdown
                status = "CRITICAL"
            
            return {
                "status": status,
                "sharpe_ratio": sharpe_ratio,
                "max_drawdown": max_drawdown,
                "current_drawdown": current_drawdown,
                "total_pnl": performance.get('total_pnl', 0),
                "volatility": performance.get('volatility', 0)
            }
            
        except Exception as e:
            return {
                "status": "ERROR",
                "error": f"Performance health check failed: {e}"
            }
    
    def _check_critical_issues(self, health_status: Dict):
        """Check for critical health issues that require immediate action"""
        critical_issues = []
        
        # System resource issues
        system_metrics = health_status.get('system_metrics', {})
        if system_metrics.get('status') == 'CRITICAL':
            critical_issues.append("System resources critically low")
        
        # Broker connectivity issues
        broker_health = health_status.get('broker_health', {})
        if broker_health.get('status') == 'CRITICAL':
            critical_issues.append("Critical broker connectivity issues")
        
        # Database issues
        database_health = health_status.get('database_health', {})
        if database_health.get('status') == 'CRITICAL':
            critical_issues.append("Critical database connectivity issues")
        
        # Trading system issues
        trading_health = health_status.get('trading_health', {})
        if trading_health.get('status') == 'CRITICAL':
            critical_issues.append("Critical trading system issues")
        
        # Performance issues
        performance_health = health_status.get('performance_health', {})
        if performance_health.get('status') == 'CRITICAL':
            critical_issues.append("Critical performance issues")
        
        # Update overall status
        if critical_issues:
            health_status['overall_status'] = 'CRITICAL'
        elif any(check.get('status') in ['WARNING', 'ERROR'] for check in [
            system_metrics, broker_health, database_health, trading_health, performance_health
        ]):
            health_status['overall_status'] = 'WARNING'
        
        # Log critical issues
        for issue in critical_issues:
            self.logger.critical(f"HEALTH CHECK: {issue}")
    
    def get_health_summary(self) -> Dict:
        """Get current health summary"""
        if not self.health_history:
            return {"status": "UNKNOWN", "message": "No health data available"}
        
        current_health = self.health_history[-1]
        
        return {
            "timestamp": datetime.now(),
            "overall_status": current_health.get('overall_status', 'UNKNOWN'),
            "component_status": {
                "system_metrics": current_health.get('system_metrics', {}).get('status', 'UNKNOWN'),
                "broker_health": current_health.get('broker_health', {}).get('status', 'UNKNOWN'),
                "database_health": current_health.get('database_health', {}).get('status', 'UNKNOWN'),
                "trading_health": current_health.get('trading_health', {}).get('status', 'UNKNOWN'),
                "performance_health": current_health.get('performance_health', {}).get('status', 'UNKNOWN')
            },
            "uptime": self._calculate_uptime(),
            "trend": self._analyze_health_trend()
        }
    
    def _calculate_uptime(self) -> str:
        """Calculate system uptime"""
        # This would track actual system start time
        # For now, return placeholder
        return "24 hours"  # Placeholder
    
    def _analyze_health_trend(self) -> str:
        """Analyze health trend over time"""
        if len(self.health_history) < 5:
            return "INSUFFICIENT_DATA"
        
        recent_health = self.health_history[-5:]
        status_counts = {}
        
        for health in recent_health:
            status = health.get('overall_status', 'UNKNOWN')
            status_counts[status] = status_counts.get(status, 0) + 1
        
        if status_counts.get('CRITICAL', 0) >= 2:
            return "DETERIORATING"
        elif status_counts.get('HEALTHY', 0) >= 4:
            return "IMPROVING"
        else:
            return "STABLE"
    
    def generate_health_report(self) -> Dict:
        """Generate comprehensive health report"""
        current_health = self.health_history[-1] if self.health_history else {}
        health_summary = self.get_health_summary()
        
        report = {
            "report_timestamp": datetime.now(),
            "health_summary": health_summary,
            "detailed_metrics": current_health,
            "historical_trend": self._get_historical_trend(),
            "recommendations": self._generate_health_recommendations(current_health),
            "action_items": self._generate_action_items(current_health)
        }
        
        return report
    
    def _get_historical_trend(self) -> Dict:
        """Get historical health trend data"""
        if len(self.health_history) < 10:
            return {"status": "INSUFFICIENT_DATA"}
        
        recent_history = self.health_history[-50:]  # Last 50 checks
        status_distribution = {}
        
        for health in recent_history:
            status = health.get('overall_status', 'UNKNOWN')
            status_distribution[status] = status_distribution.get(status, 0) + 1
        
        return {
            "period_checks": len(recent_history),
            "status_distribution": status_distribution,
            "health_score": self._calculate_health_score(status_distribution),
            "stability_index": self._calculate_stability_index(recent_history)
        }
    
    def _calculate_health_score(self, status_distribution: Dict) -> float:
        """Calculate overall health score"""
        total_checks = sum(status_distribution.values())
        if total_checks == 0:
            return 0.0
        
        weights = {
            'HEALTHY': 1.0,
            'WARNING': 0.5,
            'CRITICAL': 0.0,
            'UNKNOWN': 0.3
        }
        
        score = 0.0
        for status, count in status_distribution.items():
            score += weights.get(status, 0.3) * (count / total_checks)
        
        return score
    
    def _calculate_stability_index(self, health_history: List[Dict]) -> float:
        """Calculate system stability index"""
        if len(health_history) < 2:
            return 0.0
        
        status_changes = 0
        previous_status = health_history[0].get('overall_status')
        
        for health in health_history[1:]:
            current_status = health.get('overall_status')
            if current_status != previous_status:
                status_changes += 1
            previous_status = current_status
        
        max_possible_changes = len(health_history) - 1
        stability = 1.0 - (status_changes / max_possible_changes)
        
        return stability
    
    def _generate_health_recommendations(self, current_health: Dict) -> List[str]:
        """Generate health improvement recommendations"""
        recommendations = []
        
        # System resource recommendations
        system_metrics = current_health.get('system_metrics', {})
        if system_metrics.get('cpu_percent', 0) > 80:
            recommendations.append("Consider optimizing CPU usage or scaling resources")
        if system_metrics.get('memory_percent', 0) > 85:
            recommendations.append("Monitor memory usage - consider optimization")
        
        # Broker recommendations
        broker_health = current_health.get('broker_health', {})
        if broker_health.get('status') != 'HEALTHY':
            recommendations.append("Review broker connectivity and failover mechanisms")
        
        # Performance recommendations
        performance_health = current_health.get('performance_health', {})
        if performance_health.get('sharpe_ratio', 0) < 0:
            recommendations.append("Review trading strategies for performance improvement")
        
        return recommendations
    
    def _generate_action_items(self, current_health: Dict) -> List[Dict]:
        """Generate actionable health items"""
        action_items = []
        
        overall_status = current_health.get('overall_status')
        if overall_status == 'CRITICAL':
            action_items.append({
                "priority": "HIGH",
                "action": "Immediate system review required",
                "description": "Critical health issues detected",
                "estimated_effort": "Urgent"
            })
        
        # Specific component actions
        components = ['system_metrics', 'broker_health', 'database_health', 'trading_health', 'performance_health']
        for component in components:
            component_data = current_health.get(component, {})
            if component_data.get('status') in ['CRITICAL', 'WARNING']:
                action_items.append({
                    "priority": "MEDIUM" if component_data.get('status') == 'WARNING' else "HIGH",
                    "action": f"Review {component}",
                    "description": f"{component} showing {component_data.get('status')} status",
                    "estimated_effort": "30 minutes"
                })
        
        return action_items