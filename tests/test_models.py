"""数据模型单元测试"""
import sys
sys.path.insert(0, 'src')

import pytest
from models.nurse import Nurse
from models.shift import Shift, ShiftType
from models.constraints import SchedulingConstraints


class TestNurse:
    """测试 Nurse 数据类"""

    def test_nurse_creation(self):
        """测试护士创建和属性访问"""
        nurse = Nurse(
            id="N001",
            name="张三",
            seniority=3,
            preferences={0: 1, 1: 2, 2: 3},
            special_constraints=["不连续夜班"]
        )
        assert nurse.id == "N001"
        assert nurse.name == "张三"
        assert nurse.seniority == 3
        assert nurse.preferences == {0: 1, 1: 2, 2: 3}
        assert nurse.special_constraints == ["不连续夜班"]

    def test_nurse_repr(self):
        """测试 Nurse 的 __repr__ 方法"""
        nurse = Nurse(id="N001", name="张三", seniority=3)
        repr_str = repr(nurse)
        assert "N001" in repr_str
        assert "张三" in repr_str
        assert "seniority=3" in repr_str

    def test_get_preference_score(self):
        """测试获取班次偏好分数"""
        nurse = Nurse(id="N001", name="张三", seniority=3, preferences={0: 1, 1: 2})
        assert nurse.get_preference_score(0) == 1  # 强烈偏好早班
        assert nurse.get_preference_score(1) == 2  # 一般偏好中班
        assert nurse.get_preference_score(2) == 3  # 可以接受晚班
        assert nurse.get_preference_score(99) == 3  # 未设置默认可以接受

    def test_prefers_shift(self):
        """测试是否强烈偏好某班次"""
        nurse = Nurse(id="N001", name="张三", seniority=3, preferences={0: 1, 1: 2})
        assert nurse.prefers_shift(0) is True   # 强烈偏好早班
        assert nurse.prefers_shift(1) is False  # 一般偏好
        assert nurse.prefers_shift(2) is False  # 可以接受

    def test_nurse_default_preferences(self):
        """测试护士默认偏好为空字典"""
        nurse = Nurse(id="N002", name="李四", seniority=2)
        assert nurse.preferences == {}
        assert nurse.get_preference_score(0) == 3  # 默认可以接受


class TestShift:
    """测试 Shift 数据类和 ShiftType 枚举"""

    def test_shift_creation(self):
        """测试班次创建"""
        shift = Shift(date="2026-05-25", shift_type=0, required_staff=2)
        assert shift.date == "2026-05-25"
        assert shift.shift_type == 0
        assert shift.required_staff == 2
        assert shift.nurse_ids == []

    def test_shift_auto_id(self):
        """测试班次自动生成 ID"""
        shift = Shift(date="2026-05-25", shift_type=0)
        assert shift.id == "2026-05-25-0"

    def test_shift_repr(self):
        """测试 Shift 的 __repr__ 方法"""
        shift = Shift(date="2026-05-25", shift_type=0, required_staff=2)
        repr_str = repr(shift)
        assert "2026-05-25" in repr_str
        assert "早班" in repr_str
        assert "required_staff=2" in repr_str

    def test_shift_type_enum(self):
        """测试 ShiftType 枚举值"""
        assert ShiftType.EARLY == 0
        assert ShiftType.MIDDLE == 1
        assert ShiftType.LATE == 2
        assert ShiftType.NIGHT == 3

    def test_shift_nurse_assignment(self):
        """测试护士分配"""
        shift = Shift(date="2026-05-25", shift_type=0, required_staff=1)
        shift.nurse_ids.append("N001")
        assert "N001" in shift.nurse_ids
        assert len(shift.nurse_ids) == 1


class TestSchedulingConstraints:
    """测试 SchedulingConstraints 数据类"""

    def test_constraints_creation(self):
        """测试约束配置创建"""
        constraints = SchedulingConstraints(
            max_night_shifts_per_week=3,
            max_consecutive_days=5,
            max_seniority_gap=2,
            holiday_rotation_years=2,
            min_shifts_per_week=3,
            max_shifts_per_week=6
        )
        assert constraints.max_night_shifts_per_week == 3
        assert constraints.max_consecutive_days == 5
        assert constraints.max_seniority_gap == 2
        assert constraints.holiday_rotation_years == 2
        assert constraints.min_shifts_per_week == 3
        assert constraints.max_shifts_per_week == 6

    def test_constraints_defaults(self):
        """测试约束配置默认值"""
        constraints = SchedulingConstraints()
        assert constraints.max_night_shifts_per_week == 3
        assert constraints.max_consecutive_days == 5
        assert constraints.max_seniority_gap == 2
        assert constraints.holiday_rotation_years == 2
        assert constraints.min_shifts_per_week == 0
        assert constraints.max_shifts_per_week == 6
        assert constraints.prefer_same_day_off is True
        assert constraints.holidays == []
        assert constraints.team_constraints == {}

    def test_constraints_repr(self):
        """测试 SchedulingConstraints 的 __repr__ 方法"""
        constraints = SchedulingConstraints(max_night_shifts_per_week=4)
        repr_str = repr(constraints)
        assert "max_night_shifts_per_week=4" in repr_str

    def test_constraints_with_holidays(self):
        """测试节假日配置"""
        holidays = ["2026-01-01", "2026-05-01", "2026-10-01"]
        constraints = SchedulingConstraints(holidays=holidays)
        assert len(constraints.holidays) == 3
        assert "2026-01-01" in constraints.holidays

    def test_constraints_team_constraints(self):
        """测试团队约束配置"""
        team_config = {"A": {"max_night": 2}, "B": {"max_night": 3}}
        constraints = SchedulingConstraints(team_constraints=team_config)
        assert constraints.team_constraints["A"]["max_night"] == 2