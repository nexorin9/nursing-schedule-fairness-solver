"""JSON 配置文件加载模块

支持通过 JSON 配置文件设置所有参数，方便护士长保存和复用配置。
"""
import json
from typing import Dict, Any, Optional
from pathlib import Path


def load_config(json_path: str) -> Dict[str, Any]:
    """加载 JSON 配置文件

    Args:
        json_path: JSON 配置文件路径

    Returns:
        配置字典

    配置格式示例:
    {
        "nurses_data": "data/nurses_sample.json",
        "shifts_data": "data/shifts_sample.json",
        "constraints": {
            "max_night_shifts_per_week": 3,
            "max_consecutive_days": 5,
            "max_seniority_gap": 2,
            "holiday_rotation_years": 2,
            "min_shifts_per_week": 0,
            "max_shifts_per_week": 6,
            "holidays": ["2026-01-01", "2026-02-17"]
        },
        "max_seconds": 30,
        "output": "output/schedule.csv",
        "export_csv": "output/schedule.csv",
        "export_stats_csv": "output/stats.csv",
        "history": "data/history.csv",
        "verbose": true
    }
    """
    path = Path(json_path)
    if not path.exists():
        raise FileNotFoundError(f"配置文件不存在: {json_path}")

    with open(path, 'r', encoding='utf-8') as f:
        config = json.load(f)

    return config


def validate_config(config: Dict[str, Any]) -> tuple[bool, Optional[str]]:
    """验证配置文件是否包含必要字段

    Args:
        config: 配置字典

    Returns:
        (是否有效, 错误消息)
    """
    # 检查必要的数据文件路径
    if "nurses_data" not in config:
        return False, "缺少 'nurses_data' 字段"
    if "shifts_data" not in config:
        return False, "缺少 'shifts_data' 字段"
    if "constraints_data" not in config:
        # 允许使用内联 constraints
        if "constraints" not in config:
            return False, "缺少 'constraints_data' 或 'constraints' 字段"

    return True, None


def merge_cli_and_config(
    cli_args: Dict[str, Any],
    config: Dict[str, Any]
) -> Dict[str, Any]:
    """合并 CLI 参数和配置文件

    CLI 参数优先级更高。

    Args:
        cli_args: CLI 参数字典
        config: 配置文件字典

    Returns:
        合并后的参数字典
    """
    merged = config.copy()

    # CLI 参数覆盖配置文件
    for key, value in cli_args.items():
        if value is not None:
            merged[key] = value

    return merged