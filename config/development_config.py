from .base_config import BaseConfig, BrokerConfig, DataConfig

class DevelopmentConfig(BaseConfig):
    """Development configuration"""
    
    BROKERS = {
        'binance': BrokerConfig(name='binance', paper_trading=True),
        'ibkr': BrokerConfig(name='ibkr', paper_trading=True),
        'zerodha': BrokerConfig(name='zerodha', paper_trading=True)
    }
    
    DATA = DataConfig(
        symbols=['BTCUSDT', 'ETHUSDT', 'AAPL'],  # Limited symbols for development
        timeframes=['5min', '1hour'],  # Limited timeframes
        data_types=['bar']
    )
    
    # Development settings
    LOG_LEVEL = 'DEBUG'
    DEBUG_MODE = True
    USE_SAMPLE_DATA = True