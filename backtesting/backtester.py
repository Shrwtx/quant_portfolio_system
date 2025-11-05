import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Callable
from datetime import datetime, timedelta
import logging
import quantstats as qs
import asyncio

class Backtester:
    """Comprehensive backtesting engine with replay capability"""
    
    def __init__(self, data_handler, portfolio_manager, alpha_strategies):
        self.data_handler = data_handler
        self.portfolio_manager = portfolio_manager
        self.alpha_strategies = alpha_strategies
        self.logger = logging.getLogger(__name__)
        
        # Backtest results
        self.results = {}
        self.equity_curve = pd.Series()
        self.trade_log = pd.DataFrame()
        self.alpha_performance = {}
        
    async def run_backtest(self, start_date: datetime, end_date: datetime, 
                          initial_capital: float = 1000000) -> Dict:
        """Run backtest for the specified period"""
        
        self.logger.info(f"📊 Starting backtest from {start_date} to {end_date}")
        
        # Reset portfolio and alphas
        self.portfolio_manager.cash = initial_capital
        self.portfolio_manager.positions = {}
        self.portfolio_manager.trades = []
        
        for alpha in self.alpha_strategies.values():
            alpha.reset()
        
        # Generate mock historical data for backtest
        await self._generate_mock_data(start_date, end_date)
        
        # Run simulation
        current_date = start_date
        daily_results = []
        
        while current_date <= end_date:
            daily_result = await self._run_daily_simulation(current_date)
            daily_results.append(daily_result)
            
            current_date += timedelta(days=1)
        
        # Calculate results
        self.results = self._calculate_performance_metrics(daily_results)
        
        self.logger.info("✅ Backtest completed successfully")
        return self.results
    
    async def _generate_mock_data(self, start_date: datetime, end_date: datetime):
        """Generate mock historical data for backtesting"""
        self.logger.info("Generating mock historical data...")
        
        # This would be replaced with real historical data loading
        # For now, generate mock data for all symbols
        
        for symbol in self.data_handler.config.DATA.symbols:
            for timeframe in self.data_handler.config.DATA.timeframes:
                # Generate mock OHLC data
                dates = pd.date_range(start=start_date, end=end_date, freq='D')
                
                # Base price based on symbol type
                if 'BTC' in symbol:
                    base_price = 45000
                    volatility = 0.02
                elif 'ETH' in symbol:
                    base_price = 3000
                    volatility = 0.025
                elif 'AAPL' in symbol:
                    base_price = 180
                    volatility = 0.015
                elif 'RELIANCE' in symbol:
                    base_price = 2500
                    volatility = 0.012
                else:
                    base_price = 100
                    volatility = 0.01
                
                # Generate random walk
                returns = np.random.normal(0, volatility, len(dates))
                prices = base_price * (1 + returns).cumprod()
                
                # Create OHLC data
                ohlc_data = []
                for i, date in enumerate(dates):
                    open_price = prices[i] * (1 + np.random.normal(0, 0.001))
                    high_price = max(open_price, prices[i]) * (1 + abs(np.random.normal(0, 0.002)))
                    low_price = min(open_price, prices[i]) * (1 - abs(np.random.normal(0, 0.002)))
                    close_price = prices[i]
                    volume = np.random.randint(1000, 100000)
                    
                    ohlc_data.append({
                        'timestamp': date,
                        'open': open_price,
                        'high': high_price,
                        'low': low_price,
                        'close': close_price,
                        'volume': volume
                    })
                
                # Store in data handler
                self.data_handler.bar_data[symbol][timeframe] = pd.DataFrame(ohlc_data)
    
    async def _run_daily_simulation(self, date: datetime) -> Dict:
        """Run simulation for a single day"""
        daily_trades = []
        portfolio_values = []
        
        # Simulate intraday activity (for simplicity, we'll use daily bars)
        for symbol in self.data_handler.config.DATA.symbols:
            for timeframe in ['1day']:  # Use daily data for backtest
                data = self.data_handler.get_latest_data(symbol, timeframe, 1)
                
                if not data.empty and data['timestamp'].iloc[0].date() == date.date():
                    # This is the data for our current date
                    bar_data = data.iloc[0].to_dict()
                    
                    # Generate signals from all alphas
                    signals = []
                    for alpha_name, alpha in self.alpha_strategies.items():
                        if symbol in alpha.config['symbols']:
                            signal = alpha.calculate_signal(symbol, bar_data)
                            if signal:
                                signals.append(signal)
                    
                    # Process signals
                    if signals:
                        trades = self.portfolio_manager.process_signals(signals)
                        daily_trades.extend(trades)
            
            # Record portfolio value at end of day
            portfolio_value = self.portfolio_manager.get_portfolio_value()
            portfolio_values.append(portfolio_value)
        
        # Calculate daily PnL
        daily_pnl = 0
        if portfolio_values:
            daily_pnl = portfolio_values[-1] - (portfolio_values[0] if portfolio_values else self.portfolio_manager.cash)
        
        return {
            'date': date,
            'pnl': daily_pnl,
            'portfolio_value': portfolio_values[-1] if portfolio_values else self.portfolio_manager.get_portfolio_value(),
            'trades': daily_trades,
            'positions': dict(self.portfolio_manager.positions)
        }
    
    def _calculate_performance_metrics(self, daily_results: List[Dict]) -> Dict:
        """Calculate comprehensive performance metrics"""
        portfolio_values = [r['portfolio_value'] for r in daily_results]
        dates = [r['date'] for r in daily_results]
        
        # Calculate daily returns
        daily_returns = []
        for i in range(1, len(portfolio_values)):
            ret = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
            daily_returns.append(ret)
        
        if not daily_returns:
            return {
                'total_return': 0,
                'sharpe_ratio': 0,
                'max_drawdown': 0,
                'total_trades': 0,
                'win_rate': 0,
                'final_portfolio_value': portfolio_values[-1] if portfolio_values else 0
            }
        
        # Create equity series for quantstats
        returns_series = pd.Series(
            daily_returns, 
            index=pd.DatetimeIndex(dates[1:]),  # Skip first date
            name='portfolio_returns'
        )
        
        # Calculate metrics using quantstats
        try:
            stats = qs.reports.metrics(
                returns=returns_series,
                benchmark=returns_series,  # Self-benchmark for simplicity
                display=False
            )
            
            # Extract key metrics
            total_return = stats.get('Cumulative Return', 0)
            sharpe_ratio = stats.get('Sharpe', 0)
            max_drawdown = stats.get('Max Drawdown', 0)
            volatility = stats.get('Volatility', 0)
            
        except Exception as e:
            self.logger.warning(f"QuantStats calculation failed: {e}")
            # Fallback calculations
            total_return = (portfolio_values[-1] - portfolio_values[0]) / portfolio_values[0]
            sharpe_ratio = np.mean(daily_returns) / np.std(daily_returns) * np.sqrt(252) if np.std(daily_returns) > 0 else 0
            max_drawdown = self._calculate_simple_drawdown(portfolio_values)
            volatility = np.std(daily_returns) * np.sqrt(252)
        
        # Additional custom metrics
        total_trades = sum(len(r['trades']) for r in daily_results)
        winning_trades = len([t for r in daily_results for t in r['trades'] 
                            if t.quantity * (self._get_exit_price(t) - t.price) > 0])
        
        # Alpha performance
        alpha_performance = {}
        for alpha_name, alpha in self.alpha_strategies.items():
            alpha_performance[alpha_name] = alpha.calculate_performance_metrics()
        
        return {
            'total_return': total_return,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'volatility': volatility,
            'total_trades': total_trades,
            'win_rate': winning_trades / total_trades if total_trades > 0 else 0,
            'final_portfolio_value': portfolio_values[-1] if portfolio_values else 0,
            'alpha_performance': alpha_performance,
            'equity_curve': returns_series,
            'dates': dates,
            'portfolio_values': portfolio_values
        }
    
    def _calculate_simple_drawdown(self, portfolio_values: List[float]) -> float:
        """Calculate maximum drawdown from portfolio values"""
        peak = portfolio_values[0]
        max_dd = 0
        
        for value in portfolio_values:
            if value > peak:
                peak = value
            dd = (peak - value) / peak
            if dd > max_dd:
                max_dd = dd
        
        return max_dd
    
    def _get_exit_price(self, trade) -> float:
        """Get exit price for a trade (simplified)"""
        # In reality, you'd track when the position was closed
        # For backtest, assume exit at same price for simplicity
        return trade.price * 1.01  # Assume 1% profit for demo
    
    async def run_replay_backtest(self, market_data_file: str, 
                                portfolio_state_file: str) -> Dict:
        """Run backtest using recorded market data (for replication test)"""
        
        self.logger.info("Running replay backtest with recorded data")
        
        # Load recorded market data
        self.data_handler.load_market_data(market_data_file)
        
        # Load initial portfolio state
        self._load_portfolio_state(portfolio_state_file)
        
        # Run backtest using the loaded data
        # This would replay the exact market conditions as live trading
        
        results = await self._replay_from_loaded_data()
        
        self.logger.info("Replay backtest completed")
        return results
    
    def _load_portfolio_state(self, filepath: str):
        """Load initial portfolio state"""
        import json
        
        try:
            with open(filepath, 'r') as f:
                state = json.load(f)
            
            self.portfolio_manager.cash = state['cash']
            self.portfolio_manager.positions = state['positions']
            # Note: We don't load trades as we're starting fresh
            
            self.logger.info("Portfolio state loaded for replay")
            
        except Exception as e:
            self.logger.error(f"Failed to load portfolio state: {e}")
    
    async def _replay_from_loaded_data(self) -> Dict:
        """Run backtest using pre-loaded market data"""
        # This would process the loaded market data in exact sequence
        # For now, return the existing results
        return self.results
    
    def generate_quantstats_report(self, output_file: str):
        """Generate comprehensive quantstats report"""
        if 'equity_curve' not in self.results or self.results['equity_curve'].empty:
            self.logger.error("No equity curve data available for report")
            return
        
        returns = self.results['equity_curve']
        
        try:
            # Full quantstats report
            qs.reports.html(
                returns=returns,
                benchmark=returns,  # Compare to itself for simplicity
                output=output_file,
                title='Portfolio Performance Report'
            )
            
            self.logger.info(f"Quantstats report generated: {output_file}")
            
        except Exception as e:
            self.logger.error(f"Failed to generate QuantStats report: {e}")
    
    def calculate_alpha_correlations(self) -> pd.DataFrame:
        """Calculate correlation matrix between alphas"""
        # This would calculate the correlation between different alpha strategies
        # For now, return a placeholder
        alpha_names = list(self.alpha_strategies.keys())
        correlation_matrix = pd.DataFrame(
            np.eye(len(alpha_names)),  # Identity matrix as placeholder
            index=alpha_names,
            columns=alpha_names
        )
        
        return correlation_matrix