import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging
from dataclasses import dataclass

@dataclass
class PositionDetail:
    symbol: str
    quantity: float
    avg_entry_price: float
    current_price: float
    unrealized_pnl: float
    realized_pnl: float
    entry_time: datetime
    last_update: datetime
    alpha_source: str
    broker: str

class PositionTracker:
    """Advanced position tracking and management"""
    
    def __init__(self, portfolio_manager):
        self.portfolio_manager = portfolio_manager
        self.logger = logging.getLogger(__name__)
        self.position_history = {}
        self.trade_history = []
        
    def update_position(self, symbol: str, quantity: float, price: float, 
                       alpha_name: str, broker: str) -> PositionDetail:
        """Update position with detailed tracking"""
        current_time = datetime.now()
        
        if symbol not in self.position_history:
            # New position
            position = PositionDetail(
                symbol=symbol,
                quantity=quantity,
                avg_entry_price=price,
                current_price=price,
                unrealized_pnl=0.0,
                realized_pnl=0.0,
                entry_time=current_time,
                last_update=current_time,
                alpha_source=alpha_name,
                broker=broker
            )
            self.position_history[symbol] = position
        else:
            # Existing position update
            position = self.position_history[symbol]
            
            if position.quantity * quantity >= 0:  # Same direction
                # Average the entry price
                total_quantity = position.quantity + quantity
                if total_quantity != 0:
                    position.avg_entry_price = (
                        position.quantity * position.avg_entry_price + 
                        quantity * price
                    ) / total_quantity
                position.quantity = total_quantity
            else:  # Reducing or reversing position
                # Calculate realized PnL for closed portion
                closed_quantity = min(abs(position.quantity), abs(quantity)) * np.sign(quantity)
                realized_pnl = closed_quantity * (price - position.avg_entry_price)
                position.realized_pnl += realized_pnl
                
                position.quantity += quantity
                if abs(position.quantity) < 1e-6:  # Position closed
                    position.quantity = 0
                    position.avg_entry_price = 0
            
            position.last_update = current_time
            position.alpha_source = alpha_name  # Update alpha source
        
        # Update current price and unrealized PnL
        position.current_price = self._get_current_price(symbol)
        position.unrealized_pnl = position.quantity * (position.current_price - position.avg_entry_price)
        
        # Record trade
        self._record_trade(symbol, quantity, price, alpha_name, broker, current_time)
        
        return position
    
    def _get_current_price(self, symbol: str) -> float:
        """Get current price for symbol"""
        return self.portfolio_manager._get_current_price(symbol)
    
    def _record_trade(self, symbol: str, quantity: float, price: float, 
                     alpha_name: str, broker: str, timestamp: datetime):
        """Record trade in history"""
        trade = {
            'timestamp': timestamp,
            'symbol': symbol,
            'quantity': quantity,
            'price': price,
            'alpha_name': alpha_name,
            'broker': broker,
            'trade_value': quantity * price
        }
        self.trade_history.append(trade)
        
        # Keep only last 10,000 trades to manage memory
        if len(self.trade_history) > 10000:
            self.trade_history = self.trade_history[-5000:]
    
    def get_position_details(self, symbol: str) -> Optional[PositionDetail]:
        """Get detailed position information"""
        return self.position_history.get(symbol)
    
    def get_all_positions(self) -> Dict[str, PositionDetail]:
        """Get all current positions"""
        return {sym: pos for sym, pos in self.position_history.items() 
                if abs(pos.quantity) > 1e-6}
    
    def calculate_position_metrics(self) -> Dict:
        """Calculate comprehensive position metrics"""
        positions = self.get_all_positions()
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        
        if portfolio_value == 0:
            return {}
        
        metrics = {
            "total_positions": len(positions),
            "total_exposure": 0.0,
            "gross_exposure": 0.0,
            "net_exposure": 0.0,
            "unrealized_pnl": 0.0,
            "realized_pnl": 0.0,
            "sector_exposure": {},
            "broker_exposure": {},
            "alpha_exposure": {},
            "concentration_metrics": self._calculate_concentration_metrics(positions, portfolio_value),
            "liquidity_metrics": self._calculate_liquidity_metrics(positions),
            "risk_metrics": self._calculate_position_risk_metrics(positions)
        }
        
        for symbol, position in positions.items():
            position_value = position.quantity * position.current_price
            abs_position_value = abs(position_value)
            
            metrics["total_exposure"] += position_value
            metrics["gross_exposure"] += abs_position_value
            metrics["unrealized_pnl"] += position.unrealized_pnl
            metrics["realized_pnl"] += position.realized_pnl
            
            # Sector exposure
            sector = self._classify_symbol(symbol)
            if sector not in metrics["sector_exposure"]:
                metrics["sector_exposure"][sector] = 0.0
            metrics["sector_exposure"][sector] += position_value / portfolio_value
            
            # Broker exposure
            broker = position.broker
            if broker not in metrics["broker_exposure"]:
                metrics["broker_exposure"][broker] = 0.0
            metrics["broker_exposure"][broker] += abs_position_value / portfolio_value
            
            # Alpha exposure
            alpha = position.alpha_source
            if alpha not in metrics["alpha_exposure"]:
                metrics["alpha_exposure"][alpha] = 0.0
            metrics["alpha_exposure"][alpha] += abs_position_value / portfolio_value
        
        metrics["net_exposure"] = metrics["total_exposure"] / portfolio_value
        metrics["gross_exposure"] = metrics["gross_exposure"] / portfolio_value
        
        return metrics
    
    def _classify_symbol(self, symbol: str) -> str:
        """Classify symbol into sector/asset class"""
        if 'BTC' in symbol or 'ETH' in symbol:
            return 'crypto'
        elif 'AAPL' in symbol or 'MSFT' in symbol or 'GOOG' in symbol:
            return 'technology'
        elif '.NS' in symbol:
            return 'indian_equity'
        elif 'EUR' in symbol or 'USD' in symbol or 'JPY' in symbol:
            return 'forex'
        elif 'XAU' in symbol or 'XAG' in symbol:
            return 'commodities'
        else:
            return 'other'
    
    def _calculate_concentration_metrics(self, positions: Dict[str, PositionDetail], 
                                       portfolio_value: float) -> Dict:
        """Calculate position concentration metrics"""
        if portfolio_value == 0:
            return {}
        
        position_values = []
        for position in positions.values():
            position_value = abs(position.quantity * position.current_price)
            position_values.append(position_value)
        
        total_value = sum(position_values)
        if total_value == 0:
            return {}
        
        # Herfindahl-Hirschman Index
        hhi = sum((v / total_value) ** 2 for v in position_values)
        
        # Top positions
        sorted_values = sorted(position_values, reverse=True)
        top_1_pct = sorted_values[0] / total_value if len(sorted_values) >= 1 else 0
        top_3_pct = sum(sorted_values[:3]) / total_value if len(sorted_values) >= 3 else 0
        top_5_pct = sum(sorted_values[:5]) / total_value if len(sorted_values) >= 5 else 0
        
        return {
            "hhi_index": hhi,
            "top_1_concentration": top_1_pct,
            "top_3_concentration": top_3_pct,
            "top_5_concentration": top_5_pct,
            "effective_n_positions": 1 / hhi if hhi > 0 else 0,
            "gini_coefficient": self._calculate_gini_coefficient(position_values)
        }
    
    def _calculate_gini_coefficient(self, values: List[float]) -> float:
        """Calculate Gini coefficient for position concentration"""
        if len(values) == 0:
            return 0.0
        
        values = sorted(values)
        n = len(values)
        cumulative_values = np.cumsum(values)
        
        if cumulative_values[-1] == 0:
            return 0.0
        
        # Calculate Gini coefficient
        gini = (n + 1 - 2 * np.sum(cumulative_values) / cumulative_values[-1]) / n
        return gini
    
    def _calculate_liquidity_metrics(self, positions: Dict[str, PositionDetail]) -> Dict:
        """Calculate position liquidity metrics"""
        liquidity_scores = []
        position_sizes = []
        
        for symbol, position in positions.items():
            position_value = abs(position.quantity * position.current_price)
            position_sizes.append(position_value)
            
            # Simplified liquidity score based on symbol type
            if 'BTC' in symbol or 'ETH' in symbol:
                liquidity_score = 0.9  # High liquidity
            elif 'AAPL' in symbol or 'MSFT' in symbol:
                liquidity_score = 0.8  # High liquidity
            elif '.NS' in symbol:
                liquidity_score = 0.6  # Medium liquidity
            else:
                liquidity_score = 0.4  # Lower liquidity
            
            liquidity_scores.append(liquidity_score)
        
        if not liquidity_scores:
            return {}
        
        # Weighted average liquidity score
        total_value = sum(position_sizes)
        if total_value == 0:
            return {}
        
        weighted_liquidity = sum(score * size for score, size in zip(liquidity_scores, position_sizes)) / total_value
        
        return {
            "weighted_liquidity_score": weighted_liquidity,
            "min_liquidity_score": min(liquidity_scores) if liquidity_scores else 0,
            "max_liquidity_score": max(liquidity_scores) if liquidity_scores else 0,
            "illiquid_positions_count": len([score for score in liquidity_scores if score < 0.5])
        }
    
    def _calculate_position_risk_metrics(self, positions: Dict[str, PositionDetail]) -> Dict:
        """Calculate position-level risk metrics"""
        if not positions:
            return {}
        
        # Calculate position volatilities (simplified)
        volatilities = []
        for symbol in positions.keys():
            # Simplified volatility estimation
            if 'BTC' in symbol or 'ETH' in symbol:
                volatilities.append(0.02)  # 2% daily volatility for crypto
            elif '.NS' in symbol:
                volatilities.append(0.015)  # 1.5% for Indian stocks
            else:
                volatilities.append(0.012)  # 1.2% for others
        
        position_values = [abs(pos.quantity * pos.current_price) for pos in positions.values()]
        total_value = sum(position_values)
        
        if total_value == 0:
            return {}
        
        # Weighted average volatility
        weighted_vol = sum(vol * value for vol, value in zip(volatilities, position_values)) / total_value
        
        # Position VaR (simplified)
        position_var = weighted_vol * 2.33  # 99% confidence
        
        return {
            "weighted_volatility": weighted_vol,
            "estimated_var_99": position_var,
            "max_single_position_risk": max(volatilities) if volatilities else 0,
            "risk_diversification_score": 1 - (max(position_values) / total_value) if total_value > 0 else 0
        }
    
    def get_trade_analysis(self, lookback_days: int = 30) -> Dict:
        """Analyze trading activity"""
        cutoff_time = datetime.now() - timedelta(days=lookback_days)
        recent_trades = [t for t in self.trade_history if t['timestamp'] > cutoff_time]
        
        if not recent_trades:
            return {}
        
        # Trade analysis
        trade_df = pd.DataFrame(recent_trades)
        
        # Basic statistics
        total_trades = len(recent_trades)
        total_volume = sum(abs(t['quantity'] * t['price']) for t in recent_trades)
        avg_trade_size = total_volume / total_trades if total_trades > 0 else 0
        
        # By alpha
        alpha_trades = trade_df.groupby('alpha_name').agg({
            'quantity': 'count',
            'trade_value': 'sum'
        }).to_dict('index')
        
        # By broker
        broker_trades = trade_df.groupby('broker').agg({
            'quantity': 'count',
            'trade_value': 'sum'
        }).to_dict('index')
        
        # By symbol
        symbol_trades = trade_df.groupby('symbol').agg({
            'quantity': 'count',
            'trade_value': 'sum'
        }).to_dict('index')
        
        return {
            "period": lookback_days,
            "total_trades": total_trades,
            "total_volume": total_volume,
            "avg_trade_size": avg_trade_size,
            "trades_per_day": total_trades / lookback_days,
            "volume_per_day": total_volume / lookback_days,
            "alpha_breakdown": alpha_trades,
            "broker_breakdown": broker_trades,
            "symbol_breakdown": symbol_trades,
            "trade_timing_analysis": self._analyze_trade_timing(recent_trades)
        }
    
    def _analyze_trade_timing(self, trades: List[Dict]) -> Dict:
        """Analyze trade timing patterns"""
        if not trades:
            return {}
        
        trade_times = [t['timestamp'].hour for t in trades]
        hour_counts = {hour: trade_times.count(hour) for hour in range(24)}
        
        return {
            "most_active_hour": max(hour_counts, key=hour_counts.get) if hour_counts else 0,
            "hourly_distribution": hour_counts,
            "trading_hours_utilization": len([h for h in hour_counts.values() if h > 0]) / 24
        }
    
    def generate_position_report(self) -> Dict:
        """Generate comprehensive position report"""
        positions = self.get_all_positions()
        metrics = self.calculate_position_metrics()
        trade_analysis = self.get_trade_analysis()
        
        report = {
            "timestamp": datetime.now(),
            "summary": {
                "active_positions": len(positions),
                "total_exposure": metrics.get("total_exposure", 0),
                "gross_exposure": metrics.get("gross_exposure", 0),
                "net_exposure": metrics.get("net_exposure", 0),
                "total_unrealized_pnl": metrics.get("unrealized_pnl", 0),
                "total_realized_pnl": metrics.get("realized_pnl", 0)
            },
            "position_details": {
                symbol: {
                    "quantity": pos.quantity,
                    "avg_entry_price": pos.avg_entry_price,
                    "current_price": pos.current_price,
                    "unrealized_pnl": pos.unrealized_pnl,
                    "realized_pnl": pos.realized_pnl,
                    "alpha_source": pos.alpha_source,
                    "broker": pos.broker,
                    "holding_period_days": (datetime.now() - pos.entry_time).days
                } for symbol, pos in positions.items()
            },
            "exposure_analysis": {
                "sector_exposure": metrics.get("sector_exposure", {}),
                "broker_exposure": metrics.get("broker_exposure", {}),
                "alpha_exposure": metrics.get("alpha_exposure", {})
            },
            "risk_metrics": metrics.get("risk_metrics", {}),
            "concentration_metrics": metrics.get("concentration_metrics", {}),
            "liquidity_metrics": metrics.get("liquidity_metrics", {}),
            "recent_trading_activity": trade_analysis,
            "recommendations": self._generate_position_recommendations(metrics)
        }
        
        return report
    
    def _generate_position_recommendations(self, metrics: Dict) -> List[str]:
        """Generate position management recommendations"""
        recommendations = []
        
        # Concentration recommendations
        concentration = metrics.get("concentration_metrics", {})
        if concentration.get("top_1_concentration", 0) > 0.2:
            recommendations.append("Reduce top position concentration - exceeds 20% threshold")
        
        if concentration.get("hhi_index", 0) > 0.15:
            recommendations.append("Improve portfolio diversification - high concentration detected")
        
        # Liquidity recommendations
        liquidity = metrics.get("liquidity_metrics", {})
        if liquidity.get("weighted_liquidity_score", 0) < 0.6:
            recommendations.append("Increase portfolio liquidity - weighted score below target")
        
        if liquidity.get("illiquid_positions_count", 0) > 3:
            recommendations.append("Reduce number of illiquid positions")
        
        # Risk recommendations
        risk_metrics = metrics.get("risk_metrics", {})
        if risk_metrics.get("weighted_volatility", 0) > 0.02:
            recommendations.append("Reduce portfolio volatility - consider less risky assets")
        
        # Exposure recommendations
        if metrics.get("gross_exposure", 0) > 2.0:
            recommendations.append("Reduce gross exposure - leverage above 2x detected")
        
        return recommendations