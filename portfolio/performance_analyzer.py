import pandas as pd
import numpy as np
import quantstats as qs
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
import logging
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

class PerformanceAnalyzer:
    """Comprehensive performance analysis and reporting"""
    
    def __init__(self, portfolio_manager):
        self.portfolio_manager = portfolio_manager
        self.logger = logging.getLogger(__name__)
        
    def generate_comprehensive_report(self) -> Dict:
        """Generate comprehensive performance report"""
        report = {
            "summary_metrics": self._calculate_summary_metrics(),
            "alpha_performance": self._analyze_alpha_performance(),
            "risk_analysis": self._analyze_risk_metrics(),
            "attribution_analysis": self._perform_attribution_analysis(),
            "correlation_analysis": self._analyze_correlations(),
            "regime_analysis": self._analyze_market_regimes(),
            "recommendations": self._generate_recommendations()
        }
        
        return report
    
    def _calculate_summary_metrics(self) -> Dict:
        """Calculate comprehensive performance metrics"""
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        performance = self.portfolio_manager.calculate_performance_metrics()
        
        # Calculate additional metrics
        returns_series = self._get_returns_series()
        
        if len(returns_series) > 1:
            # Basic metrics
            total_return = performance.get('total_return', 0)
            sharpe = performance.get('sharpe_ratio', 0)
            max_dd = performance.get('max_drawdown', 0)
            volatility = performance.get('volatility', 0)
            
            # Advanced metrics
            sortino = self._calculate_sortino_ratio(returns_series)
            calmar = self._calculate_calmar_ratio(total_return, max_dd)
            omega = self._calculate_omega_ratio(returns_series)
            var_95 = self._calculate_var(returns_series, 0.95)
            cvar_95 = self._calculate_cvar(returns_series, 0.95)
            
            # Win/loss analysis
            win_rate = performance.get('win_rate', 0)
            profit_factor = self._calculate_profit_factor(returns_series)
            avg_win_loss_ratio = self._calculate_avg_win_loss_ratio(returns_series)
            
            # Statistical tests
            normality_test = self._test_normality(returns_series)
            stationarity_test = self._test_stationarity(returns_series)
            
        else:
            # Default values if insufficient data
            total_return, sharpe, max_dd, volatility = 0, 0, 0, 0
            sortino, calmar, omega, var_95, cvar_95 = 0, 0, 0, 0, 0
            win_rate, profit_factor, avg_win_loss_ratio = 0, 0, 0
            normality_test = {"p_value": 0, "is_normal": False}
            stationarity_test = {"p_value": 0, "is_stationary": False}
        
        return {
            "portfolio_value": portfolio_value,
            "total_return": total_return,
            "annualized_return": self._annualize_return(total_return, len(returns_series)),
            "sharpe_ratio": sharpe,
            "sortino_ratio": sortino,
            "calmar_ratio": calmar,
            "omega_ratio": omega,
            "volatility": volatility,
            "max_drawdown": max_dd,
            "var_95": var_95,
            "cvar_95": cvar_95,
            "win_rate": win_rate,
            "profit_factor": profit_factor,
            "avg_win_loss_ratio": avg_win_loss_ratio,
            "total_trades": performance.get('total_trades', 0),
            "normality_test": normality_test,
            "stationarity_test": stationarity_test,
            "analysis_period_days": len(returns_series)
        }
    
    def _get_returns_series(self) -> pd.Series:
        """Get portfolio returns series"""
        if not self.portfolio_manager.portfolio_value_history:
            return pd.Series()
        
        values = [entry['value'] for entry in self.portfolio_manager.portfolio_value_history]
        dates = [entry['timestamp'] for entry in self.portfolio_manager.portfolio_value_history]
        
        if len(values) < 2:
            return pd.Series()
        
        returns = []
        for i in range(1, len(values)):
            ret = (values[i] - values[i-1]) / values[i-1]
            returns.append(ret)
        
        return pd.Series(returns, index=dates[1:])
    
    def _calculate_sortino_ratio(self, returns: pd.Series, risk_free_rate: float = 0.02) -> float:
        """Calculate Sortino ratio"""
        if len(returns) < 2:
            return 0.0
        
        excess_returns = returns - (risk_free_rate / 252)
        downside_returns = excess_returns[excess_returns < 0]
        
        if len(downside_returns) == 0:
            return np.mean(excess_returns) * np.sqrt(252)
        
        downside_deviation = np.std(downside_returns)
        if downside_deviation == 0:
            return 0.0
        
        return np.mean(excess_returns) * np.sqrt(252) / downside_deviation
    
    def _calculate_calmar_ratio(self, total_return: float, max_drawdown: float) -> float:
        """Calculate Calmar ratio"""
        if max_drawdown == 0:
            return 0.0
        return total_return / abs(max_drawdown)
    
    def _calculate_omega_ratio(self, returns: pd.Series, threshold: float = 0.0) -> float:
        """Calculate Omega ratio"""
        if len(returns) == 0:
            return 0.0
        
        gains = returns[returns > threshold].sum()
        losses = abs(returns[returns <= threshold].sum())
        
        if losses == 0:
            return float('inf') if gains > 0 else 0.0
        
        return gains / losses
    
    def _calculate_var(self, returns: pd.Series, confidence: float = 0.95) -> float:
        """Calculate Value at Risk"""
        if len(returns) == 0:
            return 0.0
        return np.percentile(returns, (1 - confidence) * 100)
    
    def _calculate_cvar(self, returns: pd.Series, confidence: float = 0.95) -> float:
        """Calculate Conditional Value at Risk"""
        if len(returns) == 0:
            return 0.0
        
        var = self._calculate_var(returns, confidence)
        tail_returns = returns[returns <= var]
        
        if len(tail_returns) == 0:
            return var
        
        return tail_returns.mean()
    
    def _calculate_profit_factor(self, returns: pd.Series) -> float:
        """Calculate profit factor (gross profit / gross loss)"""
        if len(returns) == 0:
            return 0.0
        
        gross_profit = returns[returns > 0].sum()
        gross_loss = abs(returns[returns < 0].sum())
        
        if gross_loss == 0:
            return float('inf') if gross_profit > 0 else 0.0
        
        return gross_profit / gross_loss
    
    def _calculate_avg_win_loss_ratio(self, returns: pd.Series) -> float:
        """Calculate average win/loss ratio"""
        if len(returns) == 0:
            return 0.0
        
        winning_trades = returns[returns > 0]
        losing_trades = returns[returns < 0]
        
        if len(winning_trades) == 0 or len(losing_trades) == 0:
            return 0.0
        
        avg_win = winning_trades.mean()
        avg_loss = abs(losing_trades.mean())
        
        return avg_win / avg_loss
    
    def _annualize_return(self, total_return: float, periods: int) -> float:
        """Annualize return"""
        if periods == 0:
            return 0.0
        return (1 + total_return) ** (252 / periods) - 1
    
    def _test_normality(self, returns: pd.Series) -> Dict:
        """Test returns for normality using Shapiro-Wilk test"""
        if len(returns) < 3:
            return {"p_value": 0, "is_normal": False}
        
        try:
            stat, p_value = stats.shapiro(returns)
            return {
                "p_value": p_value,
                "is_normal": p_value > 0.05,
                "test_statistic": stat
            }
        except:
            return {"p_value": 0, "is_normal": False}
    
    def _test_stationarity(self, returns: pd.Series) -> Dict:
        """Test returns for stationarity using Augmented Dickey-Fuller test"""
        if len(returns) < 4:
            return {"p_value": 0, "is_stationary": False}
        
        try:
            from statsmodels.tsa.stattools import adfuller
            result = adfuller(returns)
            return {
                "p_value": result[1],
                "is_stationary": result[1] < 0.05,
                "test_statistic": result[0]
            }
        except:
            return {"p_value": 0, "is_stationary": False}
    
    def _analyze_alpha_performance(self) -> Dict:
        """Analyze performance of individual alpha strategies"""
        alpha_performance = {}
        
        for alpha_name, alpha in self.portfolio_manager.alpha_strategies.items():
            alpha_state = alpha.get_state()
            performance = alpha_state.get('performance', {})
            
            # Calculate additional alpha-specific metrics
            alpha_returns = self._get_alpha_returns(alpha_name)
            
            if len(alpha_returns) > 1:
                alpha_sharpe = performance.get('sharpe_ratio', 0)
                alpha_max_dd = performance.get('max_drawdown', 0)
                information_ratio = self._calculate_information_ratio(alpha_returns)
                hit_rate = performance.get('win_rate', 0)
            else:
                alpha_sharpe, alpha_max_dd, information_ratio, hit_rate = 0, 0, 0, 0
            
            alpha_performance[alpha_name] = {
                "total_pnl": performance.get('total_pnl', 0),
                "sharpe_ratio": alpha_sharpe,
                "max_drawdown": alpha_max_dd,
                "information_ratio": information_ratio,
                "hit_rate": hit_rate,
                "total_trades": performance.get('total_trades', 0),
                "current_positions": len(alpha.positions),
                "signals_generated": len(alpha.signals),
                "contribution_to_portfolio": self._calculate_alpha_contribution(alpha_name)
            }
        
        return alpha_performance
    
    def _get_alpha_returns(self, alpha_name: str) -> pd.Series:
        """Get returns series for a specific alpha"""
        # This would track alpha-specific returns
        # For now, return empty series
        return pd.Series()
    
    def _calculate_information_ratio(self, alpha_returns: pd.Series) -> float:
        """Calculate information ratio"""
        if len(alpha_returns) < 2:
            return 0.0
        
        # Assuming benchmark returns are zero for simplicity
        excess_returns = alpha_returns - 0
        tracking_error = np.std(excess_returns)
        
        if tracking_error == 0:
            return 0.0
        
        return np.mean(excess_returns) * np.sqrt(252) / tracking_error
    
    def _calculate_alpha_contribution(self, alpha_name: str) -> float:
        """Calculate alpha's contribution to portfolio performance"""
        # Simplified calculation
        total_pnl = self.portfolio_manager.calculate_performance_metrics().get('total_pnl', 0)
        alpha_pnl = self.portfolio_manager.alpha_strategies[alpha_name].pnl
        
        if total_pnl == 0:
            return 0.0
        
        return alpha_pnl / total_pnl
    
    def _analyze_risk_metrics(self) -> Dict:
        """Comprehensive risk analysis"""
        returns_series = self._get_returns_series()
        
        if len(returns_series) < 2:
            return {}
        
        # Drawdown analysis
        drawdown_analysis = self._analyze_drawdowns(returns_series)
        
        # Tail risk analysis
        tail_risk = self._analyze_tail_risk(returns_series)
        
        # Liquidity analysis
        liquidity_analysis = self._analyze_liquidity()
        
        # Concentration analysis
        concentration_analysis = self._analyze_concentration()
        
        return {
            "drawdown_analysis": drawdown_analysis,
            "tail_risk_analysis": tail_risk,
            "liquidity_analysis": liquidity_analysis,
            "concentration_analysis": concentration_analysis,
            "risk_decomposition": self._decompose_risk()
        }
    
    def _analyze_drawdowns(self, returns: pd.Series) -> Dict:
        """Analyze drawdown characteristics"""
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdowns = (cumulative - running_max) / running_max
        
        return {
            "max_drawdown": drawdowns.min(),
            "avg_drawdown": drawdowns.mean(),
            "drawdown_std": drawdowns.std(),
            "recovery_periods": self._calculate_recovery_periods(drawdowns),
            "drawdown_frequency": len(drawdowns[drawdowns < -0.01]) / len(drawdowns) if len(drawdowns) > 0 else 0
        }
    
    def _calculate_recovery_periods(self, drawdowns: pd.Series) -> List[int]:
        """Calculate recovery periods from drawdowns"""
        # Simplified implementation
        return [5]  # Placeholder
    
    def _analyze_tail_risk(self, returns: pd.Series) -> Dict:
        """Analyze tail risk characteristics"""
        if len(returns) == 0:
            return {}
        
        return {
            "skewness": returns.skew(),
            "kurtosis": returns.kurtosis(),
            "var_95": self._calculate_var(returns, 0.95),
            "var_99": self._calculate_var(returns, 0.99),
            "cvar_95": self._calculate_cvar(returns, 0.95),
            "cvar_99": self._calculate_cvar(returns, 0.99),
            "max_single_day_loss": returns.min(),
            "tail_dependence": self._calculate_tail_dependence(returns)
        }
    
    def _calculate_tail_dependence(self, returns: pd.Series) -> float:
        """Calculate tail dependence coefficient"""
        # Simplified implementation
        if len(returns) == 0:
            return 0.0
        return len(returns[returns < returns.quantile(0.05)]) / len(returns)
    
    def _analyze_liquidity(self) -> Dict:
        """Analyze portfolio liquidity"""
        positions = self.portfolio_manager.positions
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        
        if portfolio_value == 0:
            return {}
        
        # Simplified liquidity analysis
        large_positions = 0
        for symbol, quantity in positions.items():
            position_value = abs(quantity * self.portfolio_manager._get_current_price(symbol))
            if position_value > portfolio_value * 0.05:  # 5% threshold
                large_positions += 1
        
        return {
            "large_positions_count": large_positions,
            "liquidity_score": 1.0 - (large_positions / len(positions)) if len(positions) > 0 else 1.0,
            "turnover_estimate": self._estimate_turnover()
        }
    
    def _estimate_turnover(self) -> float:
        """Estimate portfolio turnover"""
        total_trades = len(self.portfolio_manager.trades)
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        
        if portfolio_value == 0:
            return 0.0
        
        # Simplified turnover calculation
        trade_volume = sum(abs(trade.quantity * trade.price) for trade in self.portfolio_manager.trades[-30:])
        return trade_volume / portfolio_value
    
    def _analyze_concentration(self) -> Dict:
        """Analyze portfolio concentration"""
        positions = self.portfolio_manager.positions
        portfolio_value = self.portfolio_manager.get_portfolio_value()
        
        if portfolio_value == 0:
            return {}
        
        position_values = []
        for symbol, quantity in positions.items():
            current_price = self.portfolio_manager._get_current_price(symbol)
            position_values.append(abs(quantity * current_price))
        
        total_value = sum(position_values)
        if total_value == 0:
            return {}
        
        # Herfindahl-Hirschman Index
        hhi = sum((v / total_value) ** 2 for v in position_values)
        
        # Top positions concentration
        sorted_values = sorted(position_values, reverse=True)
        top_3_concentration = sum(sorted_values[:3]) / total_value if len(sorted_values) >= 3 else 1.0
        top_5_concentration = sum(sorted_values[:5]) / total_value if len(sorted_values) >= 5 else 1.0
        
        return {
            "hhi_index": hhi,
            "top_3_concentration": top_3_concentration,
            "top_5_concentration": top_5_concentration,
            "effective_n": 1 / hhi if hhi > 0 else 0,
            "positions_count": len(positions)
        }
    
    def _decompose_risk(self) -> Dict:
        """Decompose risk by source"""
        # Simplified risk decomposition
        return {
            "market_risk": 0.6,
            "idiosyncratic_risk": 0.3,
            "liquidity_risk": 0.1,
            "currency_risk": 0.0,
            "methodology": "Simplified factor-based decomposition"
        }
    
    def _perform_attribution_analysis(self) -> Dict:
        """Perform performance attribution analysis"""
        # Simplified attribution
        attribution = {}
        
        for alpha_name, alpha in self.portfolio_manager.alpha_strategies.items():
            alpha_pnl = alpha.pnl
            total_pnl = self.portfolio_manager.calculate_performance_metrics().get('total_pnl', 0)
            
            if total_pnl != 0:
                attribution[alpha_name] = {
                    "contribution": alpha_pnl / total_pnl,
                    "contribution_pnl": alpha_pnl,
                    "efficiency": alpha_pnl / len(alpha.trades) if len(alpha.trades) > 0 else 0
                }
        
        return attribution
    
    def _analyze_correlations(self) -> Dict:
        """Analyze correlations between alphas and assets"""
        correlations = {}
        
        # Alpha correlation analysis
        alpha_returns = {}
        for alpha_name in self.portfolio_manager.alpha_strategies.keys():
            # This would require tracking alpha-specific returns
            alpha_returns[alpha_name] = pd.Series([0.01, -0.005, 0.02])  # Placeholder
        
        if alpha_returns:
            alpha_corr_df = pd.DataFrame(alpha_returns).corr()
            correlations["alpha_correlations"] = alpha_corr_df.to_dict()
        
        # Asset correlation analysis
        try:
            symbols = list(self.portfolio_manager.positions.keys())
            if len(symbols) > 1:
                asset_correlations = self.portfolio_manager.data_handler.get_correlation_matrix(
                    symbols, '1day', 30
                )
                correlations["asset_correlations"] = asset_correlations.to_dict()
        except:
            pass
        
        return correlations
    
    def _analyze_market_regimes(self) -> Dict:
        """Analyze performance across different market regimes"""
        # Simplified regime analysis
        returns = self._get_returns_series()
        
        if len(returns) < 10:
            return {}
        
        # Simple volatility regimes
        volatility = returns.rolling(window=10).std().dropna()
        high_vol_periods = volatility > volatility.quantile(0.7)
        low_vol_periods = volatility < volatility.quantile(0.3)
        
        high_vol_performance = returns[high_vol_periods.index].mean() if len(high_vol_periods) > 0 else 0
        low_vol_performance = returns[low_vol_periods.index].mean() if len(low_vol_periods) > 0 else 0
        
        return {
            "high_volatility_performance": high_vol_performance,
            "low_volatility_performance": low_vol_performance,
            "regime_adaptability": abs(high_vol_performance - low_vol_performance),
            "analysis_method": "Volatility-based regime classification"
        }
    
    def _generate_recommendations(self) -> List[str]:
        """Generate performance improvement recommendations"""
        recommendations = []
        metrics = self._calculate_summary_metrics()
        
        # Sharpe ratio recommendations
        if metrics['sharpe_ratio'] < 0.5:
            recommendations.append("Consider strategies to improve risk-adjusted returns (Sharpe ratio)")
        
        # Drawdown recommendations
        if metrics['max_drawdown'] < -0.1:
            recommendations.append("Implement additional drawdown control mechanisms")
        
        # Concentration recommendations
        concentration = self._analyze_concentration()
        if concentration.get('hhi_index', 0) > 0.2:
            recommendations.append("Diversify portfolio to reduce concentration risk")
        
        # Trading frequency recommendations
        if metrics['total_trades'] < 10:
            recommendations.append("Increase trading activity or review signal generation")
        elif metrics['total_trades'] > 1000:
            recommendations.append("Review trading costs - high frequency may impact performance")
        
        # Risk recommendations
        if metrics['var_95'] < -0.05:
            recommendations.append("Reduce portfolio risk - high VaR detected")
        
        return recommendations
    
    def generate_quantstats_report(self, output_file: str = "reports/quantstats_report.html"):
        """Generate comprehensive QuantStats report"""
        returns_series = self._get_returns_series()
        
        if returns_series.empty:
            self.logger.warning("No returns data available for QuantStats report")
            return
        
        try:
            # Generate full QuantStats report
            qs.reports.html(
                returns=returns_series,
                benchmark=returns_series,  # Self-comparison
                output=output_file,
                title='Portfolio Performance Analysis',
                download_filename=output_file
            )
            
            self.logger.info(f"QuantStats report generated: {output_file}")
            
        except Exception as e:
            self.logger.error(f"Failed to generate QuantStats report: {e}")
    
    def plot_performance_charts(self, output_dir: str = "reports"):
        """Generate performance visualization charts"""
        returns_series = self._get_returns_series()
        
        if returns_series.empty:
            return
        
        try:
            # Set style
            plt.style.use('seaborn-v0_8')
            fig, axes = plt.subplots(2, 2, figsize=(15, 12))
            
            # Equity curve
            equity_curve = (1 + returns_series).cumprod()
            axes[0, 0].plot(equity_curve.index, equity_curve.values, linewidth=2)
            axes[0, 0].set_title('Portfolio Equity Curve')
            axes[0, 0].set_ylabel('Cumulative Return')
            axes[0, 0].grid(True, alpha=0.3)
            
            # Drawdown chart
            rolling_max = equity_curve.expanding().max()
            drawdown = (equity_curve - rolling_max) / rolling_max
            axes[0, 1].fill_between(drawdown.index, drawdown.values, 0, alpha=0.3, color='red')
            axes[0, 1].set_title('Portfolio Drawdown')
            axes[0, 1].set_ylabel('Drawdown')
            axes[0, 1].grid(True, alpha=0.3)
            
            # Returns distribution
            axes[1, 0].hist(returns_series.values, bins=50, alpha=0.7, edgecolor='black')
            axes[1, 0].axvline(returns_series.mean(), color='red', linestyle='--', label=f'Mean: {returns_series.mean():.4f}')
            axes[1, 0].set_title('Returns Distribution')
            axes[1, 0].set_xlabel('Daily Returns')
            axes[1, 0].set_ylabel('Frequency')
            axes[1, 0].legend()
            axes[1, 0].grid(True, alpha=0.3)
            
            # Rolling Sharpe ratio
            rolling_sharpe = returns_series.rolling(window=21).mean() / returns_series.rolling(window=21).std() * np.sqrt(252)
            axes[1, 1].plot(rolling_sharpe.index, rolling_sharpe.values, linewidth=2, color='green')
            axes[1, 1].set_title('Rolling Sharpe Ratio (21-day)')
            axes[1, 1].set_ylabel('Sharpe Ratio')
            axes[1, 1].grid(True, alpha=0.3)
            
            plt.tight_layout()
            plt.savefig(f"{output_dir}/performance_charts.png", dpi=300, bbox_inches='tight')
            plt.close()
            
            self.logger.info(f"Performance charts saved to {output_dir}/performance_charts.png")
            
        except Exception as e:
            self.logger.error(f"Failed to generate performance charts: {e}")