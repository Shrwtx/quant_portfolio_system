#!/usr/bin/env python3
"""
System Runner with Different Modes
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from main import QuantitativePortfolioSystem
from config.live_config import LiveConfig

async def run_backtest_mode():
    """Run in backtest mode"""
    print("🎯 Starting Backtest Mode...")
    
    system = QuantitativePortfolioSystem(LiveConfig())
    await system.initialize_system()
    
    results = await system.run_backtest(
        start_date=datetime(2023, 1, 1),
        end_date=datetime(2023, 12, 31),
        initial_capital=1000000
    )
    
    # Generate reports
    system.backtester.generate_quantstats_report("reports/backtest_report.html")
    
    print(f"📈 Backtest Completed:")
    print(f"   - Total Return: {results.get('total_return', 0):.2%}")
    print(f"   - Sharpe Ratio: {results.get('sharpe_ratio', 0):.2f}")
    print(f"   - Max Drawdown: {results.get('max_drawdown', 0):.2%}")
    print(f"   - Total Trades: {results.get('total_trades', 0)}")
    
    await system.shutdown()

async def run_live_mode(duration_days: int = 7):
    """Run in live trading mode"""
    print(f"🎯 Starting Live Trading Mode for {duration_days} days...")
    
    system = QuantitativePortfolioSystem(LiveConfig())
    await system.initialize_system()
    
    await system.run_live_trading(duration_days=duration_days)
    await system.shutdown()

async def run_optimization_mode():
    """Run in optimization mode"""
    print("🎯 Starting Optimization Mode...")
    
    system = QuantitativePortfolioSystem(LiveConfig())
    await system.initialize_system()
    
    best_params = await system.run_hyperparameter_tuning()
    
    print(f"✅ Optimization completed.")
    for alpha, params in best_params.items():
        print(f"   {alpha}: {params}")
    
    await system.shutdown()

async def run_walkforward_mode():
    """Run in walk-forward optimization mode"""
    print("🎯 Starting Walk-Forward Optimization Mode...")
    
    system = QuantitativePortfolioSystem(LiveConfig())
    await system.initialize_system()
    
    results = await system.run_walkforward_optimization()
    
    print(f"✅ Walk-Forward Optimization completed:")
    print(f"   - Avg In-Sample Sharpe: {results.get('average_in_sample_sharpe', 0):.2f}")
    print(f"   - Avg Out-Sample Sharpe: {results.get('average_out_of_sample_sharpe', 0):.2f}")
    print(f"   - Robustness Ratio: {results.get('robustness_ratio', 0):.2%}")
    
    await system.shutdown()

async def run_replication_mode():
    """Run in replication test mode"""
    print("🎯 Starting Replication Test Mode...")
    
    system = QuantitativePortfolioSystem(LiveConfig())
    await system.initialize_system()
    
    results = await system.run_replication_test(
        market_data_path="logs/market_data_live.pkl",
        portfolio_state_path="logs/portfolio_state_initial.json"
    )
    
    print(f"✅ Replication test completed:")
    portfolio_match = results.get('portfolio_pnl', {}).get('pnl_match', 'FAIL')
    print(f"   - Portfolio PnL Match: {portfolio_match}")
    
    alpha_results = results.get('alphas', {})
    for alpha_name, alpha_result in alpha_results.items():
        match_status = alpha_result.get('match', 'FAIL')
        trades = alpha_result.get('trades', 0)
        pnl = alpha_result.get('pnl', 0)
        print(f"   - {alpha_name}: {match_status} (Trades: {trades}, PnL: ${pnl:.2f})")
    
    await system.shutdown()

def show_usage():
    """Show usage information"""
    print("""
Usage: python run_system.py <mode> [options]

Modes:
  backtest      - Run comprehensive backtest
  live          - Run live trading (default: 7 days)
  optimize      - Run hyperparameter optimization
  wfo           - Run walk-forward optimization  
  replication   - Run replication test

Examples:
  python run_system.py backtest
  python run_system.py live --days 7
  python run_system.py optimize
  python run_system.py wfo
  python run_system.py replication
""")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        show_usage()
        sys.exit(1)
    
    mode = sys.argv[1].lower()
    
    try:
        if mode == "backtest":
            asyncio.run(run_backtest_mode())
        elif mode == "live":
            days = int(sys.argv[2]) if len(sys.argv) > 2 else 7
            asyncio.run(run_live_mode(days))
        elif mode == "optimize":
            asyncio.run(run_optimization_mode())
        elif mode == "wfo":
            asyncio.run(run_walkforward_mode())
        elif mode == "replication":
            asyncio.run(run_replication_mode())
        else:
            print(f"❌ Unknown mode: {mode}")
            show_usage()
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n🛑 System stopped by user")
    except Exception as e:
        print(f"❌ System error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)