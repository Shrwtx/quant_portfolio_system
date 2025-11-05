import pandas as pd
import numpy as np
from typing import Dict, Optional, List
from datetime import datetime
from .base_alpha import BaseAlpha, Signal

class OrderBookImbalanceAlpha(BaseAlpha):
    """Order book imbalance strategy"""
    
    def __init__(self, name: str, config: Dict, data_handler):
        super().__init__(name, config, data_handler)
        self.orderbook_data = {}
        self.imbalance_history = {}
        
    def calculate_signal(self, symbol: str, data: Dict) -> Optional[Signal]:
        # This would typically use real-time order book data
        # For simulation, we'll use a simplified approach
        
        # Check if we have orderbook data in the incoming data
        orderbook = data.get('orderbook')
        if not orderbook:
            # Try to get from data handler (if available)
            tick_data = self.data_handler.get_tick_data(symbol, lookback=10)
            if not tick_data:
                return None
            
            # Simulate orderbook imbalance from recent trades
            recent_buys = sum(1 for tick in tick_data[-5:] if not tick.get('is_buyer_maker', False))
            recent_sells = sum(1 for tick in tick_data[-5:] if tick.get('is_buyer_maker', False))
            
            if recent_buys + recent_sells == 0:
                return None
            
            imbalance = (recent_buys - recent_sells) / (recent_buys + recent_sells)
        else:
            # Use actual orderbook data
            depth = self.config['depth_levels']
            
            # Calculate bid-ask imbalance
            bids = orderbook.get('bids', [])
            asks = orderbook.get('asks', [])
            
            if not bids or not asks:
                return None
            
            bid_volume = sum(level.get('quantity', 0) for level in bids[:depth])
            ask_volume = sum(level.get('quantity', 0) for level in asks[:depth])
            
            if bid_volume + ask_volume == 0:
                return None
            
            imbalance = (bid_volume - ask_volume) / (bid_volume + ask_volume)
        
        # Store imbalance history
        if symbol not in self.imbalance_history:
            self.imbalance_history[symbol] = []
        
        self.imbalance_history[symbol].append(imbalance)
        if len(self.imbalance_history[symbol]) > 100:
            self.imbalance_history[symbol].pop(0)
        
        direction = 0
        strength = abs(imbalance)
        
        if imbalance > self.config['imbalance_threshold']:
            direction = 1  # Buy signal - more buy pressure
            self.logger.info(f"Buy imbalance: {symbol} imbalance={imbalance:.3f}")
        elif imbalance < -self.config['imbalance_threshold']:
            direction = -1  # Sell signal - more sell pressure
            self.logger.info(f"Sell imbalance: {symbol} imbalance={imbalance:.3f}")
        
        if direction != 0:
            return Signal(
                symbol=symbol,
                direction=direction,
                strength=strength,
                timestamp=data.get('timestamp', datetime.now()),
                alpha_name=self.name,
                suggested_size=0.01  # Smaller size for HFT-like strategy
            )
        
        return None
    
    def get_state(self) -> Dict:
        """Get alpha state including imbalance data"""
        state = super().get_state()
        
        imbalance_stats = {}
        for symbol in self.config['symbols']:
            if symbol in self.imbalance_history and self.imbalance_history[symbol]:
                imbalances = self.imbalance_history[symbol]
                imbalance_stats[symbol] = {
                    'current_imbalance': imbalances[-1] if imbalances else 0,
                    'avg_imbalance': np.mean(imbalances),
                    'imbalance_std': np.std(imbalances),
                    'history_length': len(imbalances)
                }
        
        state['imbalance_stats'] = imbalance_stats
        return state