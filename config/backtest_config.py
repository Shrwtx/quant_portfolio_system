from .base_config import BaseConfig, BrokerConfig, DataConfig

class BacktestConfig(BaseConfig):
    """Backtesting configuration"""
    
    # Backtest-specific settings
    BROKERS = {
        'binance': BrokerConfig(name='binance', paper_trading=True),
        'ibkr': BrokerConfig(name='ibkr', paper_trading=True),
        'zerodha': BrokerConfig(name='zerodha', paper_trading=True)
    }
    
    DATA = DataConfig(
        symbols=['BTCUSDT', 'ETHUSDT', 'AAPL', 'MSFT', 'RELIANCE.NS', 'TCS.NS', 'EURUSD'],
        timeframes=['1min', '5min', '1hour', '1day'],
        data_types=['bar']  # Backtest typically uses bar data
    )
    
    # Backtest Parameters
    INITIAL_CAPITAL = 1000000
    COMMISSION_RATE = 0.001
    SLIPPAGE = 0.0001  # 0.01% slippage
    
    # Performance Analysis
    BENCHMARK_SYMBOL = 'BTCUSDT'
    RISK_FREE_RATE = 0.02  # 2% annual