"""求解结果敏感性分析模块

分析约束放松程度对求解时间和解质量的影响。
"""
from typing import Dict, List, Tuple, Any, Optional
from ortools.sat.python import cp_model

from .cp_sat_engine import CpSatEngine
from .solver import CpSolver, CpSolverResponse
from .models import SchedulingConstraints


class SensitivityAnalyzer:
    """敏感性分析器

    分析「如果某约束稍微放松（如夜班上限+1），求解时间/解质量会如何变化」。
    """

    def __init__(self, engine: CpSatEngine):
        """初始化敏感性分析器

        Args:
            engine: CP-SAT 引擎
        """
        self.engine = engine
        self.base_constraints = engine.constraints

    def analyze_constraint_relaxation(
        self,
        constraint_name: str,
        relaxation_range: range,
        max_seconds: int = 30
    ) -> Dict[str, List[Dict[str, Any]]]:
        """分析约束放松对求解的影响

        Args:
            constraint_name: 约束名称，如 "max_night_shifts_per_week"
            relaxation_range: 放松程度范围，如 range(1, 5) 表示从+1到+4
            max_seconds: 最大求解时间

        Returns:
            分析结果字典，格式：
            {
                "constraint_name": "max_night_shifts_per_week",
                "results": [
                    {"relaxation": 1, "objective_value": 150, "solve_time": 2.5, "status": "OPTIMAL"},
                    {"relaxation": 2, "objective_value": 120, "solve_time": 1.8, "status": "OPTIMAL"},
                    ...
                ]
            }
        """
        results = []

        # 获取当前约束值
        base_value = getattr(self.base_constraints, constraint_name, None)
        if base_value is None:
            return {"constraint_name": constraint_name, "results": [], "error": f"Unknown constraint: {constraint_name}"}

        for relaxation in relaxation_range:
            # 创建放松后的约束副本
            relaxed_constraints = self._create_relaxed_constraints(constraint_name, base_value, relaxation)

            # 使用放松后的约束创建新引擎
            relaxed_engine = CpSatEngine(
                self.engine.nurses,
                self.engine.shifts,
                relaxed_constraints
            )

            # 复制基础约束（不包括要分析的约束）
            self._copy_base_constraints(relaxed_engine, constraint_name)

            # 求解
            solver = CpSolver(relaxed_engine)
            response = solver.solve(max_seconds=max_seconds)

            # 记录结果
            result = {
                "relaxation": relaxation,
                "objective_value": response.objective_value if response.objective_value else None,
                "solve_time": solver.solver.WallTime() if solver.solver else None,
                "status": response.status,
                "has_solution": response.has_solution()
            }
            results.append(result)

        return {
            "constraint_name": constraint_name,
            "base_value": base_value,
            "results": results
        }

    def _create_relaxed_constraints(
        self,
        constraint_name: str,
        base_value: int,
        relaxation: int
    ) -> SchedulingConstraints:
        """创建放松后的约束配置

        Args:
            constraint_name: 约束名称
            base_value: 基础值
            relaxation: 放松程度

        Returns:
            新的约束配置对象
        """
        import copy
        relaxed = copy.deepcopy(self.base_constraints)

        # 根据约束类型调整值
        if "max_night" in constraint_name.lower():
            relaxed.max_night_shifts_per_week = base_value + relaxation
        elif "max_consecutive" in constraint_name.lower():
            relaxed.max_consecutive_days = base_value + relaxation
        elif "max_seniority" in constraint_name.lower():
            relaxed.max_seniority_gap = base_value + relaxation
        elif "holiday_rotation" in constraint_name.lower():
            relaxed.holiday_rotation_years = base_value + relaxation
        elif "max_shifts" in constraint_name.lower():
            relaxed.max_shifts_per_week = base_value + relaxation
        elif "min_shifts" in constraint_name.lower():
            # min_shifts 放松意味着降低下限，所以用负值
            relaxed.min_shifts_per_week = max(0, base_value - relaxation)
        else:
            # 通用处理：假设是可加的松弛
            setattr(relaxed, constraint_name, base_value + relaxation)

        return relaxed

    def _copy_base_constraints(self, target_engine: CpSatEngine, exclude_constraint: str) -> None:
        """复制基础约束到目标引擎

        Args:
            target_engine: 目标引擎
            exclude_constraint: 要排除的约束名称
        """
        # 添加年资公平约束
        if exclude_constraint != "max_seniority_gap":
            target_engine.seniority_fairness_constraint(
                max_gap=target_engine.constraints.max_seniority_gap
            )

        # 添加偏好软约束
        target_engine.preference_soft_constraint(penalty_weight=1)

        # 添加节假日轮转约束（但不包含历史约束）
        if exclude_constraint != "holiday_rotation_years":
            target_engine.holiday_rotation_constraint()

    def print_sensitivity_report(self, analysis_result: Dict) -> None:
        """打印敏感性分析报告

        Args:
            analysis_result: analyze_constraint_relaxation 的返回值
        """
        if "error" in analysis_result:
            print(f"错误: {analysis_result['error']}")
            return

        print("\n" + "=" * 70)
        print(f"敏感性分析报告: {analysis_result['constraint_name']}")
        print("=" * 70)
        print(f"基础值: {analysis_result['base_value']}")
        print("-" * 70)
        print(f"{'放松程度':>10} | {'目标函数值':>12} | {'求解时间(秒)':>14} | {'状态':>10}")
        print("-" * 70)

        for result in analysis_result["results"]:
            obj_val = str(result.get("objective_value", "N/A"))
            solve_time = f"{result.get('solve_time', 0):.2f}" if result.get('solve_time') else "N/A"
            status = result.get("status", "UNKNOWN")
            relaxation = result.get("relaxation", 0)

            print(f"{'+' + str(relaxation):>10} | {obj_val:>12} | {solve_time:>14} | {status:>10}")

        print("-" * 70)

        # 分析趋势
        results = analysis_result["results"]
        if len(results) >= 2:
            # 检查目标函数值趋势
            obj_values = [r.get("objective_value") for r in results if r.get("objective_value") is not None]
            if obj_values:
                if obj_values[-1] < obj_values[0]:
                    print("趋势: 放松约束 → 目标函数值降低（解质量改善）")
                elif obj_values[-1] > obj_values[0]:
                    print("趋势: 放松约束 → 目标函数值升高（解质量下降）")
                else:
                    print("趋势: 放松约束对目标函数值影响不大")

            # 检查求解时间趋势
            solve_times = [r.get("solve_time") for r in results if r.get("solve_time") is not None]
            if solve_times:
                if solve_times[-1] < solve_times[0]:
                    print("趋势: 放松约束 → 求解时间缩短")
                elif solve_times[-1] > solve_times[0]:
                    print("趋势: 放松约束 → 求解时间延长")
                else:
                    print("趋势: 放松约束对求解时间影响不大")