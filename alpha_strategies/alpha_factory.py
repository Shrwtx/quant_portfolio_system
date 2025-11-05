from typing import Dict
from .base_alpha import BaseAlpha
from .pairs_trading import PairsTradingAlpha
from .breakout_strategy import BreakoutAlpha
from .multi_timeframe_momentum import MultiTimeframeMomentumAlpha
from .multi_asset_momentum import MultiAssetMomentumAlpha
from .orderbook_imbalance import OrderBookImbalanceAlpha

class AlphaFactory:
    """Factory class to create alpha strategies"""
    
    @staticmethod
    def create_alpha(alpha_type: str, name: str, config: Dict, data_handler) -> BaseAlpha:
        """
        Create alpha strategy instance
        
        Args:
            alpha_type: Type of alpha strategy
            name: Unique name for the alpha
            config: Configuration parameters
            data_handler: Data handler instance
            
        Returns:
            BaseAlpha instance
        """
        alpha_map = {
            'pairs_trading': PairsTradingAlpha,
            'breakout': BreakoutAlpha,
            'multi_timeframe_momentum': MultiTimeframeMomentumAlpha,
            'multi_asset_momentum': MultiAssetMomentumAlpha,
            'orderbook_imbalance': OrderBookImbalanceAlpha
        }
        
        if alpha_type not in alpha_map:
            raise ValueError(f"Unknown alpha type: {alpha_type}. Available: {list(alpha_map.keys())}")
        
        return alpha_map[alpha_type](name, config, data_handler)
    
    @staticmethod
    def get_available_alphas() -> Dict:
        """Get list of available alpha strategies"""
        return {
            'pairs_trading': 'Statistical arbitrage using cointegration',
            'breakout': 'Volatility breakout strategy',
            'multi_timeframe_momentum': 'Momentum across multiple timeframes',
            'multi_asset_momentum': 'Cross-asset momentum ranking',
            'orderbook_imbalance': 'Order book imbalance signals'
        }