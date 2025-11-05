import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List
import logging

class MonitoringDashboard:
    """Real-time monitoring dashboard for the trading system"""
    
    def __init__(self, system):
        self.system = system
        self.logger = logging.getLogger(__name__)
        self.metrics_history = []
        
    def get_system_overview(self) -> Dict:
        """Get system overview metrics"""
        overview = {
            "timestamp": datetime.now(),
            "system_status": self._get_system_status(),
            "broker_connectivity": self._get_broker_connectivity(),
            "alpha_performance": self._get_alpha_performance_summary(),
            "portfolio_metrics": self._get_portfolio_metrics(),
            "risk_metrics": self._get_risk_metrics()
        }
        
        # Store in history
        self.metrics_history.append(overview)
        if len(self.metrics_history) > 1000:  # Keep last 1000 records
            self.metrics_history.pop(0)
            
        return overview
    
    def _get_system_status(self) -> Dict:
        """Get system operational status"""
        brokers_connected = len(self.system.broker_interface.brokers) if self.system.broker_interface else 0
        alphas_active = len(self.system.alpha_strategies) if self.system.alpha_strategies else 0
        
        return {
            "brokers_connected": brokers_connected,
            "alphas_active": alphas_active,
            "data_streaming": self.system.data_handler.is_streaming if self.system.data_handler else False,
            "total_trades": len(self.system.portfolio_manager.trades) if self.system.portfolio_manager else 0,
            "uptime_hours": self._calculate_uptime()
        }
    
    def _get_broker_connectivity(self) -> Dict:
        """Get broker connectivity status"""
        connectivity = {}
        
        if self.system.broker_interface:
            for broker_name, broker in self.system.broker_interface.brokers.items():
                connectivity[broker_name] = {
                    "connected": getattr(broker, 'is_connected', False),
                    "last_heartbeat": datetime.now(),
                    "symbols_available": len([s for s in self.system.config.DATA.symbols 
                                            if self.system.broker_interface.get_broker_for_symbol(s) == broker_name])
                }
        
        return connectivity
    
    def _get_alpha_performance_summary(self) -> Dict:
        """Get summary of alpha performance"""
        performance = {}
        
        if self.system.alpha_strategies:
            for alpha_name, alpha in self.system.alpha_strategies.items():
                alpha_state = alpha.get_state()
                performance[alpha_name] = {
                    "signals_generated": len(alpha.signals),
                    "current_positions": len(alpha.positions),
                    "total_pnl": alpha.pnl,
                    "sharpe_ratio": alpha_state.get('performance', {}).get('sharpe_ratio', 0),
                    "win_rate": alpha_state.get('performance', {}).get('win_rate', 0)
                }
        
        return performance
    
    def _get_portfolio_metrics(self) -> Dict:
        """Get portfolio performance metrics"""
        if not self.system.portfolio_manager:
            return {}
        
        portfolio_value = self.system.portfolio_manager.get_portfolio_value()
        performance = self.system.portfolio_manager.calculate_performance_metrics()
        
        return {
            "portfolio_value": portfolio_value,
            "cash": self.system.portfolio_manager.cash,
            "positions_count": len(self.system.portfolio_manager.positions),
            "total_pnl": performance.get('total_pnl', 0),
            "daily_pnl": performance.get('daily_pnl', 0),
            "unrealized_pnl": self._calculate_unrealized_pnl()
        }
    
    def _get_risk_metrics(self) -> Dict:
        """Get risk management metrics"""
        if not self.system.portfolio_manager:
            return {}
        
        performance = self.system.portfolio_manager.calculate_performance_metrics()
        
        return {
            "current_drawdown": performance.get('current_drawdown', 0),
            "max_drawdown": performance.get('max_drawdown', 0),
            "volatility": performance.get('volatility', 0),
            "var_95": self._calculate_var_95(),
            "position_concentration": self._calculate_position_concentration(),
            "leverage": self._calculate_leverage()
        }
    
    def _calculate_uptime(self) -> float:
        """Calculate system uptime in hours"""
        # This would track actual system start time
        # For now, return placeholder
        return 1.0
    
    def _calculate_unrealized_pnl(self) -> float:
        """Calculate unrealized PnL from current positions"""
        if not self.system.portfolio_manager:
            return 0.0
        
        unrealized_pnl = 0.0
        for symbol, quantity in self.system.portfolio_manager.positions.items():
            current_price = self.system.portfolio_manager._get_current_price(symbol)
            avg_price = 0  # This would be stored in position data
            unrealized_pnl += quantity * (current_price - avg_price)
        
        return unrealized_pnl
    
    def _calculate_var_95(self) -> float:
        """Calculate Value at Risk at 95% confidence"""
        if len(self.metrics_history) < 10:
            return 0.0
        
        # Simplified VaR calculation
        portfolio_values = [m['portfolio_metrics']['portfolio_value'] for m in self.metrics_history[-100:]]
        returns = np.diff(portfolio_values) / portfolio_values[:-1]
        
        if len(returns) == 0:
            return 0.0
        
        return np.percentile(returns, 5) * portfolio_values[-1]
    
    def _calculate_position_concentration(self) -> float:
        """Calculate position concentration (Herfindahl index)"""
        if not self.system.portfolio_manager or not self.system.portfolio_manager.positions:
            return 0.0
        
        portfolio_value = self.system.portfolio_manager.get_portfolio_value()
        if portfolio_value == 0:
            return 0.0
        
        position_values = []
        for symbol, quantity in self.system.portfolio_manager.positions.items():
            current_price = self.system.portfolio_manager._get_current_price(symbol)
            position_values.append(abs(quantity * current_price))
        
        total_value = sum(position_values)
        if total_value == 0:
            return 0.0
        
        # Herfindahl index
        concentrations = [(v / total_value) ** 2 for v in position_values]
        return sum(concentrations)
    
    def _calculate_leverage(self) -> float:
        """Calculate portfolio leverage"""
        if not self.system.portfolio_manager:
            return 0.0
        
        portfolio_value = self.system.portfolio_manager.get_portfolio_value()
        if portfolio_value == 0:
            return 0.0
        
        gross_exposure = 0.0
        for symbol, quantity in self.system.portfolio_manager.positions.items():
            current_price = self.system.portfolio_manager._get_current_price(symbol)
            gross_exposure += abs(quantity * current_price)
        
        return gross_exposure / portfolio_value
    
    def generate_alert(self, metric: str, threshold: float, current_value: float) -> Dict:
        """Generate alert for metric breach"""
        return {
            "timestamp": datetime.now(),
            "metric": metric,
            "threshold": threshold,
            "current_value": current_value,
            "severity": "HIGH" if abs(current_value - threshold) > threshold * 0.5 else "MEDIUM",
            "message": f"{metric} breached threshold: {current_value:.4f} > {threshold:.4f}"
        }
    
    def get_alerts(self) -> List[Dict]:
        """Get current system alerts"""
        alerts = []
        overview = self.get_system_overview()
        
        # Check risk metrics
        risk_metrics = overview['risk_metrics']
        if risk_metrics.get('current_drawdown', 0) < -0.05:  # 5% drawdown
            alerts.append(self.generate_alert(
                "Current Drawdown", -0.05, risk_metrics['current_drawdown']
            ))
        
        if risk_metrics.get('leverage', 0) > 2.0:  # 2x leverage
            alerts.append(self.generate_alert(
                "Leverage", 2.0, risk_metrics['leverage']
            ))
        
        # Check broker connectivity
        broker_connectivity = overview['broker_connectivity']
        disconnected_brokers = [name for name, status in broker_connectivity.items() 
                              if not status['connected']]
        
        for broker in disconnected_brokers:
            alerts.append({
                "timestamp": datetime.now(),
                "metric": "Broker Connectivity",
                "broker": broker,
                "severity": "HIGH",
                "message": f"Broker {broker} is disconnected"
            })
        
        return alerts