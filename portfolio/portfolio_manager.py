import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import logging
from collections import defaultdict
import json
from datetime import datetime, date
import asyncio

@dataclass
class Position:
    symbol: str
    quantity: float
    avg_price: float
    current_price: float
    unrealized_pnl: float
    alpha_source: str
    timestamp: datetime

@dataclass
class Trade:
    trade_id: str
    symbol: str
    quantity: float
    price: float
    timestamp: datetime
    alpha_name: str
    direction: int
    broker: str

class PortfolioManager:
    """Manages portfolio-level positions, risk, and order execution"""
    
    def __init__(self, config, data_handler, broker_interface):
        self.config = config
        self.data_handler = data_handler
        self.broker_interface = broker_interface
        self.logger = logging.getLogger(__name__)
        
        # Portfolio state
        self.cash = self.config.INITIAL_CAPITAL
        self.positions = {}
        self.trades = []
        self.daily_pnl = defaultdict(float)
        self.portfolio_value_history = []
        
        # Risk limits
        self.max_position_size = config.RISK_LIMITS['max_position_size']
        self.max_leverage = config.RISK_LIMITS['max_leverage']
        self.daily_loss_limit = config.RISK_LIMITS['daily_loss_limit']
        self.max_drawdown = config.RISK_LIMITS['max_portfolio_drawdown']
        
        # Alpha tracking
        self.alpha_positions = defaultdict(dict)
        self.alpha_pnl = defaultdict(float)
        self.alpha_trades = defaultdict(list)
        
        # Performance tracking
        self.starting_capital = self.config.INITIAL_CAPITAL
        self.peak_portfolio_value = self.config.INITIAL_CAPITAL
        
    def process_signals(self, signals: List) -> List[Trade]:
        """Process signals from alphas and generate trades"""
        trades = []
        
        for signal in signals:
            # Check if we should take this signal
            if self._should_accept_signal(signal):
                trade = self._generate_trade_from_signal(signal)
                if trade:
                    trades.append(trade)
        
        # Execute trades through broker
        executed_trades = self._execute_trades(trades)
        
        # Update portfolio state
        self._update_portfolio(executed_trades)
        
        return executed_trades
    
    def _should_accept_signal(self, signal) -> bool:
        """Check if signal should be accepted based on risk limits"""
        portfolio_value = self.get_portfolio_value()
        
        # Check position size limits
        current_position = self.positions.get(signal.symbol, 0)
        max_position_value = portfolio_value * self.max_position_size
        
        proposed_trade_value = abs(signal.suggested_size * portfolio_value)
        current_position_value = abs(current_position * self._get_current_price(signal.symbol))
        
        if current_position_value + proposed_trade_value > max_position_value:
            self.logger.info(f"Signal rejected: position size limit for {signal.symbol}")
            return False
        
        # Check daily loss limit for this alpha
        today = datetime.now().date()
        alpha_daily_pnl = self.alpha_pnl.get(signal.alpha_name, {}).get(today, 0)
        if alpha_daily_pnl < -portfolio_value * self.daily_loss_limit:
            self.logger.info(f"Signal rejected: daily loss limit for {signal.alpha_name}")
            return False
        
        # Check portfolio drawdown
        current_drawdown = self._calculate_current_drawdown()
        if current_drawdown > self.max_drawdown:
            self.logger.info(f"Signal rejected: max drawdown limit reached ({current_drawdown:.2%})")
            return False
        
        # Check correlation with existing positions
        if not self._check_diversification(signal):
            self.logger.info(f"Signal rejected: diversification check failed for {signal.symbol}")
            return False
        
        return True
    
    def _check_diversification(self, signal) -> bool:
        """Check if signal provides sufficient diversification"""
        if len(self.positions) < 2:
            return True
        
        # Calculate correlation with existing positions
        try:
            symbol_correlations = self.data_handler.get_correlation_matrix(
                [signal.symbol] + list(self.positions.keys()),
                '1day', 30
            )
            
            if symbol_correlations.empty:
                return True
            
            # Average correlation with existing positions
            existing_symbols = [s for s in self.positions.keys() if s != signal.symbol]
            if not existing_symbols:
                return True
            
            avg_correlation = symbol_correlations[signal.symbol][existing_symbols].mean()
            
            # Reject if highly correlated and we already have similar exposure
            return avg_correlation < 0.7
            
        except Exception as e:
            self.logger.warning(f"Could not calculate diversification: {e}")
            return True
    
    def _generate_trade_from_signal(self, signal) -> Optional[Trade]:
        """Generate trade from signal"""
        current_price = self._get_current_price(signal.symbol)
        portfolio_value = self.get_portfolio_value()
        
        if current_price <= 0:
            self.logger.error(f"Invalid price for {signal.symbol}: {current_price}")
            return None
        
        # Calculate position size
        position_size = signal.suggested_size * portfolio_value * signal.strength
        quantity = position_size / current_price
        
        # Round quantity to lot size if applicable
        quantity = self._round_quantity(signal.symbol, quantity)
        
        if abs(quantity) < 1e-6:  # Minimum quantity check
            return None
        
        # Determine broker
        broker_name = self.broker_interface.get_broker_for_symbol(signal.symbol)
        
        return Trade(
            trade_id=f"trade_{len(self.trades) + 1}_{datetime.now().strftime('%H%M%S')}",
            symbol=signal.symbol,
            quantity=quantity * signal.direction,
            price=current_price,
            timestamp=signal.timestamp,
            alpha_name=signal.alpha_name,
            broker=broker_name
        )
    
    def _get_current_price(self, symbol: str) -> float:
        """Get current price for a symbol"""
        try:
            data = self.data_handler.get_latest_data(symbol, '1min', 1)
            if not data.empty:
                return data['close'].iloc[-1]
            
            # Fallback: try to get from broker
            broker_name = self.broker_interface.get_broker_for_symbol(symbol)
            return asyncio.run(self.broker_interface.get_symbol_price(broker_name, symbol))
            
        except Exception as e:
            self.logger.error(f"Could not get price for {symbol}: {e}")
            return 0.0
    
    def _round_quantity(self, symbol: str, quantity: float) -> float:
        """Round quantity to appropriate lot size"""
        # This would be broker-specific
        if 'BTC' in symbol or 'ETH' in symbol:
            # Crypto - allow small quantities
            return round(quantity, 6)
        elif '.NS' in symbol:
            # Indian stocks - typically whole shares
            return int(quantity)
        else:
            # US stocks - typically whole shares
            return int(quantity)
    
    def _execute_trades(self, trades: List[Trade]) -> List[Trade]:
        """Execute trades through broker interface"""
        executed_trades = []
        
        for trade in trades:
            try:
                # Execute through appropriate broker
                execution = asyncio.run(
                    self.broker_interface.execute_order(
                        trade.broker,
                        trade.symbol,
                        trade.quantity,
                        trade.price,
                        'MARKET'
                    )
                )
                
                if execution and execution.get('status') in ['FILLED', 'COMPLETE', 'SUBMITTED']:
                    trade.execution_price = execution.get('price', trade.price)
                    trade.execution_time = datetime.now()
                    executed_trades.append(trade)
                    self.logger.info(f"Trade executed: {trade.symbol} {trade.quantity} @ {trade.execution_price}")
                else:
                    self.logger.error(f"Trade execution failed: {execution}")
                
            except Exception as e:
                self.logger.error(f"Trade execution failed: {e}")
        
        return executed_trades
    
    def _update_portfolio(self, executed_trades: List[Trade]):
        """Update portfolio state after trades"""
        for trade in executed_trades:
            # Update cash
            trade_value = trade.quantity * trade.execution_price
            self.cash -= trade_value
            
            # Update positions
            if trade.symbol not in self.positions:
                self.positions[trade.symbol] = trade.quantity
            else:
                self.positions[trade.symbol] += trade.quantity
            
            # Remove position if zero
            if abs(self.positions[trade.symbol]) < 1e-6:
                del self.positions[trade.symbol]
            
            # Update alpha tracking
            self.alpha_trades[trade.alpha_name].append(trade)
            
            # Record trade
            self.trades.append(trade)
            
            # Log trade for replication
            self._log_trade(trade)
    
    def _log_trade(self, trade: Trade):
        """Log trade for replication testing"""
        try:
            log_entry = {
                'trade_id': trade.trade_id,
                'symbol': trade.symbol,
                'quantity': trade.quantity,
                'price': trade.execution_price,
                'timestamp': trade.timestamp.isoformat(),
                'alpha_name': trade.alpha_name,
                'broker': trade.broker
            }
            
            log_file = 'logs/trades.jsonl'
            with open(log_file, 'a') as f:
                f.write(json.dumps(log_entry) + '\n')
                
        except Exception as e:
            self.logger.error(f"Failed to log trade: {e}")
    
    def get_portfolio_value(self) -> float:
        """Calculate current portfolio value"""
        total_value = self.cash
        
        for symbol, quantity in self.positions.items():
            current_price = self._get_current_price(symbol)
            total_value += quantity * current_price
        
        # Update portfolio value history
        self.portfolio_value_history.append({
            'timestamp': datetime.now(),
            'value': total_value
        })
        
        # Update peak value for drawdown calculation
        if total_value > self.peak_portfolio_value:
            self.peak_portfolio_value = total_value
        
        return total_value
    
    def calculate_performance_metrics(self) -> Dict:
        """Calculate comprehensive portfolio performance metrics"""
        portfolio_value = self.get_portfolio_value()
        total_pnl = portfolio_value - self.starting_capital
        
        # Calculate returns
        if len(self.portfolio_value_history) > 1:
            returns = []
            for i in range(1, len(self.portfolio_value_history)):
                ret = (self.portfolio_value_history[i]['value'] - 
                       self.portfolio_value_history[i-1]['value']) / \
                       self.portfolio_value_history[i-1]['value']
                returns.append(ret)
            
            returns_series = pd.Series(returns)
            total_return = (1 + returns_series).prod() - 1
            volatility = returns_series.std() * np.sqrt(252) if len(returns) > 1 else 0
            sharpe = total_return / volatility if volatility > 0 else 0
            
            # Calculate max drawdown
            cumulative = (1 + returns_series).cumprod()
            running_max = cumulative.expanding().max()
            drawdowns = (cumulative - running_max) / running_max
            max_drawdown = drawdowns.min()
        else:
            total_return = total_pnl / self.starting_capital
            volatility = 0
            sharpe = 0
            max_drawdown = 0
        
        # Alpha performance
        alpha_performance = {}
        for alpha_name, trades in self.alpha_trades.items():
            alpha_pnl = sum(trade.quantity * (self._get_current_price(trade.symbol) - trade.execution_price) 
                           for trade in trades)
            alpha_performance[alpha_name] = {
                'pnl': alpha_pnl,
                'trades': len(trades),
                'win_rate': self._calculate_win_rate(trades)
            }
        
        return {
            'portfolio_value': portfolio_value,
            'total_pnl': total_pnl,
            'total_return': total_return,
            'sharpe_ratio': sharpe,
            'volatility': volatility,
            'max_drawdown': max_drawdown,
            'cash': self.cash,
            'positions_count': len(self.positions),
            'total_trades': len(self.trades),
            'alpha_performance': alpha_performance,
            'current_drawdown': self._calculate_current_drawdown()
        }
    
    def _calculate_win_rate(self, trades: List[Trade]) -> float:
        """Calculate win rate for trades"""
        if not trades:
            return 0.0
        
        winning_trades = 0
        for trade in trades:
            current_price = self._get_current_price(trade.symbol)
            trade_pnl = trade.quantity * (current_price - trade.execution_price)
            if trade_pnl > 0:
                winning_trades += 1
        
        return winning_trades / len(trades)
    
    def _calculate_current_drawdown(self) -> float:
        """Calculate current drawdown from peak"""
        current_value = self.get_portfolio_value()
        if self.peak_portfolio_value > 0:
            return (current_value - self.peak_portfolio_value) / self.peak_portfolio_value
        return 0.0
    
    def save_portfolio_state(self, filepath: str):
        """Save portfolio state for replication testing"""
        try:
            state = {
                'cash': self.cash,
                'positions': self.positions,
                'trades': [{
                    'trade_id': t.trade_id,
                    'symbol': t.symbol,
                    'quantity': t.quantity,
                    'price': t.price,
                    'timestamp': t.timestamp.isoformat(),
                    'alpha_name': t.alpha_name,
                    'broker': t.broker
                } for t in self.trades],
                'portfolio_value': self.get_portfolio_value(),
                'saved_at': datetime.now().isoformat()
            }
            
            with open(filepath, 'w') as f:
                json.dump(state, f, indent=2)
            
            self.logger.info(f"Portfolio state saved to {filepath}")
            
        except Exception as e:
            self.logger.error(f"Failed to save portfolio state: {e}")