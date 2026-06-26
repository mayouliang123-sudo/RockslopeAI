"""
滑坡风险分析引擎 — 综合裂隙检测结果 + 多因素研判
"""

import os, sys
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)


# 岩体风化程度描述
WEATHERING_DESC = {
    1: "微风化 — 岩体完整，裂隙不发育",
    2: "弱风化 — 岩体较完整，少量裂隙",
    3: "中等风化 — 裂隙较发育，局部岩体破碎",
    4: "强风化 — 岩体破碎，裂隙密集发育",
    5: "全风化 — 岩体极破碎，接近土状",
}

# 坡度分级
SLOPE_GRADES = [
    (5, "极缓坡 — 基本无滑坡风险"),
    (15, "缓坡 — 滑坡风险较低"),
    (25, "中坡 — 需关注稳定性"),
    (35, "陡坡 — 滑坡风险较高"),
    (45, "极陡坡 — 极易发生滑坡"),
    (99, "悬崖 — 极高滑坡崩塌风险"),
]


def classify_slope(deg):
    """坡度分级"""
    for threshold, desc in SLOPE_GRADES:
        if deg < threshold:
            return desc
    return SLOPE_GRADES[-1][1]


def analyze_joint_risk(crack_result, env_factors):
    """
    综合裂隙检测结果与环境因子进行分析

    Parameters
    ----------
    crack_result : dict
        裂隙CNN检测结果 {"class": "有裂隙"/"无裂隙", "confidence": 0.95}
    env_factors : dict
        环境因子 {"slope_deg": 42, "weathering": 4, "rainfall": 1500}

    Returns
    -------
    dict 综合分析文本
    """
    lines = []

    # 1. 裂隙分析
    if crack_result["class"] == "有裂隙":
        lines.append(f"⚠ 检测到岩体裂隙 (置信度 {crack_result['confidence']*100:.0f}%)")
        if crack_result["confidence"] > 0.8:
            lines.append("  裂隙特征明显，建议实测裂隙宽度和密度")
    else:
        lines.append(f"✅ 未检测到明显裂隙 (置信度 {crack_result['confidence']*100:.0f}%)")

    # 2. 坡度分析
    slope_desc = classify_slope(env_factors.get("slope_deg", 0))
    lines.append(f"📐 {slope_desc}")

    # 3. 风化程度
    wl = env_factors.get("weathering_level", 1)
    lines.append(f"🪨 {WEATHERING_DESC.get(wl, '未知')}")

    # 4. 综合判断
    has_crack = crack_result["class"] == "有裂缝"
    slope_dangerous = env_factors.get("slope_deg", 0) > 35
    weathering_bad = env_factors.get("weathering_level", 1) >= 4

    if has_crack and slope_dangerous and weathering_bad:
        lines.append("\n🚨 综合警示: 裂隙+陡坡+强风化，滑坡风险极高！")
    elif has_crack and (slope_dangerous or weathering_bad):
        lines.append("\n⚠ 综合提示: 存在危险组合，建议尽快评估")
    else:
        lines.append("\n✅ 综合评估: 当前风险可控，按计划巡检")

    return "\n".join(lines)


def get_risk_radar_data(result):
    """
    从研判结果提取雷达图数据（用于前端展示）
    """
    return {
        "factors": [c["factor"] for c in result["factor_contributions"]],
        "contributions": [c["contribution"] for c in result["factor_contributions"]],
        "percentages": [c["percentage"] for c in result["factor_contributions"]],
    }
