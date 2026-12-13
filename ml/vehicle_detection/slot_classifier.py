"""PyTorch Parking Slot Occupancy CNN Classifier (empty vs. occupied).

Inspired by per-slot patch classification (crops each mapped parking bay and
classifies occupancy directly rather than relying solely on COCO street YOLO boxes).
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Sequence, Tuple

import cv2
import numpy as np
import torch
import torch.nn as nn

SLOT_INPUT_SIZE = 64
DEFAULT_WEIGHTS_PATH = Path(__file__).with_name("slot_classifier.pt")


class SlotOccupancyNet(nn.Module):
    """Compact 4-block BatchNorm CNN for 64x64 parking bay crop classification."""

    def __init__(self, num_classes: int = 2):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),  # 32x32
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),  # 16x16
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.BatchNorm2d(128),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),  # 8x8
            nn.Conv2d(128, 192, kernel_size=3, padding=1),
            nn.BatchNorm2d(192),
            nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(0.25),
            nn.Linear(192, 64),
            nn.ReLU(inplace=True),
            nn.Linear(64, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(x))


class PyTorchSlotClassifier:
    """Inference wrapper for classifying cropped parking bay patches (0=empty, 1=occupied)."""

    def __init__(self, weights_path: Path = DEFAULT_WEIGHTS_PATH):
        self.weights_path = Path(weights_path)
        self._model: SlotOccupancyNet | None = None
        self.device = torch.device("cpu")

    @property
    def is_available(self) -> bool:
        return self.weights_path.exists()

    def _load(self) -> SlotOccupancyNet:
        if self._model is None:
            if not self.weights_path.exists():
                raise FileNotFoundError(f"Slot classifier weights not found at {self.weights_path}")
            model = SlotOccupancyNet(num_classes=2)
            state = torch.load(self.weights_path, map_location=self.device, weights_only=True)
            model.load_state_dict(state)
            model.eval()
            self._model = model
        return self._model

    def predict_crops(
        self, crops_bgr: Sequence[np.ndarray]
    ) -> List[Tuple[bool, float]]:
        """Return list of (is_occupied, probability) for each BGR slot crop."""
        if not crops_bgr:
            return []
        model = self._load()

        tensors = []
        for crop in crops_bgr:
            if crop is None or crop.size == 0:
                tensors.append(np.zeros((3, SLOT_INPUT_SIZE, SLOT_INPUT_SIZE), dtype=np.float32))
                continue
            rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
            resized = cv2.resize(rgb, (SLOT_INPUT_SIZE, SLOT_INPUT_SIZE), interpolation=cv2.INTER_AREA)
            arr = resized.astype(np.float32) / 255.0
            arr = (arr - 0.5) / 0.5  # [-1, 1]
            tensors.append(np.transpose(arr, (2, 0, 1)))

        batch = torch.from_numpy(np.stack(tensors)).to(self.device)
        with torch.no_grad():
            logits = model(batch)
            probs = torch.softmax(logits, dim=1).cpu().numpy()

        results: List[Tuple[bool, float]] = []
        for p in probs:
            occ_prob = float(p[1])
            empty_prob = float(p[0])
            is_occ = occ_prob >= 0.5
            conf = occ_prob if is_occ else empty_prob
            results.append((is_occ, round(conf, 3)))
        return results
