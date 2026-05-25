"""排班约束配置数据模型"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional


@dataclass
class SchedulingConstraints:
    """排班约束配置数据类

    属性:
        max_night_shifts_per_week: 每周夜班上限
        max_consecutive_days: 连续上班最大天数
        max_seniority_gap: 年资差距容忍值（高年资比低年资总班次少不超过此值视为公平）
        holiday_rotation_years: 节假日轮转年份（同一节日同一护士不能连续N年值班）
        min_shifts_per_week: 每周最少班次（用于保证每个人都有班）
        max_shifts_per_week: 每周最多班次
        prefer_same_day_off: 是否优先保证连续休息
        holidays: 节假日列表，格式 ["2026-01-01", "2026-02-17", ...]
        team_constraints: 团队约束配置，Dict格式
    """
    max_night_shifts_per_week: int = 3
    max_consecutive_days: int = 5
    max_seniority_gap: int = 2
    holiday_rotation_years: int = 2
    min_shifts_per_week: int = 0
    max_shifts_per_week: int = 6
    prefer_same_day_off: bool = True
    holidays: List[str] = field(default_factory=list)
    team_constraints: Dict[str, any] = field(default_factory=dict)

    def __repr__(self) -> str:
        return (f"SchedulingConstraints(max_night_shifts_per_week={self.max_night_shifts_per_week}, "
                f"max_consecutive_days={self.max_consecutive_days}, "
                f"max_seniority_gap={self.max_seniority_gap}, "
                f"holiday_rotation_years={self.holiday_rotation_years}, "
                f"min_shifts_per_week={self.min_shifts_per_week}, "
                f"max_shifts_per_week={self.max_shifts_per_week}, "
                f"holidays={self.holidays})")