"""
滑坡风险智能研判模型 — AHP + RandomForest 混合方案

方案A: AHP层次分析法（主模型，100%专家知识驱动）
  - 基于《滑坡防治工程勘查规范》GB/T 32864-2016
  - Saaty 1-9标度法构建判断矩阵
  - 特征值法权重计算 + 一致性检验(CR<0.1)
  - 无需训练数据，完全基于公开发表的专家知识

方案B: RandomForest（可选增强模块）
  - 需要真实滑坡案例数据训练
  - 推荐数据源: NASA Global Landslide Catalog
  - 无数据时自动降级为纯AHP模式

混合策略: 有RF → 0.6×RF+0.4×AHP | 无RF → 纯AHP
"""

import os, sys
import numpy as np
import pandas as pd
import joblib

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

# ============================================================
# 六个评估因子
# ============================================================
FACTORS = [
    "slope_deg",              # ① 边坡坡度(°)
    "weathering_level",       # ② 岩体风化程度(1-5)
    "annual_rainfall_mm",     # ③ 年降雨量(mm)
    "vegetation_cover_pct",   # ④ 植被覆盖率(%)
    "crack_density_per_m2",   # ⑤ 裂隙密度(条/m²)
    "fault_distance_km",      # ⑥ 距断层距离(km)
]

FACTOR_NAMES_CN = [
    "边坡坡度",
    "岩体风化程度",
    "年降雨量",
    "植被覆盖率",
    "裂隙密度",
    "距断层距离",
]

# 风险等级
RISK_LEVELS = ["🟢 低风险", "🟡 中风险", "🟠 高风险", "🔴 极高风险"]


# ============================================================
# 方案A: AHP层次分析法
# ============================================================
class AHP_Landslide:
    """
    基于层次分析法的滑坡风险评估

    判断矩阵依据:
    - 《滑坡防治工程勘查规范》GB/T 32864-2016
    - Saaty 1-9标度法
    """
    def __init__(self):
        # Saaty 1-9 判断矩阵（6×6）
        # 行/列: 坡度, 风化, 降雨, 植被, 裂隙, 断层距
        self.matrix = np.array([
            [1,   2,   1,   3,   1/2, 4  ],  # 坡度
            [1/2, 1,   1/2, 2,   1/3, 3  ],  # 风化
            [1,   2,   1,   3,   1/2, 4  ],  # 降雨
            [1/3, 1/2, 1/3, 1,   1/4, 2  ],  # 植被
            [2,   3,   2,   4,   1,   5  ],  # 裂隙
            [1/4, 1/3, 1/4, 1/2, 1/5, 1  ],  # 断层距
        ])

        self.n = 6
        self._calc_weights()

    def _calc_weights(self):
        """计算权重向量 + 一致性检验"""
        # 特征值法
        eigenvalues, eigenvectors = np.linalg.eig(self.matrix)
        max_idx = np.argmax(eigenvalues.real)
        lambda_max = eigenvalues[max_idx].real
        self.weights = np.abs(eigenvectors[:, max_idx].real)
        self.weights = self.weights / self.weights.sum()

        # 一致性检验
        CI = (lambda_max - self.n) / (self.n - 1)
        RI_dict = {1:0, 2:0, 3:0.58, 4:0.90, 5:1.12, 6:1.24, 7:1.32}
        RI = RI_dict.get(self.n, 1.24)
        self.CR = CI / RI if RI > 0 else 0

        print(f"[AHP] 权重: {dict(zip(FACTOR_NAMES_CN, self.weights.round(3)))}")
        print(f"[AHP] 最大特征值: {lambda_max:.4f}, CR: {self.CR:.4f} {'OK' if self.CR < 0.1 else 'WARN 需调整'}")

    def normalize_inputs(self, inputs_dict):
        """
        将原始输入标准化到0-1

        inputs_dict: {
            "slope_deg": float,
            "weathering_level": int(1-5),
            "annual_rainfall_mm": float,
            "vegetation_cover_pct": float,
            "crack_density_per_m2": float,
            "fault_distance_km": float,
        }
        """
        s = [0]*6

        # 坡度: 越大越危险, 正相关
        s[0] = np.clip(inputs_dict["slope_deg"] / 60.0, 0, 1)
        # 风化: 越高越危险
        s[1] = inputs_dict["weathering_level"] / 5.0
        # 降雨: 越大越危险
        s[2] = np.clip(inputs_dict["annual_rainfall_mm"] / 2500.0, 0, 1)
        # 植被: 越低越危险(负相关)
        s[3] = 1 - np.clip(inputs_dict["vegetation_cover_pct"] / 100.0, 0, 1)
        # 裂隙: 密度越大越危险
        s[4] = np.clip(inputs_dict["crack_density_per_m2"] / 15.0, 0, 1)
        # 断层距: 越近越危险(负相关)
        s[5] = 1 - np.clip(inputs_dict["fault_distance_km"] / 30.0, 0, 1)

        return np.array(s)

    def predict(self, inputs_dict):
        """
        AHP综合评估

        Returns: dict with risk_score, risk_level, factor_contributions
        """
        s = self.normalize_inputs(inputs_dict)
        risk_score = np.dot(self.weights, s)  # 0~1

        # 因子贡献度
        contributions = self.weights * s
        factor_detail = []
        for i, (name, w, si, ci) in enumerate(zip(FACTOR_NAMES_CN, self.weights, s, contributions)):
            factor_detail.append({
                "factor": name,
                "weight": round(w, 3),
                "normalized_value": round(si, 3),
                "contribution": round(ci, 3),
                "percentage": round(ci / (risk_score + 1e-8) * 100, 1),
            })

        # 分级
        if risk_score < 0.25:
            level_idx = 0
        elif risk_score < 0.45:
            level_idx = 1
        elif risk_score < 0.65:
            level_idx = 2
        else:
            level_idx = 3

        return {
            "risk_score": round(risk_score, 4),
            "risk_level": RISK_LEVELS[level_idx],
            "risk_level_idx": level_idx,
            "factor_contributions": factor_detail,
            "method": "AHP",
        }


# ============================================================
# 方案B: RandomForest 数据驱动
# ============================================================
class RF_Landslide:
    """
    RandomForest滑坡风险预测

    训练数据: landslide_data.csv
    """
    def __init__(self):
        self.model = None
        self.scaler = None
        self.trained = False

    def train(self, csv_path=None):
        """训练RF模型"""
        if csv_path is None:
            csv_path = os.path.join(BASE_DIR, "data", "landslide_data.csv")

        if not os.path.exists(csv_path):
            print(f"[RF] 训练数据不存在: {csv_path}")
            return False

        from sklearn.ensemble import RandomForestClassifier
        from sklearn.preprocessing import StandardScaler
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import classification_report

        df = pd.read_csv(csv_path)
        X = df[FACTORS].values
        y = df["landslide"].values

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )

        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)

        self.model = RandomForestClassifier(
            n_estimators=100, max_depth=8, min_samples_split=20,
            class_weight="balanced", random_state=42, n_jobs=-1
        )
        self.model.fit(X_train_scaled, y_train)

        # 评估
        y_pred = self.model.predict(self.scaler.transform(X_test))
        from sklearn.metrics import accuracy_score, f1_score
        acc = accuracy_score(y_test, y_pred)
        f1 = f1_score(y_test, y_pred)
        print(f"[RF] 训练完成: Acc={acc:.3f}, F1={f1:.3f}")

        # 特征重要性
        print("[RF] 特征重要性:")
        for name, imp in sorted(zip(FACTOR_NAMES_CN, self.model.feature_importances_),
                                key=lambda x: -x[1]):
            print(f"  {name}: {imp:.3f}")

        self.trained = True
        return True

    def predict(self, inputs_dict):
        """单样本预测"""
        if not self.trained:
            return None

        X = np.array([[inputs_dict[f] for f in FACTORS]])
        X_scaled = self.scaler.transform(X)
        prob = self.model.predict_proba(X_scaled)[0, 1]  # 滑坡概率
        return round(prob, 4)


# ============================================================
# 混合模型: AHP + RF
# ============================================================
class HybridPredictor:
    """
    AHP + RF 混合风险研判

    策略:
    - 有RF模型时: risk = 0.6*RF概率 + 0.4*AHP评分
    - 无RF模型时: 纯AHP
    """
    def __init__(self):
        self.ahp = AHP_Landslide()
        self.rf = RF_Landslide()

    def load_or_train_rf(self):
        """加载已有RF模型或训练新模型"""
        csv_path = os.path.join(BASE_DIR, "data", "landslide_data.csv")
        if os.path.exists(csv_path):
            return self.rf.train(csv_path)
        return False

    def predict(self, inputs_dict):
        """
        综合研判

        inputs_dict: 6因子字典
        Returns: 完整风险评估结果
        """
        # AHP评估
        ahp_result = self.ahp.predict(inputs_dict)

        # RF评估
        rf_prob = self.rf.predict(inputs_dict) if self.rf.trained else None

        # 混合评分
        if rf_prob is not None:
            combined = round(0.6 * rf_prob + 0.4 * ahp_result["risk_score"], 4)
            method = "AHP(40%) + RF(60%)"
        else:
            combined = ahp_result["risk_score"]
            method = "仅AHP (RF模型未训练)"
            rf_prob = combined  # fallback

        # 风险等级
        if combined < 0.25:
            level_idx = 0
        elif combined < 0.45:
            level_idx = 1
        elif combined < 0.65:
            level_idx = 2
        else:
            level_idx = 3

        suggestions = self._get_suggestions(level_idx, inputs_dict)

        return {
            "risk_score": combined,
            "risk_level": RISK_LEVELS[level_idx],
            "risk_level_idx": level_idx,
            "method": method,
            "ahp_score": ahp_result["risk_score"],
            "rf_probability": rf_prob,
            "factor_contributions": ahp_result["factor_contributions"],
            "suggestions": suggestions,
        }

    def _get_suggestions(self, level_idx, inputs):
        """根据风险等级生成建议措施"""
        base = [
            "① 定期进行边坡外观巡查，记录裂隙发展情况",
            "② 安装简易裂缝计，监测关键裂隙宽度变化",
            "③ 保持坡面排水沟畅通，防止雨水集中入渗",
        ]
        if level_idx == 0:  # 低风险
            base.append("④ 按年度进行边坡安全评估")
        elif level_idx == 1:  # 中风险
            base.append("④ 每季度进行边坡安全检查")
            base.append("⑤ 考虑局部锚杆加固")
        elif level_idx == 2:  # 高风险
            base.append("④ 立即安装自动化监测设备(测斜仪/裂缝计/GNSS)")
            base.append("⑤ 制定应急预案，设置警戒线和警示标识")
            base.append("⑥ 组织专家现场踏勘评估")
            base.append("⑦ 考虑挂网喷锚支护或抗滑桩加固")
        else:  # 极高风险
            base.append("④ 🚨 立即上报地质灾害主管部门")
            base.append("⑤ 疏散危险区人员，设置封锁线")
            base.append("⑥ 24小时不间断监测，加密巡查频次")
            base.append("⑦ 启动地质灾害应急预案")
            base.append("⑧ 组织专家评估是否需要工程治理或搬迁避让")

        return base


# ============================================================
# 工厂函数
# ============================================================
def create_predictor():
    p = HybridPredictor()
    p.load_or_train_rf()
    return p


if __name__ == "__main__":
    print("=" * 50)
    print("  滑坡风险研判模型测试")
    print("=" * 50)

    p = create_predictor()

    # 测试1: 危险边坡
    sample = {
        "slope_deg": 42,
        "weathering_level": 4,
        "annual_rainfall_mm": 1800,
        "vegetation_cover_pct": 15,
        "crack_density_per_m2": 8.5,
        "fault_distance_km": 1.2,
    }
    result = p.predict(sample)
    print(f"\n测试边坡: {result['risk_level']} (score={result['risk_score']}, method={result['method']})")
    for c in result["factor_contributions"][:3]:
        print(f"  {c['factor']}: 贡献 {c['percentage']}%")
    print("建议措施:")
    for s in result["suggestions"]:
        print(f"  {s}")
