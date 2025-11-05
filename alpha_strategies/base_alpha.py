import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import logging
from abc import ABC, abstractmethod
from datetime import datetime

@dataclass
class Signal:
    symbol: str
    direction: int  # 1 for long, -1 for short, 0 for flat
    strength: float
    timestamp: datetime
    alpha_name: str
    suggested_size: float = 0.0

class BaseAlpha(ABC):
    """Base class for all alpha strategies"""
    
    def __init__(self, name: str, config: Dict, data_handler):
        self.name = name
        self.config = config
        self.data_handler = data_handler
        self.logger = logging.getLogger(f"{__name__}.{name}")
        
        # Strategy state
        self.positions = {}
        self.signals = []
        self.pnl = 0.0
        self.trades = []
        self.returns = []
        
        # Performance tracking
        self.equity_curve = []
        self.max_drawdown = 0.0
        self.sharpe_ratio = 0.0
        
    @abstractmethod
    def calculate_signal(self, symbol: str, data: Dict) -> Optional[Signal]:
        """Calculate trading signal for a symbol"""
        pass
    
    def update_portfolio(self, symbol: str, price: float, quantity: float):
        """Update portfolio position"""
        if symbol not in self.positions:
            self.positions[symbol] = {'quantity': 0, 'avg_price': 0}
        
        position = self.positions[symbol]
        
        if position['quantity'] * quantity >= 0:  # Same direction
            total_quantity = position['quantity'] + quantity
            if total_quantity != 0:
                position['avg_price'] = (
                    position['quantity'] * position['avg_price'] + 
                    quantity * price
                ) / total_quantity
            position['quantity'] = total_quantity
        else:  # Reducing or reversing position
            # Calculate PnL for closed portion
            closed_pnl = quantity * (price - position['avg_price'])
            self.pnl += closed_pnl
            
            position['quantity'] += quantity
            if position['quantity'] == 0:
                position['avg_price'] = 0
        
        self.logger.debug(f"Alpha {self.name}: {symbol} position updated to {position['quantity']}")
    
    def calculate_performance_metrics(self) -> Dict:
        """Calculate performance metrics for this alpha"""
        if not self.returns:
            return {}
        
        returns = pd.Series(self.returns)
        
        total_return = (1 + returns).prod() - 1
        annual_return = (1 + total_return) ** (252 / len(returns)) - 1
        volatility = returns.std() * np.sqrt(252)
        sharpe = annual_return / volatility if volatility > 0 else 0
        
        # Calculate max drawdown
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        max_drawdown = drawdown.min()
        
        win_rate = (returns > 0).mean()
        
        return {
            'total_return': total_return,
            'annual_return': annual_return,
            'volatility': volatility,
            'sharpe_ratio': sharpe,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate,
            'total_trades': len(self.trades),
            'total_pnl': self.pnl
        }
    
    def reset(self):
        """Reset alpha state"""
        self.positions = {}
        self.signals = []
        self.pnl = 0.0
        self.trades = []
        self.returns = []
        self.equity_curve = []
    
    def get_state(self) -> Dict:
        """Get current alpha state"""
        return {
            'name': self.name,
            'positions': self.positions,
            'pnl': self.pnl,
            'total_trades': len(self.trades),
            'performance': self.calculate_performance_metrics()
        }