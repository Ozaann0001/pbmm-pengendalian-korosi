"""U-Net untuk segmentasi korosi, dengan encoder ResNet dari torchvision.

Bentuk input dan output sama dengan DeepLabV3+, jadi hasil export ONNX langsung bisa dipakai dashboard.
"""

import torch
import torchvision
from torch import nn


def _block(a: int, b: int) -> nn.Sequential:
    layers = []
    for i, o in ((a, b), (b, b)):
        layers += [nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True)]
    return nn.Sequential(*layers)


class UNet(nn.Module):
    def __init__(self, num_classes: int, backbone: str = "resnet50", pretrained: bool = True):
        super().__init__()
        r = getattr(torchvision.models, backbone)(weights="DEFAULT" if pretrained else None)
        self.stem = nn.Sequential(r.conv1, r.bn1, r.relu)
        self.downs = nn.ModuleList([nn.Sequential(r.maxpool, r.layer1), r.layer2, r.layer3, r.layer4])
        deep = r.fc.in_features
        skips, width = [deep // 2, deep // 4, deep // 8, 64], [256, 128, 64, 48]
        self.ups = nn.ModuleList(_block(a + b, c) for a, b, c in zip([deep, *width[:-1]], skips, width, strict=True))
        self.head = nn.Conv2d(width[-1], num_classes, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        size = x.shape[-2:]
        x = self.stem(x)
        skips = [x]
        for down in self.downs:
            x = down(x)
            skips.append(x)
        skips.pop()
        for up in self.ups:
            skip = skips.pop()
            x = nn.functional.interpolate(x, size=skip.shape[-2:], mode="bilinear", align_corners=False)
            x = up(torch.cat([x, skip], 1))
        return nn.functional.interpolate(self.head(x), size=size, mode="bilinear", align_corners=False)
