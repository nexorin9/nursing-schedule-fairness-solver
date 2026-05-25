"""班次数据模型"""
from dataclasses import dataclass
from enum import IntEnum
from typing import Optional


class ShiftType(IntEnum):
    """班次类型枚举"""
    EARLY = 0   # 早班
    MIDDLE = 1  # 中班
    LATE = 2    # 晚班/中班（有些医院叫法不同）
    NIGHT = 3   # 夜班


@dataclass
class Shift:
    """班次数据类

    属性:
        id: 班次ID，格式 "YYYY-MM-DD-X"（日期-班次类型）
        date: 日期字符串 "YYYY-MM-DD"
        shift_type: 班次类型（0=早班, 1=中班, 2=晚班, 3=夜班）
        required_staff: 必要人手数量
        nurse_ids: 已分配护士ID列表（用于结果存储）
    """
    date: str
    shift_type: int
    required_staff: int = 1
    nurse_ids: list = None
    _id: Optional[str] = None

    def __post_init__(self):
        if self.nurse_ids is None:
            self.nurse_ids = []
        if self._id is None:
            # 自动生成 ID: date-shift_type
            self._id = f"{self.date}-{self.shift_type}"

    @property
    def id(self) -> str:
        """班次ID"""
        return self._id

    def __repr__(self) -> str:
        shift_names = {0: "早班", 1: "中班", 2: "晚班", 3: "夜班"}
        name = shift_names.get(self.shift_type, f"未知({self.shift_type})")
        return (f"Shift(id={self.id!r}, date={self.date!r}, "
                f"shift_type={name}, required_staff={self.required_staff})")