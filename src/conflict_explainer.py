"""约束冲突说明生成器

分析求解结果中的约束违反情况，自动生成「谁为什么拿到了不想要的班」的中文说明。
"""
from typing import List, Dict, Optional, Set
from collections import defaultdict

from .solver import CpSolver
from .models import Nurse, Shift, ShiftType


# 班次中文名映射
SHIFT_NAME_CN = {
    0: "早班",
    1: "中班",
    2: "晚班",
    3: "夜班",
}

# ShiftType 值的映射（兼容字符串和枚举）
SHIFT_TYPE_VALUE_MAP = {
    "EARLY": 0,
    "MIDDLE": 1,
    "LATE": 2,
    "NIGHT": 3,
    0: "EARLY",
    1: "MIDDLE",
    2: "LATE",
    3: "NIGHT",
}


class ConflictExplainer:
    """约束冲突说明生成器

    分析 CP-SAT 求解结果，生成可读的中文约束冲突说明。
    """

    def __init__(self, solver: CpSolver):
        """初始化冲突说明生成器

        Args:
            solver: CP-SAT 求解器
        """
        self.solver = solver

    def _get_shift_type_value(self, shift_type) -> int:
        """获取班次类型的整数值"""
        if isinstance(shift_type, str):
            return SHIFT_TYPE_VALUE_MAP.get(shift_type, shift_type)
        return shift_type

    def _get_nurse_preferred_shifts(self, nurse: Nurse) -> Set[int]:
        """获取护士强烈偏好的班次类型集合"""
        if not nurse.preferences:
            return set()
        # preference_score == 1 表示强烈偏好
        return {st for st, score in nurse.preferences.items() if score == 1}

    def _get_nurse_acceptable_shifts(self, nurse: Nurse) -> Set[int]:
        """获取护士可接受的班次类型集合"""
        if not nurse.preferences:
            return {0, 1, 2, 3}  # 全部接受
        # preference_score <= 2 表示可接受
        return {st for st, score in nurse.preferences.items() if score <= 2}

    def explain_unmet_preferences(self) -> List[str]:
        """解释未满足的班次偏好

        分析哪些护士拿到了他们不想要的班次，并生成说明。

        Returns:
            未满足偏好的中文说明列表
        """
        issues = []
        solution = self.solver.get_solution()
        if solution is None:
            return issues

        for nurse_idx, nurse in enumerate(self.solver.engine.nurses):
            if not nurse.preferences:
                continue

            acceptable = self._get_nurse_acceptable_shifts(nurse)

            # 统计该护士实际拿到的班次类型
            received_types = set()
            for shift_idx in range(self.solver.engine.shift_count):
                if solution.get((nurse_idx, shift_idx), False):
                    shift = self.solver.engine.get_shift_by_index(shift_idx)
                    shift_val = self._get_shift_type_value(shift.shift_type)
                    received_types.add(shift_val)

            # 检查是否有强烈偏好未被满足
            preferred = self._get_nurse_preferred_shifts(nurse)
            if preferred:
                unmet = preferred - received_types
                if unmet:
                    unmet_names = [SHIFT_NAME_CN.get(t, f"未知({t})") for t in unmet]
                    issues.append(
                        f"• {nurse.name}（年资{nurse.seniority}级）：希望 "
                        f"{'、'.join(unmet_names)}，但本周期未轮到"
                    )

            # 检查是否拿到了不可接受的班次
            unacceptable = received_types - acceptable
            if unacceptable:
                unaccept_names = [SHIFT_NAME_CN.get(t, f"未知({t})") for t in unacceptable]
                issues.append(
                    f"• {nurse.name}（年资{nurse.seniority}级）：排到了 "
                    f"{'、'.join(unaccept_names)}，与个人偏好有冲突"
                )

        return issues

    def explain_seniority_gap_issues(self, max_gap: int = 2) -> List[str]:
        """解释年资公平性问题

        检查高年资护士是否比低年资护士总班次少太多。

        Args:
            max_gap: 允许的最大班次差距（默认2）

        Returns:
            年资公平性问题说明列表
        """
        issues = []
        solution = self.solver.get_solution()
        if solution is None:
            return issues

        # 统计每名护士的总班次
        nurse_counts = {}
        for nurse_idx in range(self.solver.engine.nurse_count):
            count = sum(
                1 for shift_idx in range(self.solver.engine.shift_count)
                if solution.get((nurse_idx, shift_idx), False)
            )
            nurse = self.solver.engine.get_nurse_by_index(nurse_idx)
            nurse_counts[nurse.name] = (nurse.seniority, count)

        if not nurse_counts:
            return issues

        # 按年资排序
        sorted_nurses = sorted(nurse_counts.items(), key=lambda x: x[1][0])

        # 找出最大和最小班次
        max_count = max(c[1] for c in nurse_counts.values())
        min_count = min(c[1] for c in nurse_counts.values())

        # 检查差距是否超过允许值
        if max_count - min_count > max_gap:
            # 找出高年资但班次偏少的护士
            high_seniority_low_shifts = [
                (name, seniority, count)
                for name, (seniority, count) in sorted_nurses
                if count < max_count - max_gap and seniority >= 3
            ]

            for name, seniority, count in high_seniority_low_shifts[:3]:
                issues.append(
                    f"• {name}（年资 {seniority} 级）：本周期 {count} 班，"
                    f"与高年资同事差距较大，建议下周期适当增加班次"
                )

        # 检查是否有低年资护士班次明显多于高年资
        low_seniority_high_shifts = [
            (name, seniority, count)
            for name, (seniority, count) in sorted_nurses
            if count > min_count + max_gap and seniority <= 2
        ]

        for name, seniority, count in low_seniority_high_shifts[:3]:
            issues.append(
                f"• {name}（年资 {seniority} 级）：本周期 {count} 班，"
                f"高年资护士需注意轮换休息"
            )

        return issues

    def explain_holiday_violations(self) -> List[str]:
        """解释节假日轮转问题

        检查是否有护士在节假日的班次分配存在问题。

        Returns:
            节假日问题说明列表
        """
        issues = []
        solution = self.solver.get_solution()
        if solution is None:
            return issues

        constraints = self.solver.engine.constraints
        # holidays 可能是字符串列表或字典列表，需要兼容处理
        holidays = set()
        if constraints.holidays:
            for h in constraints.holidays:
                if isinstance(h, dict) and "date" in h:
                    holidays.add(h["date"])
                elif isinstance(h, str):
                    holidays.add(h)

        if not holidays:
            return issues

        # 统计每名护士在节假日的班次
        nurse_holiday_counts: Dict[str, int] = defaultdict(int)

        for shift_idx in range(self.solver.engine.shift_count):
            shift = self.solver.engine.get_shift_by_index(shift_idx)
            if shift.date in holidays:
                for nurse_idx in range(self.solver.engine.nurse_count):
                    if solution.get((nurse_idx, shift_idx), False):
                        nurse = self.solver.engine.get_nurse_by_index(nurse_idx)
                        nurse_holiday_counts[nurse.name] += 1

        # 检查是否某位护士节假日班次过多
        max_allowed = constraints.holiday_rotation_years
        for name, count in nurse_holiday_counts.items():
            if count > max_allowed:
                issues.append(
                    f"• {name}：本周期节假日值班 {count} 次，"
                    f"超过轮转规则上限（{max_allowed}次）"
                )

        # 找出没有任何节假日班次的护士（提示）
        all_nurses_with_holiday = set(nurse_holiday_counts.keys())
        for nurse_idx, nurse in enumerate(self.solver.engine.nurses):
            if nurse.name not in all_nurses_with_holiday and nurse.seniority >= 3:
                issues.append(
                    f"• {nurse.name}（年资 {nurse.seniority} 级）："
                    f"本周期无节假日班次，节后注意排班均衡"
                )

        return issues

    def explain_night_shift_fatigue(self) -> List[str]:
        """解释夜班疲劳问题

        检查夜班数量分布是否合理。

        Returns:
            夜班疲劳问题说明列表
        """
        issues = []
        solution = self.solver.get_solution()
        if solution is None:
            return issues

        constraints = self.solver.engine.constraints
        max_night = constraints.max_night_shifts_per_week

        # 统计每名护士的夜班数
        night_counts: Dict[str, int] = {}
        for nurse_idx in range(self.solver.engine.nurse_count):
            count = sum(
                1 for shift_idx in range(self.solver.engine.shift_count)
                if solution.get((nurse_idx, shift_idx), False)
                and self.solver.engine.get_shift_by_index(shift_idx).shift_type == 3  # NIGHT = 3
            )
            nurse = self.solver.engine.get_nurse_by_index(nurse_idx)
            night_counts[nurse.name] = count

        if not night_counts:
            return issues

        max_night_count = max(night_counts.values())
        min_night_count = min(night_counts.values())

        # 找出夜班过多的护士
        for name, count in night_counts.items():
            if count == max_night_count and count > max_night:
                issues.append(
                    f"• {name}：本周期 {count} 次夜班，接近上限，"
                    f"需注意休息和身体状态"
                )
            elif count == max_night_count and count > 3 and max_night_count - min_night_count > 2:
                issues.append(
                    f"• {name}：本周期 {count} 次夜班，为本科室最高，"
                    f"建议轮换减少疲劳"
                )

        return issues

    def explain_consecutive_work_days(self) -> List[str]:
        """解释连续工作天数问题

        检查是否有护士连续工作天数过多。

        Returns:
            连续工作问题说明列表
        """
        issues = []
        solution = self.solver.get_solution()
        if solution is None:
            return issues

        constraints = self.solver.engine.constraints
        max_consecutive = constraints.max_consecutive_days

        # 按日期排序
        dates = sorted(list(set(
            shift.date for shift in self.solver.engine.shifts
        )))

        for nurse_idx, nurse in enumerate(self.solver.engine.nurses):
            # 计算每天是否工作
            day_work = []
            for date in dates:
                date_shifts = [
                    shift_idx for shift_idx, s in enumerate(self.solver.engine.shifts)
                    if s.date == date
                ]
                if not date_shifts:
                    day_work.append(False)  # 无需求当天休息
                else:
                    is_working = any(
                        solution.get((nurse_idx, s_idx), False)
                        for s_idx in date_shifts
                    )
                    day_work.append(is_working)

            # 检查连续工作天数
            consecutive = 0
            max_run = 0
            for working in day_work:
                if working:
                    consecutive += 1
                    max_run = max(max_run, consecutive)
                else:
                    consecutive = 0

            if max_run > max_consecutive:
                issues.append(
                    f"• {nurse.name}：连续工作 {max_run} 天，"
                    f"超过规则限制（{max_consecutive}天）"
                )

        return issues

    def generate_conflict_narrative(self) -> str:
        """生成冲突叙事

        将所有冲突说明整合为一个连贯的中文段落。

        Returns:
            中文冲突叙事段落
        """
        all_issues: List[str] = []

        # 收集各类问题
        unmet_prefs = self.explain_unmet_preferences()
        if unmet_prefs:
            all_issues.append("【班次偏好】\n" + "\n".join(unmet_prefs))

        seniority_issues = self.explain_seniority_gap_issues()
        if seniority_issues:
            all_issues.append("【年资公平】\n" + "\n".join(seniority_issues))

        holiday_issues = self.explain_holiday_violations()
        if holiday_issues:
            all_issues.append("【节假日轮转】\n" + "\n".join(holiday_issues))

        night_fatigue = self.explain_night_shift_fatigue()
        if night_fatigue:
            all_issues.append("【夜班疲劳】\n" + "\n".join(night_fatigue))

        consecutive_issues = self.explain_consecutive_work_days()
        if consecutive_issues:
            all_issues.append("【连续工作】\n" + "\n".join(consecutive_issues))

        if not all_issues:
            return "本周期排班方案约束冲突较少，未发现明显问题。"

        return "\n\n".join(all_issues)

    def get_conflict_summary(self) -> Dict[str, int]:
        """获取冲突摘要统计

        Returns:
            各类型冲突数量的字典
        """
        return {
            "unmet_preferences": len(self.explain_unmet_preferences()),
            "seniority_gap_issues": len(self.explain_seniority_gap_issues()),
            "holiday_violations": len(self.explain_holiday_violations()),
            "night_fatigue": len(self.explain_night_shift_fatigue()),
            "consecutive_work_days": len(self.explain_consecutive_work_days()),
        }