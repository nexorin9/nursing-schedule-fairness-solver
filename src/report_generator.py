"""彩色 CLI 报告生成器

使用 Rich 库生成彩色 CLI 排班报告，含护士班表、冲突说明、统计摘要。
"""
from typing import List, Dict, Optional, Tuple
from datetime import datetime

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import box as rich_box

from .solver import CpSolver, CpSolverResponse
from .models import Nurse, Shift, ShiftType


# ASCII 艺术风格的班次 emoji
SHIFT_EMOJI = {0: "🌅", 1: "🌇", 2: "🌙", 3: "🌙"}

# 班次中文名
SHIFT_NAME_CN = {
    "EARLY": "早",
    "MIDDLE": "中",
    "LATE": "夜",
    "NIGHT": "深夜",
}


class ReportGenerator:
    """彩色 CLI 报告生成器"""

    def __init__(self, solver: CpSolver, console: Optional[Console] = None):
        """初始化报告生成器

        Args:
            solver: CP-SAT 求解器
            console: Rich 控制台对象（默认创建新实例）
        """
        self.solver = solver
        self.console = console or Console()

    def generate_schedule_table(self) -> Table:
        """生成排班表

        Returns:
            Rich Table 对象
        """
        table = Table(
            title="📋 护士排班表",
            show_header=True,
            header_style="bold cyan",
            box=rich_box.ROUNDED,
            padding=1,
        )

        # 获取所有班次按日期分组
        shifts_by_date: Dict[str, List[Tuple[int, Shift]]] = {}
        for shift_idx in range(self.solver.engine.shift_count):
            shift = self.solver.engine.get_shift_by_index(shift_idx)
            date_str = shift.date[:5]  # 取 "YYYY-MM-DD" 前5个字符即 "MM-DD"
            if date_str not in shifts_by_date:
                shifts_by_date[date_str] = []
            shifts_by_date[date_str].append((shift_idx, shift))

        # 添加表头
        header_row = ["护士姓名"]
        dates_sorted = sorted(shifts_by_date.keys())
        for date_str in dates_sorted:
            # 简化日期显示
            header_row.append(date_str)
        table.add_column(header_row[0], style="bold green", min_width=12)
        for col in header_row[1:]:
            table.add_column(col, justify="center", min_width=8)

        # 添加数据行
        for nurse_idx in range(self.solver.engine.nurse_count):
            nurse = self.solver.engine.get_nurse_by_index(nurse_idx)
            row = [nurse.name]

            for date_str in dates_sorted:
                # 找到该护士在这一天的班次
                day_shifts = shifts_by_date[date_str]
                day_assignments = []
                for shift_idx, shift in day_shifts:
                    if self.solver._solution and self.solver._solution.get((nurse_idx, shift_idx), False):
                        emoji = SHIFT_EMOJI.get(shift.shift_type, "❓")
                        day_assignments.append(emoji)

                if day_assignments:
                    row.append("".join(day_assignments))
                else:
                    row.append("⛔")

            table.add_row(*row)

        return table

    def generate_conflict_report(self) -> List[Panel]:
        """生成约束冲突说明面板列表

        Returns:
            Panel 列表
        """
        panels = []

        # 分析未满足偏好
        unmet_prefs = self._analyze_unmet_preferences()
        if unmet_prefs:
            content = "\n".join(unmet_prefs)
            panels.append(Panel(
                content,
                title="⚠️ 未满足的班次偏好",
                border_style="yellow",
                padding=1,
            ))

        # 分析年资公平问题
        seniority_issues = self._analyze_seniority_gap()
        if seniority_issues:
            content = "\n".join(seniority_issues)
            panels.append(Panel(
                content,
                title="⚖️ 年资公平提醒",
                border_style="cyan",
                padding=1,
            ))

        # 分析夜班分布
        night_issues = self._analyze_night_distribution()
        if night_issues:
            content = "\n".join(night_issues)
            panels.append(Panel(
                content,
                title="🌙 夜班分布情况",
                border_style="magenta",
                padding=1,
            ))

        return panels

    def _analyze_unmet_preferences(self) -> List[str]:
        """分析未满足的班次偏好

        Returns:
            未满足偏好说明列表
        """
        issues = []
        if self.solver._solution is None:
            return issues

        for nurse_idx, nurse in enumerate(self.solver.engine.nurses):
            if not nurse.preferences:
                continue

            # 统计该护士实际拿到的班次类型
            received_types = set()
            for shift_idx in range(self.solver.engine.shift_count):
                if self.solver._solution.get((nurse_idx, shift_idx), False):
                    shift = self.solver.engine.get_shift_by_index(shift_idx)
                    received_types.add(shift.shift_type)

            # 检查是否有偏好未被满足
            unmet = set(nurse.preferences) - received_types
            if unmet:
                unmet_names = [SHIFT_NAME_CN.get(t, t) for t in unmet]
                issues.append(f"• {nurse.name}：希望{SHIFT_NAME_CN.get(list(nurse.preferences)[0], '未知')}班但本周未轮到")

        return issues

    def _analyze_seniority_gap(self) -> List[str]:
        """分析年资公平问题

        Returns:
            年资公平说明列表
        """
        issues = []
        if self.solver._solution is None:
            return issues

        # 统计每名护士的总班次
        nurse_counts = {}
        for nurse_idx in range(self.solver.engine.nurse_count):
            count = sum(
                1 for shift_idx in range(self.solver.engine.shift_count)
                if self.solver._solution.get((nurse_idx, shift_idx), False)
            )
            nurse = self.solver.engine.get_nurse_by_index(nurse_idx)
            nurse_counts[nurse.name] = (nurse.seniority, count)

        if not nurse_counts:
            return issues

        # 按年资排序
        sorted_nurses = sorted(nurse_counts.items(), key=lambda x: x[1][0])
        max_count = max(c[1] for c in nurse_counts.values())
        min_count = min(c[1] for c in nurse_counts.values())

        if max_count - min_count > 3:
            # 差距过大，给出提示
            for name, (seniority, count) in sorted_nurses[:2]:
                if count < max_count - 1:
                    issues.append(f"• {name}（年资 {seniority} 级）：本周期 {count} 班，高年资护士适当轮换")

        return issues

    def _analyze_night_distribution(self) -> List[str]:
        """分析夜班分布

        Returns:
            夜班分布说明列表
        """
        issues = []
        if self.solver._solution is None:
            return issues

        # 统计每名护士的夜班数
        night_counts = {}
        for nurse_idx in range(self.solver.engine.nurse_count):
            count = sum(
                1 for shift_idx in range(self.solver.engine.shift_count)
                if self.solver._solution.get((nurse_idx, shift_idx), False)
                and self.solver.engine.get_shift_by_index(shift_idx).shift_type == 3
            )
            nurse = self.solver.engine.get_nurse_by_index(nurse_idx)
            night_counts[nurse.name] = count

        if not night_counts:
            return issues

        max_night = max(night_counts.values())
        min_night = min(night_counts.values())

        if max_night - min_night > 2:
            for name, count in night_counts.items():
                if count == max_night and count > 2:
                    issues.append(f"• {name}：本周期 {count} 次夜班，为夜班较多护士")

        return issues

    def generate_statistics(self) -> Table:
        """生成统计表

        Returns:
            Rich Table 对象
        """
        stats = self.solver.get_statistics()

        table = Table(
            title="📊 排班统计",
            show_header=True,
            header_style="bold cyan",
            box=rich_box.ROUNDED,
            padding=1,
        )

        table.add_column("指标", style="bold yellow", min_width=20)
        table.add_column("数值", justify="right", min_width=15)

        # 基本信息
        table.add_row("求解状态", stats.get("status", "UNKNOWN"))
        table.add_row("总班次分配", str(stats.get("total_assignments", 0)))
        table.add_row("偏好满足率", f"{stats.get('preference_satisfaction_rate', 0):.1f}%")

        # 班次类型分布
        shift_counts = stats.get("shift_type_counts", {})
        table.add_row("早班次数", str(shift_counts.get("EARLY", 0)))
        table.add_row("中班次数", str(shift_counts.get("MIDDLE", 0)))
        table.add_row("夜班次数", str(shift_counts.get("LATE", 0)))
        table.add_row("深夜班次数", str(shift_counts.get("NIGHT", 0)))

        # 目标函数值
        obj_val = stats.get("objective_value")
        if obj_val is not None:
            table.add_row("目标函数值", str(obj_val))

        return table

    def generate_solve_status_panel(self) -> Panel:
        """生成求解状态面板

        Returns:
            状态 Panel
        """
        if self.solver.response is None:
            return Panel(
                "状态：未知",
                title="🔍 求解状态",
                border_style="red",
            )

        status = self.solver.response.status

        # 根据状态选择样式
        style_map = {
            "OPTIMAL": ("green", "✅ 最优解"),
            "FEASIBLE": ("yellow", "⚠️ 可行解（非最优）"),
            "INFEASIBLE": ("red", "❌ 无解，需调整约束"),
            "TIMEOUT": ("red", "⏱️ 超时，返回当前最优解"),
            "UNKNOWN": ("white", "❓ 未知状态"),
        }

        style, label = style_map.get(status, ("white", "❓ 未知状态"))

        # 获取求解时间
        if self.solver.solver:
            wall_time = self.solver.solver.WallTime()
            time_str = f"（耗时 {wall_time:.2f} 秒）"
        else:
            time_str = ""

        content = f"{label} {time_str}"

        return Panel(
            content,
            title="🔍 求解状态",
            border_style=style,
            padding=1,
        )

    def generate_ascii_schedule_board(self) -> Table:
        """生成 ASCII 艺术风格的周班表

        Returns:
            周班表 Table
        """
        # 按日期分组
        shifts_by_date: Dict[str, List[Tuple[int, Shift]]] = {}
        for shift_idx in range(self.solver.engine.shift_count):
            shift = self.solver.engine.get_shift_by_index(shift_idx)
            date_str = shift.date[:5]  # 取 "YYYY-MM-DD" 前5个字符即 "MM-DD"
            if date_str not in shifts_by_date:
                shifts_by_date[date_str] = []
            shifts_by_date[date_str].append((shift_idx, shift))

        dates_sorted = sorted(shifts_by_date.keys())

        # 创建ASCII班表
        table = Table(
            title="📅 周班表（ASCII 风格）",
            show_header=True,
            header_style="bold cyan",
            box=rich_box.SIMPLE,
            padding=0,
        )

        # 表头
        header = ["护士"]
        for date_str in dates_sorted:
            header.append(date_str)
        for h in header:
            table.add_column(h, justify="center")

        # 数据行
        for nurse_idx in range(self.solver.engine.nurse_count):
            nurse = self.solver.engine.get_nurse_by_index(nurse_idx)
            row = [f"[bold]{nurse.name[:4]}[/bold]"]

            for date_str in dates_sorted:
                day_shifts = shifts_by_date[date_str]
                chars = []
                for shift_idx, shift in day_shifts:
                    if self.solver._solution and self.solver._solution.get((nurse_idx, shift_idx), False):
                        emoji = SHIFT_EMOJI.get(shift.shift_type, "?")
                        chars.append(emoji)

                if chars:
                    row.append("".join(chars))
                else:
                    row.append("·")

            table.add_row(*row)

        return table

    def print_report(self):
        """输出完整报告到控制台"""
        self.console.print("\n")
        self.console.print(Panel.fit(
            "[bold cyan]护理排班CP-SAT公平求解器[/bold cyan]",
            border_style="cyan",
            padding=1,
        ))
        self.console.print("\n")

        # 求解状态
        status_panel = self.generate_solve_status_panel()
        self.console.print(status_panel)
        self.console.print("\n")

        # 统计信息
        stats_table = self.generate_statistics()
        self.console.print(stats_table)
        self.console.print("\n")

        # ASCII 班表
        ascii_board = self.generate_ascii_schedule_board()
        self.console.print(ascii_board)
        self.console.print("\n")

        # 冲突说明
        conflict_panels = self.generate_conflict_report()
        if conflict_panels:
            for panel in conflict_panels:
                self.console.print(panel)
                self.console.print("\n")

        # 详细排班表
        schedule_table = self.generate_schedule_table()
        self.console.print(schedule_table)
        self.console.print("\n")