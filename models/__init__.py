"""
models/ — 模型加载与推理接口

裂隙检测: load_crack_classifier() + predict_crack()
裂隙分割: load_crack_segmenter() + segment_crack()
滑坡研判: get_landslide_predictor() + predict_landslide_risk()
"""
import os, sys
import numpy as np
import torch
from PIL import Image
from torchvision import transforms

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

CLASSIFIER_PATH = os.path.join(BASE_DIR, "models", "crack_classifier.pth")
SEG_PATH = os.path.join(BASE_DIR, "models", "crack_segmenter.pth")

CLASS_NAMES = ["无裂隙", "有裂隙"]

EVAL_TF = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])

# ========== 裂隙分类 ==========
def load_crack_classifier(device=None):
    if device is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"
    from models.crack_cnn import CrackClassifier
    model = CrackClassifier(pretrained=False, freeze_backbone=False).to(device)
    if os.path.exists(CLASSIFIER_PATH):
        ckpt = torch.load(CLASSIFIER_PATH, map_location=device, weights_only=False)
        model.load_state_dict(ckpt["model_state_dict"])
        model.eval()
        print(f"[裂隙CNN] 已加载 (Val Acc {ckpt.get('val_acc', 0):.1f}%)")
    else:
        print(f"[警告] 分类器未训练: {CLASSIFIER_PATH}")
    return model, device

def predict_crack(model, image, device="cpu"):
    if isinstance(image, str):
        image = Image.open(image).convert("RGB")
    tensor = EVAL_TF(image).unsqueeze(0).to(device)
    pred, conf, probs = model.predict(tensor)
    return {
        "class": CLASS_NAMES[pred], "class_idx": pred,
        "confidence": round(conf, 4),
        "probabilities": {CLASS_NAMES[0]: round(probs[0], 4),
                          CLASS_NAMES[1]: round(probs[1], 4)},
    }

# ========== 裂隙分割 ==========
def load_crack_segmenter(device=None):
    if device is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"
    from models.crack_seg import UNet
    model = UNet(in_channels=3, out_channels=1).to(device)
    if os.path.exists(SEG_PATH):
        ckpt = torch.load(SEG_PATH, map_location=device, weights_only=False)
        model.load_state_dict(ckpt["model_state_dict"])
        model.eval()
        print("[裂隙分割] U-Net已加载")
    else:
        print(f"[警告] 分割模型未训练: {SEG_PATH}")
    return model, device

def segment_crack(model, image, device="cpu"):
    if isinstance(image, str):
        image = Image.open(image).convert("RGB")
    image = image.resize((256, 256))
    tensor = transforms.ToTensor()(image).unsqueeze(0).to(device)
    mask = model.predict_mask(tensor)
    ratio = model.compute_crack_ratio(mask)
    from models.crack_seg import estimate_crack_width
    width, num_cracks = estimate_crack_width(mask)
    return {"crack_ratio_pct": ratio, "estimated_width_mm": width,
            "crack_count": num_cracks, "mask": mask}

# ========== 滑坡研判 ==========
_predictor = None

def get_landslide_predictor():
    global _predictor
    if _predictor is None:
        from models.landslide_risk import create_predictor
        _predictor = create_predictor()
    return _predictor

def predict_landslide_risk(inputs_dict):
    return get_landslide_predictor().predict(inputs_dict)
