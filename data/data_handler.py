import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Callable
from datetime import datetime, timedelta
import threading
import queue
import time
from collections import defaultdict
import logging
import pickle
from pathlib import Path

class MultiAssetDataHandler:
    """
    Handles multiple data sources, symbols, and timeframes with synchronization
    """
    
    def __init__(self, config, broker_interface):
        self.config = config
        self.broker_interface = broker_interface
        self.logger = logging.getLogger(__name__)
        
        # Data storage
        self.tick_data = defaultdict(lambda: defaultdict(list))
        self.bar_data = defaultdict(lambda: defaultdict(dict))
        self.portfolio_data = defaultdict(dict)
        
        # Synchronization
        self.data_queues = defaultdict(queue.Queue)
        self.last_timestamps = defaultdict(dict)
        
        # Real-time data state
        self.is_streaming = False
        self.streaming_thread = None
        
        self._initialize_data_structures()
        
    def _initialize_data_structures(self):
        """Initialize data containers for all symbols and timeframes"""
        for symbol in self.config.DATA.symbols:
            for timeframe in self.config.DATA.timeframes:
                self.bar_data[symbol][timeframe] = pd.DataFrame()
    
    async def start_real_time_streaming(self):
        """Start real-time data streaming from all brokers"""
        if self.is_streaming:
            self.logger.warning("Data streaming already running")
            return
        
        self.is_streaming = True
        self.logger.info("Starting real-time data streaming...")
        
        # Group symbols by broker
        broker_symbols = defaultdict(list)
        for symbol in self.config.DATA.symbols:
            broker_name = self.broker_interface.get_broker_for_symbol(symbol)
            broker_symbols[broker_name].append(symbol)
        
        # Start WebSocket streams for each broker
        for broker_name, symbols in broker_symbols.items():
            if broker_name in self.broker_interface.brokers:
                try:
                    await self.broker_interface.start_websocket_stream(
                        broker_name, symbols, self._handle_realtime_data
                    )
                    self.logger.info(f"Started WebSocket for {broker_name}: {symbols}")
                except Exception as e:
                    self.logger.error(f"Failed to start WebSocket for {broker_name}: {e}")
    
    def _handle_realtime_data(self, data: Dict):
        """Handle incoming real-time data from brokers"""
        try:
            symbol = data.get('symbol')
            event_type = data.get('event_type', 'unknown')
            
            if event_type == 'trade':
                self.on_tick_data(symbol, data)
            elif event_type == 'bar':
                timeframe = data.get('timeframe', '1min')
                self.on_bar_data(symbol, timeframe, data)
                
        except Exception as e:
            self.logger.error(f"Error handling real-time data: {e}")
    
    def on_tick_data(self, symbol: str, tick_data: Dict):
        """Handle incoming tick data"""
        timestamp = tick_data.get('timestamp', datetime.now())
        
        # Store tick data
        self.tick_data[symbol]['ticks'].append(tick_data)
        
        # Limit storage for memory management
        if len(self.tick_data[symbol]['ticks']) > 10000:
            self.tick_data[symbol]['ticks'] = self.tick_data[symbol]['ticks'][-5000:]
        
        # Update last timestamp
        self.last_timestamps[symbol]['tick'] = timestamp
        
        # Put in queue for strategy processing
        self.data_queues['tick'].put({
            'symbol': symbol,
            'data_type': 'tick',
            'data': tick_data,
            'timestamp': timestamp
        })
        
        # Generate 1-minute bars from ticks
        self._update_bar_from_tick(symbol, tick_data)
        
        # Log for replication testing
        self._log_market_data('tick', symbol, tick_data)
    
    def on_bar_data(self, symbol: str, timeframe: str, bar_data: Dict):
        """Handle incoming bar data"""
        timestamp = bar_data.get('timestamp', datetime.now())
        
        # Convert to DataFrame row
        bar_df = pd.DataFrame([{
            'timestamp': timestamp,
            'open': bar_data.get('open', 0),
            'high': bar_data.get('high', 0),
            'low': bar_data.get('low', 0),
            'close': bar_data.get('close', 0),
            'volume': bar_data.get('volume', 0)
        }])
        
        # Update bar data
        if self.bar_data[symbol][timeframe].empty:
            self.bar_data[symbol][timeframe] = bar_df
        else:
            self.bar_data[symbol][timeframe] = pd.concat([
                self.bar_data[symbol][timeframe], bar_df
            ]).drop_duplicates('timestamp').reset_index(drop=True)
        
        # Limit storage for memory management
        if len(self.bar_data[symbol][timeframe]) > 10000:
            self.bar_data[symbol][timeframe] = self.bar_data[symbol][timeframe].iloc[-5000:]
        
        # Update last timestamp
        self.last_timestamps[symbol][timeframe] = timestamp
        
        # Put in queue for strategy processing
        self.data_queues[timeframe].put({
            'symbol': symbol,
            'data_type': 'bar',
            'timeframe': timeframe,
            'data': bar_data,
            'timestamp': timestamp
        })
        
        # Log for replication testing
        self._log_market_data('bar', symbol, bar_data)
    
    def _update_bar_from_tick(self, symbol: str, tick_data: Dict):
        """Generate 1-minute bars from tick data"""
        timeframe = '1min'
        timestamp = tick_data.get('timestamp', datetime.now())
        price = tick_data.get('price', 0)
        volume = tick_data.get('quantity', 0)
        
        # Round to minute
        minute_timestamp = timestamp.replace(second=0, microsecond=0)
        
        if symbol not in self.portfolio_data:
            self.portfolio_data[symbol] = {}
        
        if timeframe not in self.portfolio_data[symbol]:
            # Start new bar
            self.portfolio_data[symbol][timeframe] = {
                'timestamp': minute_timestamp,
                'open': price,
                'high': price,
                'low': price,
                'close': price,
                'volume': volume,
                'tick_count': 1
            }
        else:
            current_bar = self.portfolio_data[symbol][timeframe]
            
            # If we've moved to a new minute, finalize the bar and start new one
            if minute_timestamp > current_bar['timestamp']:
                # Emit completed bar
                self.on_bar_data(symbol, timeframe, current_bar)
                
                # Start new bar
                self.portfolio_data[symbol][timeframe] = {
                    'timestamp': minute_timestamp,
                    'open': price,
                    'high': price,
                    'low': price,
                    'close': price,
                    'volume': volume,
                    'tick_count': 1
                }
            else:
                # Update current bar
                current_bar['high'] = max(current_bar['high'], price)
                current_bar['low'] = min(current_bar['low'], price)
                current_bar['close'] = price
                current_bar['volume'] += volume
                current_bar['tick_count'] += 1
    
    def get_latest_data(self, symbol: str, timeframe: str, lookback: int = None) -> pd.DataFrame:
        """Get latest bar data for a symbol and timeframe"""
        if symbol in self.bar_data and timeframe in self.bar_data[symbol]:
            data = self.bar_data[symbol][timeframe]
            if lookback:
                return data.tail(lookback)
            return data
        return pd.DataFrame()
    
    def get_tick_data(self, symbol: str, lookback: int = None) -> List[Dict]:
        """Get latest tick data for a symbol"""
        if symbol in self.tick_data and 'ticks' in self.tick_data[symbol]:
            ticks = self.tick_data[symbol]['ticks']
            if lookback:
                return ticks[-lookback:]
            return ticks
        return []
    
    def get_correlation_matrix(self, symbols: List[str], timeframe: str, lookback: int = 252) -> pd.DataFrame:
        """Calculate correlation matrix between symbols"""
        closes = []
        
        for symbol in symbols:
            data = self.get_latest_data(symbol, timeframe, lookback)
            if not data.empty and len(data) > 10:
                closes.append(data['close'].rename(symbol))
        
        if len(closes) > 1:
            df = pd.concat(closes, axis=1)
            return df.corr()
        
        return pd.DataFrame()
    
    def _log_market_data(self, data_type: str, symbol: str, data: Dict):
        """Log market data for replication testing"""
        try:
            log_entry = {
                'timestamp': datetime.now().isoformat(),
                'data_type': data_type,
                'symbol': symbol,
                'data': data
            }
            
            # Write to log file
            log_file = Path('logs') / f"market_data_{datetime.now().strftime('%Y%m%d')}.jsonl"
            log_file.parent.mkdir(exist_ok=True)
            
            with open(log_file, 'a') as f:
                f.write(str(log_entry) + '\n')
                
        except Exception as e:
            self.logger.error(f"Failed to log market data: {e}")
    
    def save_market_data(self, filepath: str):
        """Save all market data for replication testing"""
        try:
            data_to_save = {
                'bar_data': dict(self.bar_data),
                'tick_data': dict(self.tick_data),
                'last_timestamps': dict(self.last_timestamps),
                'saved_at': datetime.now()
            }
            
            with open(filepath, 'wb') as f:
                pickle.dump(data_to_save, f)
            
            self.logger.info(f"Market data saved to {filepath}")
            
        except Exception as e:
            self.logger.error(f"Failed to save market data: {e}")
    
    def load_market_data(self, filepath: str):
        """Load market data for replay backtesting"""
        try:
            with open(filepath, 'rb') as f:
                data = pickle.load(f)
            
            self.bar_data = defaultdict(lambda: defaultdict(dict), data['bar_data'])
            self.tick_data = defaultdict(lambda: defaultdict(list), data['tick_data'])
            self.last_timestamps = data['last_timestamps']
            
            self.logger.info(f"Market data loaded from {filepath}")
            
        except Exception as e:
            self.logger.error(f"Failed to load market data: {e}")
    
    def stop_streaming(self):
        """Stop real-time data streaming"""
        self.is_streaming = False
        if self.streaming_thread:
            self.streaming_thread.join()
        self.logger.info("Real-time data streaming stopped")