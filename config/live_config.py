import os
from .base_config import BaseConfig, BrokerConfig, DataConfig

class LiveConfig(BaseConfig):
    """Live trading configuration"""
    
    # Binance Testnet API Keys
    BINANCE_API_KEY = os.getenv('BINANCE_API_KEY', 'your_binance_api_key_here')
    BINANCE_API_SECRET = os.getenv('BINANCE_API_SECRET', 'your_binance_secret_here')
    
    # Interactive Brokers
    IBKR_ACCOUNT_ID = os.getenv('IBKR_ACCOUNT_ID', '')
    IBKR_HOST = os.getenv('IBKR_HOST', '127.0.0.1')
    IBKR_PORT = int(os.getenv('IBKR_PORT', '7497'))
    
    # Zerodha
    ZERODHA_API_KEY = os.getenv('ZERODHA_API_KEY', '')
    ZERODHA_API_SECRET = os.getenv('ZERODHA_API_SECRET', '')
    ZERODHA_ACCESS_TOKEN = os.getenv('ZERODHA_ACCESS_TOKEN', '')
    
    # Brokers configuration
    BROKERS = {
        'binance': BrokerConfig(
            name='binance',
            api_key=BINANCE_API_KEY,
            api_secret=BINANCE_API_SECRET,
            paper_trading=True
        ),
        'ibkr': BrokerConfig(
            name='ibkr',
            api_key=IBKR_ACCOUNT_ID,  # IBKR uses account ID differently
            paper_trading=True
        ),
        'zerodha': BrokerConfig(
            name='zerodha',
            api_key=ZERODHA_API_KEY,
            api_secret=ZERODHA_API_SECRET,
            paper_trading=True
        )
    }
    
    # Data Configuration
    DATA = DataConfig(
        symbols=['BTCUSDT', 'ETHUSDT', 'AAPL', 'MSFT', 'RELIANCE.NS', 'TCS.NS', 'EURUSD'],
        timeframes=['1min', '5min', '1hour', '1day'],
        data_types=['tick', 'bar']
    )
    
    # Trading Parameters
    INITIAL_CAPITAL = 1000000
    COMMISSION_RATE = 0.001  # 0.1%
    
    # System Settings
    HEARTBEAT_INTERVAL = 60  # seconds
    LOG_LEVEL = 'INFO'