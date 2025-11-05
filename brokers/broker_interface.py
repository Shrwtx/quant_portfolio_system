from typing import Dict, List, Optional
import logging
from .binance_client import BinanceTradingClient
from .ibkr_client import IBKRAsyncWrapper
from .zerodha_client import ZerodhaAsyncWrapper

class UnifiedBrokerInterface:
    """
    Unified interface for multiple brokers
    """
    
    def __init__(self, config):
        self.config = config
        self.brokers = {}
        self.logger = logging.getLogger(__name__)
        self.setup_brokers()
    
    def setup_brokers(self):
        """Initialize all broker connections"""
        # Binance
        binance_config = self.config.BROKERS['binance']
        if binance_config.api_key and binance_config.api_secret:
            self.brokers['binance'] = BinanceTradingClient(
                api_key=binance_config.api_key,
                api_secret=binance_config.api_secret,
                testnet=binance_config.paper_trading
            )
            self.logger.info("✅ Binance client initialized")
        else:
            self.logger.warning("❌ Binance API keys not configured")
        
        # Interactive Brokers
        ibkr_config = self.config.BROKERS['ibkr']
        self.brokers['ibkr'] = IBKRAsyncWrapper(
            host=self.config.IBKR_HOST,
            port=self.config.IBKR_PORT,
            client_id=1
        )
        self.logger.info("✅ IBKR client initialized")
        
        # Zerodha
        zerodha_config = self.config.BROKERS['zerodha']
        if zerodha_config.api_key and zerodha_config.api_secret:
            self.brokers['zerodha'] = ZerodhaAsyncWrapper(
                api_key=zerodha_config.api_key,
                api_secret=zerodha_config.api_secret,
                access_token=zerodha_config.api_secret  # In production, use actual access token
            )
            self.logger.info("✅ Zerodha client initialized")
        else:
            self.logger.warning("❌ Zerodha API keys not configured")
    
    async def connect_all(self):
        """Connect to all brokers"""
        for broker_name, client in self.brokers.items():
            try:
                if hasattr(client, 'connect'):
                    success = await client.connect()
                    if success:
                        self.logger.info(f"✅ Connected to {broker_name}")
                    else:
                        self.logger.warning(f"⚠️ Failed to connect to {broker_name}")
                else:
                    self.logger.warning(f"⚠️ {broker_name} client doesn't have connect method")
            except Exception as e:
                self.logger.error(f"❌ Failed to connect to {broker_name}: {e}")
    
    async def disconnect_all(self):
        """Disconnect from all brokers"""
        for broker_name, client in self.brokers.items():
            try:
                if hasattr(client, 'disconnect'):
                    await client.disconnect()
                    self.logger.info(f"🔌 Disconnected from {broker_name}")
            except Exception as e:
                self.logger.error(f"❌ Error disconnecting from {broker_name}: {e}")
    
    def get_broker_for_symbol(self, symbol: str) -> str:
        """Determine which broker to use for a symbol"""
        if 'USDT' in symbol:
            return 'binance'
        elif '.NS' in symbol or '.BO' in symbol:
            return 'zerodha'
        else:
            return 'ibkr'
    
    async def execute_order(self, broker_name: str, symbol: str, 
                          quantity: float, price: float = None, 
                          order_type: str = 'MARKET') -> Dict:
        """Execute order through specified broker"""
        if broker_name not in self.brokers:
            raise ValueError(f"Broker {broker_name} not available")
        
        broker = self.brokers[broker_name]
        
        try:
            # Determine side and format parameters based on broker
            is_buy = quantity > 0
            quantity = abs(quantity)
            
            if broker_name == 'binance':
                if order_type.upper() == 'MARKET':
                    result = await broker.place_market_order(symbol, 'BUY' if is_buy else 'SELL', quantity)
                elif order_type.upper() == 'LIMIT':
                    if not price:
                        raise ValueError("Limit orders require price")
                    result = await broker.place_limit_order(symbol, 'BUY' if is_buy else 'SELL', quantity, price)
                else:
                    raise ValueError(f"Unsupported order type for Binance: {order_type}")
            
            elif broker_name == 'ibkr':
                if order_type.upper() == 'MARKET':
                    result = await broker.place_market_order(symbol, quantity, is_buy)
                elif order_type.upper() == 'LIMIT':
                    if not price:
                        raise ValueError("Limit orders require price")
                    result = await broker.place_limit_order(symbol, quantity, price, is_buy)
                else:
                    raise ValueError(f"Unsupported order type for IBKR: {order_type}")
            
            elif broker_name == 'zerodha':
                # Extract exchange from symbol
                exchange = 'NSE' if '.NS' in symbol else 'BSE'
                clean_symbol = symbol.replace('.NS', '').replace('.BO', '')
                
                if order_type.upper() == 'MARKET':
                    result = await broker.place_market_order(exchange, clean_symbol, int(quantity), is_buy)
                elif order_type.upper() == 'LIMIT':
                    if not price:
                        raise ValueError("Limit orders require price")
                    result = await broker.place_limit_order(exchange, clean_symbol, int(quantity), price, is_buy)
                else:
                    raise ValueError(f"Unsupported order type for Zerodha: {order_type}")
            
            else:
                raise ValueError(f"Unknown broker: {broker_name}")
            
            self.logger.info(f"✅ Order executed on {broker_name}: {symbol} {'BUY' if is_buy else 'SELL'} {quantity}")
            return result
            
        except Exception as e:
            self.logger.error(f"❌ Order execution failed on {broker_name}: {e}")
            raise
    
    async def get_account_balance(self, broker_name: str) -> Dict:
        """Get account balance for broker"""
        if broker_name not in self.brokers:
            raise ValueError(f"Broker {broker_name} not available")
        
        broker = self.brokers[broker_name]
        
        if broker_name == 'binance':
            return await broker.get_balances()
        elif broker_name == 'ibkr':
            return await broker.get_account_balance()
        elif broker_name == 'zerodha':
            return await broker.get_account_balance()
        else:
            raise ValueError(f"Unknown broker: {broker_name}")
    
    async def start_websocket_stream(self, broker_name: str, symbols: List[str], callback):
        """Start WebSocket stream for symbols"""
        if broker_name not in self.brokers:
            raise ValueError(f"Broker {broker_name} not available")
        
        broker = self.brokers[broker_name]
        
        if hasattr(broker, 'start_websocket'):
            await broker.start_websocket(symbols, callback)
        else:
            self.logger.warning(f"WebSocket not supported for {broker_name}")
    
    async def get_symbol_price(self, broker_name: str, symbol: str) -> float:
        """Get current price for a symbol"""
        if broker_name not in self.brokers:
            raise ValueError(f"Broker {broker_name} not available")
        
        broker = self.brokers[broker_name]
        
        if hasattr(broker, 'get_symbol_price'):
            return await broker.get_symbol_price(symbol)
        else:
            # Fallback to mock price
            self.logger.warning(f"Price lookup not implemented for {broker_name}, using mock price")
            return 100.0  # Mock price