import os
from dataclasses import dataclass
from typing import Dict, List, Optional

@dataclass
class BrokerConfig:
    name: str
    api_key: str = ""
    api_secret: str = ""
    paper_trading: bool = True

@dataclass
class DataConfig:
    symbols: List[str]
    timeframes: List[str]
    data_types: List[str]

@dataclass
class AlphaConfig:
    name: str
    symbols: List[str]
    timeframes: List[str]
    parameters: Dict

class BaseConfig:
    """Base configuration with common settings"""
    
    # Risk Management
    RISK_LIMITS = {
        'max_portfolio_drawdown': 0.10,
        'max_position_size': 0.05,
        'max_leverage': 2.0,
        'daily_loss_limit': 0.02
    }
    
    # Alpha Strategies Configuration
    ALPHAS = {
        'alpha_1_pairs': AlphaConfig(
            name='pairs_trading',
            symbols=['BTCUSDT', 'ETHUSDT'],
            timeframes=['5min', '1hour'],
            parameters={'lookback': 60, 'z_threshold': 2.0, 'stop_loss': 0.02}
        ),
        'alpha_2_breakout': AlphaConfig(
            name='breakout',
            symbols=['AAPL', 'MSFT'],
            timeframes=['1min', '5min'],
            parameters={'lookback': 20, 'volatility_lookback': 50, 'multiplier': 2.0}
        ),
        'alpha_3_mtf': AlphaConfig(
            name='multi_timeframe_momentum',
            symbols=['BTCUSDT', 'ETHUSDT', 'AAPL'],
            timeframes=['5min', '1hour', '1day'],
            parameters={'fast_ema': 12, 'slow_ema': 26, 'signal_line': 9}
        ),
        'alpha_4_multi_asset': AlphaConfig(
            name='multi_asset_momentum',
            symbols=['BTCUSDT', 'AAPL', 'EURUSD'],
            timeframes=['1hour', '1day'],
            parameters={'momentum_lookback': 21, 'vol_weighted': True}
        ),
        'alpha_5_orderbook': AlphaConfig(
            name='orderbook_imbalance',
            symbols=['BTCUSDT', 'ETHUSDT'],
            timeframes=['1min'],
            parameters={'depth_levels': 5, 'imbalance_threshold': 0.7}
        )
    }