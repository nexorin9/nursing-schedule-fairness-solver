"""CP-SAT 约束建模引擎

将护理排班问题建模为 Google OR-Tools CP-SAT 约束规划问题。
"""
from typing import List, Dict, Tuple, Optional
from ortools.sat.python import cp_model

from .models import Nurse, Shift, ShiftType, SchedulingConstraints


class CpSatEngine:
    """CP-SAT 约束建模引擎

    将护士排班问题建模为 CP-SAT 问题，包括：
    - 每位护士每天最多一个班次
    - 每个班次满足必要人手
    - 夜班上限约束
    - 连续上班天数限制
    """

    def __init__(
        self,
        nurses: List[Nurse],
        shifts: List[Shift],
        constraints: SchedulingConstraints
    ):
        """初始化 CP-SAT 引擎

        Args:
            nurses: 护士列表
            shifts: 班次列表
            constraints: 排班约束配置
        """
        self.nurses = nurses
        self.shifts = shifts
        self.constraints = constraints

        # 创建 CP 模型
        self.model = cp_model.CpModel()

        # 创建决策变量矩阵 x[nurse_idx][shift_idx] = 1 if nurse works shift
        self.nurse_count = len(nurses)
        self.shift_count = len(shifts)

        # 使用字典存储变量，便于后续访问
        self.x: Dict[Tuple[int, int], cp_model.IntVar] = {}

        # 初始化变量矩阵
        self._create_decision_variables()

        # 添加约束
        self._add_base_constraints()

    def _create_decision_variables(self) -> None:
        """创建决策变量矩阵"""
        for nurse_idx in range(self.nurse_count):
            for shift_idx in range(self.shift_count):
                self.x[(nurse_idx, shift_idx)] = self.model.NewBoolVar(
                    f'x_{nurse_idx}_{shift_idx}'
                )

    def _add_base_constraints(self) -> None:
        """添加基础约束"""
        self._add_one_nurse_per_day_constraint()
        self._add_staffing_requirement_constraint()
        self._add_max_night_shifts_constraint()
        self._add_max_consecutive_days_constraint()
        self._add_shift_range_constraints()

    def _add_one_nurse_per_day_constraint(self) -> None:
        """每班每护士每天最多一个班次

        同一护士在同一天不能同时上早班和中班，或中班和夜班
        """
        # 按日期分组班次
        shifts_by_date: Dict[str, List[int]] = {}
        for shift_idx, shift in enumerate(self.shifts):
            if shift.date not in shifts_by_date:
                shifts_by_date[shift.date] = []
            shifts_by_date[shift.date].append(shift_idx)

        # 对于每天，如果一个护士被分配到多个班次，约束只能有一个为1
        for date, day_shift_indices in shifts_by_date.items():
            if len(day_shift_indices) <= 1:
                continue
            # 同一护士同一天所有班次的变量和 <= 1
            for nurse_idx in range(self.nurse_count):
                vars_list = [self.x[(nurse_idx, s_idx)] for s_idx in day_shift_indices]
                self.model.Add(sum(vars_list) <= 1)

    def _add_staffing_requirement_constraint(self) -> None:
        """每班次必要人手约束

        每个班次必须分配足够数量的护士
        """
        for shift_idx, shift in enumerate(self.shifts):
            # 统计被分配到该班次的所有护士变量
            assigned_nurses = [
                self.x[(nurse_idx, shift_idx)]
                for nurse_idx in range(self.nurse_count)
            ]
            # 总人数必须 >= 必要人手
            self.model.Add(sum(assigned_nurses) >= shift.required_staff)

    def _add_max_night_shifts_constraint(self) -> None:
        """夜班上限约束

        每位护士每周/周期内夜班数量不超过上限
        """
        # 按日期分组所有夜班
        night_shift_indices = [
            shift_idx for shift_idx, shift in enumerate(self.shifts)
            if shift.shift_type == ShiftType.NIGHT
        ]

        for nurse_idx in range(self.nurse_count):
            if not night_shift_indices:
                continue
            # 该护士所有夜班变量之和 <= 上限
            night_vars = [self.x[(nurse_idx, s_idx)] for s_idx in night_shift_indices]
            self.model.Add(
                sum(night_vars) <= self.constraints.max_night_shifts_per_week
            )

    def _add_max_consecutive_days_constraint(self) -> None:
        """连续上班天数限制

        每位护士连续上班天数不能超过上限
        """
        # 按日期排序班次
        dates = sorted(list(set(shift.date for shift in self.shifts)))
        date_to_shifts: Dict[str, List[int]] = {}
        for shift_idx, shift in enumerate(self.shifts):
            if shift.date not in date_to_shifts:
                date_to_shifts[shift.date] = []
            date_to_shifts[shift.date].append(shift_idx)

        for nurse_idx in range(self.nurse_count):
            # 创建每天是否工作的辅助变量
            day_work_vars = []
            for date in dates:
                shift_indices = date_to_shifts.get(date, [])
                if not shift_indices:
                    # 那天没有班次需求，护士肯定休息
                    day_off_var = self.model.NewBoolVar(f'day_off_{nurse_idx}_{date}')
                    self.model.Add(day_off_var == 1)
                    day_work_vars.append(day_off_var)
                else:
                    # 那天有班次，变量表示是否至少上一个班
                    day_work_var = self.model.NewBoolVar(f'day_work_{nurse_idx}_{date}')
                    # day_work_var = 1 if any shift is taken
                    shift_vars = [self.x[(nurse_idx, s_idx)] for s_idx in shift_indices]
                    self.model.Add(day_work_var == sum(shift_vars))
                    day_work_vars.append(day_work_var)

            # 强制约束连续工作天数
            max_consecutive = self.constraints.max_consecutive_days
            self._add_sequence_constraint(
                nurse_idx, day_work_vars, dates, max_consecutive
            )

    def _add_sequence_constraint(
        self,
        nurse_idx: int,
        day_vars: List[cp_model.IntVar],
        dates: List[str],
        max_consecutive: int
    ) -> None:
        """添加序列约束：限制连续1的数量

        Args:
            nurse_idx: 护士索引
            day_vars: 每天是否工作的变量列表
            dates: 日期列表
            max_consecutive: 最大连续工作天数
        """
        n_days = len(dates)
        if n_days <= max_consecutive:
            return

        # 使用辅助变量追踪连续序列
        # 使用标准的"滑动窗口"方法：任何 max_consecutive+1 天内，不能全部为1
        for i in range(n_days - max_consecutive):
            window_vars = day_vars[i:i + max_consecutive + 1]
            # 这 window 内不能全部是工作日（和 <= max_consecutive）
            self.model.Add(sum(window_vars) <= max_consecutive)

    def _add_shift_range_constraints(self) -> None:
        """添加班次数量范围约束

        每周/周期内每名护士班次数量在合理范围内
        """
        for nurse_idx in range(self.nurse_count):
            all_shift_vars = [
                self.x[(nurse_idx, shift_idx)]
                for shift_idx in range(self.shift_count)
            ]
            total_shifts = sum(all_shift_vars)

            if self.constraints.min_shifts_per_week > 0:
                self.model.Add(total_shifts >= self.constraints.min_shifts_per_week)

            if self.constraints.max_shifts_per_week > 0:
                self.model.Add(total_shifts <= self.constraints.max_shifts_per_week)

    def get_model(self) -> cp_model.CpModel:
        """获取 CP 模型"""
        return self.model

    def get_variable(self, nurse_idx: int, shift_idx: int) -> cp_model.IntVar:
        """获取特定决策变量"""
        return self.x.get((nurse_idx, shift_idx))

    def get_all_variables(self) -> Dict[Tuple[int, int], cp_model.IntVar]:
        """获取所有决策变量"""
        return self.x.copy()

    def get_nurse_by_index(self, idx: int) -> Nurse:
        """根据索引获取护士对象"""
        return self.nurses[idx]

    def get_shift_by_index(self, idx: int) -> Shift:
        """根据索引获取班次对象"""
        return self.shifts[idx]

    def get_total_shifts_var(self, nurse_idx: int) -> cp_model.IntVar:
        """获取某护士的总班次数变量（所有班次的和）"""
        all_shift_vars = [
            self.x[(nurse_idx, shift_idx)]
            for shift_idx in range(self.shift_count)
        ]
        return sum(all_shift_vars)

    def nurse_count(self) -> int:
        """获取护士数量"""
        return self.nurse_count

    def shift_count(self) -> int:
        """获取班次数量"""
        return self.shift_count

    def _compute_seniority_weights(self) -> List[float]:
        """计算年资权重数组

        年资越高，权重越大。用于公平约束。
        """
        weights = []
        for nurse in self.nurses:
            # 年资等级映射为权重：1级=1.0, 2级=1.5, 3级=2.0, 4级=2.5, 5级=3.0
            seniority_weights = {1: 1.0, 2: 1.5, 3: 2.0, 4: 2.5, 5: 3.0}
            weight = seniority_weights.get(nurse.seniority, 1.0)
            weights.append(weight)
        return weights

    def seniority_fairness_constraint(self, max_gap: int = 2) -> None:
        """年资权重公平约束

        高年资护士的总班次数不能比低年资护士少太多，防止老护士吃亏。

        约束：对于任意护士对 (i, j)，如果 seniority[i] > seniority[j]，
        则 total_shifts[i] >= total_shifts[j] - max_gap

        Args:
            max_gap: 允许的最大班次差距（默认2）
        """
        for i in range(self.nurse_count):
            for j in range(self.nurse_count):
                if i == j:
                    continue
                # 如果护士i年资高于护士j
                if self.nurses[i].seniority > self.nurses[j].seniority:
                    # 计算两人的总班次
                    shifts_i = [
                        self.x[(i, shift_idx)]
                        for shift_idx in range(self.shift_count)
                    ]
                    shifts_j = [
                        self.x[(j, shift_idx)]
                        for shift_idx in range(self.shift_count)
                    ]
                    total_i = sum(shifts_i)
                    total_j = sum(shifts_j)
                    # 高年资的班次总数 >= 低年资的班次总数 - 允许差距
                    self.model.Add(total_i >= total_j - max_gap)

    def preference_soft_constraint(self, penalty_weight: int = 1) -> cp_model.IntVar:
        """班次偏好软约束

        尽量满足护士的个人班次偏好，用目标函数惩罚未满足偏好的情况。

        Args:
            penalty_weight: 未满足偏好时的惩罚权重

        Returns:
            惩罚变量（未满足偏好的总次数）
        """
        penalty_var = self.model.NewIntVar(0, 10000, 'preference_penalty')
        penalty_terms = []

        for nurse_idx, nurse in enumerate(self.nurses):
            if not nurse.preferences:
                continue

            for shift_idx, shift in enumerate(self.shifts):
                # 如果护士不喜欢这个班次类型（不在偏好中）
                # shift.shift_type 是 int 类型 (0=EARLY, 1=MIDDLE, 2=LATE, 3=NIGHT)
                if shift.shift_type not in nurse.preferences:
                    # x[nurse_idx, shift_idx] = 1 表示分配了该班次
                    # unmet_var = x 表示如果分配了不喜欢的班次，则 penalty 增加
                    x_var = self.x[(nurse_idx, shift_idx)]
                    penalty_terms.append(x_var * penalty_weight)

        if penalty_terms:
            self.model.Add(penalty_var == sum(penalty_terms))
        else:
            self.model.Add(penalty_var == 0)

        return penalty_var

    def holiday_rotation_constraint(
        self,
        historical_holiday_assignments: Optional[Dict[str, List[int]]] = None
    ) -> None:
        """节假日轮转公平约束

        确保节假日排班公平，且（如果提供历史数据）同一护士不能连续N年在同一节日值班。

        约束：
        1. 每位护士在当前计划期内的节假日班次数量 <= holiday_rotation_years
        2. 如果提供历史数据，则今年工作过某节假日的护士，明年不能再次工作同一节假日

        Args:
            historical_holiday_assignments: 可选的历史节假日分配，
                格式: {holiday_date: [nurse_ids who worked last year]}
        """
        # 找出所有节假日班次
        holiday_shift_indices = []
        for shift_idx, shift in enumerate(self.shifts):
            if shift.date in self.constraints.holidays:
                holiday_shift_indices.append(shift_idx)

        if not holiday_shift_indices:
            return

        # 约束1：限制每位护士的节假日班次总数
        # 防止某位护士承担过多节假日班次
        max_holidays_per_nurse = self.constraints.holiday_rotation_years
        for nurse_idx in range(self.nurse_count):
            holiday_vars = [
                self.x[(nurse_idx, s_idx)]
                for s_idx in holiday_shift_indices
            ]
            self.model.Add(sum(holiday_vars) <= max_holidays_per_nurse)

        # 约束2：如果有历史数据，确保不重复
        # 同一节假日去年已安排的护士，今年不能再次安排
        if historical_holiday_assignments:
            for shift_idx in holiday_shift_indices:
                shift = self.shifts[shift_idx]
                if shift.date in historical_holiday_assignments:
                    last_year_nurses = historical_holiday_assignments[shift.date]
                    for nurse_idx in last_year_nurses:
                        if nurse_idx < self.nurse_count:
                            # 该护士今年不能安排在这个节假日
                            self.model.Add(self.x[(nurse_idx, shift_idx)] == 0)

        # 约束3：同一天多个节假日班次时，确保公平分配
        # 按日期分组节假日班次
        holidays_by_date: Dict[str, List[int]] = {}
        for s_idx in holiday_shift_indices:
            shift = self.shifts[s_idx]
            if shift.date not in holidays_by_date:
                holidays_by_date[shift.date] = []
            holidays_by_date[shift.date].append(s_idx)

        # 每个节假日的班次应该尽量分配给不同的护士
        for date, shift_indices in holidays_by_date.items():
            if len(shift_indices) <= 1:
                continue
            # 确保同一天同一护士不会同时上多个节假日班次（已经在基础约束中处理）
            # 但如果某护士有特殊假期请求，可以通过此处扩展
            pass

        # 约束4：确保所有节假日班次都被分配（满足人力需求）
        for shift_idx in holiday_shift_indices:
            shift = self.shifts[shift_idx]
            assigned = [
                self.x[(nurse_idx, shift_idx)]
                for nurse_idx in range(self.nurse_count)
            ]
            self.model.Add(sum(assigned) >= shift.required_staff)

    def team_based_staffing_constraint(self, team_id: str, shift_type_filter: Optional[int] = None) -> None:
        """多班组协同排班约束

        不同班组之间共享某些班次，但班次容量独立计算。
        指定班组的护士只能在特定班次类型上工作，或者某班次类型可由多个班组分别满足容量。

        Args:
            team_id: 班组ID，用于筛选该班组专属的班次
            shift_type_filter: 可选，指定该班组只能上的班次类型（如 ShiftType.NIGHT）
        """
        # 获取该班组的所有护士索引
        team_nurse_indices = [
            idx for idx, nurse in enumerate(self.nurses)
            if nurse.team_id == team_id
        ]

        if not team_nurse_indices:
            return

        # 对于每个班次，如果设置了班组过滤，则该班组护士只能在指定类型班次上工作
        for shift_idx, shift in enumerate(self.shifts):
            if shift_type_filter is not None and shift.shift_type != shift_type_filter:
                # 该班次类型不在此班组负责范围内，该班组护士不能上这个班
                for nurse_idx in team_nurse_indices:
                    self.model.Add(self.x[(nurse_idx, shift_idx)] == 0)
