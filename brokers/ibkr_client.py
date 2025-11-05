import asyncio
import threading
import time
from typing import Dict, List, Optional, Callable
from datetime import datetime
import logging

try:
    from ibapi.client import EClient
    from ibapi.wrapper import EWrapper
    from ibapi.contract import Contract
    from ibapi.order import Order
    from ibapi.common import TickerId
    from ibapi.ticktype import TickTypeEnum
except ImportError:
    print("⚠️ IBAPI not installed. Run: pip install ibapi")
    # Create mock classes for development
    class EClient: pass
    class EWrapper: pass
    class Contract: pass
    class Order: pass
    class TickerId: pass
    TickTypeEnum = type('TickTypeEnum', (), {
        'BID': 1, 'ASK': 2, 'LAST': 4, 'VOLUME': 8, 'CLOSE': 9
    })()

class IBKRClient(EWrapper, EClient):
    """
    Interactive Brokers TWS/Gateway Client
    """
    
    def __init__(self):
        EClient.__init__(self, self)
        self.logger = logging.getLogger(__name__)
        
        # Data storage
        self.historical_data = {}
        self.realtime_data = {}
        self.account_data = {}
        self.positions = {}
        self.orders = {}
        
        # Callbacks
        self.on_tick_callback = None
        self.on_bar_callback = None
        self.on_order_update_callback = None
        
        # Request tracking
        self.next_order_id = None
        self.data_req_id = 0
        self.historical_data_requests = {}
        self.realtime_data_requests = {}
        
        # Threading
        self.connected = False
        self.connection_error = None
        
    def connect_to_tws(self, host: str = '127.0.0.1', port: int = 7497, client_id: int = 1):
        """Connect to TWS/Gateway"""
        try:
            self.connect(host, port, clientId=client_id)
            
            # Start message processing thread
            self.thread = threading.Thread(target=self.run, daemon=True)
            self.thread.start()
            
            # Wait for connection
            self.wait_for_connection()
            
            if self.connected:
                self.logger.info("✅ Connected to IBKR TWS/Gateway")
                return True
            else:
                self.logger.error(f"❌ Failed to connect to IBKR: {self.connection_error}")
                return False
                
        except Exception as e:
            self.logger.error(f"❌ IBKR connection error: {e}")
            return False
    
    def wait_for_connection(self, timeout: int = 10):
        """Wait for connection to be established"""
        start_time = time.time()
        while not self.connected and (time.time() - start_time) < timeout:
            time.sleep(0.1)
    
    # Connection callbacks
    def nextValidId(self, orderId: int):
        """Received next valid order ID"""
        super().nextValidId(orderId)
        self.next_order_id = orderId
        self.logger.info(f"Next valid order ID: {orderId}")
    
    def connectAck(self):
        """Connection acknowledged"""
        super().connectAck()
        self.connected = True
    
    def error(self, reqId: TickerId, errorCode: int, errorString: str):
        """Error callback"""
        super().error(reqId, errorCode, errorString)
        if errorCode in [2104, 2106, 2158]:  # Market data farm messages
            return
        self.logger.error(f"IBKR Error {errorCode}: {errorString}")
        self.connection_error = errorString
    
    # Account and portfolio callbacks
    def updateAccountValue(self, key: str, val: str, currency: str, accountName: str):
        """Update account value"""
        if accountName not in self.account_data:
            self.account_data[accountName] = {}
        self.account_data[accountName][key] = val
    
    def updatePortfolio(self, contract: Contract, position: float, marketPrice: float, 
                       marketValue: float, averageCost: float, unrealizedPNL: float, 
                       realizedPNL: float, accountName: str):
        """Update portfolio position"""
        symbol = contract.symbol
        self.positions[symbol] = {
            'position': position,
            'market_price': marketPrice,
            'market_value': marketValue,
            'average_cost': averageCost,
            'unrealized_pnl': unrealizedPNL,
            'realized_pnl': realizedPNL,
            'account': accountName
        }
    
    # Market data callbacks
    def tickPrice(self, reqId: TickerId, tickType: int, price: float, attrib):
        """Receive tick price data"""
        if reqId in self.realtime_data_requests:
            symbol = self.realtime_data_requests[reqId]
            
            tick_data = {
                'symbol': symbol,
                'tick_type': tickType,
                'price': price,
                'timestamp': datetime.now(),
                'event_type': 'tick_price'
            }
            
            if self.on_tick_callback:
                self.on_tick_callback(tick_data)
    
    def tickSize(self, reqId: TickerId, tickType: int, size: int):
        """Receive tick size data"""
        if reqId in self.realtime_data_requests:
            symbol = self.realtime_data_requests[reqId]
            
            tick_data = {
                'symbol': symbol,
                'tick_type': tickType,
                'size': size,
                'timestamp': datetime.now(),
                'event_type': 'tick_size'
            }
            
            if self.on_tick_callback:
                self.on_tick_callback(tick_data)
    
    # Order callbacks
    def orderStatus(self, orderId: int, status: str, filled: float, 
                   remaining: float, avgFillPrice: float, permId: int, 
                   parentId: int, lastFillPrice: float, clientId: int, 
                   whyHeld: str, mktCapPrice: float):
        """Order status update"""
        order_update = {
            'order_id': orderId,
            'status': status,
            'filled': filled,
            'remaining': remaining,
            'avg_fill_price': avgFillPrice,
            'last_fill_price': lastFillPrice,
            'timestamp': datetime.now()
        }
        
        self.orders[orderId] = order_update
        
        if self.on_order_update_callback:
            self.on_order_update_callback(order_update)
    
    # Public methods
    def create_contract(self, symbol: str, sec_type: str = "STK", 
                       exchange: str = "SMART", currency: str = "USD") -> Contract:
        """Create IB contract"""
        contract = Contract()
        contract.symbol = symbol
        contract.secType = sec_type
        contract.exchange = exchange
        contract.currency = currency
        return contract
    
    def create_order(self, action: str, quantity: float, order_type: str = "MKT", 
                    limit_price: float = None) -> Order:
        """Create IB order"""
        order = Order()
        order.action = action
        order.totalQuantity = quantity
        order.orderType = order_type
        
        if order_type == "LMT" and limit_price:
            order.lmtPrice = limit_price
        elif order_type == "STP":
            order.auxPrice = limit_price
            
        return order
    
    async def get_historical_data(self, symbol: str, timeframe: str = "1 min", 
                                duration: str = "1 D") -> List[Dict]:
        """Get historical data for symbol (mock implementation)"""
        # In production, this would use reqHistoricalData
        # For now, return mock data
        self.logger.info(f"Mock historical data for {symbol}, {timeframe}")
        return []
    
    def subscribe_realtime_data(self, symbol: str, on_tick_callback: Callable):
        """Subscribe to real-time data"""
        contract = self.create_contract(symbol)
        self.data_req_id += 1
        req_id = self.data_req_id
        
        self.realtime_data_requests[req_id] = symbol
        self.on_tick_callback = on_tick_callback
        
        # Request real-time data
        self.reqMktData(
            reqId=req_id,
            contract=contract,
            genericTickList="",
            snapshot=False,
            regulatorySnapshot=False,
            mktDataOptions=[]
        )
    
    async def place_order(self, symbol: str, action: str, quantity: float, 
                         order_type: str = "MKT", limit_price: float = None) -> Dict:
        """Place order through IBKR"""
        if not self.next_order_id:
            raise Exception("Not connected to IBKR")
        
        contract = self.create_contract(symbol)
        order = self.create_order(action, quantity, order_type, limit_price)
        
        # Place order
        self.placeOrder(self.next_order_id, contract, order)
        
        order_result = {
            'order_id': self.next_order_id,
            'symbol': symbol,
            'action': action,
            'quantity': quantity,
            'order_type': order_type,
            'status': 'SUBMITTED'
        }
        
        self.next_order_id += 1
        return order_result
    
    async def get_account_info(self) -> Dict:
        """Get account information"""
        # Request account updates
        self.reqAccountUpdates(True, "")
        await asyncio.sleep(1)  # Wait for updates
        
        return self.account_data
    
    def disconnect(self):
        """Disconnect from IBKR"""
        if self.connected:
            super().disconnect()
            self.connected = False
            self.logger.info("🔌 Disconnected from IBKR")

class IBKRAsyncWrapper:
    """Async wrapper for IBKR client"""
    
    def __init__(self, host: str = '127.0.0.1', port: int = 7497, client_id: int = 1):
        self.client = IBKRClient()
        self.host = host
        self.port = port
        self.client_id = client_id
        self.logger = logging.getLogger(__name__)
    
    async def connect(self):
        """Connect to IBKR"""
        loop = asyncio.get_event_loop()
        connected = await loop.run_in_executor(
            None, self.client.connect_to_tws, self.host, self.port, self.client_id
        )
        return connected
    
    async def disconnect(self):
        """Disconnect from IBKR"""
        await asyncio.get_event_loop().run_in_executor(None, self.client.disconnect)
    
    async def place_market_order(self, symbol: str, quantity: float, is_buy: bool = True):
        """Place market order"""
        action = "BUY" if is_buy else "SELL"
        return await self.client.place_order(symbol, action, abs(quantity), "MKT")
    
    async def place_limit_order(self, symbol: str, quantity: float, price: float, is_buy: bool = True):
        """Place limit order"""
        action = "BUY" if is_buy else "SELL"
        return await self.client.place_order(symbol, action, abs(quantity), "LMT", price)
    
    async def get_historical_data(self, symbol: str, timeframe: str, duration: str = "1 D"):
        """Get historical data"""
        return await self.client.get_historical_data(symbol, timeframe, duration)
    
    async def subscribe_realtime_data(self, symbol: str, callback: Callable):
        """Subscribe to real-time data"""
        self.client.subscribe_realtime_data(symbol, callback)
    
    async def get_account_balance(self):
        """Get account balance"""
        account_info = await self.client.get_account_info()
        return account_info
    
    async def get_symbol_price(self, symbol: str) -> float:
        """Get current price for a symbol (mock)"""
        # In production, this would use real market data
        self.logger.info(f"Mock price for {symbol}")
        return 100.0  # Mock price