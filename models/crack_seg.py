"""
裂隙语义分割模型 — U-Net (轻量版)

对岩体图像进行像素级裂隙分割
输出: 裂隙掩膜二值图 + 裂隙率(裂隙像素/总像素)
"""
import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
import cv2


class DoubleConv(nn.Module):
    """U-Net基础卷积块: Conv->BN->ReLU ×2"""
    def __init__(self, in_ch, out_ch):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(in_ch, out_ch, 3, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_ch, out_ch, 3, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
        )

    def forward(self, x):
        return self.conv(x)


class UNet(nn.Module):
    """
    轻量U-Net — 适合裂隙分割任务
    输入: (B, 3, 256, 256)
    输出: (B, 1, 256, 256) — 每个像素的裂隙概率
    参数量: ~7.8M
    """
    def __init__(self, in_channels=3, out_channels=1):
        super().__init__()

        # 编码器
        self.enc1 = DoubleConv(in_channels, 32)
        self.enc2 = DoubleConv(32, 64)
        self.enc3 = DoubleConv(64, 128)
        self.enc4 = DoubleConv(128, 256)

        self.pool = nn.MaxPool2d(2)
        self.dropout = nn.Dropout2d(0.3)

        # 瓶颈
        self.bottleneck = DoubleConv(256, 512)

        # 解码器
        self.up4 = nn.ConvTranspose2d(512, 256, 2, stride=2)
        self.dec4 = DoubleConv(512, 256)
        self.up3 = nn.ConvTranspose2d(256, 128, 2, stride=2)
        self.dec3 = DoubleConv(256, 128)
        self.up2 = nn.ConvTranspose2d(128, 64, 2, stride=2)
        self.dec2 = DoubleConv(128, 64)
        self.up1 = nn.ConvTranspose2d(64, 32, 2, stride=2)
        self.dec1 = DoubleConv(64, 32)

        self.final = nn.Conv2d(32, out_channels, 1)

    def forward(self, x):
        # 编码
        e1 = self.enc1(x)
        e2 = self.enc2(self.pool(e1))
        e3 = self.enc3(self.pool(e2))
        e4 = self.enc4(self.pool(e3))
        e4 = self.dropout(e4)

        # 瓶颈
        b = self.bottleneck(self.pool(e4))

        # 解码 (skip connection)
        d4 = self.dec4(torch.cat([self.up4(b), e4], dim=1))
        d3 = self.dec3(torch.cat([self.up3(d4), e3], dim=1))
        d2 = self.dec2(torch.cat([self.up2(d3), e2], dim=1))
        d1 = self.dec1(torch.cat([self.up1(d2), e1], dim=1))

        return torch.sigmoid(self.final(d1))

    def predict_mask(self, image_tensor):
        """推理: 输入图像张量 (1,3,256,256) -> 分割掩膜 (256,256)"""
        self.eval()
        with torch.no_grad():
            mask = self.forward(image_tensor)
            mask = (mask > 0.5).float().squeeze().cpu().numpy()
        return mask

    def compute_crack_ratio(self, mask):
        """从掩膜计算裂隙率: 裂隙像素 / 总像素"""
        total = mask.size
        crack_pixels = (mask > 0.5).sum()
        return round(crack_pixels / total * 100, 2)


def create_unet(device="cpu"):
    m = UNet(in_channels=3, out_channels=1).to(device)
    total = sum(p.numel() for p in m.parameters())
    print(f"[裂隙分割] U-Net就绪, 参数量: {total:,}, 设备: {device}")
    return m


def estimate_crack_width(mask, pixel_scale_mm=0.5):
    """
    从掩膜估算裂隙平均宽度
    pixel_scale_mm: 每个像素对应实际尺寸(mm)，默认0.5mm/pixel
    """
    contours, _ = cv2.findContours(
        (mask * 255).astype(np.uint8),
        cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    if not contours:
        return 0.0, 0
    widths = []
    for cnt in contours:
        if len(cnt) < 5:
            continue
        rect = cv2.minAreaRect(cnt)
        w = min(rect[1]) * pixel_scale_mm
        widths.append(w)
    return round(np.mean(widths), 2) if widths else 0.0, len(contours)


if __name__ == "__main__":
    m = create_unet()
    x = torch.randn(1, 3, 256, 256)
    out = m(x)
    print(f"Input: {x.shape} -> Output: {out.shape}")

    mask = m.predict_mask(x)
    ratio = m.compute_crack_ratio(mask)
    print(f"Crack ratio: {ratio}%")
