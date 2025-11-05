import asyncio
import hmac
import hashlib
import time
import json
from typing import Dict, List, Optional, Callable
from urllib.parse import urlencode
import aiohttp
from datetime import datetime
import logging

class BinanceTradingClient:
    """
    Binance REST API and WebSocket client for testnet
    """
    
    def __init__(self, api_key: str, api_secret: str, testnet: bool = True):
        self.api_key = api_key
        self.api_secret = api_secret
        self.testnet = testnet
        self.base_url = "https://testnet.binance.vision" if testnet else "https://api.binance.com"
        self.websocket_url = "wss://testnet.binance.vision/ws" if testnet else "wss://stream.binance.com:9443/ws"
        
        self.session = None
        self.websocket = None
        self.is_connected = False
        self.logger = logging.getLogger(__name__)
        
    async def __aenter__(self):
        await self.connect()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.disconnect()
    
    async def connect(self):
        """Establish HTTP session and WebSocket connection"""
        try:
            # Create aiohttp session
            self.session = aiohttp.ClientSession()
            
            # Test connection with a simple API call
            server_time = await self.get_server_time()
            self.logger.info(f"✅ Binance connection successful. Server time: {server_time}")
            
            self.is_connected = True
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Binance connection failed: {e}")
            return False
    
    async def disconnect(self):
        """Close connections"""
        if self.session:
            await self.session.close()
        if self.websocket:
            await self.websocket.close()
        self.is_connected = False
        self.logger.info("🔌 Binance client disconnected")
    
    def _generate_signature(self, params: Dict) -> str:
        """Generate HMAC SHA256 signature for private endpoints"""
        query_string = urlencode(params)
        return hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
    
    async def _make_request(self, method: str, endpoint: str, params: Dict = None, signed: bool = False) -> Dict:
        """Make HTTP request to Binance API"""
        if params is None:
            params = {}
        
        url = f"{self.base_url}{endpoint}"
        
        # Add signature if required
        if signed:
            params['timestamp'] = int(time.time() * 1000)
            params['signature'] = self._generate_signature(params)
        
        headers = {
            'X-MBX-APIKEY': self.api_key
        }
        
        try:
            if method.upper() == 'GET':
                async with self.session.get(url, params=params, headers=headers) as response:
                    data = await response.json()
            elif method.upper() == 'POST':
                async with self.session.post(url, params=params, headers=headers) as response:
                    data = await response.json()
            elif method.upper() == 'DELETE':
                async with self.session.delete(url, params=params, headers=headers) as response:
                    data = await response.json()
            
            # Check for API errors
            if 'code' in data and data['code'] != 0:
                raise Exception(f"Binance API error {data['code']}: {data['msg']}")
                
            return data
            
        except Exception as e:
            self.logger.error(f"API request failed: {e}")
            raise
    
    # Public endpoints
    async def get_server_time(self) -> int:
        """Get server time"""
        data = await self._make_request('GET', '/api/v3/time')
        return data['serverTime']
    
    async def get_exchange_info(self, symbol: str = None) -> Dict:
        """Get exchange information"""
        params = {}
        if symbol:
            params['symbol'] = symbol
        return await self._make_request('GET', '/api/v3/exchangeInfo', params)
    
    async def get_symbol_price(self, symbol: str) -> float:
        """Get current price for a symbol"""
        params = {'symbol': symbol}
        data = await self._make_request('GET', '/api/v3/ticker/price', params)
        return float(data['price'])
    
    async def get_klines(self, symbol: str, interval: str, limit: int = 500) -> List:
        """Get kline/candlestick data"""
        params = {
            'symbol': symbol,
            'interval': interval,
            'limit': limit
        }
        return await self._make_request('GET', '/api/v3/klines', params)
    
    # Account endpoints (signed)
    async def get_account_info(self) -> Dict:
        """Get account information"""
        return await self._make_request('GET', '/api/v3/account', {}, signed=True)
    
    async def get_balances(self) -> Dict:
        """Get account balances"""
        account_info = await self.get_account_info()
        return {balance['asset']: float(balance['free']) for balance in account_info['balances']}
    
    # Trading endpoints
    async def place_order(self, symbol: str, side: str, order_type: str, 
                         quantity: float, price: float = None, time_in_force: str = 'GTC') -> Dict:
        """Place a new order"""
        params = {
            'symbol': symbol,
            'side': side.upper(),
            'type': order_type.upper(),
            'quantity': quantity,
            'timeInForce': time_in_force
        }
        
        if price:
            params['price'] = price
        
        return await self._make_request('POST', '/api/v3/order', params, signed=True)
    
    async def place_market_order(self, symbol: str, side: str, quantity: float) -> Dict:
        """Place market order"""
        return await self.place_order(symbol, side, 'MARKET', quantity)
    
    async def place_limit_order(self, symbol: str, side: str, quantity: float, price: float) -> Dict:
        """Place limit order"""
        return await self.place_order(symbol, side, 'LIMIT', quantity, price)
    
    async def get_order(self, symbol: str, order_id: str) -> Dict:
        """Check order status"""
        params = {
            'symbol': symbol,
            'orderId': order_id
        }
        return await self._make_request('GET', '/api/v3/order', params, signed=True)
    
    async def cancel_order(self, symbol: str, order_id: str) -> Dict:
        """Cancel an active order"""
        params = {
            'symbol': symbol,
            'orderId': order_id
        }
        return await self._make_request('DELETE', '/api/v3/order', params, signed=True)
    
    async def get_open_orders(self, symbol: str = None) -> List:
        """Get open orders"""
        params = {}
        if symbol:
            params['symbol'] = symbol
        return await self._make_request('GET', '/api/v3/openOrders', params, signed=True)
    
    # WebSocket functionality
    async def start_websocket(self, symbols: List[str], on_message_callback: Callable):
        """Start WebSocket for real-time data"""
        streams = [f"{symbol.lower()}@trade" for symbol in symbols]
        combined_stream = '/'.join(streams)
        ws_url = f"{self.websocket_url}/{combined_stream}"
        
        try:
            self.websocket = await self.session.ws_connect(ws_url)
            self.logger.info(f"🔌 WebSocket connected for symbols: {symbols}")
            
            async for msg in self.websocket:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    data = json.loads(msg.data)
                    await on_message_callback(data)
                elif msg.type == aiohttp.WSMsgType.ERROR:
                    self.logger.error("WebSocket error")
                    break
                    
        except Exception as e:
            self.logger.error(f"WebSocket error: {e}")
    
    @staticmethod
    def parse_trade_data(ws_data: Dict) -> Dict:
        """Parse WebSocket trade data into standardized format"""
        return {
            'symbol': ws_data['s'],
            'price': float(ws_data['p']),
            'quantity': float(ws_data['q']),
            'timestamp': datetime.fromtimestamp(ws_data['T'] / 1000),
            'is_buyer_maker': ws_data['m'],
            'event_type': 'trade',
            'exchange': 'binance'
        }