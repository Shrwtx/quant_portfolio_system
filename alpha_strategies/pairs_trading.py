import pandas as pd
import numpy as np
from typing import Dict, Optional
from datetime import datetime
from .base_alpha import BaseAlpha, Signal

class PairsTradingAlpha(BaseAlpha):
    """Pairs trading strategy using cointegration"""
    
    def __init__(self, name: str, config: Dict, data_handler):
        super().__init__(name, config, data_handler)
        self.spread_history = []
        self.coint_p_value = None
        self.hedge_ratio = None
        self.spread_mean = 0.0
        self.spread_std = 1.0
        
    def calculate_signal(self, symbol: str, data: Dict) -> Optional[Signal]:
        if len(self.config['symbols']) != 2:
            self.logger.error("Pairs trading requires exactly 2 symbols")
            return None
        
        sym1, sym2 = self.config['symbols']
        
        # Only generate signals for the first symbol (we'll handle both in portfolio)
        if symbol != sym1:
            return None
        
        # Get historical data
        data1 = self.data_handler.get_latest_data(sym1, '1hour', self.config['lookback'])
        data2 = self.data_handler.get_latest_data(sym2, '1hour', self.config['lookback'])
        
        if len(data1) < self.config['lookback'] or len(data2) < self.config['lookback']:
            return None
        
        # Calculate spread
        if self.hedge_ratio is None:
            self._calculate_hedge_ratio(data1, data2)
        
        if self.hedge_ratio is None:
            return None
        
        # Get current prices
        current_price1 = data1['close'].iloc[-1] if not data1.empty else data.get('close', 0)
        current_price2 = data2['close'].iloc[-1] if not data2.empty else 0
        
        spread = current_price1 - self.hedge_ratio * current_price2
        self.spread_history.append(spread)
        
        if len(self.spread_history) > self.config['lookback']:
            self.spread_history.pop(0)
        
        # Calculate z-score
        self.spread_mean = np.mean(self.spread_history)
        self.spread_std = np.std(self.spread_history)
        
        if self.spread_std == 0:
            return None
        
        z_score = (spread - self.spread_mean) / self.spread_std
        
        # Generate signals
        direction = 0
        strength = min(abs(z_score) / 3.0, 1.0)  # Normalize strength
        
        if z_score > self.config['z_threshold']:
            direction = -1  # Short spread (sell sym1, buy sym2)
        elif z_score < -self.config['z_threshold']:
            direction = 1   # Long spread (buy sym1, sell sym2)
        
        if direction != 0:
            return Signal(
                symbol=symbol,
                direction=direction,
                strength=strength,
                timestamp=data.get('timestamp', datetime.now()),
                alpha_name=self.name,
                suggested_size=0.02  # 2% position size
            )
        
        return None
    
    def _calculate_hedge_ratio(self, data1: pd.DataFrame, data2: pd.DataFrame):
        """Calculate hedge ratio using OLS regression"""
        try:
            from scipy import stats
            
            # Ensure same length
            min_len = min(len(data1), len(data2))
            prices1 = data1['close'].tail(min_len)
            prices2 = data2['close'].tail(min_len)
            
            # Test for cointegration
            score, pvalue, _ = stats.coint(prices1, prices2)
            self.coint_p_value = pvalue
            
            if pvalue > 0.05:  # Not cointegrated at 95% confidence
                self.logger.warning(f"Symbols not cointegrated (p-value: {pvalue:.4f})")
                return
            
            # Calculate hedge ratio using OLS
            hedge_ratio = np.polyfit(prices2, prices1, 1)[0]
            self.hedge_ratio = hedge_ratio
            
            self.logger.info(f"Hedge ratio calculated: {hedge_ratio:.4f}, p-value: {pvalue:.4f}")
            
        except ImportError:
            self.logger.error("Scipy not available, using simple ratio")
            # Fallback to simple ratio
            self.hedge_ratio = data1['close'].mean() / data2['close'].mean()
        except Exception as e:
            self.logger.error(f"Error calculating hedge ratio: {e}")
            self.hedge_ratio = 1.0
    
    def get_state(self) -> Dict:
        """Get alpha state including pairs trading specific metrics"""
        state = super().get_state()
        state.update({
            'hedge_ratio': self.hedge_ratio,
            'coint_p_value': self.coint_p_value,
            'spread_mean': self.spread_mean,
            'spread_std': self.spread_std,
            'spread_history_length': len(self.spread_history)
        })
        return state