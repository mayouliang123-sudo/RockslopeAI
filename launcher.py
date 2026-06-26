"""
RockSlopeAI 启动器
自动检查环境、安装依赖、配置Streamlit、启动服务
"""
import os, sys, subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

def setup_streamlit():
    """配置Streamlit：空邮箱、关遥测、关CORS"""
    d = os.path.join(os.path.expanduser("~"), ".streamlit")
    os.makedirs(d, exist_ok=True)
    cred = os.path.join(d, "credentials.toml")
    if not os.path.exists(cred):
        with open(cred, "w", encoding="utf-8") as f:
            f.write('[general]\nemail = ""\n')
    cfg = os.path.join(d, "config.toml")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write("[browser]\ngatherUsageStats = false\n[server]\nenableXsrfProtection = false\nenableCORS = false\nheadless = true\n")

def install_deps():
    """检查关键依赖并安装"""
    req = os.path.join(BASE_DIR, "requirements.txt")
    missing = []
    for m in ["streamlit","torch","torchvision","numpy","pandas","cv2","PIL","sklearn","matplotlib","plotly","docx"]:
        try:
            if m == "cv2": __import__("cv2")
            elif m == "PIL": from PIL import Image
            elif m == "sklearn": __import__("sklearn")
            elif m == "docx": __import__("docx")
            else: __import__(m)
        except ImportError:
            missing.append(m)
    if missing:
        print(f"[安装] 缺少依赖: {missing}")
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", req,
                       "-i", "https://pypi.tuna.tsinghua.edu.cn/simple",
                       "--trusted-host", "pypi.tuna.tsinghua.edu.cn"], cwd=BASE_DIR)

if __name__ == "__main__":
    print("=" * 60)
    print("  RockSlopeAI — 危岩边坡裂隙检测+滑坡风险智能研判")
    print("=" * 60)
    setup_streamlit()
    install_deps()
    print("\n[启动] http://localhost:8503")
    sys.argv = ["streamlit", "run", os.path.join(BASE_DIR, "app.py"),
                "--server.port", "8503", "--server.headless", "true"]
    subprocess.run([sys.executable, "-m"] + sys.argv, cwd=BASE_DIR)
