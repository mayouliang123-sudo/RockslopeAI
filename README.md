# RockSlopeAI — 山区危岩边坡裂隙检测+滑坡风险智能研判平台

> 集成 **ResNet18 裂隙检测**、**U-Net 裂隙语义分割**、**AHP+RF 混合滑坡研判** 与 **Word 报告一键生成**，面向山区边坡安全监测的 AI 智能诊断工具。

---

## 项目目录结构

```
RockSlopeAI/
├── app.py                     # Streamlit主界面 (4页面)
├── run.bat                    # 双击运行（自动检测Python+安装依赖）
├── launcher.py                # 一键启动器
├── requirements.txt           # Python依赖清单（精确版本号）
├── README.md                  # 本文件
│
├── data/                      # 数据层
│   ├── dataset_downloader.py  # 真实数据集下载器
│   ├── landslide_data.csv     # 滑坡案例数据（可选，NASA公开数据）
│   └── __init__.py
│
├── models/                    # 模型层
│   ├── crack_cnn.py           # ResNet18裂隙检测CNN
│   ├── crack_seg.py           # U-Net裂隙语义分割
│   ├── landslide_risk.py      # AHP+RF混合滑坡风险研判
│   ├── train.py               # 模型训练脚本
│   └── __init__.py            # 模型加载与推理接口
│
└── llm/                       # 分析引擎层
    ├── risk_analyzer.py       # 滑坡风险综合分析
    ├── report_generator.py    # Word项目报告生成器
    └── __init__.py
```

## 环境要求

| 组件 | 版本要求 |
|------|---------|
| Python | 3.11+ |
| PyTorch | 2.2+ |
| Streamlit | 1.31+ |
| 操作系统 | Windows 10/11 |

## 快速启动

### 方式一：双击运行（推荐）

```
双击 run.bat → 自动检测Python → 安装依赖 → 启动服务 → 浏览器打开
```

### 方式二：命令行

```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
streamlit run app.py --server.port 8503
# 浏览器访问 http://localhost:8503
```

## 功能模块

| 页面 | 功能 | 核心技术 |
|------|------|---------|
| 📸 裂隙检测 | 上传岩体照片，AI自动识别有无裂隙 | ResNet18 迁移学习 |
| 🔬 裂隙分割 | U-Net像素级裂隙提取，定量裂隙率+宽度 | U-Net 语义分割 |
| 📊 滑坡研判 | 六大因子综合评估，四级风险等级+防治建议 | AHP层次分析 + RF随机森林 |
| 📄 报告中心 | 一键生成Word综合检测评估报告 | python-docx |

## 技术栈

- **深度学习**: PyTorch, ResNet18 (迁移学习), U-Net (语义分割)
- **风险评估**: AHP层次分析法 (GB/T 32864-2016) + RandomForest (可选增强)
- **前端**: Streamlit 4页面仪表盘, Plotly 交互式图表
- **报告**: python-docx Word 自动生成
- **数据**: 真实公开数据集 (Concrete Crack Images + NASA Landslide Catalog)

## 数据来源

- **裂隙检测/分割**: Özgenel & Sorguç (2018) Concrete Crack Images, Mendeley Data V2 — 40,000张真实裂缝图像
- **滑坡研判 (AHP)**: 基于《滑坡防治工程勘查规范》GB/T 32864-2016 专家判断矩阵，100%专家知识驱动
- **滑坡研判 (RF)**: 可选增强模块，需 NASA Global Landslide Catalog 等真实滑坡案例数据

## 小组成员

| 角色 | 姓名 |
|------|------|
| 组长 | 张俊杰 |
| 组员 | 罗颖杰 |
| 组员 | 罗俊轩 |
