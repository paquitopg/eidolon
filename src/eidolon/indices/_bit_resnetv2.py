# Copyright 2020 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#            http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""ResNetV2 « BiT » (pré-activation, GroupNorm, convolutions standardisées), backbone du modèle siamois de Phishpedia.

Ce n'est pas un indice : un module d'appui de visuel.py (B05). Repris de google-research/big_transfer via
lindsey98/Phishpedia (models.py), réduit à BiT-M-R50x1 et sans le chargement des poids TensorFlow. Les noms des
couches sont inchangés : ils doivent correspondre aux clés des poids de Phishpedia (resnetv2_rgb_new.pth.tar).
"""
from collections import OrderedDict

import torch
import torch.nn as nn
import torch.nn.functional as F


class StdConv2d(nn.Conv2d):

    def forward(self, x):
        w = self.weight
        v, m = torch.var_mean(w, dim=[1, 2, 3], keepdim=True, unbiased=False)
        w = (w - m) / torch.sqrt(v + 1e-10)
        return F.conv2d(x, w, self.bias, self.stride, self.padding, self.dilation, self.groups)


def conv3x3(cin, cout, stride=1, groups=1, bias=False):
    return StdConv2d(cin, cout, kernel_size=3, stride=stride, padding=1, bias=bias, groups=groups)


def conv1x1(cin, cout, stride=1, bias=False):
    return StdConv2d(cin, cout, kernel_size=1, stride=stride, padding=0, bias=bias)


class PreActBottleneck(nn.Module):
    """Bloc bottleneck pré-activation (v2), stride sur la convolution 3×3."""

    def __init__(self, cin, cout=None, cmid=None, stride=1):
        super().__init__()
        cout = cout or cin
        cmid = cmid or cout // 4
        self.gn1 = nn.GroupNorm(32, cin)
        self.conv1 = conv1x1(cin, cmid)
        self.gn2 = nn.GroupNorm(32, cmid)
        self.conv2 = conv3x3(cmid, cmid, stride)
        self.gn3 = nn.GroupNorm(32, cmid)
        self.conv3 = conv1x1(cmid, cout)
        self.relu = nn.ReLU(inplace=True)
        if stride != 1 or cin != cout:
            self.downsample = conv1x1(cin, cout, stride)

    def forward(self, x):
        out = self.relu(self.gn1(x))
        residual = self.downsample(out) if hasattr(self, "downsample") else x
        out = self.conv1(out)
        out = self.conv2(self.relu(self.gn2(out)))
        out = self.conv3(self.relu(self.gn3(out)))
        return out + residual


class ResNetV2(nn.Module):

    def __init__(self, block_units, width_factor, head_size=21843):
        super().__init__()
        wf = width_factor
        self.root = nn.Sequential(OrderedDict([
            ("conv", StdConv2d(3, 64 * wf, kernel_size=7, stride=2, padding=3, bias=False)),
            ("pad", nn.ConstantPad2d(1, 0)),
            ("pool", nn.MaxPool2d(kernel_size=3, stride=2, padding=0)),
        ]))
        blocs, cin = [], 64 * wf
        for i, (n, cmid, stride) in enumerate(zip(block_units, (64, 128, 256, 512), (1, 2, 2, 2)), start=1):
            cout = cmid * 4 * wf
            unites = [("unit01", PreActBottleneck(cin=cin, cout=cout, cmid=cmid * wf, stride=stride))]
            unites += [(f"unit{j:02d}", PreActBottleneck(cin=cout, cout=cout, cmid=cmid * wf)) for j in range(2, n + 1)]
            blocs.append((f"block{i}", nn.Sequential(OrderedDict(unites))))
            cin = cout
        self.body = nn.Sequential(OrderedDict(blocs))
        self.head = nn.Sequential(OrderedDict([
            ("gn", nn.GroupNorm(32, 2048 * wf)),
            ("relu", nn.ReLU(inplace=True)),
            ("avg", nn.AdaptiveAvgPool2d(output_size=1)),
            ("conv", nn.Conv2d(2048 * wf, head_size, kernel_size=1, bias=True)),
        ]))

    def features(self, x):
        """Vecteur de 2048 dimensions avant la couche de classification : l'empreinte du logo."""
        return self.head[:-1](self.body(self.root(x))).squeeze(-1).squeeze(-1)

    def forward(self, x):
        return self.head(self.body(self.root(x)))[..., 0, 0]


def bit_m_r50x1(head_size: int) -> ResNetV2:
    return ResNetV2([3, 4, 6, 3], 1, head_size=head_size)
