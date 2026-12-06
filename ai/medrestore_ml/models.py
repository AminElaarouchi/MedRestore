"""Protocol architectures; random initialization is never a serving artifact."""

import torch
from torch import nn
from torch.nn import functional as F


class DnCNN(nn.Module):
    def __init__(self):
        super().__init__()
        layers = [nn.Conv2d(1, 32, 3, padding=1), nn.ReLU()]
        for _ in range(7):
            layers.extend([nn.Conv2d(32, 32, 3, padding=1, bias=False), nn.BatchNorm2d(32), nn.ReLU()])
        layers.append(nn.Conv2d(32, 1, 3, padding=1))
        self.net = nn.Sequential(*layers)

    def forward(self, image):
        return self.net(image)


def double_conv(input_channels, output_channels):
    return nn.Sequential(
        nn.Conv2d(input_channels, output_channels, 3, padding=1), nn.ReLU(),
        nn.Conv2d(output_channels, output_channels, 3, padding=1), nn.ReLU(),
    )


class Autoencoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.enc1 = double_conv(1, 16)
        self.enc2 = double_conv(16, 32)
        self.bottleneck = double_conv(32, 64)
        self.dec2 = double_conv(64, 32)
        self.dec1 = double_conv(32, 16)
        self.head = nn.Conv2d(16, 1, 1)

    def forward(self, image):
        x = F.max_pool2d(self.enc1(image), 2)
        x = F.max_pool2d(self.enc2(x), 2)
        x = self.bottleneck(x)
        x = self.dec2(F.interpolate(x, scale_factor=2, mode="bilinear", align_corners=False))
        x = self.dec1(F.interpolate(x, scale_factor=2, mode="bilinear", align_corners=False))
        return torch.sigmoid(self.head(x))


class UNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.enc1 = double_conv(1, 16)
        self.enc2 = double_conv(16, 32)
        self.enc3 = double_conv(32, 64)
        self.bottleneck = double_conv(64, 128)
        self.dec3 = double_conv(192, 64)
        self.dec2 = double_conv(96, 32)
        self.dec1 = double_conv(48, 16)
        self.head = nn.Conv2d(16, 1, 1)

    def forward(self, image):
        a = self.enc1(image)
        b = self.enc2(F.max_pool2d(a, 2))
        c = self.enc3(F.max_pool2d(b, 2))
        x = self.bottleneck(F.max_pool2d(c, 2))
        for skip, block in ((c, self.dec3), (b, self.dec2), (a, self.dec1)):
            x = F.interpolate(x, scale_factor=2, mode="bilinear", align_corners=False)
            x = block(torch.cat((x, skip), dim=1))
        return torch.sigmoid(self.head(x))
