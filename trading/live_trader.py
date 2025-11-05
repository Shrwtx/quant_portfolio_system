import asyncio
import time
import json
from datetime import datetime, timedelta
import logging
from typing import List, Dict
from pathlib import Path

class LiveTrader:
    """Live trading execution engine"""
    
    def __init__(self, system):
        self.system = system
        self.is_running = False
        self.logger = logging.getLogger(__name__)
        self.iteration_count = 0
        
    async def start_trading(self, duration_days: int = 7):
        """Start live trading for specified duration"""
        self.is_running = True
        start_time = datetime.now()
        end_time = start_time + timedelta(days=duration_days)
        
        self.logger.info(f"🚀 Starting live trading until {end_time}")
        
        # Initialize trading state
        await self._initialize_trading()
        
        # Main trading loop
        while datetime.now() < end_time and self.is_running:
            try:
                await self._trading_iteration()
                self.iteration_count += 1
                
                # Sleep between iterations (adjust based on strategy frequency)
                await asyncio.sleep(60)  # 1 minute between iterations
                
            except Exception as e:
                self.logger.error(f"Trading iteration error: {e}")
                await asyncio.sleep(10)  # Wait before retry
        
        await self._finalize_trading()
        self.logger.info("✅ Live trading session completed")
        
        return self._generate_trading_report()
    
    async def _initialize_trading(self):
        """Initialize trading session"""
        self.logger.info("Initializing trading session...")
        
        # Create necessary directories
        Path('logs').mkdir(exist_ok=True)
        Path('reports').mkdir(exist_ok=True)
        
        # Save initial portfolio state
        self.system.portfolio_manager.save_portfolio_state("logs/portfolio_state_initial.json")
        
        # Start data streaming
        await self.system.data_handler.start_real_time_streaming()
        
        self.logger.info("✅ Trading initialization completed")
    
    async def _trading_iteration(self):
        """Single trading iteration"""
        iteration_start = datetime.now()
        self.logger.debug(f"Trading iteration {self.iteration_count} started at {iteration_start}")
        
        # Generate signals from all alphas
        signals = await self._generate_signals()
        
        # Process signals through portfolio manager
        if signals:
            trades = self.system.portfolio_manager.process_signals(signals)
            self.logger.info(f"Executed {len(trades)} trades in this iteration")
        
        # Calculate and log performance
        performance = self.system.portfolio_manager.calculate_performance_metrics()
        self._log_performance(performance)
        
        # Save periodic state for replication (every hour)
        if datetime.now().minute == 0:
            self.system.data_handler.save_market_data(
                f"logs/market_data_snapshot_{datetime.now().strftime('%Y%m%d_%H%M')}.pkl"
            )
            
        iteration_end = datetime.now()
        duration = (iteration_end - iteration_start).total_seconds()
        self.logger.debug(f"Iteration {self.iteration_count} completed in {duration:.2f}s")
    
    async def _generate_signals(self) -> List:
        """Generate trading signals from all alphas"""
        signals = []
        
        for alpha_name, alpha in self.system.alpha_strategies.items():
            alpha_signals = 0
            for symbol in alpha.config['symbols']:
                # Get latest data for this alpha
                latest_data = self._get_latest_alpha_data(alpha, symbol)
                if latest_data:
                    signal = alpha.calculate_signal(symbol, latest_data)
                    if signal:
                        signals.append(signal)
                        alpha_signals += 1
                        self.logger.debug(f"📢 {alpha_name} generated signal: {symbol} {signal.direction}")
            
            if alpha_signals > 0:
                self.logger.info(f"Alpha {alpha_name} generated {alpha_signals} signals")
        
        return signals
    
    def _get_latest_alpha_data(self, alpha, symbol: str) -> Dict:
        """Get latest data relevant for alpha"""
        # Try primary timeframe first
        primary_tf = alpha.config['timeframes'][0]
        data = self.system.data_handler.get_latest_data(symbol, primary_tf, 1)
        
        if not data.empty:
            return data.iloc[-1].to_dict()
        
        # Fallback to any available data
        for timeframe in alpha.config['timeframes']:
            data = self.system.data_handler.get_latest_data(symbol, timeframe, 1)
            if not data.empty:
                return data.iloc[-1].to_dict()
        
        return {}
    
    def _log_performance(self, performance: Dict):
        """Log performance metrics"""
        try:
            log_entry = {
                'timestamp': datetime.now().isoformat(),
                'portfolio_value': performance.get('portfolio_value', 0),
                'total_pnl': performance.get('total_pnl', 0),
                'total_return': performance.get('total_return', 0),
                'positions_count': performance.get('positions_count', 0),
                'current_drawdown': performance.get('current_drawdown', 0)
            }
            
            log_file = 'logs/performance.jsonl'
            with open(log_file, 'a') as f:
                f.write(json.dumps(log_entry) + '\n')
                
        except Exception as e:
            self.logger.error(f"Failed to log performance: {e}")
    
    async def _finalize_trading(self):
        """Finalize trading session"""
        self.logger.info("Finalizing trading session...")
        
        # Save final portfolio state
        self.system.portfolio_manager.save_portfolio_state("logs/portfolio_state_final.json")
        
        # Save final market data
        self.system.data_handler.save_market_data("logs/market_data_final.pkl")
        
        # Stop data streaming
        self.system.data_handler.stop_streaming()
        
        # Generate final report
        self._generate_final_report()
        
        self.logger.info("✅ Trading session finalized")
    
    def _generate_trading_report(self) -> Dict:
        """Generate trading session report"""
        performance = self.system.portfolio_manager.calculate_performance_metrics()
        
        report = {
            'session_summary': {
                'start_time': datetime.now() - timedelta(days=7),  # Approximate
                'end_time': datetime.now(),
                'duration_days': 7,
                'total_iterations': self.iteration_count
            },
            'portfolio_performance': performance,
            'alpha_performance': {},
            'risk_metrics': {
                'max_drawdown': performance.get('max_drawdown', 0),
                'volatility': performance.get('volatility', 0),
                'sharpe_ratio': performance.get('sharpe_ratio', 0)
            }
        }
        
        # Add alpha-specific performance
        for alpha_name, alpha in self.system.alpha_strategies.items():
            alpha_state = alpha.get_state()
            report['alpha_performance'][alpha_name] = alpha_state.get('performance', {})
        
        # Save report to file
        try:
            with open('reports/trading_session_report.json', 'w') as f:
                json.dump(report, f, indent=2)
            self.logger.info("Trading report saved to reports/trading_session_report.json")
        except Exception as e:
            self.logger.error(f"Failed to save trading report: {e}")
        
        return report
    
    def _generate_final_report(self):
        """Generate comprehensive final report"""
        try:
            # This would generate the PDF report required for the assignment
            # For now, create a JSON summary
            final_report = {
                'system_info': {
                    'version': '1.0',
                    'brokers_connected': list(self.system.broker_interface.brokers.keys()),
                    'alphas_active': list(self.system.alpha_strategies.keys()),
                    'trading_duration_days': 7
                },
                'performance_summary': self.system.portfolio_manager.calculate_performance_metrics(),
                'alpha_correlations': self._calculate_alpha_correlations(),
                'replication_readiness': self._check_replication_readiness()
            }
            
            with open('reports/final_report.json', 'w') as f:
                json.dump(final_report, f, indent=2)
                
            self.logger.info("Final report generated: reports/final_report.json")
            
        except Exception as e:
            self.logger.error(f"Failed to generate final report: {e}")
    
    def _calculate_alpha_correlations(self) -> Dict:
        """Calculate correlations between alpha returns"""
        # This would calculate correlation between different alpha strategies
        # For now, return placeholder
        return {
            'note': 'Alpha correlation matrix would be calculated here',
            'method': 'Pearson correlation of daily returns'
        }
    
    def _check_replication_readiness(self) -> Dict:
        """Check if system is ready for replication testing"""
        checks = {
            'market_data_logging': Path('logs/market_data_final.pkl').exists(),
            'portfolio_state_saved': Path('logs/portfolio_state_final.json').exists(),
            'trades_logged': Path('logs/trades.jsonl').exists(),
            'performance_logged': Path('logs/performance.jsonl').exists()
        }
        
        all_passed = all(checks.values())
        
        return {
            'checks': checks,
            'all_passed': all_passed,
            'ready_for_replication': all_passed
        }
    
    async def stop_trading(self):
        """Stop live trading"""
        self.is_running = False
        self.logger.info("🛑 Stopping live trading...")