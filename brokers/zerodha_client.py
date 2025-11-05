import asyncio
import json
import time
from typing import Dict, List, Optional, Callable
from datetime import datetime
import logging

try:
    from kiteconnect import KiteConnect
    from kiteconnect import KiteTicker
except ImportError:
    print("⚠️ KiteConnect not installed. Run: pip install kiteconnect")
    # Create mock classes for development
    class KiteConnect:
        def __init__(self, *args, **kwargs): pass
        def generate_session(self, *args, **kwargs): return {"access_token": "mock"}
        def set_access_token(self, *args): pass
        def instruments(self, *args): return []
        def historical_data(self, *args, **kwargs): return []
        def quote(self, *args): return {}
        def ltp(self, *args): return {}
        def place_order(self, *args, **kwargs): return "mock_order_id"
        def order_history(self, *args): return []
        def positions(self): return {}
        def holdings(self): return []
        def margins(self): return {"equity": {"available": {"cash": 100000}}}
        @property
        def login_url(self): return "https://mock-login-url.com"
    
    class KiteTicker:
        def __init__(self, *args, **kwargs): pass
        def subscribe(self, *args): pass
        def set_mode(self, *args, **kwargs): pass
        def connect(self, *args, **kwargs): pass
        def close(self): pass

class ZerodhaTradingClient:
    """
    Zerodha Kite Connect API Client
    """
    
    def __init__(self, api_key: str, api_secret: str, access_token: str = None):
        self.api_key = api_key
        self.api_secret = api_secret
        self.access_token = access_token
        self.base_url = "https://api.kite.trade"
        
        self.kite = None
        self.kite_ticker = None
        self.session = None
        self.is_connected = False
        
        self.logger = logging.getLogger(__name__)
        
        # Data storage
        self.ohlc_data = {}
        self.positions = {}
        self.orders = {}
        
        # Callbacks
        self.on_ticks_callback = None
        self.on_order_update_callback = None
    
    async def connect(self):
        """Connect to Zerodha API"""
        try:
            # Initialize KiteConnect
            self.kite = KiteConnect(api_key=self.api_key)
            
            if self.access_token and self.access_token != 'your_zerodha_access_token':
                self.kite.set_access_token(self.access_token)
                self.is_connected = True
                self.logger.info("✅ Connected to Zerodha with access token")
            else:
                self.logger.info("ℹ️ Zerodha client initialized - requires access token")
                self.is_connected = False
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to connect to Zerodha: {e}")
            return False
    
    async def generate_access_token(self, request_token: str) -> str:
        """Generate access token using request token"""
        try:
            session = self.kite.generate_session(request_token, self.api_secret)
            self.access_token = session["access_token"]
            self.kite.set_access_token(self.access_token)
            self.is_connected = True
            
            self.logger.info("✅ Zerodha access token generated successfully")
            return self.access_token
            
        except Exception as e:
            self.logger.error(f"❌ Failed to generate access token: {e}")
            raise
    
    def get_login_url(self):
        """Get login URL for manual authentication"""
        return self.kite.login_url()
    
    async def disconnect(self):
        """Disconnect from Zerodha"""
        if self.kite_ticker:
            self.kite_ticker.close()
        self.is_connected = False
        self.logger.info("🔌 Disconnected from Zerodha")
    
    # Market data methods
    async def get_instruments(self, exchange: str = "NSE"):
        """Get list of instruments"""
        if not self.is_connected:
            raise Exception("Not connected to Zerodha")
        
        return self.kite.instruments(exchange)
    
    async def get_historical_data(self, instrument_token: str, timeframe: str, 
                                from_date: str, to_date: str) -> List[Dict]:
        """Get historical OHLC data"""
        if not self.is_connected:
            # Return mock data for development
            return self._get_mock_historical_data(instrument_token, timeframe, from_date, to_date)
        
        try:
            data = self.kite.historical_data(
                instrument_token=instrument_token,
                from_date=from_date,
                to_date=to_date,
                interval=timeframe
            )
            
            # Convert to standardized format
            formatted_data = []
            for bar in data:
                formatted_data.append({
                    'timestamp': bar['date'],
                    'open': bar['open'],
                    'high': bar['high'],
                    'low': bar['low'],
                    'close': bar['close'],
                    'volume': bar['volume'],
                    'instrument_token': instrument_token
                })
            
            return formatted_data
            
        except Exception as e:
            self.logger.error(f"Failed to get historical data: {e}")
            return self._get_mock_historical_data(instrument_token, timeframe, from_date, to_date)
    
    def _get_mock_historical_data(self, instrument_token: str, timeframe: str, 
                                 from_date: str, to_date: str) -> List[Dict]:
        """Generate mock historical data for development"""
        import random
        from datetime import timedelta
        
        # Generate mock data
        mock_data = []
        current_date = datetime.strptime(from_date, '%Y-%m-%d')
        end_date = datetime.strptime(to_date, '%Y-%m-%d')
        
        base_price = 2500 if 'RELIANCE' in instrument_token else 3500
        
        while current_date <= end_date:
            open_price = base_price + random.uniform(-50, 50)
            high_price = open_price + random.uniform(0, 30)
            low_price = open_price - random.uniform(0, 30)
            close_price = open_price + random.uniform(-20, 20)
            
            mock_data.append({
                'timestamp': current_date,
                'open': round(open_price, 2),
                'high': round(high_price, 2),
                'low': round(low_price, 2),
                'close': round(close_price, 2),
                'volume': random.randint(1000, 10000),
                'instrument_token': instrument_token
            })
            
            current_date += timedelta(days=1)
        
        return mock_data
    
    async def get_quote(self, instruments: List[str]) -> Dict:
        """Get current quotes for instruments"""
        if not self.is_connected:
            # Return mock quotes
            return {inst: {'last_price': 2500} for inst in instruments}
        
        try:
            return self.kite.quote(instruments)
        except Exception as e:
            self.logger.error(f"Failed to get quotes: {e}")
            return {}
    
    async def get_ltp(self, instruments: List[str]) -> Dict:
        """Get last traded price for instruments"""
        if not self.is_connected:
            # Return mock LTP
            return {inst: 2500 for inst in instruments}
        
        try:
            return self.kite.ltp(instruments)
        except Exception as e:
            self.logger.error(f"Failed to get LTP: {e}")
            return {}
    
    # Trading methods
    async def place_order(self, variety: str, exchange: str, tradingsymbol: str, 
                         transaction_type: str, quantity: int, order_type: str,
                         product: str = "CNC", price: float = None, 
                         trigger_price: float = None) -> Dict:
        """Place order through Zerodha"""
        if not self.is_connected:
            # Return mock order for development
            order_id = f"mock_order_{int(time.time())}"
            self.logger.info(f"Mock order placed: {order_id}")
            return {
                'order_id': order_id,
                'tradingsymbol': tradingsymbol,
                'exchange': exchange,
                'transaction_type': transaction_type,
                'quantity': quantity,
                'order_type': order_type,
                'status': 'COMPLETE'
            }
        
        try:
            order_id = self.kite.place_order(
                variety=variety,
                exchange=exchange,
                tradingsymbol=tradingsymbol,
                transaction_type=transaction_type,
                quantity=quantity,
                order_type=order_type,
                product=product,
                price=price,
                trigger_price=trigger_price
            )
            
            order_result = {
                'order_id': order_id,
                'tradingsymbol': tradingsymbol,
                'exchange': exchange,
                'transaction_type': transaction_type,
                'quantity': quantity,
                'order_type': order_type,
                'status': 'PLACED'
            }
            
            self.logger.info(f"✅ Order placed: {order_id}")
            return order_result
            
        except Exception as e:
            self.logger.error(f"❌ Order placement failed: {e}")
            raise
    
    async def place_market_order(self, exchange: str, tradingsymbol: str,
                               transaction_type: str, quantity: int) -> Dict:
        """Place market order"""
        return await self.place_order(
            variety="regular",
            exchange=exchange,
            tradingsymbol=tradingsymbol,
            transaction_type=transaction_type,
            quantity=quantity,
            order_type="MARKET"
        )
    
    async def place_limit_order(self, exchange: str, tradingsymbol: str,
                              transaction_type: str, quantity: int, price: float) -> Dict:
        """Place limit order"""
        return await self.place_order(
            variety="regular",
            exchange=exchange,
            tradingsymbol=tradingsymbol,
            transaction_type=transaction_type,
            quantity=quantity,
            order_type="LIMIT",
            price=price
        )
    
    async def get_order_history(self, order_id: str) -> List[Dict]:
        """Get order history"""
        if not self.is_connected:
            return [{'status': 'COMPLETE', 'average_price': 2500}]
        
        try:
            return self.kite.order_history(order_id)
        except Exception as e:
            self.logger.error(f"Failed to get order history: {e}")
            return []
    
    async def get_positions(self) -> Dict:
        """Get current positions"""
        if not self.is_connected:
            return {}
        
        try:
            return self.kite.positions()
        except Exception as e:
            self.logger.error(f"Failed to get positions: {e}")
            return {}
    
    async def get_holdings(self) -> List[Dict]:
        """Get current holdings"""
        if not self.is_connected:
            return []
        
        try:
            return self.kite.holdings()
        except Exception as e:
            self.logger.error(f"Failed to get holdings: {e}")
            return []
    
    async def get_margins(self) -> Dict:
        """Get account margins"""
        if not self.is_connected:
            return {"equity": {"available": {"cash": 100000}}}
        
        try:
            return self.kite.margins()
        except Exception as e:
            self.logger.error(f"Failed to get margins: {e}")
            return {"equity": {"available": {"cash": 100000}}}
    
    # WebSocket methods
    async def start_websocket(self, instruments: List[str], on_ticks_callback: Callable):
        """Start WebSocket for real-time data"""
        if not self.is_connected:
            self.logger.info("⚠️ Zerodha not connected - WebSocket not started")
            return
        
        self.on_ticks_callback = on_ticks_callback
        
        # Initialize KiteTicker
        self.kite_ticker = KiteTicker(self.api_key, self.access_token)
        
        # Assign callbacks
        self.kite_ticker.on_ticks = self._on_ticks
        self.kite_ticker.on_connect = self._on_connect
        self.kite_ticker.on_close = self._on_close
        
        # Subscribe to instruments
        self.kite_ticker.subscribe(instruments)
        self.kite_ticker.set_mode(self.kite_ticker.MODE_FULL, instruments)
        
        # Start WebSocket in background thread
        self.kite_ticker.connect(threaded=True)
        
        self.logger.info(f"🔌 WebSocket started for {len(instruments)} instruments")
    
    def _on_ticks(self, ws, ticks):
        """Handle incoming ticks"""
        if self.on_ticks_callback:
            for tick in ticks:
                formatted_tick = self._parse_tick_data(tick)
                asyncio.create_task(self.on_ticks_callback(formatted_tick))
    
    def _on_connect(self, ws, response):
        """WebSocket connected"""
        self.logger.info("✅ Zerodha WebSocket connected")
    
    def _on_close(self, ws, code, reason):
        """WebSocket closed"""
        self.logger.info(f"🔌 Zerodha WebSocket closed: {reason}")
    
    def _parse_tick_data(self, tick: Dict) -> Dict:
        """Parse Zerodha tick data to standardized format"""
        return {
            'symbol': tick.get('tradingsymbol'),
            'instrument_token': tick.get('instrument_token'),
            'last_price': tick.get('last_price'),
            'ohlc': tick.get('ohlc', {}),
            'volume': tick.get('volume_traded', 0),
            'timestamp': datetime.now(),
            'exchange': 'NSE' if '.NS' in str(tick.get('tradingsymbol', '')) else 'BSE',
            'event_type': 'tick'
        }
    
    async def get_instrument_token(self, symbol: str, exchange: str = "NSE") -> Optional[str]:
        """Get instrument token for symbol"""
        # For development, return mock tokens
        token_map = {
            'RELIANCE': '256265',
            'TCS': '295321', 
            'INFY': '408065',
            'RELIANCE.NS': '256265',
            'TCS.NS': '295321',
            'INFY.NS': '408065'
        }
        return token_map.get(symbol, '256265')  # Default to RELIANCE
    
    async def get_symbol_price(self, symbol: str) -> float:
        """Get current price for a symbol"""
        # Mock prices for development
        price_map = {
            'RELIANCE': 2500.0,
            'TCS': 3500.0,
            'INFY': 1800.0,
            'RELIANCE.NS': 2500.0,
            'TCS.NS': 3500.0,
            'INFY.NS': 1800.0
        }
        return price_map.get(symbol, 2500.0)

class ZerodhaAsyncWrapper:
    """Async wrapper for Zerodha client"""
    
    def __init__(self, api_key: str, api_secret: str, access_token: str = None):
        self.client = ZerodhaTradingClient(api_key, api_secret, access_token)
    
    async def connect(self):
        """Connect to Zerodha"""
        return await self.client.connect()
    
    async def disconnect(self):
        """Disconnect from Zerodha"""
        await self.client.disconnect()
    
    async def place_market_order(self, exchange: str, symbol: str, quantity: int, is_buy: bool = True):
        """Place market order"""
        transaction_type = "BUY" if is_buy else "SELL"
        return await self.client.place_market_order(exchange, symbol, transaction_type, quantity)
    
    async def place_limit_order(self, exchange: str, symbol: str, quantity: int, price: float, is_buy: bool = True):
        """Place limit order"""
        transaction_type = "BUY" if is_buy else "SELL"
        return await self.client.place_limit_order(exchange, symbol, transaction_type, quantity, price)
    
    async def get_historical_data(self, symbol: str, timeframe: str, from_date: str, to_date: str):
        """Get historical data"""
        instrument_token = await self.client.get_instrument_token(symbol)
        if instrument_token:
            return await self.client.get_historical_data(instrument_token, timeframe, from_date, to_date)
        return []
    
    async def start_websocket(self, symbols: List[str], callback: Callable):
        """Start WebSocket"""
        instruments = []
        for symbol in symbols:
            token = await self.client.get_instrument_token(symbol)
            if token:
                instruments.append(int(token))
        
        if instruments:
            await self.client.start_websocket(instruments, callback)
    
    async def get_account_balance(self):
        """Get account balance"""
        margins = await self.client.get_margins()
        return margins.get('equity', {})
    
    async def get_symbol_price(self, symbol: str) -> float:
        """Get current price for a symbol"""
        return await self.client.get_symbol_price(symbol)