#!/usr/bin/env python3
"""
Main Entry Point for Quantitative Portfolio System
"""

import asyncio
import argparse
import logging
import sys
import os
from datetime import datetime, timedelta
from typing import Dict, Any

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config.live_config import LiveConfig
from brokers.broker_interface import UnifiedBrokerInterface
from data.data_handler import MultiAssetDataHandler
from alpha_strategies.alpha_factory import AlphaFactory
from portfolio.portfolio_manager import PortfolioManager
from backtesting.backtester import Backtester
from trading.live_trader import LiveTrader
from testing.replication_tester import ReplicationTester
from utils.logger import StructuredLogger

class QuantitativePortfolioSystem:
    """Main system orchestrator"""
    
    def __init__(self, config: LiveConfig):
        self.config = config
        self.setup_logging()
        
        # Core components
        self.broker_interface = None
        self.data_handler = None
        self.portfolio_manager = None
        self.alpha_strategies = {}
        self.backtester = None
        self.live_trader = None
        self.structured_logger = StructuredLogger()
        
        self.logger = logging.getLogger(__name__)
    
    def setup_logging(self):
        """Setup comprehensive logging"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('logs/system.log'),
                logging.StreamHandler()
            ]
        )
    
    async def initialize_system(self):
        """Initialize all system components"""
        self.logger.info("🚀 Initializing Quantitative Portfolio System...")
        
        try:
            # 1. Initialize broker interface
            self.broker_interface = UnifiedBrokerInterface(self.config)
            await self.broker_interface.connect_all()
            
            # 2. Initialize data handler
            self.data_handler = MultiAssetDataHandler(self.config, self.broker_interface)
            
            # 3. Initialize portfolio manager
            self.portfolio_manager = PortfolioManager(self.config, self.data_handler, self.broker_interface)
            
            # 4. Initialize alpha strategies
            self.initialize_alpha_strategies()
            
            # 5. Initialize backtester
            self.backtester = Backtester(self.data_handler, self.portfolio_manager, self.alpha_strategies)
            
            # 6. Initialize live trader
            self.live_trader = LiveTrader(self)
            
            self.logger.info("✅ System initialization completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ System initialization failed: {e}")
            return False
    
    def initialize_alpha_strategies(self):
        """Initialize all alpha strategies"""
        for alpha_id, alpha_config in self.config.ALPHAS.items():
            alpha = AlphaFactory.create_alpha(
                alpha_type=alpha_config.name,
                name=alpha_id,
                config=alpha_config.parameters,
                data_handler=self.data_handler
            )
            self.alpha_strategies[alpha_id] = alpha
        
        self.logger.info(f"✅ Initialized {len(self.alpha_strategies)} alpha strategies")
    
    async def run_backtest(self, start_date: datetime, end_date: datetime, initial_capital: float = 1000000) -> Dict:
        """Run comprehensive backtest"""
        self.logger.info(f"📊 Running backtest from {start_date} to {end_date}")
        return await self.backtester.run_backtest(start_date, end_date, initial_capital)
    
    async def run_live_trading(self, duration_days: int = 7):
        """Run live trading on sandbox"""
        self.logger.info(f"🎯 Starting live trading for {duration_days} days")
        return await self.live_trader.start_trading(duration_days)
    
    async def run_replication_test(self, market_data_path: str, portfolio_state_path: str) -> Dict:
        """Run replication test"""
        self.logger.info("🔬 Running replication test")
        tester = ReplicationTester(self.backtester, market_data_path, portfolio_state_path)
        return await tester.run_test()
    
    async def run_hyperparameter_tuning(self):
        """Run hyperparameter optimization"""
        from optimization.hyperparameter_tuning import HyperparameterOptimizer
        
        self.logger.info("⚙️ Running hyperparameter tuning")
        
        optimizer = HyperparameterOptimizer(
            self.backtester, 
            ['alpha_1_pairs', 'alpha_3_mtf']
        )
        
        param_spaces = {
            'alpha_1_pairs': {
                'z_threshold': {'type': 'float', 'low': 1.0, 'high': 3.0},
                'lookback': {'type': 'int', 'low': 30, 'high': 120}
            },
            'alpha_3_mtf': {
                'fast_ema': {'type': 'int', 'low': 5, 'high': 20},
                'slow_ema': {'type': 'int', 'low': 20, 'high': 50}
            }
        }
        
        best_params = optimizer.optimize_portfolio(param_spaces, n_trials=50)
        self.logger.info(f"✅ Best parameters: {best_params}")
        return best_params
    
    async def run_walkforward_optimization(self):
        """Run walk-forward optimization"""
        from backtesting.walkforward_optimizer import WalkForwardOptimizer
        
        self.logger.info("📈 Running walk-forward optimization")
        
        wfo = WalkForwardOptimizer(self.backtester)
        
        param_spaces = {
            'alpha_1_pairs': {
                'z_threshold': {'type': 'float', 'low': 1.5, 'high': 2.5},
                'lookback': {'type': 'int', 'low': 40, 'high': 80}
            },
            'alpha_2_breakout': {
                'lookback': {'type': 'int', 'low': 15, 'high': 30},
                'multiplier': {'type': 'float', 'low': 1.5, 'high': 2.5}
            }
        }
        
        results = await wfo.run_wfo(
            start_date=datetime(2023, 1, 1),
            end_date=datetime(2023, 12, 31),
            parameter_spaces=param_spaces
        )
        
        self.logger.info(f"✅ WFO completed: {results}")
        return results
    
    async def shutdown(self):
        """Graceful system shutdown"""
        self.logger.info("🛑 Shutting down system...")
        if self.broker_interface:
            await self.broker_interface.disconnect_all()
        self.logger.info("✅ System shutdown completed")

async def main():
    """Main execution function"""
    parser = argparse.ArgumentParser(description='Quantitative Portfolio System')
    parser.add_argument('--mode', choices=['backtest', 'live', 'replication', 'optimize', 'wfo'], 
                       required=True, help='Operation mode')
    parser.add_argument('--config', default='live', help='Configuration profile')
    parser.add_argument('--days', type=int, default=7, help='Trading days for live mode')
    parser.add_argument('--capital', type=float, default=1000000, help='Initial capital')
    
    args = parser.parse_args()
    
    # Load configuration
    config = LiveConfig()
    
    # Initialize system
    system = QuantitativePortfolioSystem(config)
    initialized = await system.initialize_system()
    
    if not initialized:
        sys.exit(1)
    
    try:
        if args.mode == 'backtest':
            # Run backtest
            results = await system.run_backtest(
                start_date=datetime(2023, 1, 1),
                end_date=datetime(2023, 12, 31),
                initial_capital=args.capital
            )
            print(f"📊 Backtest Results: {results}")
            
            # Generate reports
            system.backtester.generate_quantstats_report("reports/backtest_report.html")
            
        elif args.mode == 'live':
            # Run live trading
            await system.run_live_trading(duration_days=args.days)
            
        elif args.mode == 'replication':
            # Run replication test
            results = await system.run_replication_test(
                market_data_path="logs/market_data_live.pkl",
                portfolio_state_path="logs/portfolio_state_initial.json"
            )
            print(f"🔬 Replication Results: {results}")
            
        elif args.mode == 'optimize':
            # Run hyperparameter tuning
            best_params = await system.run_hyperparameter_tuning()
            print(f"⚙️ Optimized Parameters: {best_params}")
            
        elif args.mode == 'wfo':
            # Run walk-forward optimization
            results = await system.run_walkforward_optimization()
            print(f"📈 WFO Results: {results}")
    
    except KeyboardInterrupt:
        print("\n⚠️ Received interrupt signal...")
    except Exception as e:
        print(f"❌ Error in main execution: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await system.shutdown()

if __name__ == "__main__":
    asyncio.run(main())