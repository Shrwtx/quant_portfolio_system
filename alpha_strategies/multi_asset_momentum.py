import pandas as pd
import numpy as np
from typing import Dict, Optional, List, Tuple
from datetime import datetime, timedelta
from .base_alpha import BaseAlpha, Signal

class MultiAssetMomentumAlpha(BaseAlpha):
    """Cross-asset momentum strategy"""
    
    def __init__(self, name: str, config: Dict, data_handler):
        super().__init__(name, config, data_handler)
        self.momentum_scores = {}
        self.asset_ranks = {}
        
    def calculate_signal(self, symbol: str, data: Dict) -> Optional[Signal]:
        # Calculate momentum for all symbols in portfolio
        momentums = {}
        
        for asset_symbol in self.config['symbols']:
            price_data = self.data_handler.get_latest_data(
                asset_symbol, self.config['timeframes'][0], self.config['momentum_lookback'] + 10
            )
            
            if len(price_data) < self.config['momentum_lookback']:
                continue
            
            # Calculate momentum (rate of change)
            current_price = price_data['close'].iloc[-1]
            past_price = price_data['close'].iloc[-self.config['momentum_lookback']]
            momentum = (current_price - past_price) / past_price
            
            if self.config['vol_weighted']:
                # Weight by volatility (inverse)
                volatility = price_data['close'].pct_change().std()
                if volatility > 0:
                    momentum /= volatility
            
            momentums[asset_symbol] = momentum
        
        if not momentums:
            return None
        
        # Store momentum scores
        self.momentum_scores = momentums
        
        # Rank symbols by momentum
        ranked_symbols = sorted(momentums.items(), key=lambda x: x[1], reverse=True)
        self.asset_ranks = {symbol: rank for rank, (symbol, _) in enumerate(ranked_symbols)}
        
        # Generate signal based on rank
        symbol_rank = self.asset_ranks.get(symbol, -1)
        total_assets = len(ranked_symbols)
        
        direction = 0
        strength = 0.0
        
        # Top ranked - strong long
        if symbol_rank == 0:
            direction = 1
            strength = min(momentums[symbol] * 10, 2.0)
        # Top 20% - moderate long
        elif symbol_rank < total_assets * 0.2:
            direction = 1
            strength = min(momentums[symbol] * 8, 1.5)
        # Bottom ranked - strong short
        elif symbol_rank == total_assets - 1:
            direction = -1
            strength = min(abs(momentums[symbol]) * 10, 2.0)
        # Bottom 20% - moderate short
        elif symbol_rank > total_assets * 0.8:
            direction = -1
            strength = min(abs(momentums[symbol]) * 8, 1.5)
        
        if direction != 0:
            return Signal(
                symbol=symbol,
                direction=direction,
                strength=strength,
                timestamp=data.get('timestamp', datetime.now()),
                alpha_name=self.name,
                suggested_size=0.02
            )
        
        return None
    
    def get_state(self) -> Dict:
        """Get alpha state including momentum rankings"""
        state = super().get_state()
        state.update({
            'momentum_scores': self.momentum_scores,
            'asset_ranks': self.asset_ranks,
            'top_assets': sorted(self.momentum_scores.items(), key=lambda x: x[1], reverse=True)[:3],
            'bottom_assets': sorted(self.momentum_scores.items(), key=lambda x: x[1])[:3]
        })
        return state