"""
模型训练脚本
1. 裂隙检测CNN (ResNet18分类)
2. 裂隙分割U-Net (可选，需要标注数据)
3. 滑坡风险RF
"""
import os, sys, numpy as np, torch, torch.nn as nn, torch.optim as optim
from torch.utils.data import DataLoader
from torchvision import transforms, datasets
from sklearn.metrics import accuracy_score, f1_score, classification_report
from tqdm import tqdm
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)


def train_crack_classifier():
    """训练裂隙检测CNN (ResNet18)"""
    print("=" * 60)
    print("  训练裂隙检测CNN (ResNet18)")
    print("=" * 60)

    from models.crack_cnn import create_crack_classifier
    from data.dataset_downloader import check_crack_data, POS_DIR, NEG_DIR

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"设备: {device}")

    # 检查数据
    ok, pos, neg = check_crack_data()
    if not ok or pos < 100:
        print(f"数据不足: Pos={pos}, Neg={neg}, 需要至少各自100张")
        print("请先运行 data/dataset_downloader.py 下载数据集")
        return False
    print(f"数据: Pos={pos}, Neg={neg}")

    # 数据准备
    train_tf = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.RandomHorizontalFlip(0.5),
        transforms.RandomRotation(20),
        transforms.ColorJitter(0.2, 0.2, 0.1, 0.05),
        transforms.ToTensor(),
        transforms.Normalize([0.485,0.456,0.406], [0.229,0.224,0.225]),
    ])
    val_tf = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize([0.485,0.456,0.406], [0.229,0.224,0.225]),
    ])

    full_ds = datasets.ImageFolder(root=os.path.dirname(POS_DIR))
    total = len(full_ds)
    indices = list(range(total))
    np.random.seed(42)
    np.random.shuffle(indices)
    train_end = int(total * 0.7)
    val_end = train_end + int(total * 0.15)

    class TransformSubset(torch.utils.data.Dataset):
        def __init__(self, ds, idx, tf):
            self.ds, self.idx, self.tf = ds, idx, tf
        def __len__(self): return len(self.idx)
        def __getitem__(self, i):
            img, lbl = self.ds[self.idx[i]]
            return self.tf(img), lbl

    train_ds = TransformSubset(full_ds, indices[:train_end], train_tf)
    val_ds = TransformSubset(full_ds, indices[train_end:val_end], val_tf)
    test_ds = TransformSubset(full_ds, indices[val_end:], val_tf)
    train_loader = DataLoader(train_ds, batch_size=32, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=32, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=32, shuffle=False, num_workers=0)

    print(f"训练: {len(train_ds)} | 验证: {len(val_ds)} | 测试: {len(test_ds)}")

    # 模型
    model = create_crack_classifier(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.AdamW(model.parameters(), lr=0.001, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=3)

    best_loss = float('inf')
    patience = 0
    best_epoch = 0

    for epoch in range(30):
        model.train()
        train_loss = 0
        for imgs, lbls in tqdm(train_loader, desc=f"Epoch {epoch+1}", ncols=80):
            imgs, lbls = imgs.to(device), lbls.to(device)
            optimizer.zero_grad()
            loss = criterion(model(imgs), lbls)
            loss.backward()
            optimizer.step()
            train_loss += loss.item()

        model.eval()
        val_loss, all_preds, all_labels = 0, [], []
        with torch.no_grad():
            for imgs, lbls in val_loader:
                imgs, lbls = imgs.to(device), lbls.to(device)
                outputs = model(imgs)
                val_loss += criterion(outputs, lbls).item()
                all_preds.extend(torch.argmax(outputs, 1).cpu().numpy())
                all_labels.extend(lbls.cpu().numpy())

        val_loss /= len(val_loader)
        acc = accuracy_score(all_labels, all_preds) * 100
        print(f"Epoch {epoch+1}: Train Loss={train_loss/len(train_loader):.4f}, Val Loss={val_loss:.4f}, Acc={acc:.1f}%")

        scheduler.step(val_loss)
        if val_loss < best_loss:
            best_loss = val_loss
            best_epoch = epoch + 1
            patience = 0
            torch.save({"model_state_dict": model.state_dict(), "val_acc": acc,
                        "class_names": full_ds.classes},
                       os.path.join(BASE_DIR, "models", "crack_classifier.pth"))
        else:
            patience += 1
            if patience >= 7:
                print(f"早停于 Epoch {epoch+1}")
                break

    # 测试
    print(f"\n最佳模型: Epoch {best_epoch}, Val Loss={best_loss:.4f}")
    ckpt = torch.load(os.path.join(BASE_DIR, "models", "crack_classifier.pth"), map_location=device, weights_only=False)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()
    all_preds, all_labels = [], []
    with torch.no_grad():
        for imgs, lbls in test_loader:
            imgs = imgs.to(device)
            all_preds.extend(torch.argmax(model(imgs), 1).cpu().numpy())
            all_labels.extend(lbls.numpy())
    print(f"测试集: Acc={accuracy_score(all_labels, all_preds)*100:.1f}%, F1={f1_score(all_labels, all_preds, average='binary')*100:.1f}%")
    print(classification_report(all_labels, all_preds, target_names=full_ds.classes))

    return True


if __name__ == "__main__":
    train_crack_classifier()
