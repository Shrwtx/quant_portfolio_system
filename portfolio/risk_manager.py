import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging

class RiskManager:
    """Advanced risk management system"""
    
    def __init__(self, config, portfolio_manager):
        self.config = config
        self.portfolio_manager = portfolio_manager
        self.logger = logging.getLogger(__name__)
        
        # Risk limits
        self.position_limits = {}
        self.var_limits = {}
        self.correlation_limits = {}
        
        # Risk metrics history
        self.risk_history = []
        
    def pre_trade_risk_check(self, signal) -> Tuple[bool, str]:
        """Comprehensive pre-trade risk assessment"""
        checks = [
            self._check_position_size(signal),
            self._check_sector_exposure(signal),
            self._check_liquidity(signal),
            self._check_var_impact(signal),
            self._check_correlation(signal),
            self._check_leverage(signal),
            self._check_drawdown_limits()
        ]
        
        for check_passed, message in checks:
            if not check_passed:
                return False, message
        
        return True, "All risk checks passed"
    
    def _check_position_size(self, signal) -> Tuple[bool, str]:
        """Check position size limits"""
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        max_position_value = portfolio_value * self.config.RISK_LIMITS['max_position_size']
        
        proposed_trade_value = abs(signal.suggested_size * portfolio_value * signal.strength)
        current_position_value = self._get_current_position_value(signal.symbol)
        
        if current_position_value + proposed_trade_value > max_position_value:
            return False, f"Position size limit exceeded for {signal.symbol}"
        
        return True, "Position size OK"
    
    def _check_sector_exposure(self, signal) -> Tuple[bool, str]:
        """Check sector exposure limits"""
        # This would require sector classification data
        # For now, implement basic version
        sector_exposure = self._calculate_sector_exposure()
        max_sector_exposure = 0.3  # 30% per sector
        
        # Simple sector detection based on symbol
        sector = self._classify_symbol(signal.symbol)
        current_exposure = sector_exposure.get(sector, 0)
        proposed_exposure = current_exposure + signal.suggested_size * signal.strength
        
        if proposed_exposure > max_sector_exposure:
            return False, f"Sector exposure limit exceeded for {sector}"
        
        return True, "Sector exposure OK"
    
    def _check_liquidity(self, signal) -> Tuple[bool, str]:
        """Check liquidity constraints"""
        # This would require volume data
        # For now, basic implementation
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        trade_value = abs(signal.suggested_size * portfolio_value * signal.strength)
        
        # Assume different liquidity thresholds based on symbol type
        if 'BTC' in signal.symbol or 'ETH' in signal.symbol:
            liquidity_threshold = portfolio_value * 0.1  # 10% for crypto
        elif '.NS' in signal.symbol:
            liquidity_threshold = portfolio_value * 0.05  # 5% for Indian stocks
        else:
            liquidity_threshold = portfolio_value * 0.08  # 8% for others
        
        if trade_value > liquidity_threshold:
            return False, f"Liquidity constraint for {signal.symbol}"
        
        return True, "Liquidity OK"
    
    def _check_var_impact(self, signal) -> Tuple[bool, str]:
        """Check Value at Risk impact"""
        current_var = self._calculate_portfolio_var()
        proposed_var = self._calculate_proposed_var(signal)
        
        var_increase = proposed_var - current_var
        max_var_increase = self.portfolio_manager.get_portfolio_value() * 0.02  # 2% increase limit
        
        if var_increase > max_var_increase:
            return False, f"VaR impact too high: {var_increase:.2%}"
        
        return True, "VaR impact OK"
    
    def _check_correlation(self, signal) -> Tuple[bool, str]:
        """Check portfolio correlation impact"""
        correlations = self.portfolio_manager.data_handler.get_correlation_matrix(
            [signal.symbol] + list(self.portfolio_manager.positions.keys()),
            '1day', 30
        )
        
        if correlations.empty:
            return True, "Correlation data unavailable"
        
        # Average correlation with existing positions
        existing_symbols = [s for s in self.portfolio_manager.positions.keys() if s != signal.symbol]
        if existing_symbols:
            avg_correlation = correlations[signal.symbol][existing_symbols].mean()
            if avg_correlation > 0.7:  # High correlation threshold
                return False, f"High correlation with existing portfolio: {avg_correlation:.2f}"
        
        return True, "Correlation OK"
    
    def _check_leverage(self, signal) -> Tuple[bool, str]:
        """Check leverage limits"""
        current_leverage = self._calculate_current_leverage()
        max_leverage = self.config.RISK_LIMITS['max_leverage']
        
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        trade_value = abs(signal.suggested_size * portfolio_value * signal.strength)
        
        # Simplified leverage impact calculation
        proposed_leverage = (self._calculate_gross_exposure() + trade_value) / portfolio_value
        
        if proposed_leverage > max_leverage:
            return False, f"Leverage limit exceeded: {proposed_leverage:.2f}"
        
        return True, "Leverage OK"
    
    def _check_drawdown_limits(self) -> Tuple[bool, str]:
        """Check drawdown limits"""
        current_drawdown = self.portfolio_manager._calculate_current_drawdown()
        max_drawdown = self.config.RISK_LIMITS['max_portfolio_drawdown']
        
        if current_drawdown < max_drawdown:
            return False, f"Max drawdown limit approached: {current_drawdown:.2%}"
        
        return True, "Drawdown OK"
    
    def _get_current_position_value(self, symbol: str) -> float:
        """Get current position value for a symbol"""
        if symbol not in self.portfolio_manager.positions:
            return 0.0
        
        quantity = self.portfolio_manager.positions[symbol]
        current_price = self.portfolio_manager._get_current_price(symbol)
        return abs(quantity * current_price)
    
    def _calculate_sector_exposure(self) -> Dict[str, float]:
        """Calculate current sector exposures"""
        # Simplified sector classification
        sectors = {}
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        
        for symbol, quantity in self.portfolio_manager.positions.items():
            sector = self._classify_symbol(symbol)
            position_value = abs(quantity * self.portfolio_manager._get_current_price(symbol))
            sector_exposure = position_value / portfolio_value
            
            if sector not in sectors:
                sectors[sector] = 0.0
            sectors[sector] += sector_exposure
        
        return sectors
    
    def _classify_symbol(self, symbol: str) -> str:
        """Classify symbol into sector"""
        if 'BTC' in symbol or 'ETH' in symbol:
            return 'crypto'
        elif 'AAPL' in symbol or 'MSFT' in symbol:
            return 'technology'
        elif '.NS' in symbol:
            return 'indian_equity'
        elif 'EUR' in symbol or 'USD' in symbol:
            return 'forex'
        else:
            return 'other'
    
    def _calculate_portfolio_var(self, confidence: float = 0.95) -> float:
        """Calculate portfolio Value at Risk"""
        # Simplified VaR calculation
        # In production, use historical simulation or parametric methods
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        
        # Assume 15% annual volatility for simplified calculation
        daily_volatility = 0.15 / np.sqrt(252)
        var = portfolio_value * daily_volatility * 2.33  # 2.33 for 99% confidence
        
        return var
    
    def _calculate_proposed_var(self, signal) -> float:
        """Calculate VaR for proposed portfolio"""
        # Simplified - in production, use proper risk model
        return self._calculate_portfolio_var() * 1.1  # Assume 10% increase
    
    def _calculate_current_leverage(self) -> float:
        """Calculate current portfolio leverage"""
        return self.portfolio_manager._calculate_leverage()
    
    def _calculate_gross_exposure(self) -> float:
        """Calculate gross exposure"""
        gross_exposure = 0.0
        for symbol, quantity in self.portfolio_manager.positions.items():
            current_price = self.portfolio_manager._get_current_price(symbol)
            gross_exposure += abs(quantity * current_price)
        return gross_exposure
    
    def intraday_risk_monitoring(self) -> List[Dict]:
        """Continuous intraday risk monitoring"""
        alerts = []
        
        # Monitor position concentrations
        concentration = self._calculate_position_concentration()
        if concentration > 0.3:  # Herfindahl index threshold
            alerts.append({
                "type": "concentration",
                "severity": "MEDIUM",
                "message": f"High position concentration: {concentration:.3f}"
            })
        
        # Monitor leverage
        leverage = self._calculate_current_leverage()
        if leverage > self.config.RISK_LIMITS['max_leverage'] * 0.8:
            alerts.append({
                "type": "leverage",
                "severity": "MEDIUM", 
                "message": f"High leverage: {leverage:.2f}"
            })
        
        # Monitor drawdown
        drawdown = self.portfolio_manager._calculate_current_drawdown()
        if drawdown < self.config.RISK_LIMITS['max_portfolio_drawdown'] * 1.2:
            alerts.append({
                "type": "drawdown",
                "severity": "HIGH",
                "message": f"Approaching max drawdown: {drawdown:.2%}"
            })
        
        # Store risk metrics
        risk_metrics = {
            "timestamp": datetime.now(),
            "leverage": leverage,
            "concentration": concentration,
            "drawdown": drawdown,
            "var": self._calculate_portfolio_var(),
            "alerts": len(alerts)
        }
        self.risk_history.append(risk_metrics)
        
        return alerts
    
    def get_risk_report(self) -> Dict:
        """Generate comprehensive risk report"""
        return {
            "timestamp": datetime.now(),
            "portfolio_metrics": {
                "leverage": self._calculate_current_leverage(),
                "concentration": self._calculate_position_concentration(),
                "drawdown": self.portfolio_manager._calculate_current_drawdown(),
                "var_95": self._calculate_portfolio_var(0.95),
                "expected_shortfall": self._calculate_expected_shortfall()
            },
            "position_analysis": self._analyze_positions(),
            "sector_exposure": self._calculate_sector_exposure(),
            "recent_alerts": self.intraday_risk_monitoring(),
            "risk_history_summary": self._summarize_risk_history()
        }
    
    def _calculate_expected_shortfall(self) -> float:
        """Calculate Expected Shortfall (CVaR)"""
        # Simplified calculation
        var = self._calculate_portfolio_var()
        return var * 1.3  # Assume ES is 30% higher than VaR
    
    def _calculate_position_concentration(self) -> float:
        """Calculate position concentration using Herfindahl index"""
        return self.portfolio_manager._calculate_position_concentration()
    
    def _analyze_positions(self) -> Dict:
        """Analyze current positions for risk"""
        analysis = {}
        
        for symbol, quantity in self.portfolio_manager.positions.items():
            position_value = abs(quantity * self.portfolio_manager._get_current_price(symbol))
            portfolio_value = self.portfolio_manager.get_portfolio_value()
            weight = position_value / portfolio_value
            
            analysis[symbol] = {
                "quantity": quantity,
                "value": position_value,
                "weight": weight,
                "sector": self._classify_symbol(symbol),
                "liquidity_tier": self._assess_liquidity_tier(symbol)
            }
        
        return analysis
    
    def _assess_liquidity_tier(self, symbol: str) -> str:
        """Assess liquidity tier for symbol"""
        if 'BTC' in symbol or 'ETH' in symbol:
            return 'high'
        elif 'AAPL' in symbol or 'MSFT' in symbol:
            return 'high'
        elif '.NS' in symbol:
            return 'medium'
        else:
            return 'low'
    
    def _summarize_risk_history(self) -> Dict:
        """Summarize risk metrics history"""
        if not self.risk_history:
            return {}
        
        df = pd.DataFrame(self.risk_history)
        return {
            "periods_monitored": len(df),
            "avg_leverage": df['leverage'].mean(),
            "max_leverage": df['leverage'].max(),
            "avg_drawdown": df['drawdown'].mean(),
            "max_drawdown": df['drawdown'].min(),
            "alert_frequency": df['alerts'].sum() / len(df)
        }