import pandas as pd
import numpy as np
from typing import Dict, Optional, List
from datetime import datetime
from .base_alpha import BaseAlpha, Signal

class MultiTimeframeMomentumAlpha(BaseAlpha):
    """Multi-timeframe momentum strategy"""
    
    def calculate_signal(self, symbol: str, data: Dict) -> Optional[Signal]:
        signals = []
        weights = []
        
        # Check momentum across different timeframes
        for i, timeframe in enumerate(self.config['timeframes']):
            price_data = self.data_handler.get_latest_data(symbol, timeframe, 100)
            
            if len(price_data) < 50:
                continue
            
            # Calculate MACD
            ema_fast = price_data['close'].ewm(span=self.config['fast_ema']).mean()
            ema_slow = price_data['close'].ewm(span=self.config['slow_ema']).mean()
            macd_line = ema_fast - ema_slow
            signal_line = macd_line.ewm(span=self.config['signal_line']).mean()
            histogram = macd_line - signal_line
            
            # Current values
            current_macd = macd_line.iloc[-1]
            current_histogram = histogram.iloc[-1]
            prev_histogram = histogram.iloc[-2] if len(histogram) > 1 else 0
            
            # Generate signal for this timeframe
            signal_strength = 0
            
            # Strong bullish: MACD > 0 and histogram positive and increasing
            if current_macd > 0 and current_histogram > 0 and current_histogram > prev_histogram:
                signal_strength = 1.0
            # Moderate bullish: MACD > 0 and histogram positive
            elif current_macd > 0 and current_histogram > 0:
                signal_strength = 0.5
            # Strong bearish: MACD < 0 and histogram negative and decreasing
            elif current_macd < 0 and current_histogram < 0 and current_histogram < prev_histogram:
                signal_strength = -1.0
            # Moderate bearish: MACD < 0 and histogram negative
            elif current_macd < 0 and current_histogram < 0:
                signal_strength = -0.5
            
            signals.append(signal_strength)
            
            # Weight by timeframe (higher weight for longer timeframes)
            weight_map = {
                '1min': 0.5,
                '5min': 1.0, 
                '15min': 1.2,
                '1hour': 1.5,
                '4hour': 1.8,
                '1day': 2.0
            }
            weight = weight_map.get(timeframe, 1.0)
            weights.append(weight)
        
        if not signals:
            return None
        
        # Calculate weighted signal
        total_signal = np.average(signals, weights=weights)
        
        if abs(total_signal) > 0.3:  # Threshold for taking action
            return Signal(
                symbol=symbol,
                direction=np.sign(total_signal),
                strength=abs(total_signal),
                timestamp=data.get('timestamp', datetime.now()),
                alpha_name=self.name,
                suggested_size=0.025
            )
        
        return None
    
    def get_state(self) -> Dict:
        """Get alpha state including timeframe signals"""
        state = super().get_state()
        
        timeframe_signals = {}
        for symbol in self.config['symbols']:
            symbol_signals = {}
            for timeframe in self.config['timeframes']:
                try:
                    price_data = self.data_handler.get_latest_data(symbol, timeframe, 100)
                    if len(price_data) < 50:
                        continue
                    
                    # Calculate MACD
                    ema_fast = price_data['close'].ewm(span=self.config['fast_ema']).mean()
                    ema_slow = price_data['close'].ewm(span=self.config['slow_ema']).mean()
                    macd_line = ema_fast - ema_slow
                    
                    current_macd = macd_line.iloc[-1]
                    signal_line = macd_line.ewm(span=self.config['signal_line']).mean().iloc[-1]
                    histogram = current_macd - signal_line
                    
                    symbol_signals[timeframe] = {
                        'macd': current_macd,
                        'signal': signal_line,
                        'histogram': histogram
                    }
                except Exception as e:
                    self.logger.error(f"Error calculating MACD for {symbol} {timeframe}: {e}")
            
            timeframe_signals[symbol] = symbol_signals
        
        state['timeframe_signals'] = timeframe_signals
        return state