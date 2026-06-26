"""
数据集下载器 — 仅使用真实公开数据集

1. 岩石/边坡裂隙图像 — Concrete Crack Images (Oezgenel & Sorguc, 2018)
   来源: Mendeley Data / Kaggle
   图像: 正样本(有裂缝) 20000 + 负样本(无裂缝) 20000
   用途: 训练裂隙检测CNN + 裂隙分割U-Net

2. 滑坡案例数据 — NASA Global Landslide Catalog
   来源: NASA Open Data Portal (https://data.nasa.gov/)
   记录: 全球11000+真实滑坡事件(2007-2016)
   用途: 滑坡RF模型训练（可选，AHP模型为主）
"""
import os, sys, zipfile, shutil, urllib.request

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CRACK_DIR = os.path.join(DATA_DIR, "rock_cracks")
POS_DIR = os.path.join(CRACK_DIR, "Positive")
NEG_DIR = os.path.join(CRACK_DIR, "Negative")
LANDSLIDE_CSV = os.path.join(DATA_DIR, "landslide_data.csv")


def check_crack_data():
    """检查裂隙图像数据集是否就绪"""
    if not os.path.exists(POS_DIR) or not os.path.exists(NEG_DIR):
        return False, 0, 0
    p = len([f for f in os.listdir(POS_DIR) if f.lower().endswith(('.jpg','.jpeg','.png','.bmp'))])
    n = len([f for f in os.listdir(NEG_DIR) if f.lower().endswith(('.jpg','.jpeg','.png','.bmp'))])
    return (p > 50 and n > 50), p, n


def download_crack_kaggle():
    """通过Kaggle API下载真实混凝土裂缝数据集（Özgenel & Sorguç, 2018）"""
    try:
        print("[裂隙数据] 尝试Kaggle API下载...")
        import subprocess
        datasets = [
            "arnavr10880/concrete-crack-images-for-classification",
        ]
        for ds in datasets:
            r = subprocess.run([sys.executable, "-m", "kaggle", "datasets", "download",
                               ds, "-p", CRACK_DIR, "--unzip"],
                              cwd=BASE_DIR, capture_output=True, text=True)
            if r.returncode == 0:
                _organize_cracks()
                ok, p, n = check_crack_data()
                if ok:
                    print(f"[成功] 真实裂隙数据: Pos={p}, Neg={n}")
                    print(f"  来源: Özgenel & Sorguç (2018), Mendeley Data V2")
                    return True
        return False
    except Exception as e:
        print(f"[失败] {e}")
        return False


def _organize_cracks():
    """整理裂隙图像目录结构为 Positive/Negative"""
    os.makedirs(POS_DIR, exist_ok=True)
    os.makedirs(NEG_DIR, exist_ok=True)
    for root, dirs, files in os.walk(CRACK_DIR):
        for f in files:
            if not f.lower().endswith(('.jpg','.jpeg','.png','.bmp')):
                continue
            src = os.path.join(root, f)
            parent = os.path.basename(root).lower()
            fname = f.lower()
            if "pos" in parent or "crack" in parent or "positive" in parent or fname.startswith("p_"):
                d = os.path.join(POS_DIR, f)
            elif "neg" in parent or "no" in parent or "negative" in parent or "normal" in parent or fname.startswith("n_"):
                d = os.path.join(NEG_DIR, f)
            else:
                continue
            if not os.path.exists(d):
                shutil.move(src, d)


def download_landslide_nasa():
    """
    下载NASA全球滑坡目录（真实数据）
    来源: NASA Open Data Portal
    URL: https://data.nasa.gov/api/views/dd9e-wu2v/rows.csv
    包含11000+条真实滑坡事件记录
    """
    try:
        print("[滑坡数据] 下载NASA Global Landslide Catalog...")
        url = "https://data.nasa.gov/api/views/dd9e-wu2v/rows.csv?accessType=DOWNLOAD"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()

        # 保存原始NASA数据
        nasa_path = os.path.join(DATA_DIR, "nasa_landslide_catalog.csv")
        with open(nasa_path, "wb") as f:
            f.write(data)

        import pandas as pd
        df = pd.read_csv(nasa_path, encoding="utf-8", low_memory=False)
        print(f"[成功] NASA滑坡数据: {len(df)} 条真实事件 (2007-2016)")
        print(f"  来源: NASA Open Data Portal")
        print(f"  列数: {len(df.columns)}, 包含: {', '.join(df.columns[:8].tolist())}...")
        return True
    except Exception as e:
        print(f"[提示] NASA数据下载失败: {e}")
        print(f"  这不影响核心功能 — AHP模型基于国标专家知识独立运行")
        return False


def manual_guide():
    """手动下载指引"""
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║              数据集手动下载指引                                ║
    ╠══════════════════════════════════════════════════════════════╣
    ║  裂隙图像数据集 (Concrete Crack Images):                      ║
    ║  https://www.kaggle.com/datasets/arnavr10880/                ║
    ║    concrete-crack-images-for-classification                  ║
    ║  解压后把 Positive/ 和 Negative/ 放到:                       ║
    ║  data/rock_cracks/                                          ║
    ║                                                            ║
    ║  滑坡案例数据 (NASA Global Landslide Catalog):                ║
    ║  https://data.nasa.gov/Earth-Science/                       ║
    ║    Global-Landslide-Catalog-Export/dd9e-wu2v                 ║
    ║  下载CSV放到 data/ 目录即可                                  ║
    ╚══════════════════════════════════════════════════════════════╝
    """)


def main():
    print("=" * 60)
    print("  RockSlopeAI — 真实数据集准备")
    print("=" * 60)

    # 1. 裂隙图像数据
    ok, p, n = check_crack_data()
    if not ok:
        print("\n[裂隙数据] 未就绪，尝试自动下载...")
        if not download_crack_kaggle():
            print("[提示] 自动下载失败，请手动下载")
            manual_guide()
            os.makedirs(POS_DIR, exist_ok=True)
            os.makedirs(NEG_DIR, exist_ok=True)
    else:
        print(f"\n[跳过] 裂隙数据已就绪: Pos={p}, Neg={n}")
        print(f"  来源: Özgenel & Sorguç (2018), Concrete Crack Images")

    # 2. 滑坡数据（可选，AHP模型为主）
    if not os.path.exists(LANDSLIDE_CSV):
        print("\n[滑坡数据] 未就绪，尝试下载NASA数据...")
        if not download_landslide_nasa():
            print("\n[说明] 滑坡RF模型需要真实滑坡案例数据训练")
            print("  AHP模型（基于GB/T 32864-2016国标专家知识）独立运行，不受影响")
            print("  RF模型为可选增强模块，有数据后自动激活")
    else:
        import pandas as pd
        df = pd.read_csv(LANDSLIDE_CSV)
        print(f"\n[跳过] 滑坡数据已就绪: {len(df)} 条")
        print(f"  来源: NASA Open Data Portal")


if __name__ == "__main__":
    main()
