"""模拟排班数据生成器

从 sample JSON 文件加载护士、班次、约束数据，支持自定义规模的数据生成。
"""
import json
import random
from pathlib import Path
from typing import List, Optional
from datetime import datetime, timedelta

try:
    from .models import Nurse, Shift, ShiftType, SchedulingConstraints
except ImportError:
    from models import Nurse, Shift, ShiftType, SchedulingConstraints


def load_nurses(json_path: str) -> List[Nurse]:
    """从 JSON 文件加载护士数据

    Args:
        json_path: 护士数据 JSON 文件路径

    Returns:
        Nurse 对象列表
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    nurses = []
    for item in data:
        # 转换 preferences: 字符串格式转换为整型偏好分数
        # JSON 格式: {"preferred_shifts": ["EARLY"], "avoid_shifts": ["NIGHT"]}
        # 模型格式: {0: 1, 3: 3} 表示 早班=1(强烈偏好), 夜班=3(避免)
        preferences = {}

        # 初始化默认为 3（可以接受）
        for st in [0, 1, 2, 3]:
            preferences[st] = 3

        # 设置强烈偏好 (score=1)
        nurse_prefs = item.get('preferences', {})
        if 'preferred_shifts' in nurse_prefs:
            for shift_name in nurse_prefs['preferred_shifts']:
                shift_type = _parse_shift_type(shift_name)
                preferences[shift_type] = 1

        # 设置避免 (score=3，在 get_preference_score 中视为不偏好)
        if 'avoid_shifts' in nurse_prefs:
            for shift_name in nurse_prefs['avoid_shifts']:
                shift_type = _parse_shift_type(shift_name)
                preferences[shift_type] = 3

        # 解析特殊约束
        special_constraints = []
        if 'special_constraints' in item:
            sc = item['special_constraints']
            if 'max_night_per_week' in sc:
                special_constraints.append(f"max_night_per_week:{sc['max_night_per_week']}")
            if 'max_consecutive_days' in sc:
                special_constraints.append(f"max_consecutive_days:{sc['max_consecutive_days']}")

        nurse = Nurse(
            id=item['id'],
            name=item['name'],
            seniority=item['seniority'],
            preferences=preferences,
            special_constraints=special_constraints
        )
        nurses.append(nurse)

    return nurses


def load_shifts(json_path: str) -> List[Shift]:
    """从 JSON 文件加载班次数据

    Args:
        json_path: 班次数据 JSON 文件路径

    Returns:
        Shift 对象列表
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    shifts = []
    for item in data:
        shift_type = _parse_shift_type(item['shift_type'])
        shift = Shift(
            date=item['date'],
            shift_type=shift_type,
            required_staff=item.get('required_staff', 1)
        )
        shifts.append(shift)

    return shifts


def load_constraints(json_path: str) -> SchedulingConstraints:
    """从 JSON 文件加载排班约束配置

    Args:
        json_path: 约束配置 JSON 文件路径

    Returns:
        SchedulingConstraints 对象
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 提取节假日日期列表
    holidays = []
    if 'holidays' in data:
        for h in data['holidays']:
            if isinstance(h, dict) and 'date' in h:
                holidays.append(h['date'])
            elif isinstance(h, str):
                holidays.append(h)

    return SchedulingConstraints(
        max_night_shifts_per_week=data.get('max_night_shifts_per_week', 3),
        max_consecutive_days=data.get('max_consecutive_days', 5),
        max_seniority_gap=data.get('max_seniority_gap', 2),
        holiday_rotation_years=data.get('holiday_rotation_years', 2),
        min_shifts_per_week=data.get('min_shifts_per_week', 0),
        max_shifts_per_week=data.get('max_shifts_per_week', 6),
        prefer_same_day_off=data.get('prefer_same_day_off', True),
        holidays=holidays
    )


def generate_random_constraints(n_nurses: int = 10) -> SchedulingConstraints:
    """生成随机约束配置（用于测试）

    Args:
        n_nurses: 护士数量，用于调整约束参数

    Returns:
        SchedulingConstraints 对象
    """
    base_shifts = n_nurses // 3 if n_nurses >= 3 else 1

    return SchedulingConstraints(
        max_night_shifts_per_week=random.randint(2, 4),
        max_consecutive_days=random.randint(4, 6),
        max_seniority_gap=random.randint(2, 4),
        holiday_rotation_years=random.randint(1, 3),
        min_shifts_per_week=random.randint(0, 2),
        max_shifts_per_week=random.randint(5, 7),
        prefer_same_day_off=random.choice([True, False]),
        holidays=[
            "2026-01-01", "2026-02-12", "2026-04-04",
            "2026-05-01", "2026-10-01"
        ]
    )


def generate_random_nurses(n_nurses: int = 10, start_id: int = 1) -> List[Nurse]:
    """生成随机护士数据（用于测试）

    Args:
        n_nurses: 护士数量
        start_id: 起始工号

    Returns:
        Nurse 对象列表
    """
    surnames = ["张", "王", "李", "刘", "陈", "杨", "赵", "黄", "周", "吴",
                "徐", "孙", "胡", "朱", "高", "林", "何", "郭", "马", "罗"]
    given_names = ["丽", "建国", "秀英", "小红", "志强", "美琴", "伟明", "晓燕", "海峰", "雅琴",
                   "建军", "桂英", "永强", "桂兰", "建华", "秀兰", "国强", "秀珍", "建军", "莉"]

    nurses = []
    for i in range(n_nurses):
        nurse_id = f"N{start_id + i:03d}"
        name = random.choice(surnames) + random.choice(given_names)
        seniority = random.randint(1, 20)

        # 随机偏好
        preferences = {}
        shift_types = [0, 1, 2, 3]  # EARLY, MIDDLE, LATE, NIGHT
        preferred = random.sample(shift_types, k=random.randint(1, 2))
        for st in shift_types:
            if st in preferred:
                preferences[st] = 1  # 强烈偏好
            else:
                preferences[st] = random.choice([2, 3])  # 一般或可以接受

        nurses.append(Nurse(
            id=nurse_id,
            name=name,
            seniority=seniority,
            preferences=preferences,
            special_constraints=[]
        ))

    return nurses


def generate_random_shifts(n_days: int = 7, start_date: str = None,
                           required_early: int = 3,
                           required_middle: int = 3,
                           required_night: int = 2) -> List[Shift]:
    """生成随机班次数据（用于测试）

    Args:
        n_days: 天数
        start_date: 起始日期 (YYYY-MM-DD)，默认为今天
        required_early: 早班需求人数
        required_middle: 中班需求人数
        required_night: 夜班需求人数

    Returns:
        Shift 对象列表
    """
    if start_date is None:
        start_date = datetime.now().strftime("%Y-%m-%d")

    start = datetime.strptime(start_date, "%Y-%m-%d")
    shifts = []

    for i in range(n_days):
        date = (start + timedelta(days=i)).strftime("%Y-%m-%d")

        shifts.append(Shift(date=date, shift_type=0, required_staff=required_early))
        shifts.append(Shift(date=date, shift_type=1, required_staff=required_middle))
        shifts.append(Shift(date=date, shift_type=3, required_staff=required_night))

    return shifts


def _parse_shift_type(value) -> int:
    """解析班次类型为整数

    Args:
        value: 班次类型（字符串或整数）

    Returns:
        整数班次类型
    """
    if isinstance(value, int):
        return value

    if isinstance(value, str):
        upper = value.upper()
        if upper == "EARLY":
            return 0
        elif upper in ("MIDDLE", "MID"):
            return 1
        elif upper in ("LATE", "AFTERNOON"):
            return 2
        elif upper == "NIGHT":
            return 3

    raise ValueError(f"无法解析班次类型: {value}")


# CLI 支持
if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description="生成随机排班数据")
    parser.add_argument("--n-nurses", type=int, default=10, help="护士数量")
    parser.add_argument("--n-days", type=int, default=7, help="天数")
    parser.add_argument("--output-dir", type=str, default="data/", help="输出目录")
    parser.add_argument("--seed", type=int, default=None, help="随机种子")

    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    # 生成数据
    nurses = generate_random_nurses(args.n_nurses)
    shifts = generate_random_shifts(args.n_days)
    constraints = generate_random_constraints(args.n_nurses)

    # 保存
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with open(output_dir / "nurses_random.json", 'w', encoding='utf-8') as f:
        json.dump([
            {
                "id": n.id,
                "name": n.name,
                "seniority": n.seniority,
                "preferences": {
                    "preferred_shifts": [list(n.preferences.keys())[list(n.preferences.values()).index(1)]] if 1 in n.preferences.values() else [],
                    "avoid_shifts": []
                },
                "special_constraints": {}
            }
            for n in nurses
        ], f, ensure_ascii=False, indent=2)

    print(f"已生成 {len(nurses)} 名护士数据到 {output_dir / 'nurses_random.json'}")
    print(f"已生成 {len(shifts)} 条班次数据")