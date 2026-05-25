"""CP-SAT 求解器包装类

封装 CpSatEngine 和 OR-Tools CpSolver，提供统一的求解接口。
"""
from typing import List, Dict, Optional, Tuple
from ortools.sat.python import cp_model

from .cp_sat_engine import CpSatEngine
from .models import Nurse, Shift


class CpSolverResponse:
    """求解器响应"""

    def __init__(
        self,
        status: str,
        solver_response: Optional[cp_model.CpSolverResponse],
        solution: Optional[Dict[Tuple[int, int], bool]],
        objective_value: Optional[int]
    ):
        """
        Args:
            status: 求解状态 (OPTIMAL/FEASIBLE/INFEASIBLE/TIMEOUT/UNKNOWN)
            solver_response: OR-Tools 原始响应
            solution: 解字典 {(nurse_idx, shift_idx): bool}
            objective_value: 目标函数值
        """
        self.status = status
        self.solver_response = solver_response
        self.solution = solution
        self.objective_value = objective_value

    def is_optimal(self) -> bool:
        return self.status == "OPTIMAL"

    def is_feasible(self) -> bool:
        return self.status in ("FEASIBLE", "OPTIMAL")

    def has_solution(self) -> bool:
        return self.solution is not None


class CpSolver:
    """CP-SAT 求解器包装类

    提供友好的求解接口，支持超时控制和统计信息。
    """

    def __init__(self, engine: CpSatEngine):
        """初始化求解器

        Args:
            engine: CP-SAT 约束建模引擎
        """
        self.engine = engine
        self.model = engine.get_model()
        self.solver: Optional[cp_model.CpSolver] = None
        self.response: Optional[CpSolverResponse] = None
        self._solution: Optional[Dict[Tuple[int, int], bool]] = None

    def solve(self, max_seconds: int = 30) -> CpSolverResponse:
        """执行求解

        Args:
            max_seconds: 最大求解时间（秒）

        Returns:
            CpSolverResponse: 求解响应
        """
        self.solver = cp_model.CpSolver()
        self.solver.parameters.max_time_in_seconds = max_seconds
        self.solver.parameters.num_search_workers = 4

        # 执行求解
        status = self.solver.Solve(self.model)

        # 解析状态
        status_map = {
            cp_model.OPTIMAL: "OPTIMAL",
            cp_model.FEASIBLE: "FEASIBLE",
            cp_model.INFEASIBLE: "INFEASIBLE",
            cp_model.MODEL_INVALID: "MODEL_INVALID",
            cp_model.UNKNOWN: "UNKNOWN",
        }
        status_str = status_map.get(status, "UNKNOWN")

        # 如果有解，提取解
        solution = None
        objective_value = None
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            solution = self._extract_solution()
            if self.solver.ObjectiveValue():
                objective_value = int(self.solver.ObjectiveValue())

        self.response = CpSolverResponse(
            status=status_str,
            solver_response=status,
            solution=solution,
            objective_value=objective_value
        )
        self._solution = solution
        return self.response

    def _extract_solution(self) -> Dict[Tuple[int, int], bool]:
        """从求解器响应中提取解

        Returns:
            解字典 {(nurse_idx, shift_idx): bool}
        """
        solution: Dict[Tuple[int, int], bool] = {}
        for (nurse_idx, shift_idx), var in self.engine.get_all_variables().items():
            solution[(nurse_idx, shift_idx)] = bool(self.solver.Value(var))
        return solution

    def get_solution(self) -> Optional[Dict[Tuple[int, int], bool]]:
        """获取求解解

        Returns:
            解字典 {(nurse_idx, shift_idx): bool}，无解时返回 None
        """
        return self._solution

    def get_nurse_schedule(self, nurse_id: int) -> List[Shift]:
        """获取某护士的排班列表

        Args:
            nurse_id: 护士索引

        Returns:
            该护士被分配到的班次列表
        """
        if self._solution is None:
            return []

        schedule = []
        for shift_idx in range(self.engine.shift_count):
            if self._solution.get((nurse_id, shift_idx), False):
                shift = self.engine.get_shift_by_index(shift_idx)
                schedule.append(shift)
        return schedule

    def get_shift_assignments(self, shift: Shift) -> List[Nurse]:
        """获取某班次被分配的护士列表

        Args:
            shift: 班次对象

        Returns:
            被分配到该班次的护士列表
        """
        if self._solution is None:
            return []

        # 找到班次索引
        shift_idx = None
        for idx, s in enumerate(self.engine.shifts):
            if s == shift:
                shift_idx = idx
                break
        if shift_idx is None:
            return []

        assignments = []
        for nurse_idx in range(self.engine.nurse_count):
            if self._solution.get((nurse_idx, shift_idx), False):
                nurse = self.engine.get_nurse_by_index(nurse_idx)
                assignments.append(nurse)
        return assignments

    def get_statistics(self) -> Dict[str, any]:
        """获取求解统计信息

        Returns:
            统计信息字典
        """
        if self._solution is None or self.response is None:
            return {
                "status": self.response.status if self.response else "UNKNOWN",
                "has_solution": False
            }

        # 统计总班次数
        total_assignments = sum(1 for v in self._solution.values() if v)

        # 统计每名护士的班次数
        nurse_shift_counts = {}
        for nurse_idx in range(self.engine.nurse_count):
            count = sum(
                1 for shift_idx in range(self.engine.shift_count)
                if self._solution.get((nurse_idx, shift_idx), False)
            )
            nurse = self.engine.get_nurse_by_index(nurse_idx)
            nurse_shift_counts[nurse.name] = count

        # 统计每种班次的班次数
        shift_type_counts = {"EARLY": 0, "MIDDLE": 0, "LATE": 0, "NIGHT": 0}
        shift_type_names = {0: "EARLY", 1: "MIDDLE", 2: "LATE", 3: "NIGHT"}
        for (nurse_idx, shift_idx), assigned in self._solution.items():
            if assigned:
                shift = self.engine.get_shift_by_index(shift_idx)
                shift_type_key = shift_type_names.get(shift.shift_type, shift.shift_type)
                shift_type_counts[shift_type_key] += 1

        # 统计夜班分布
        night_shifts_per_nurse = {}
        for nurse_idx in range(self.engine.nurse_count):
            count = sum(
                1 for shift_idx in range(self.engine.shift_count)
                if self._solution.get((nurse_idx, shift_idx), False)
                and self.engine.get_shift_by_index(shift_idx).shift_type == 3  # NIGHT = 3
            )
            nurse = self.engine.get_nurse_by_index(nurse_idx)
            night_shifts_per_nurse[nurse.name] = count

        # 计算满足偏好率
        preference_satisfied = 0
        preference_total = 0
        for nurse_idx, nurse in enumerate(self.engine.nurses):
            if not nurse.preferences:
                continue
            for shift_idx in range(self.engine.shift_count):
                if self._solution.get((nurse_idx, shift_idx), False):
                    shift = self.engine.get_shift_by_index(shift_idx)
                    preference_total += 1
                    shift_type_key = shift.shift_type  # shift_type is already an int
                    if shift_type_key in nurse.preferences:
                        preference_satisfied += 1

        preference_rate = (
            preference_satisfied / preference_total * 100
            if preference_total > 0 else 100.0
        )

        return {
            "status": self.response.status,
            "has_solution": True,
            "total_assignments": total_assignments,
            "nurse_shift_counts": nurse_shift_counts,
            "shift_type_counts": shift_type_counts,
            "night_shifts_per_nurse": night_shifts_per_nurse,
            "preference_satisfaction_rate": round(preference_rate, 1),
            "objective_value": self.response.objective_value
        }