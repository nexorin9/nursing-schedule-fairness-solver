"""CSV 导出功能

导出排班结果为 CSV 文件，供护士长打印使用。
"""
import csv
from pathlib import Path
from typing import List, Dict, Any

from .solver import CpSolver
from .models import Nurse, Shift, ShiftType


# 班次类型到显示名的映射
SHIFT_DISPLAY_NAMES = {
    ShiftType.EARLY: "早",
    ShiftType.MIDDLE: "中",
    ShiftType.LATE: "晚",
    ShiftType.NIGHT: "夜",
}

# 班次类型到简写的映射
SHIFT_SHORT_NAMES = {
    ShiftType.EARLY: "早",
    ShiftType.MIDDLE: "中",
    ShiftType.LATE: "晚",
    ShiftType.NIGHT: "夜",
}


def export_weekly_schedule_csv(solver: CpSolver, output_path: str) -> None:
    """导出周班表为 CSV 文件

    CSV格式：行=护士，列=周一到周日，单元格=早/中/夜/休

    Args:
        solver: CP-SAT 求解器
        output_path: 输出文件路径
    """
    engine = solver.engine
    nurses = engine.nurses
    shifts = engine.shifts

    # 按日期分组班次
    shifts_by_date: Dict[str, List[tuple]] = {}  # date -> [(shift_idx, shift_type)]
    for shift_idx, shift in enumerate(shifts):
        if shift.date not in shifts_by_date:
            shifts_by_date[shift.date] = []
        shifts_by_date[shift.date].append((shift_idx, shift.shift_type))

    # 获取所有日期并排序
    all_dates = sorted(shifts_by_date.keys())

    # 构建护士-日期-班次映射
    solution = solver.get_solution()
    schedule_matrix: Dict[str, Dict[str, str]] = {}  # nurse_name -> {date: shift_type}

    for nurse_idx, nurse in enumerate(nurses):
        schedule_matrix[nurse.name] = {}
        for date in all_dates:
            # 查找该护士在该日期的班次
            assigned_shift = ""
            for shift_idx, shift_type in shifts_by_date.get(date, []):
                if solution and solution.get((nurse_idx, shift_idx), False):
                    assigned_shift = SHIFT_SHORT_NAMES.get(shift_type, "休")
                    break
            if not assigned_shift:
                assigned_shift = "休"
            schedule_matrix[nurse.name][date] = assigned_shift

    # 写入 CSV
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)

        # 写入表头
        header = ["护士姓名"] + all_dates
        writer.writerow(header)

        # 写入每行护士的班次
        for nurse in nurses:
            row = [nurse.name] + [schedule_matrix[nurse.name].get(date, "休") for date in all_dates]
            writer.writerow(row)


def export_statistics_csv(solver: CpSolver, output_path: str) -> None:
    """导出统计信息为 CSV 文件

    统计字段：护士姓名、总班次、早班数、中班数、夜班数、满足偏好率

    Args:
        solver: CP-SAT 求解器
        output_path: 输出文件路径
    """
    stats = solver.get_statistics()
    engine = solver.engine
    nurses = engine.nurses
    solution = solver.get_solution()

    # 构建班次统计
    nurse_stats: List[Dict[str, Any]] = []

    for nurse_idx, nurse in enumerate(nurses):
        # 统计该护士各种班次数量
        early_count = 0
        middle_count = 0
        late_count = 0
        night_count = 0
        total_shifts = 0
        preference_satisfied = 0
        preference_total = 0

        for shift_idx in range(engine.shift_count):
            if solution and solution.get((nurse_idx, shift_idx), False):
                shift = engine.get_shift_by_index(shift_idx)
                total_shifts += 1

                if shift.shift_type == ShiftType.EARLY:
                    early_count += 1
                elif shift.shift_type == ShiftType.MIDDLE:
                    middle_count += 1
                elif shift.shift_type == ShiftType.LATE:
                    late_count += 1
                elif shift.shift_type == ShiftType.NIGHT:
                    night_count += 1

                # 统计偏好满足情况
                if nurse.preferences:
                    preferred = nurse.preferences.get("preferred_shifts", [])
                    if preferred:
                        preference_total += 1
                        # 获取班次类型名称
                        shift_type_name = shift.shift_type.name if hasattr(shift.shift_type, 'name') else str(shift.shift_type)
                        if shift_type_name in preferred or str(shift.shift_type.value) in [p for p in preferred if isinstance(p, int)]:
                            preference_satisfied += 1

        preference_rate = (
            preference_satisfied / preference_total * 100
            if preference_total > 0 else 100.0
        )

        nurse_stats.append({
            "护士姓名": nurse.name,
            "总班次": total_shifts,
            "早班数": early_count,
            "中班数": middle_count,
            "晚班数": late_count,
            "夜班数": night_count,
            "满足偏好率": f"{preference_rate:.1f}%"
        })

    # 写入 CSV
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        if nurse_stats:
            fieldnames = list(nurse_stats[0].keys())
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(nurse_stats)