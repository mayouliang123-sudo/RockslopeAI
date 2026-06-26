"""
裂隙检测CNN模型 — ResNet18迁移学习二分类

判断岩体表面是否存在裂缝/裂隙
输出: 有裂隙 / 无裂隙 + 置信度
"""
import torch
import torch.nn as nn
import torchvision.models as models


class CrackClassifier(nn.Module):
    """
    岩石裂隙二分类CNN
    基于ResNet18迁移学习，冻结前3个残差块，微调layer4+分类头
    """
    def __init__(self, pretrained=True, freeze_backbone=True):
        super().__init__()
        self.backbone = models.resnet18(weights="IMAGENET1K_V1" if pretrained else None)
        in_feat = self.backbone.fc.in_features

        # 分类头: 512 -> 256 -> 2
        self.backbone.fc = nn.Sequential(
            nn.Dropout(0.3),
            nn.Linear(in_feat, 256),
            nn.ReLU(inplace=True),
            nn.Dropout(0.3),
            nn.Linear(256, 2),
        )

        if freeze_backbone:
            self._freeze()

    def _freeze(self):
        for layer in [self.backbone.conv1, self.backbone.bn1,
                      self.backbone.layer1, self.backbone.layer2,
                      self.backbone.layer3]:
            for p in layer.parameters():
                p.requires_grad = False
        trainable = sum(p.numel() for p in self.parameters() if p.requires_grad)
        total = sum(p.numel() for p in self.parameters())
        print(f"[裂隙CNN] 可训练参数: {trainable:,} / {total:,} ({100*trainable/total:.1f}%)")

    def forward(self, x):
        return self.backbone(x)

    def predict(self, x):
        self.eval()
        with torch.no_grad():
            logits = self.forward(x)
            probs = torch.softmax(logits, dim=1)
            pred = torch.argmax(probs, dim=1).item()
            conf = probs[0, pred].item()
        return pred, conf, probs.cpu().numpy().flatten()


def create_crack_classifier(device="cpu"):
    m = CrackClassifier(pretrained=True, freeze_backbone=True).to(device)
    print(f"[裂隙CNN] ResNet18 分类器就绪, 设备: {device}")
    return m


if __name__ == "__main__":
    m = create_crack_classifier()
    x = torch.randn(1, 3, 224, 224)
    pred, conf, probs = m.predict(x)
    print(f"Test: pred={pred}, conf={conf:.4f}, probs={probs}")
