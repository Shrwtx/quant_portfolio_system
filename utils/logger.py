import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any
import logging.config

class StructuredLogger:
    """Structured logging for replication testing"""
    
    def __init__(self, log_dir: str = "logs"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        
        # Setup logging configuration
        self._setup_logging()
        
    def _setup_logging(self):
        """Setup comprehensive logging configuration"""
        logging_config = {
            'version': 1,
            'disable_existing_loggers': False,
            'formatters': {
                'standard': {
                    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
                },
                'json': {
                    'format': '{"timestamp": "%(asctime)s", "name": "%(name)s", "level": "%(levelname)s", "message": "%(message)s"}'
                }
            },
            'handlers': {
                'file': {
                    'level': 'INFO',
                    'class': 'logging.FileHandler',
                    'filename': self.log_dir / 'system.log',
                    'formatter': 'standard',
                },
                'console': {
                    'level': 'INFO',
                    'class': 'logging.StreamHandler',
                    'formatter': 'standard',
                },
                'json_file': {
                    'level': 'DEBUG',
                    'class': 'logging.FileHandler',
                    'filename': self.log_dir / 'structured.log',
                    'formatter': 'json',
                }
            },
            'loggers': {
                '': {
                    'handlers': ['file', 'console'],
                    'level': 'INFO',
                    'propagate': True
                },
                'quant_portfolio_system': {
                    'handlers': ['file', 'console', 'json_file'],
                    'level': 'DEBUG',
                    'propagate': False
                }
            }
        }
        
        logging.config.dictConfig(logging_config)
    
    def log_market_data(self, data_type: str, symbol: str, data: Dict):
        """Log market data with nanosecond precision"""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'type': data_type,
            'symbol': symbol,
            'data': data,
            'source': 'live'
        }
        self._write_log('market_data', log_entry)
    
    def log_signal(self, alpha_name: str, signal: Dict):
        """Log trading signal"""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'alpha_name': alpha_name,
            'signal': signal
        }
        self._write_log('signals', log_entry)
    
    def log_order(self, order: Dict):
        """Log order placement"""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'order': order
        }
        self._write_log('orders', log_entry)
    
    def log_fill(self, fill: Dict):
        """Log order fill"""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z', 
            'fill': fill
        }
        self._write_log('fills', log_entry)
    
    def log_portfolio_update(self, portfolio_state: Dict):
        """Log portfolio state update"""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'portfolio': portfolio_state
        }
        self._write_log('portfolio', log_entry)
    
    def log_performance(self, performance: Dict):
        """Log performance metrics"""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'performance': performance
        }
        self._write_log('performance', log_entry)
    
    def _write_log(self, log_type: str, entry: Dict):
        """Write log entry to file"""
        try:
            filename = f"{log_type}_{datetime.utcnow().strftime('%Y%m%d')}.jsonl"
            log_file = self.log_dir / filename
            
            with open(log_file, 'a') as f:
                f.write(json.dumps(entry) + '\n')
                
        except Exception as e:
            logging.error(f"Failed to write log entry: {e}")
    
    def get_log_stats(self) -> Dict:
        """Get logging statistics"""
        log_files = list(self.log_dir.glob('*.jsonl'))
        stats = {}
        
        for log_file in log_files:
            try:
                with open(log_file, 'r') as f:
                    lines = f.readlines()
                stats[log_file.name] = {
                    'entries': len(lines),
                    'size_kb': log_file.stat().st_size / 1024
                }
            except Exception as e:
                stats[log_file.name] = {'error': str(e)}
        
        return stats

def setup_logging(level: str = 'INFO', log_file: str = 'logs/system.log'):
    """Setup basic logging configuration"""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )