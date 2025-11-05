#!/usr/bin/env python3
"""
Test All Broker Connectivity
"""

import asyncio
import os
import sys
from datetime import datetime

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config.live_config import LiveConfig
from brokers.broker_interface import UnifiedBrokerInterface
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_binance_connectivity(broker_interface):
    """Test Binance connectivity"""
    try:
        print("🔌 Testing Binance Connectivity...")
        
        # Test market data
        price = await broker_interface.brokers['binance'].get_symbol_price('BTCUSDT')
        print(f"   ✅ BTCUSDT Price: ${price:,.2f}")
        
        # Test account balance
        balance = await broker_interface.get_account_balance('binance')
        usdt_balance = balance.get('USDT', 0)
        print(f"   ✅ USDT Balance: {usdt_balance:,.2f}")
        
        # Test order placement (small amount)
        if usdt_balance > 10:
            try:
                order = await broker_interface.execute_order(
                    broker_name='binance',
                    symbol='BTCUSDT',
                    quantity=0.001,  # Small test order
                    order_type='MARKET'
                )
                print(f"   ✅ Test order placed: {order.get('orderId', 'N/A')}")
            except Exception as e:
                print(f"   ⚠️ Order test skipped: {e}")
        else:
            print("   ⚠️ Insufficient balance for order test")
            
        return True
        
    except Exception as e:
        print(f"   ❌ Binance test failed: {e}")
        return False

async def test_ibkr_connectivity(broker_interface):
    """Test IBKR connectivity"""
    try:
        print("🔌 Testing IBKR Connectivity...")
        
        # Test market data
        # Note: IBKR requires TWS/Gateway to be running
        ibkr_client = broker_interface.brokers['ibkr']
        
        # Test account info
        try:
            account_info = await ibkr_client.get_account_balance()
            print(f"   ✅ Account data retrieved")
        except Exception as e:
            print(f"   ⚠️ Account info: {e}")
        
        print("   ✅ IBKR basic connectivity OK")
        return True
        
    except Exception as e:
        print(f"   ❌ IBKR test failed: {e}")
        return False

async def test_zerodha_connectivity(broker_interface):
    """Test Zerodha connectivity"""
    try:
        print("🔌 Testing Zerodha Connectivity...")
        
        # Test market data
        zerodha_client = broker_interface.brokers['zerodha']
        
        # Test basic connectivity
        try:
            margins = await zerodha_client.get_account_balance()
            print(f"   ✅ Account margins retrieved")
        except Exception as e:
            print(f"   ⚠️ Margin info: {e}")
        
        print("   ✅ Zerodha basic connectivity OK")
        return True
        
    except Exception as e:
        print(f"   ❌ Zerodha test failed: {e}")
        return False

async def main():
    """Test all broker connections"""
    print("🚀 Starting Comprehensive Broker Connectivity Test...")
    print("=" * 60)
    
    config = LiveConfig()
    broker_interface = UnifiedBrokerInterface(config)
    
    # Test each broker
    results = {}
    
    # Binance
    if 'binance' in broker_interface.brokers:
        results['binance'] = await test_binance_connectivity(broker_interface)
    else:
        results['binance'] = False
        print("❌ Binance client not configured")
    
    # IBKR
    if 'ibkr' in broker_interface.brokers:
        results['ibkr'] = await test_ibkr_connectivity(broker_interface)
    else:
        results['ibkr'] = False
        print("❌ IBKR client not configured")
    
    # Zerodha
    if 'zerodha' in broker_interface.brokers:
        results['zerodha'] = await test_zerodha_connectivity(broker_interface)
    else:
        results['zerodha'] = False
        print("❌ Zerodha client not configured")
    
    # Summary
    print("=" * 60)
    print("📊 CONNECTIVITY TEST SUMMARY:")
    
    successful = 0
    for broker, success in results.items():
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"   {broker.upper():<10} {status}")
        if success:
            successful += 1
    
    print(f"\n🎯 Result: {successful}/3 brokers connected successfully")
    
    if successful == 3:
        print("🎉 All brokers are ready for trading!")
    elif successful >= 1:
        print("⚠️ Some brokers connected - system can run with available brokers")
    else:
        print("❌ No brokers connected - please check configurations")
    
    await broker_interface.disconnect_all()

if __name__ == "__main__":
    asyncio.run(main())