"""
RockSlopeAI — 山区危岩边坡裂隙检测+滑坡风险智能研判平台
Streamlit Web主界面 (4页面)
"""

import os, sys, time, io
import numpy as np
from PIL import Image
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

st.set_page_config(page_title="RockSlopeAI 边坡安全智能研判", page_icon="⛰", layout="wide")

# ===== CSS =====
st.markdown("""<style>
.main-title{font-size:2.2rem;font-weight:800;background:linear-gradient(135deg,#1a237e,#4a148c);-webkit-background-clip:text;-webkit-text-fill-color:transparent;padding:.5rem 0;}
.card{border-radius:14px;padding:1.2rem;margin:.5rem 0;box-shadow:0 3px 15px rgba(0,0,0,.08);border:1px solid #e0e0e0;}
.result-safe{background:linear-gradient(135deg,#e8f5e9,#c8e6c9);border-left:5px solid #4caf50;border-radius:14px;padding:1.2rem;margin:1rem 0;}
.result-danger{background:linear-gradient(135deg,#fbe9e7,#ffccbc);border-left:5px solid #f44336;border-radius:14px;padding:1.2rem;margin:1rem 0;}
.result-warn{background:linear-gradient(135deg,#fff8e1,#ffecb3);border-left:5px solid #ff9800;border-radius:14px;padding:1.2rem;margin:1rem 0;}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def load_models():
    """加载所有模型"""
    from models import load_crack_classifier, load_crack_segmenter, get_landslide_predictor
    clf, dev = load_crack_classifier()
    seg, _ = load_crack_segmenter()
    pred = get_landslide_predictor()
    return clf, seg, pred, dev


# ==================== 页面: 裂隙检测 ====================
def page_crack_detect(model, device):
    st.markdown("## 📸 岩体裂隙智能检测")
    st.markdown("上传边坡岩体照片，AI自动识别是否存在裂隙")
    st.markdown("---")
    c1, c2 = st.columns([1, 1])
    with c1:
        f = st.file_uploader("选择岩体照片", type=["jpg","jpeg","png","bmp"], key="detect_upload")
        if f:
            img = Image.open(f).convert("RGB")
            st.image(img, caption=f.name, width=500)
    with c2:
        if f:
            with st.spinner("AI分析中..."):
                from models import predict_crack
                r = predict_crack(model, img, device)
            cls = "result-danger" if r["class"]=="有裂隙" else "result-safe"
            st.markdown(f'<div class="{cls}"><h3>{"⚠" if r["class"]=="有裂隙" else "✅"} 检测结论: {r["class"]}</h3>', unsafe_allow_html=True)
            # 置信度仪表盘
            fig = go.Figure(go.Indicator(mode="gauge+number", value=r["confidence"]*100,
                title={"text":"置信度","font":{"size":16}},
                number={"suffix":"%","font":{"size":32}},
                gauge={"axis":{"range":[0,100]},"bar":{"color":"#1a237e"},
                       "steps":[{"range":[0,40],"color":"#e8f5e9"},{"range":[40,70],"color":"#fff8e1"},{"range":[70,100],"color":"#fbe9e7"}]}))
            fig.update_layout(height=200, margin=dict(t=20,b=0))
            st.plotly_chart(fig, use_container_width=True)
            probs = r["probabilities"]
            fig2 = go.Figure([go.Bar(y=list(probs.keys()), x=[v*100 for v in probs.values()],
                orientation='h', marker_color=["#4caf50","#f44336"],
                text=[f"{v*100:.1f}%" for v in probs.values()], textposition='outside')])
            fig2.update_layout(height=120, margin=dict(t=5,b=5), xaxis=dict(range=[0,100],title="概率(%)"))
            st.plotly_chart(fig2, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
            st.session_state["detect_result"] = r


# ==================== 页面: 裂隙分割 ====================
def page_crack_seg(model, device):
    st.markdown("## 🔬 裂隙语义分割")
    st.markdown("U-Net像素级裂隙提取，定量计算裂隙率与宽度")
    st.markdown("---")
    c1, c2 = st.columns([1, 1])
    with c1:
        f = st.file_uploader("选择岩体照片", type=["jpg","jpeg","png","bmp"], key="seg_upload")
        if f:
            img = Image.open(f).convert("RGB")
            st.image(img, caption="原始图像", width=400)
    with c2:
        if f:
            with st.spinner("U-Net分割中..."):
                from models import segment_crack
                r = segment_crack(model, img, device)
            # 显示掩膜
            mask_display = (r["mask"] * 255).astype(np.uint8)
            st.image(mask_display, caption=f"裂隙掩膜 (裂隙率: {r['crack_ratio_pct']}%)", width=400, channels="GRAY")
            col_a, col_b, col_c = st.columns(3)
            col_a.metric("裂隙率", f"{r['crack_ratio_pct']}%")
            col_b.metric("估算宽度", f"{r['estimated_width_mm']} mm")
            col_c.metric("裂隙条数", r["crack_count"])
            st.session_state["seg_result"] = r


# ==================== 页面: 滑坡研判 ====================
def page_landslide(predictor):
    st.markdown("## 📊 滑坡风险智能研判")
    st.markdown("综合六大因子，AHP+RF混合模型评估滑坡风险等级")
    st.markdown("---")

    col_left, col_right = st.columns([1, 1])
    with col_left:
        st.markdown("### ⚙ 输入评估因子")
        slope = st.slider("边坡坡度 (°)", 5, 70, 35, 1, help="坡度越大，滑坡风险越高")
        weathering = st.select_slider("岩体风化程度", [1,2,3,4,5], 3,
            help="1=微风化(岩体完整) → 5=全风化(接近土状)")
        rainfall = st.slider("年降雨量 (mm)", 200, 3000, 1200, 50)
        vegetation = st.slider("植被覆盖率 (%)", 0, 100, 40, 5, help="植被越低，水土保持越差")
        crack_density = st.slider("裂隙密度 (条/m²)", 0.0, 20.0, 5.0, 0.5,
            help="可从裂隙分割结果获取")
        fault_dist = st.slider("距断层距离 (km)", 0.0, 50.0, 10.0, 0.5,
            help="距离断层越近，地质越不稳定")

        # 快速预设按钮
        st.caption("快速预设:")
        cols_btn = st.columns(2)
        if cols_btn[0].button("🟢 稳定边坡", use_container_width=True):
            st.session_state.preset = {"slope":15,"weathering":1,"rainfall":600,"vegetation":80,"crack":0.5,"fault":25}
        if cols_btn[1].button("🔴 危险边坡", use_container_width=True):
            st.session_state.preset = {"slope":45,"weathering":5,"rainfall":2000,"vegetation":10,"crack":12,"fault":1}

    with col_right:
        st.markdown("### 📈 研判结果")
        inputs = {"slope_deg": slope, "weathering_level": weathering,
                  "annual_rainfall_mm": rainfall, "vegetation_cover_pct": vegetation,
                  "crack_density_per_m2": crack_density, "fault_distance_km": fault_dist}

        result = predictor.predict(inputs)

        # 风险等级颜色
        level_colors = {0: "#4caf50", 1: "#ff9800", 2: "#f44336", 3: "#b71c1c"}
        color = level_colors[result["risk_level_idx"]]

        st.markdown(f"""
        <div style="background:{color};border-radius:16px;padding:1.5rem;text-align:center;color:white;margin:10px 0;">
            <h2 style="margin:0;font-size:2rem;">{result['risk_level']}</h2>
            <p style="margin:8px 0 0;font-size:1rem;">综合风险评分: {result['risk_score']:.3f} | {result['method']}</p>
        </div>
        """, unsafe_allow_html=True)

        # AHP vs RF
        cm1, cm2 = st.columns(2)
        cm1.metric("AHP评分", f"{result['ahp_score']:.3f}")
        cm2.metric("RF概率", f"{result['rf_probability']:.3f}")

        # 因子贡献雷达图
        radar_data = result["factor_contributions"]
        fig = go.Figure(go.Scatterpolar(
            r=[d["percentage"] for d in radar_data],
            theta=[d["factor"] for d in radar_data],
            fill="toself", marker=dict(color=color),
            name="因子贡献度(%)"
        ))
        fig.update_layout(polar=dict(radialaxis=dict(range=[0, 100])), height=320, margin=dict(t=20,b=20))
        st.plotly_chart(fig, use_container_width=True)

        # 建议措施
        st.markdown("### 📋 防治建议")
        for s in result["suggestions"]:
            st.markdown(f"- {s}")

        st.session_state["landslide_result"] = result
        st.session_state["landslide_inputs"] = inputs


# ==================== 页面: 报告中心 ====================
def page_report():
    st.markdown("## 📄 报告中心")
    st.markdown("一键生成Word综合检测评估报告")
    st.markdown("---")

    has_detect = "detect_result" in st.session_state
    has_seg = "seg_result" in st.session_state
    has_landslide = "landslide_result" in st.session_state

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### 当前会话数据")
        st.markdown(f"- 裂隙检测: {'✅ 已完成' if has_detect else '❌ 未检测'}")
        st.markdown(f"- 裂隙分割: {'✅ 已完成' if has_seg else '❌ 未检测'}")
        st.markdown(f"- 滑坡研判: {'✅ 已完成' if has_landslide else '❌ 未研判'}")

    with col2:
        st.markdown("### 📄 项目报告")
        st.markdown("生成完整的项目设计报告\n(2500+字, 6章, Word格式)")
        if st.button("📥 生成项目报告 (Word)", type="primary", use_container_width=True):
            with st.spinner("生成中..."):
                from llm.report_generator import build
                build()
                report_path = os.path.join(BASE_DIR, "危岩边坡裂隙检测与滑坡风险研判_项目报告.docx")
                if os.path.exists(report_path):
                    with open(report_path, "rb") as fp:
                        st.download_button("📥 下载项目报告 (.docx)", fp,
                            "危岩边坡裂隙检测与滑坡风险研判_项目报告.docx",
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            use_container_width=True)
                    st.success("报告生成成功！")


# ==================== 主入口 ====================
def main():
    with st.sidebar:
        st.markdown("## ⛰ RockSlopeAI")
        st.markdown("危岩边坡裂隙检测+滑坡风险研判")
        st.markdown("---")
        page = st.radio("导航", ["📸 裂隙检测", "🔬 裂隙分割", "📊 滑坡研判", "📄 报告中心"], label_visibility="collapsed")
        st.markdown("---")
        try:
            clf, seg, pred, dev = load_models()
            st.success(f"模型就绪 | {dev.upper()}")
        except Exception as e:
            st.error(f"加载失败: {e}")
            clf = seg = pred = dev = None
        st.markdown("---")
        st.caption("组长: 张俊杰 | 组员: 罗颖杰 罗俊轩")
        st.caption(f"© 2026 RockSlopeAI")

    if page == "📸 裂隙检测":
        if clf: page_crack_detect(clf, dev)
        else: st.warning("模型未加载")
    elif page == "🔬 裂隙分割":
        if seg: page_crack_seg(seg, dev)
        else: st.warning("模型未加载")
    elif page == "📊 滑坡研判":
        if pred: page_landslide(pred)
        else: st.warning("模型未加载")
    elif page == "📄 报告中心":
        page_report()


if __name__ == "__main__":
    main()
