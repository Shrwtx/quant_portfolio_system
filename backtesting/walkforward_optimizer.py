import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
import logging
import matplotlib.pyplot as plt
from optimization.hyperparameter_tuning import HyperparameterOptimizer

class WalkForwardOptimizer:
    """Walk-Forward Optimization for robustness testing"""
    
    def __init__(self, backtester, 
                 optimization_window: int = 180,  # 6 months
                 testing_window: int = 90):       # 3 months
        self.backtester = backtester
        self.optimization_window = optimization_window
        self.testing_window = testing_window
        self.logger = logging.getLogger(__name__)
        
        self.is_curves = []  # In-sample curves
        self.oos_curves = []  # Out-of-sample curves
        self.window_results = []
    
    async def run_wfo(self, start_date: datetime, end_date: datetime,
                     parameter_spaces: Dict) -> Dict:
        """Run Walk-Forward Optimization"""
        
        current_date = start_date
        all_results = []
        window_number = 1
        
        while current_date + timedelta(days=self.optimization_window + self.testing_window) <= end_date:
            # Define windows
            is_start = current_date
            is_end = current_date + timedelta(days=self.optimization_window)
            oos_start = is_end
            oos_end = oos_start + timedelta(days=self.testing_window)
            
            self.logger.info(f"WFO Window {window_number}:")
            self.logger.info(f"  In-Sample: {is_start} to {is_end}")
            self.logger.info(f"  Out-of-Sample: {oos_start} to {oos_end}")
            
            # In-sample optimization
            optimizer = HyperparameterOptimizer(self.backtester, list(parameter_spaces.keys()))
            best_params = optimizer.optimize_portfolio(parameter_spaces, n_trials=50)
            
            # Apply best parameters
            for alpha_name, params in best_params.items():
                alpha = self.backtester.alpha_strategies[alpha_name]
                alpha.config.update(params)
            
            # In-sample performance
            self.logger.info("Running in-sample backtest...")
            is_results = await self.backtester.run_backtest(is_start, is_end)
            self.is_curves.append(is_results.get('equity_curve', pd.Series()))
            
            # Out-of-sample performance
            self.logger.info("Running out-of-sample backtest...")
            oos_results = await self.backtester.run_backtest(oos_start, oos_end)
            self.oos_curves.append(oos_results.get('equity_curve', pd.Series()))
            
            window_result = {
                'window': window_number,
                'in_sample_period': (is_start, is_end),
                'out_of_sample_period': (oos_start, oos_end),
                'best_params': best_params,
                'in_sample_sharpe': is_results.get('sharpe_ratio', 0),
                'out_of_sample_sharpe': oos_results.get('sharpe_ratio', 0),
                'in_sample_return': is_results.get('total_return', 0),
                'out_of_sample_return': oos_results.get('total_return', 0),
                'performance_decay': oos_results.get('sharpe_ratio', 0) - is_results.get('sharpe_ratio', 0)
            }
            
            all_results.append(window_result)
            self.window_results.append(window_result)
            
            self.logger.info(f"Window {window_number} completed:")
            self.logger.info(f"  IS Sharpe: {window_result['in_sample_sharpe']:.4f}")
            self.logger.info(f"  OOS Sharpe: {window_result['out_of_sample_sharpe']:.4f}")
            self.logger.info(f"  Decay: {window_result['performance_decay']:.4f}")
            
            current_date = oos_start
            window_number += 1
        
        return self._analyze_wfo_results(all_results)
    
    def _analyze_wfo_results(self, results: List[Dict]) -> Dict:
        """Analyze WFO results"""
        is_sharpes = [r['in_sample_sharpe'] for r in results]
        oos_sharpes = [r['out_of_sample_sharpe'] for r in results]
        decays = [r['performance_decay'] for r in results]
        
        # Calculate statistics
        avg_is_sharpe = np.mean(is_sharpes)
        avg_oos_sharpe = np.mean(oos_sharpes)
        avg_decay = np.mean(decays)
        decay_std = np.std(decays)
        
        # Count positive windows (minimal decay)
        positive_windows = len([d for d in decays if d > -0.1])
        total_windows = len(decays)
        robustness_ratio = positive_windows / total_windows
        
        # Calculate consistency
        consistency = np.corrcoef(is_sharpes, oos_sharpes)[0, 1] if len(is_sharpes) > 1 else 0
        
        analysis = {
            'average_in_sample_sharpe': avg_is_sharpe,
            'average_out_of_sample_sharpe': avg_oos_sharpe,
            'average_decay': avg_decay,
            'decay_std': decay_std,
            'positive_windows': positive_windows,
            'total_windows': total_windows,
            'robustness_ratio': robustness_ratio,
            'consistency_correlation': consistency,
            'performance_summary': self._generate_performance_summary(results)
        }
        
        self.logger.info("WFO Analysis Results:")
        self.logger.info(f"  Avg IS Sharpe: {avg_is_sharpe:.4f}")
        self.logger.info(f"  Avg OOS Sharpe: {avg_oos_sharpe:.4f}")
        self.logger.info(f"  Robustness Ratio: {robustness_ratio:.2%}")
        self.logger.info(f"  Consistency: {consistency:.4f}")
        
        return analysis
    
    def _generate_performance_summary(self, results: List[Dict]) -> Dict:
        """Generate performance summary across all windows"""
        if not results:
            return {}
        
        # Best performing window
        best_window = max(results, key=lambda x: x['out_of_sample_sharpe'])
        worst_window = min(results, key=lambda x: x['out_of_sample_sharpe'])
        
        # Parameter stability analysis
        param_stability = self._analyze_parameter_stability(results)
        
        return {
            'best_window': {
                'window': best_window['window'],
                'oos_sharpe': best_window['out_of_sample_sharpe'],
                'period': best_window['out_of_sample_period']
            },
            'worst_window': {
                'window': worst_window['window'],
                'oos_sharpe': worst_window['out_of_sample_sharpe'],
                'period': worst_window['out_of_sample_period']
            },
            'parameter_stability': param_stability,
            'recommendation': self._generate_wfo_recommendation(results)
        }
    
    def _analyze_parameter_stability(self, results: List[Dict]) -> Dict:
        """Analyze stability of optimized parameters across windows"""
        if not results or 'best_params' not in results[0]:
            return {}
        
        # Get all alpha names from first result
        alpha_names = list(results[0]['best_params'].keys())
        param_stability = {}
        
        for alpha_name in alpha_names:
            alpha_params = {}
            
            # Collect all parameter values for this alpha across windows
            for window in results:
                if alpha_name in window['best_params']:
                    for param_name, param_value in window['best_params'][alpha_name].items():
                        if param_name not in alpha_params:
                            alpha_params[param_name] = []
                        alpha_params[param_name].append(param_value)
            
            # Calculate stability metrics for each parameter
            param_metrics = {}
            for param_name, values in alpha_params.items():
                if len(values) > 1:
                    param_metrics[param_name] = {
                        'mean': np.mean(values),
                        'std': np.std(values),
                        'cv': np.std(values) / np.mean(values) if np.mean(values) != 0 else 0,  # Coefficient of variation
                        'min': min(values),
                        'max': max(values),
                        'stability': 'High' if np.std(values) / np.mean(values) < 0.1 else 'Medium' if np.std(values) / np.mean(values) < 0.3 else 'Low'
                    }
            
            param_stability[alpha_name] = param_metrics
        
        return param_stability
    
    def _generate_wfo_recommendation(self, results: List[Dict]) -> str:
        """Generate recommendation based on WFO results"""
        if not results:
            return "Insufficient data for recommendation"
        
        robustness_ratio = len([r for r in results if r['performance_decay'] > -0.1]) / len(results)
        avg_decay = np.mean([r['performance_decay'] for r in results])
        
        if robustness_ratio >= 0.8 and avg_decay > -0.05:
            return "STRONG - Strategy shows excellent robustness and minimal performance decay"
        elif robustness_ratio >= 0.6 and avg_decay > -0.1:
            return "GOOD - Strategy shows good robustness with acceptable performance decay"
        elif robustness_ratio >= 0.4:
            return "MODERATE - Strategy shows moderate robustness, consider parameter stabilization"
        else:
            return "WEAK - Strategy shows poor robustness, significant performance decay observed"
    
    def plot_wfo_curves(self, output_file: str = 'reports/wfo_curves.png'):
        """Plot in-sample vs out-of-sample equity curves"""
        if not self.is_curves or not self.oos_curves:
            self.logger.warning("No WFO curves to plot")
            return
        
        plt.figure(figsize=(12, 10))
        
        # Plot 2x2 grid
        for i, (is_curve, oos_curve) in enumerate(zip(self.is_curves, self.oos_curves)):
            if is_curve.empty or oos_curve.empty:
                continue
            
            # Normalize curves to start at 1
            is_normalized = (1 + is_curve).cumprod()
            oos_normalized = (1 + oos_curve).cumprod()
            
            plt.subplot(2, 2, min(i+1, 4))  # Max 4 subplots
            plt.plot(is_normalized.index, is_normalized.values, 
                    label='In-Sample', linewidth=2, alpha=0.8)
            plt.plot(oos_normalized.index, oos_normalized.values,
                    label='Out-of-Sample', linewidth=2, alpha=0.8)
            
            plt.title(f'WFO Window {i+1}')
            plt.legend()
            plt.ylabel('Normalized Value')
            plt.grid(True, alpha=0.3)
            
            # Only show x labels for bottom plots
            if i >= 2:
                plt.xlabel('Date')
        
        plt.tight_layout()
        plt.savefig(output_file, dpi=300, bbox_inches='tight')
        plt.close()
        
        self.logger.info(f"WFO curves saved to {output_file}")
    
    def generate_wfo_report(self, output_file: str = 'reports/wfo_report.json'):
        """Generate comprehensive WFO report"""
        import json
        
        report = {
            'wfo_parameters': {
                'optimization_window_days': self.optimization_window,
                'testing_window_days': self.testing_window,
                'total_windows': len(self.window_results)
            },
            'window_results': self.window_results,
            'summary_statistics': self._analyze_wfo_results(self.window_results),
            'parameter_analysis': self._analyze_parameter_stability(self.window_results),
            'recommendations': self._generate_detailed_recommendations()
        }
        
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        self.logger.info(f"WFO report saved to {output_file}")
    
    def _generate_detailed_recommendations(self) -> List[str]:
        """Generate detailed recommendations based on WFO analysis"""
        recommendations = []
        
        if not self.window_results:
            return ["No WFO results available for analysis"]
        
        analysis = self._analyze_wfo_results(self.window_results)
        param_stability = self._analyze_parameter_stability(self.window_results)
        
        # Robustness recommendations
        robustness = analysis['robustness_ratio']
        if robustness < 0.5:
            recommendations.append("Consider strategy redesign - low robustness indicates potential overfitting")
        elif robustness < 0.7:
            recommendations.append("Implement parameter stabilization techniques to improve robustness")
        else:
            recommendations.append("Strategy shows good robustness - proceed with confidence")
        
        # Parameter stability recommendations
        for alpha_name, params in param_stability.items():
            for param_name, metrics in params.items():
                stability = metrics.get('stability', 'Unknown')
                if stability == 'Low':
                    recommendations.append(f"{alpha_name}.{param_name}: High parameter variability detected - consider fixing this parameter")
        
        # Performance decay recommendations
        avg_decay = analysis['average_decay']
        if avg_decay < -0.15:
            recommendations.append("Significant performance decay observed - strategy may not be adaptive enough")
        elif avg_decay < -0.05:
            recommendations.append("Moderate performance decay - consider shorter re-optimization periods")
        
        return recommendations