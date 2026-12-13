"""Training script for ParkSmart AI's PyTorch per-slot occupancy CNN classifier."""

from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torch.utils.data import DataLoader
from torchvision import datasets, transforms

from ml.vehicle_detection.slot_classifier import (
    DEFAULT_WEIGHTS_PATH,
    SLOT_INPUT_SIZE,
    SlotOccupancyNet,
)


def train_slot_classifier(
    dataset_root: Path = Path("ml/experiments/slot_dataset/train_data"),
    output_path: Path = DEFAULT_WEIGHTS_PATH,
    epochs: int = 24,
    batch_size: int = 32,
    lr: float = 1.5e-3,
) -> float:
    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)

    train_tf = transforms.Compose([
        transforms.Resize((SLOT_INPUT_SIZE, SLOT_INPUT_SIZE)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomVerticalFlip(p=0.5),
        transforms.RandomRotation(degrees=15),
        transforms.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize((0.5, 0.5, 0.5), (0.5, 0.5, 0.5)),
    ])
    val_tf = transforms.Compose([
        transforms.Resize((SLOT_INPUT_SIZE, SLOT_INPUT_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize((0.5, 0.5, 0.5), (0.5, 0.5, 0.5)),
    ])

    train_ds = datasets.ImageFolder(dataset_root / "train", transform=train_tf)
    test_ds = datasets.ImageFolder(dataset_root / "test", transform=val_tf)
    assert train_ds.class_to_idx == {"empty": 0, "occupied": 1}, train_ds.class_to_idx

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False)

    # Inverse-frequency class weighting for empty vs occupied balance
    counts = np.bincount(train_ds.targets)
    class_weights = torch.tensor(
        [counts.sum() / (2.0 * c) for c in counts], dtype=torch.float32
    )

    model = SlotOccupancyNet(num_classes=2)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_acc = 0.0
    best_state = None

    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        for imgs, labels in train_loader:
            optimizer.zero_grad()
            out = model(imgs)
            loss = criterion(out, labels)
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(labels)
        scheduler.step()

        model.eval()
        correct = 0
        total = 0
        empty_correct = 0
        empty_total = 0
        with torch.no_grad():
            for imgs, labels in test_loader:
                preds = model(imgs).argmax(dim=1)
                correct += int((preds == labels).sum().item())
                total += len(labels)
                mask = labels == 0
                empty_total += int(mask.sum().item())
                empty_correct += int((preds[mask] == 0).sum().item())

        acc = correct / max(1, total)
        empty_acc = empty_correct / max(1, empty_total)
        if acc >= best_acc:
            best_acc = acc
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        if epoch in {1, 6, 12, 18, epochs}:
            print(
                f"Epoch {epoch:2d}/{epochs} | loss={total_loss/len(train_ds):.4f} "
                f"| test_acc={acc*100:.1f}% | empty_recall={empty_acc*100:.1f}%"
            )

    assert best_state is not None
    output_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(best_state, output_path)
    print(f"Saved best model ({best_acc*100:.2f}% test acc) -> {output_path}")
    return best_acc


if __name__ == "__main__":
    train_slot_classifier()
