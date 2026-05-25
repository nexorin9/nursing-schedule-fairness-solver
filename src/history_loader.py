"""历史排班数据导入模块

支持导入历史排班数据，用于节假日轮转约束。
"""
from typing import Dict, Set, List
import csv
from pathlib import Path


def load_historical_schedule(csv_path: str) -> Dict[str, Set[str]]:
    """导入历史排班数据

    Args:
        csv_path: 历史排班CSV文件路径
                 格式: nurse_id, date, shift_type
                 例如: N001, 2025-01-01, 0

    Returns:
        历史排班字典，格式: {nurse_id: {date1, date2, ...}}
        表示每位护士历史工作过的日期集合
    """
    historical_data: Dict[str, Set[str]] = {}

    path = Path(csv_path)
    if not path.exists():
        return historical_data

    with open(path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            nurse_id = row.get('nurse_id', '').strip()
            date = row.get('date', '').strip()

            if not nurse_id or not date:
                continue

            if nurse_id not in historical_data:
                historical_data[nurse_id] = set()
            historical_data[nurse_id].add(date)

    return historical_data


def load_historical_holiday_assignments(
    csv_path: str,
    holidays: List[str]
) -> Dict[str, List[int]]:
    """导入历史节假日排班数据

    用于确保同一护士不能连续两年在同一节假日值班。

    Args:
        csv_path: 历史排班CSV文件路径
        holidays: 节假日日期列表

    Returns:
        历史节假日分配字典，格式: {holiday_date: [nurse_ids who worked last year]}
    """
    historical_data = load_historical_schedule(csv_path)

    # 转换为 nurse_id -> set of dates
    nurse_to_dates = historical_data

    # 构建节假日 -> 护士列表的反向索引
    holiday_assignments: Dict[str, List[int]] = {}

    for nurse_id, dates in nurse_to_dates.items():
        # 找出该护士历史工作过的节假日
        for holiday_date in holidays:
            if holiday_date in dates:
                if holiday_date not in holiday_assignments:
                    holiday_assignments[holiday_date] = []
                # 将 nurse_id 转换为数字索引（需要外部传入护士映射）
                # 这里返回原始 nurse_id 字符串列表，由调用方转换为索引
                holiday_assignments[holiday_date].append(nurse_id)

    return holiday_assignments


def is_nurse_available_for_holiday(
    nurse_id: str,
    holiday_date: str,
    historical_holiday_assignments: Dict[str, List[str]]
) -> bool:
    """检查护士是否可以在某节假日值班（基于历史数据）

    Args:
        nurse_id: 护士ID
        holiday_date: 节假日日期
        historical_holiday_assignments: 历史节假日分配

    Returns:
        True 表示该护士今年可以安排在此节假日（去年未工作）
        False 表示该护士去年已在此节假日工作，今年不能继续
    """
    if holiday_date not in historical_holiday_assignments:
        return True

    last_year_nurses = historical_holiday_assignments[holiday_date]
    return nurse_id not in last_year_nurses