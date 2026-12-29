"""Latih DeepLabV3+ atau U-Net untuk segmentasi korosi dan export ke ONNX.

DeepLabV3+ dari github.com/beric7/corrosion_cs_classification (MIT). Kelasnya diganti ke kelas PBMM.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

from .dataset import CLASSES
from .segment import letterbox, to_tensor
from .unet import UNet

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from third_party.deeplabv3plus import modeling  # noqa: E402

IGNORE = 255


class Photos(Dataset):
    def __init__(self, root: Path, size: int, augment: bool):
        self.images = sorted(p for p in (root / "Images").iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
        if not self.images:
            raise ValueError(f"Tidak ada foto di {root / 'Images'}")
        self.masks, self.size, self.augment = root / "Masks", size, augment

    def __len__(self) -> int:
        return len(self.images)

    def __getitem__(self, i: int):
        img = cv2.imread(str(self.images[i]))
        mask = cv2.imread(str(self.masks / f"{self.images[i].stem}.png"), cv2.IMREAD_GRAYSCALE)
        if mask is None or mask.shape != img.shape[:2]:
            raise ValueError(f"Mask untuk {self.images[i].name} tidak ada atau ukurannya berbeda")
        if mask.max() >= len(CLASSES):
            raise ValueError(f"Mask {self.images[i].stem}.png berisi angka di luar 0 sampai {len(CLASSES) - 1}")
        if self.augment:
            img, mask = self._augment(img, mask)
        canvas, (h, w) = letterbox(img, self.size)
        target = np.full((self.size, self.size), IGNORE, np.int64)
        target[:h, :w] = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)
        return torch.from_numpy(to_tensor(canvas)), torch.from_numpy(target)

    @staticmethod
    def _augment(img: np.ndarray, mask: np.ndarray):
        r = torch.rand(6).tolist()
        if r[0] < 0.5:
            img, mask = img[:, ::-1], mask[:, ::-1]
        if r[1] < 0.7:  # potong acak 60 sampai 100%
            h, w = mask.shape
            s = 0.6 + 0.4 * r[2]
            ch, cw = int(h * s), int(w * s)
            y, x = int(r[3] * (h - ch)), int(r[4] * (w - cw))
            img, mask = img[y : y + ch, x : x + cw], mask[y : y + ch, x : x + cw]
        # Terang dan kontras saja. Warna tidak digeser karena warna membedakan cat, primer, dan karat.
        gain = 0.7 + 0.6 * r[5]
        img = np.clip(img.astype(np.float32) * gain, 0, 255).astype(np.uint8)
        return np.ascontiguousarray(img), np.ascontiguousarray(mask)


def class_weights(data: Photos) -> torch.Tensor:
    count = np.zeros(len(CLASSES))
    for p in data.images:
        count += np.bincount(cv2.imread(str(data.masks / f"{p.stem}.png"), 0).ravel(), minlength=len(CLASSES))
    freq = count / count.sum()
    w = 1 / np.sqrt(np.maximum(freq, 1e-4))
    return torch.tensor(w / w.mean(), dtype=torch.float32)


def dice_loss(logits: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    valid = (target != IGNORE).unsqueeze(1)
    hot = nn.functional.one_hot(target.clamp(max=len(CLASSES) - 1), len(CLASSES)).permute(0, 3, 1, 2) * valid
    prob = logits.softmax(1) * valid
    inter, total = (prob * hot).sum((0, 2, 3)), (prob + hot).sum((0, 2, 3))
    return 1 - ((2 * inter + 1) / (total + 1)).mean()


@torch.no_grad()
def evaluate(model: nn.Module, loader: DataLoader, device: torch.device) -> dict:
    model.eval()
    n = len(CLASSES)
    cm = torch.zeros(n, n, dtype=torch.long)
    for x, y in loader:
        pred = model(x.to(device)).argmax(1).cpu()
        ok = y != IGNORE
        cm += torch.bincount(y[ok] * n + pred[ok], minlength=n * n).view(n, n)
    tp, true, pred = cm.diag().double(), cm.sum(1).double(), cm.sum(0).double()
    per = {}
    for i, c in enumerate(CLASSES):
        denom = true[i] + pred[i]
        # Kelas yang tidak ada di data dan tidak ditebak tidak punya nilai.
        per[c] = None if denom == 0 else {
            "f1": round((2 * tp[i] / denom).item(), 4), "iou": round((tp[i] / (denom - tp[i])).item(), 4),
            "piksel": int(true[i]),
        }
    damage = [per[c]["f1"] for c in CLASSES[1:] if per[c]]
    return {"f1_kerusakan": round(sum(damage) / len(damage), 4) if damage else 0.0, "per_kelas": per}


def main(argv: list[str] | None = None) -> dict:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, required=True, help="folder berisi Train, Val, Test")
    p.add_argument("--out", type=Path, default=Path("models/corrosion.onnx"))
    p.add_argument("--data-source", required=True, choices=["pbmm", "publik", "sintetis"])
    p.add_argument("--arch", default="deeplabv3plus", choices=["deeplabv3plus", "unet"])
    p.add_argument("--backbone", default="resnet50", choices=["resnet18", "resnet50", "resnet101", "mobilenet"])
    p.add_argument("--no-pretrained", action="store_true", help="tanpa bobot ImageNet, hanya untuk uji alur")
    p.add_argument("--init", type=Path, help="lanjut dari bobot .pt hasil latihan sebelumnya")
    p.add_argument("--epochs", type=int, default=60)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--size", type=int, default=512)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--patience", type=int, default=12)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args(argv)
    if a.backbone == {"unet": "mobilenet", "deeplabv3plus": "resnet18"}[a.arch]:
        p.error(f"backbone {a.backbone} tidak tersedia untuk {a.arch}")

    torch.manual_seed(a.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    parts = {k: Photos(a.data / k, a.size, augment=k == "Train") for k in ("Train", "Val", "Test")}
    train = DataLoader(parts["Train"], a.batch, shuffle=True, num_workers=a.workers, drop_last=len(parts["Train"]) > a.batch)
    val, test = (DataLoader(parts[k], a.batch, num_workers=a.workers) for k in ("Val", "Test"))
    if a.arch == "unet":
        model = UNet(len(CLASSES), a.backbone, not a.no_pretrained).to(device)
    else:
        build = getattr(modeling, f"deeplabv3plus_{a.backbone}")
        model = build(num_classes=len(CLASSES), output_stride=16, pretrained_backbone=not a.no_pretrained).to(device)
    if a.init:
        model.load_state_dict(torch.load(a.init, map_location=device, weights_only=True))
    ce = nn.CrossEntropyLoss(class_weights(parts["Train"]).to(device), ignore_index=IGNORE)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=a.epochs * len(train))

    a.out.parent.mkdir(parents=True, exist_ok=True)
    weights = a.out.with_suffix(".pt")
    best, stale, history = -1.0, 0, []
    for epoch in range(1, a.epochs + 1):
        model.train()
        total = 0.0
        for x, y in train:
            x, y = x.to(device), y.to(device)
            out = model(x)
            loss = ce(out, y) + dice_loss(out, y)
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            total += loss.item()
        score = evaluate(model, val, device)["f1_kerusakan"]
        history.append({"epoch": epoch, "loss": round(total / len(train), 4), "f1_val": score})
        print(f"epoch {epoch:3d}  loss {total / len(train):.4f}  F1 kerusakan (val) {score:.4f}", flush=True)
        if score > best:
            best, stale = score, 0
            torch.save(model.state_dict(), weights)
        elif (stale := stale + 1) >= a.patience:
            break

    model.load_state_dict(torch.load(weights, map_location=device, weights_only=True))
    result = evaluate(model, test, device)
    model.cpu().eval()
    torch.onnx.export(
        model, (torch.zeros(1, 3, a.size, a.size),), str(a.out), input_names=["image"], output_names=["logits"],
        dynamo=False, opset_version=17,
    )
    meta = {
        "version": f"{a.out.stem}-{a.data_source}-{a.arch}-{a.backbone}-{a.size}",
        "data_source": a.data_source, "classes": CLASSES, "image_size": a.size, "arch": a.arch, "backbone": a.backbone,
        "data_uji": hashlib.sha256("".join(hashlib.sha256(p.read_bytes()).hexdigest() for p in parts["Test"].images).encode()).hexdigest(),
        "foto": {k: len(v) for k, v in parts.items()}, "uji": result, "riwayat": history,
    }
    a.out.with_suffix(".json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"foto": meta["foto"], "uji": result}, indent=2, ensure_ascii=False))
    return meta


if __name__ == "__main__":
    main()
