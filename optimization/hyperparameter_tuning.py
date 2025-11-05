import optuna
from optuna import Trial
import numpy as np
from typing import Dict, List, Tuple, Any
import logging
from datetime import datetime
import asyncio

class HyperparameterOptimizer:
    """Hyperparameter tuning using Optuna"""
    
    def __init__(self, backtester, alpha_names: List[str]):
        self.backtester = backtester
        self.alpha_names = alpha_names
        self.logger = logging.getLogger(__name__)
        self.study = None
        self.best_params = {}
    
    def optimize_alpha(self, alpha_name: str, 
                      parameter_space: Dict,
                      n_trials: int = 100) -> Dict:
        """Optimize parameters for a specific alpha"""
        
        def objective(trial: Trial) -> float:
            # Suggest parameters
            params = {}
            for param_name, param_config in parameter_space.items():
                if param_config['type'] == 'categorical':
                    params[param_name] = trial.suggest_categorical(
                        param_name, param_config['values']
                    )
                elif param_config['type'] == 'int':
                    params[param_name] = trial.suggest_int(
                        param_name, 
                        param_config['low'], 
                        param_config['high']
                    )
                elif param_config['type'] == 'float':
                    params[param_name] = trial.suggest_float(
                        param_name,
                        param_config['low'],
                        param_config['high']
                    )
            
            # Update alpha parameters
            alpha = self.backtester.alpha_strategies[alpha_name]
            original_params = alpha.config.copy()
            alpha.config.update(params)
            
            try:
                # Run backtest with new parameters
                results = asyncio.run(self.backtester.run_backtest(
                    start_date=datetime(2023, 1, 1),
                    end_date=datetime(2023, 6, 30),
                    initial_capital=1000000
                ))
                
                # Use Sharpe ratio as objective
                sharpe = results.get('sharpe_ratio', 0)
                
                # Also consider other metrics as constraints
                max_drawdown = results.get('max_drawdown', 0)
                total_trades = results.get('total_trades', 0)
                
                # Penalize excessive drawdown
                if max_drawdown < -0.1:  # More than 10% drawdown
                    sharpe *= 0.5
                
                # Penalize too few trades
                if total_trades < 10:
                    sharpe *= 0.7
                
                return sharpe
                
            except Exception as e:
                self.logger.error(f"Trial failed: {e}")
                return -np.inf
            
            finally:
                # Restore original parameters
                alpha.config = original_params
        
        # Create study
        study = optuna.create_study(
            direction='maximize',
            sampler=optuna.samplers.TPESampler(),
            pruner=optuna.pruners.HyperbandPruner()
        )
        
        study.optimize(objective, n_trials=n_trials)
        
        self.study = study
        self.best_params[alpha_name] = study.best_params
        
        self.logger.info(f"✅ Optimization completed for {alpha_name}")
        self.logger.info(f"Best parameters: {study.best_params}")
        self.logger.info(f"Best Sharpe ratio: {study.best_value:.4f}")
        
        return study.best_params
    
    def optimize_portfolio(self, parameter_spaces: Dict, 
                          n_trials: int = 200) -> Dict:
        """Optimize multiple alphas simultaneously (portfolio optimization)"""
        
        def objective(trial: Trial) -> float:
            all_params = {}
            
            # Suggest parameters for each alpha
            for alpha_name, param_space in parameter_spaces.items():
                alpha_params = {}
                for param_name, param_config in param_space.items():
                    if param_config['type'] == 'categorical':
                        alpha_params[param_name] = trial.suggest_categorical(
                            f"{alpha_name}_{param_name}", 
                            param_config['values']
                        )
                    elif param_config['type'] == 'int':
                        alpha_params[param_name] = trial.suggest_int(
                            f"{alpha_name}_{param_name}",
                            param_config['low'],
                            param_config['high']
                        )
                    elif param_config['type'] == 'float':
                        alpha_params[param_name] = trial.suggest_float(
                            f"{alpha_name}_{param_name}",
                            param_config['low'],
                            param_config['high']
                        )
                
                all_params[alpha_name] = alpha_params
            
            # Update all alpha parameters
            original_params = {}
            for alpha_name, params in all_params.items():
                alpha = self.backtester.alpha_strategies[alpha_name]
                original_params[alpha_name] = alpha.config.copy()
                alpha.config.update(params)
            
            try:
                # Run portfolio backtest
                results = asyncio.run(self.backtester.run_backtest(
                    start_date=datetime(2023, 1, 1),
                    end_date=datetime(2023, 6, 30),
                    initial_capital=1000000
                ))
                
                # Use portfolio Sharpe ratio as objective
                sharpe = results.get('sharpe_ratio', 0)
                
                # Consider correlation between alphas
                alpha_correlations = self.backtester.calculate_alpha_correlations()
                avg_correlation = self._calculate_avg_correlation(alpha_correlations)
                
                # Reward diversification (lower correlation)
                diversification_bonus = 1.0 + (1.0 - avg_correlation) * 0.2
                sharpe *= diversification_bonus
                
                # Penalize excessive drawdown
                max_drawdown = results.get('max_drawdown', 0)
                if max_drawdown < -0.15:  # More than 15% drawdown
                    sharpe *= 0.3
                elif max_drawdown < -0.1:  # More than 10% drawdown
                    sharpe *= 0.7
                
                return sharpe
                
            except Exception as e:
                self.logger.error(f"Portfolio trial failed: {e}")
                return -np.inf
            
            finally:
                # Restore original parameters
                for alpha_name, params in original_params.items():
                    self.backtester.alpha_strategies[alpha_name].config = params
        
        study = optuna.create_study(
            direction='maximize',
            sampler=optuna.samplers.TPESampler(),
            pruner=optuna.pruners.HyperbandPruner()
        )
        
        study.optimize(objective, n_trials=n_trials)
        
        self.study = study
        
        # Extract best parameters for each alpha
        best_params = {}
        for alpha_name in parameter_spaces.keys():
            alpha_params = {}
            for param_name in parameter_spaces[alpha_name].keys():
                full_param_name = f"{alpha_name}_{param_name}"
                if full_param_name in study.best_params:
                    alpha_params[param_name] = study.best_params[full_param_name]
            best_params[alpha_name] = alpha_params
        
        self.best_params = best_params
        
        self.logger.info("✅ Portfolio optimization completed")
        self.logger.info(f"Best parameters: {best_params}")
        self.logger.info(f"Best Sharpe ratio: {study.best_value:.4f}")
        
        return best_params
    
    def _calculate_avg_correlation(self, correlation_matrix) -> float:
        """Calculate average correlation from correlation matrix"""
        if correlation_matrix.empty:
            return 0.0
        
        # Get upper triangle without diagonal
        corr_values = correlation_matrix.where(
            np.triu(np.ones(correlation_matrix.shape), k=1).astype(bool)
        ).stack().values
        
        if len(corr_values) == 0:
            return 0.0
        
        return np.mean(np.abs(corr_values))
    
    def get_optimization_report(self) -> Dict:
        """Generate optimization report"""
        if self.study is None:
            return {"error": "No optimization study available"}
        
        trials = self.study.trials
        completed_trials = [t for t in trials if t.state == optuna.trial.TrialState.COMPLETE]
        
        report = {
            "optimization_summary": {
                "total_trials": len(trials),
                "completed_trials": len(completed_trials),
                "best_value": self.study.best_value,
                "best_params": self.best_params
            },
            "parameter_importance": self._calculate_parameter_importance(),
            "convergence_analysis": self._analyze_convergence(),
            "recommendations": self._generate_recommendations()
        }
        
        return report
    
    def _calculate_parameter_importance(self) -> Dict:
        """Calculate parameter importance using Optuna"""
        if self.study is None:
            return {}
        
        try:
            importance = optuna.importance.get_param_importances(self.study)
            return importance
        except Exception as e:
            self.logger.warning(f"Could not calculate parameter importance: {e}")
            return {}
    
    def _analyze_convergence(self) -> Dict:
        """Analyze optimization convergence"""
        if self.study is None:
            return {}
        
        trials = [t for t in self.study.trials if t.state == optuna.trial.TrialState.COMPLETE]
        
        if len(trials) < 2:
            return {"status": "Insufficient trials for convergence analysis"}
        
        values = [t.value for t in trials]
        best_values = [max(values[:i+1]) for i in range(len(values))]
        
        # Check if improvement has stalled
        recent_improvement = best_values[-1] - best_values[-min(10, len(best_values))]
        improvement_ratio = recent_improvement / abs(best_values[-1]) if best_values[-1] != 0 else 0
        
        convergence_status = "Converged" if improvement_ratio < 0.01 else "Improving"
        
        return {
            "status": convergence_status,
            "final_value": best_values[-1],
            "total_improvement": best_values[-1] - best_values[0],
            "recent_improvement": recent_improvement,
            "improvement_ratio": improvement_ratio
        }
    
    def _generate_recommendations(self) -> List[str]:
        """Generate recommendations based on optimization results"""
        recommendations = []
        
        if self.study is None:
            return recommendations
        
        best_value = self.study.best_value
        
        if best_value < 0:
            recommendations.append("Consider revising strategy logic - negative Sharpe ratio indicates poor performance")
        elif best_value < 0.5:
            recommendations.append("Strategy shows marginal performance - consider additional feature engineering")
        elif best_value < 1.0:
            recommendations.append("Good performance achieved - ready for walk-forward validation")
        else:
            recommendations.append("Excellent performance - proceed to live trading with caution")
        
        # Parameter-specific recommendations
        for alpha_name, params in self.best_params.items():
            if 'lookback' in params:
                lookback = params['lookback']
                if lookback < 20:
                    recommendations.append(f"{alpha_name}: Short lookback may lead to overfitting")
                elif lookback > 200:
                    recommendations.append(f"{alpha_name}: Long lookback may miss recent market changes")
        
        return recommendations