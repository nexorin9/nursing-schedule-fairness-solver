"""数据加载器单元测试"""
import sys
import json
import tempfile
from pathlib import Path

sys.path.insert(0, 'src')

import pytest
from data_simulator import (
    load_nurses, load_shifts, load_constraints,
    generate_random_constraints, generate_random_nurses, generate_random_shifts
)
from models import Nurse, Shift, SchedulingConstraints


class TestLoadNurses:
    """测试 load_nurses 函数"""

    def test_load_nurses_basic(self):
        """测试加载护士数据"""
        nurses = load_nurses('data/nurses_sample.json')
        assert len(nurses) == 10
        assert all(isinstance(n, Nurse) for n in nurses)

    def test_load_nurses_attributes(self):
        """测试护士属性"""
        nurses = load_nurses('data/nurses_sample.json')
        nurse = nurses[0]
        assert hasattr(nurse, 'id')
        assert hasattr(nurse, 'name')
        assert hasattr(nurse, 'seniority')
        assert hasattr(nurse, 'preferences')
        assert hasattr(nurse, 'special_constraints')

    def test_load_nurses_preferences_parsing(self):
        """测试偏好解析"""
        nurses = load_nurses('data/nurses_sample.json')
        # 检查偏好分数在有效范围内
        for nurse in nurses:
            for shift_type, score in nurse.preferences.items():
                assert score in [1, 2, 3], f"无效偏好分数: {score}"

    def test_load_nurses_invalid_file(self):
        """测试加载无效文件"""
        with pytest.raises(FileNotFoundError):
            load_nurses('data/nonexistent.json')


class TestLoadShifts:
    """测试 load_shifts 函数"""

    def test_load_shifts_basic(self):
        """测试加载班次数据"""
        shifts = load_shifts('data/shifts_sample.json')
        assert len(shifts) > 0
        assert all(isinstance(s, Shift) for s in shifts)

    def test_load_shifts_attributes(self):
        """测试班次属性"""
        shifts = load_shifts('data/shifts_sample.json')
        shift = shifts[0]
        assert hasattr(shift, 'id')
        assert hasattr(shift, 'date')
        assert hasattr(shift, 'shift_type')
        assert hasattr(shift, 'required_staff')

    def test_load_shifts_date_format(self):
        """测试日期格式"""
        shifts = load_shifts('data/shifts_sample.json')
        for shift in shifts:
            assert shift.date is not None

    def test_load_shifts_invalid_file(self):
        """测试加载无效文件"""
        with pytest.raises(FileNotFoundError):
            load_shifts('data/nonexistent.json')


class TestLoadConstraints:
    """测试 load_constraints 函数"""

    def test_load_constraints_basic(self):
        """测试加载约束配置"""
        constraints = load_constraints('data/constraints_sample.json')
        assert isinstance(constraints, SchedulingConstraints)

    def test_load_constraints_values(self):
        """测试约束配置值"""
        constraints = load_constraints('data/constraints_sample.json')
        assert constraints.max_night_shifts_per_week > 0
        assert constraints.max_consecutive_days > 0
        assert constraints.max_seniority_gap >= 0
        assert constraints.holiday_rotation_years > 0

    def test_load_constraints_invalid_file(self):
        """测试加载无效文件"""
        with pytest.raises(FileNotFoundError):
            load_constraints('data/nonexistent.json')


class TestGenerateRandomConstraints:
    """测试 generate_random_constraints 函数"""

    def test_generate_random_constraints_basic(self):
        """测试生成随机约束"""
        constraints = generate_random_constraints(10)
        assert isinstance(constraints, SchedulingConstraints)

    def test_generate_random_constraints_values(self):
        """测试随机约束值在有效范围内"""
        constraints = generate_random_constraints(10)
        assert 2 <= constraints.max_night_shifts_per_week <= 4
        assert 4 <= constraints.max_consecutive_days <= 6
        assert 2 <= constraints.max_seniority_gap <= 4
        assert 1 <= constraints.holiday_rotation_years <= 3

    def test_generate_random_constraints_different_nurses(self):
        """测试不同护士数量生成的约束"""
        c1 = generate_random_constraints(5)
        c2 = generate_random_constraints(20)
        # 约束参数可能不同，但不是必须不同
        assert isinstance(c1, SchedulingConstraints)
        assert isinstance(c2, SchedulingConstraints)


class TestGenerateRandomNurses:
    """测试 generate_random_nurses 函数"""

    def test_generate_random_nurses_count(self):
        """测试生成指定数量护士"""
        nurses = generate_random_nurses(10)
        assert len(nurses) == 10

    def test_generate_random_nurses_attributes(self):
        """测试生成的护士有正确属性"""
        nurses = generate_random_nurses(5)
        for nurse in nurses:
            assert hasattr(nurse, 'id')
            assert hasattr(nurse, 'name')
            assert hasattr(nurse, 'seniority')
            assert 1 <= nurse.seniority <= 20

    def test_generate_random_nurses_id_unique(self):
        """测试生成的护士 ID 唯一"""
        nurses = generate_random_nurses(20)
        ids = [n.id for n in nurses]
        assert len(ids) == len(set(ids))

    def test_generate_random_nurses_start_id(self):
        """测试指定起始 ID"""
        nurses = generate_random_nurses(5, start_id=100)
        assert nurses[0].id == "N100"
        assert nurses[4].id == "N104"


class TestGenerateRandomShifts:
    """测试 generate_random_shifts 函数"""

    def test_generate_random_shifts_count(self):
        """测试生成正确数量的班次"""
        shifts = generate_random_shifts(7)
        # 每天 3 个班次（早、中、夜）
        assert len(shifts) == 7 * 3

    def test_generate_random_shifts_attributes(self):
        """测试生成的班次有正确属性"""
        shifts = generate_random_shifts(1)
        for shift in shifts:
            assert hasattr(shift, 'id')
            assert hasattr(shift, 'date')
            assert hasattr(shift, 'shift_type')
            assert hasattr(shift, 'required_staff')

    def test_generate_random_shifts_date_sequence(self):
        """测试日期序列正确"""
        shifts = generate_random_shifts(3, start_date="2026-05-01")
        dates = sorted(set(s.date for s in shifts))
        assert dates == ["2026-05-01", "2026-05-02", "2026-05-03"]

    def test_generate_random_shifts_custom_requirements(self):
        """测试自定义需求人数"""
        shifts = generate_random_shifts(1, required_early=5, required_middle=3, required_night=2)
        early = [s for s in shifts if s.shift_type == 0][0]
        middle = [s for s in shifts if s.shift_type == 1][0]
        night = [s for s in shifts if s.shift_type == 3][0]
        assert early.required_staff == 5
        assert middle.required_staff == 3
        assert night.required_staff == 2


class TestIntegration:
    """测试数据加载器集成"""

    def test_load_all_sample_data(self):
        """测试加载所有样本数据"""
        nurses = load_nurses('data/nurses_sample.json')
        shifts = load_shifts('data/shifts_sample.json')
        constraints = load_constraints('data/constraints_sample.json')

        assert len(nurses) == 10
        assert len(shifts) > 0
        assert isinstance(constraints, SchedulingConstraints)

    def test_nurses_shifts_compatibility(self):
        """测试护士和班次数据兼容性"""
        nurses = load_nurses('data/nurses_sample.json')
        shifts = load_shifts('data/shifts_sample.json')

        # 检查班次类型有效
        for shift in shifts:
            assert shift.shift_type in [0, 1, 2, 3]

        # 检查护士数量合理
        assert len(nurses) >= 1