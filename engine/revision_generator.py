# -*- coding: utf-8 -*-
"""
智审云筑 - 修订建议生成器（RevisionGenerator）
================================================
基于偏差类型生成结构化整改建议：
- 缺失类 → 补充措施 + 验收记录双动作
- 数值类 → 按条文参数反向给出目标值
- 强制类 → 标注"强制性条文"并要求停止作业整改
"""
import re


class RevisionGenerator:
    def generate(self, clause_ref, level, desc, clause_text="") -> str:
        if not desc:
            return ""
        # 数值类：从条文提取目标参数
        nums = re.findall(r"(\d+(?:\.\d+)?)\s*(mm|m|MPa|d|天|层|%|℃|小时)?", clause_text)
        target = ""
        if nums:
            v, u = nums[0]
            target = f"（条文目标参数：{v}{u}）"

        if "未设置" in desc or "未安装" in desc or "未加设" in desc:
            return f"补充设置相应设施并组织专项验收，留存影像与隐蔽工程记录{target}"
        if "未经验收" in desc or "未检测" in desc or "未见证" in desc:
            return f"补做见证取样/检测并出具报告，完善验收签字流程{target}"
        if "不符合" in desc or "低于" in desc or "小于" in desc or "不足" in desc:
            return f"整改至符合条文要求{target}，复测合格后报监理复核"
        if "未" in desc or "缺失" in desc or "未见" in desc:
            return f"补充相应资料/措施，形成闭环记录{target}"
        if level == "严重":
            return f"停止相关作业，按《{clause_ref}》整改并报审{target}"
        return f"核对条文{clause_ref}执行情况，补充记录与验收{target}"
