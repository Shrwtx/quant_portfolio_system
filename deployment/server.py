from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Dict, List, Optional
import uvicorn
import asyncio
from datetime import datetime
import logging
from main import QuantitativePortfolioSystem
from config.live_config import LiveConfig

# Initialize FastAPI app
app = FastAPI(
    title="Quantitative Portfolio System API",
    description="REST API for Multi-Asset, Multi-Timeframe Trading System",
    version="1.0.0"
)

# Global system instance
system = None
system_status = "stopped"

class TradingRequest(BaseModel):
    mode: str
    duration_days: Optional[int] = 7
    initial_capital: Optional[float] = 1000000

class SystemStatus(BaseModel):
    status: str
    brokers_connected: List[str]
    alphas_active: List[str]
    portfolio_value: Optional[float]
    last_update: datetime

@app.on_event("startup")
async def startup_event():
    """Initialize system on startup"""
    global system
    logging.info("Initializing Quantitative Portfolio System...")
    
    try:
        config = LiveConfig()
        system = QuantitativePortfolioSystem(config)
        await system.initialize_system()
        logging.info("System initialized successfully")
    except Exception as e:
        logging.error(f"Failed to initialize system: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown system gracefully"""
    global system
    if system:
        await system.shutdown()
        logging.info("System shutdown completed")

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Quantitative Portfolio System API",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    global system, system_status
    
    if not system:
        raise HTTPException(status_code=503, detail="System not initialized")
    
    # Basic health checks
    brokers_connected = list(system.broker_interface.brokers.keys()) if system.broker_interface else []
    alphas_active = list(system.alpha_strategies.keys()) if system.alpha_strategies else []
    
    return {
        "status": "healthy",
        "timestamp": datetime.now(),
        "brokers_connected": brokers_connected,
        "alphas_active": alphas_active,
        "system_status": system_status
    }

@app.post("/start-trading")
async def start_trading(request: TradingRequest, background_tasks: BackgroundTasks):
    """Start trading session"""
    global system, system_status
    
    if not system:
        raise HTTPException(status_code=503, detail="System not initialized")
    
    if system_status == "running":
        raise HTTPException(status_code=400, detail="Trading already in progress")
    
    # Validate mode
    valid_modes = ["backtest", "live", "optimize", "wfo", "replication"]
    if request.mode not in valid_modes:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid mode. Must be one of: {valid_modes}"
        )
    
    # Start trading in background
    background_tasks.add_task(run_trading_mode, request.mode, request.duration_days, request.initial_capital)
    system_status = "running"
    
    return {
        "message": f"Started {request.mode} trading",
        "duration_days": request.duration_days,
        "initial_capital": request.initial_capital,
        "start_time": datetime.now()
    }

async def run_trading_mode(mode: str, duration_days: int, initial_capital: float):
    """Run trading mode in background"""
    global system, system_status
    
    try:
        if mode == "backtest":
            await system.run_backtest(
                start_date=datetime(2023, 1, 1),
                end_date=datetime(2023, 12, 31),
                initial_capital=initial_capital
            )
        elif mode == "live":
            await system.run_live_trading(duration_days=duration_days)
        elif mode == "optimize":
            await system.run_hyperparameter_tuning()
        elif mode == "wfo":
            await system.run_walkforward_optimization()
        elif mode == "replication":
            await system.run_replication_test(
                market_data_path="logs/market_data_live.pkl",
                portfolio_state_path="logs/portfolio_state_initial.json"
            )
        
        system_status = "completed"
        
    except Exception as e:
        logging.error(f"Trading mode failed: {e}")
        system_status = "error"

@app.post("/stop-trading")
async def stop_trading():
    """Stop current trading session"""
    global system_status
    
    if system_status != "running":
        raise HTTPException(status_code=400, detail="No trading session in progress")
    
    system_status = "stopping"
    
    # In a real implementation, you would signal the trading loop to stop
    return {
        "message": "Stopping trading session",
        "timestamp": datetime.now()
    }

@app.get("/status")
async def get_system_status():
    """Get current system status"""
    global system, system_status
    
    if not system:
        raise HTTPException(status_code=503, detail="System not initialized")
    
    brokers_connected = list(system.broker_interface.brokers.keys()) if system.broker_interface else []
    alphas_active = list(system.alpha_strategies.keys()) if system.alpha_strategies else []
    portfolio_value = system.portfolio_manager.get_portfolio_value() if system.portfolio_manager else None
    
    return SystemStatus(
        status=system_status,
        brokers_connected=brokers_connected,
        alphas_active=alphas_active,
        portfolio_value=portfolio_value,
        last_update=datetime.now()
    )

@app.get("/performance")
async def get_performance():
    """Get current performance metrics"""
    global system
    
    if not system or not system.portfolio_manager:
        raise HTTPException(status_code=503, detail="System not initialized")
    
    performance = system.portfolio_manager.calculate_performance_metrics()
    
    return {
        "performance": performance,
        "timestamp": datetime.now()
    }

@app.get("/alpha-status")
async def get_alpha_status():
    """Get status of all alpha strategies"""
    global system
    
    if not system or not system.alpha_strategies:
        raise HTTPException(status_code=503, detail="System not initialized")
    
    alpha_status = {}
    for alpha_name, alpha in system.alpha_strategies.items():
        alpha_status[alpha_name] = alpha.get_state()
    
    return {
        "alpha_status": alpha_status,
        "timestamp": datetime.now()
    }

@app.get("/broker-status")
async def get_broker_status():
    """Get status of all brokers"""
    global system
    
    if not system or not system.broker_interface:
        raise HTTPException(status_code=503, detail="System not initialized")
    
    broker_status = {}
    for broker_name, broker in system.broker_interface.brokers.items():
        broker_status[broker_name] = {
            "connected": hasattr(broker, 'is_connected') and broker.is_connected,
            "symbols": system.config.DATA.symbols  # Symbols configured for this broker
        }
    
    return {
        "broker_status": broker_status,
        "timestamp": datetime.now()
    }

if __name__ == "__main__":
    uvicorn.run(
        "deployment.server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # Enable auto-reload in development
        log_level="info"
    )