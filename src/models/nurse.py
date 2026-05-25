"""护士数据模型"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional


@dataclass
class Nurse:
    """护士数据类

    属性:
        id: 工号
        name: 姓名
        seniority: 年资等级（1-5，5最高）
        preferences: 班次偏好，字典格式 {0: preference_score, 1: preference_score, ...}
                   shift_type: 0=早班, 1=中班, 2=夜班
                   preference_score: 1=强烈偏好, 2=一般偏好, 3=可以接受
        special_constraints: 特殊约束，列表格式 ["constraint1", "constraint2"]
    """
    id: str
    name: str
    seniority: int
    preferences: Dict[int, int] = field(default_factory=dict)
    special_constraints: List[str] = field(default_factory=list)

    def __repr__(self) -> str:
        return (f"Nurse(id={self.id!r}, name={self.name!r}, "
                f"seniority={self.seniority}, preferences={self.preferences}, "
                f"special_constraints={self.special_constraints})")

    def get_preference_score(self, shift_type: int) -> int:
        """获取对指定班次的偏好分数（越小越偏好）"""
        return self.preferences.get(shift_type, 3)  # 默认3表示可以接受

    def prefers_shift(self, shift_type: int) -> bool:
        """是否强烈偏好某班次"""
        return self.get_preference_score(shift_type) == 1