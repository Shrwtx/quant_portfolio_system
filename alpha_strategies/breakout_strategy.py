import pandas as pd
import numpy as np
from typing import Dict, Optional
from datetime import datetime
from .base_alpha import BaseAlpha, Signal

class BreakoutAlpha(BaseAlpha):
    """Volatility breakout strategy"""
    
    def calculate_signal(self, symbol: str, data: Dict) -> Optional[Signal]:
        # Get historical data
        price_data = self.data_handler.get_latest_data(
            symbol, self.config['timeframes'][0], self.config['volatility_lookback']
        )
        
        if len(price_data) < self.config['lookback']:
            return None
        
        # Calculate volatility (ATR)
        high_low = price_data['high'] - price_data['low']
        high_close = np.abs(price_data['high'] - price_data['close'].shift())
        low_close = np.abs(price_data['low'] - price_data['close'].shift())
        
        true_range = np.maximum(high_low, np.maximum(high_close, low_close))
        atr = true_range.rolling(window=self.config['lookback']).mean().iloc[-1]
        
        if pd.isna(atr) or atr == 0:
            return None
        
        # Calculate breakout levels
        recent_high = price_data['high'].tail(self.config['lookback']).max()
        recent_low = price_data['low'].tail(self.config['lookback']).min()
        
        current_price = data.get('close', price_data['close'].iloc[-1])
        
        # Generate signals
        direction = 0
        strength = 0.0
        
        upper_breakout = recent_high + atr * self.config['multiplier']
        lower_breakout = recent_low - atr * self.config['multiplier']
        
        if current_price > upper_breakout:
            direction = 1
            strength = min((current_price - upper_breakout) / atr, 2.0)
            self.logger.info(f"Upper breakout: {symbol} at {current_price:.2f} > {upper_breakout:.2f}")
        elif current_price < lower_breakout:
            direction = -1
            strength = min((lower_breakout - current_price) / atr, 2.0)
            self.logger.info(f"Lower breakout: {symbol} at {current_price:.2f} < {lower_breakout:.2f}")
        
        if direction != 0:
            return Signal(
                symbol=symbol,
                direction=direction,
                strength=strength,
                timestamp=data.get('timestamp', datetime.now()),
                alpha_name=self.name,
                suggested_size=0.03
            )
        
        return None
    
    def get_state(self) -> Dict:
        """Get alpha state including breakout levels"""
        state = super().get_state()
        
        # Calculate current breakout levels for each symbol
        breakout_levels = {}
        for symbol in self.config['symbols']:
            try:
                price_data = self.data_handler.get_latest_data(
                    symbol, self.config['timeframes'][0], self.config['volatility_lookback']
                )
                
                if len(price_data) >= self.config['lookback']:
                    # Calculate ATR
                    high_low = price_data['high'] - price_data['low']
                    high_close = np.abs(price_data['high'] - price_data['close'].shift())
                    low_close = np.abs(price_data['low'] - price_data['close'].shift())
                    true_range = np.maximum(high_low, np.maximum(high_close, low_close))
                    atr = true_range.rolling(window=self.config['lookback']).mean().iloc[-1]
                    
                    recent_high = price_data['high'].tail(self.config['lookback']).max()
                    recent_low = price_data['low'].tail(self.config['lookback']).min()
                    
                    current_price = price_data['close'].iloc[-1]
                    
                    breakout_levels[symbol] = {
                        'current_price': current_price,
                        'upper_breakout': recent_high + atr * self.config['multiplier'],
                        'lower_breakout': recent_low - atr * self.config['multiplier'],
                        'atr': atr
                    }
            except Exception as e:
                self.logger.error(f"Error calculating breakout levels for {symbol}: {e}")
        
        state['breakout_levels'] = breakout_levels
        return state