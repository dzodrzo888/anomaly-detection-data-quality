"""Autoencoder (Hinton & Salakhutdinov, 2006; Sakurada & Yairi, 2014), Section 3.2.3.

One fixed architecture: d -> 64 -> b -> 64 -> d, ReLU, MSE loss, Adam. The anomaly score is the
per-row reconstruction error. 10 % of the training rows are held out for early stopping.
"""
from __future__ import annotations

import numpy as np
import torch
from torch import nn


class _AE(nn.Module):
    def __init__(self, d: int, hidden: int, bottleneck: int):
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(d, hidden), nn.ReLU(), nn.Linear(hidden, bottleneck), nn.ReLU())
        self.decoder = nn.Sequential(nn.Linear(bottleneck, hidden), nn.ReLU(), nn.Linear(hidden, d))

    def forward(self, x):
        return self.decoder(self.encoder(x))


class AutoencoderDetector:
    def __init__(self, seed: int, bottleneck: int = 8, hidden: int = 64, epochs: int = 40, batch_size: int = 512,
                 lr: float = 1e-3, patience: int = 5, val_share: float = 0.1):
        self.seed, self.bottleneck, self.hidden = seed, bottleneck, hidden
        self.epochs, self.batch_size, self.lr, self.patience, self.val_share = epochs, batch_size, lr, patience, val_share

    def fit(self, X: np.ndarray) -> "AutoencoderDetector":
        torch.manual_seed(self.seed)
        rng = np.random.default_rng(self.seed)
        perm = rng.permutation(len(X))
        n_val = int(len(X) * self.val_share)
        Xt = torch.tensor(X[perm[n_val:]], dtype=torch.float32)
        Xv = torch.tensor(X[perm[:n_val]], dtype=torch.float32)
        self.net = _AE(X.shape[1], self.hidden, self.bottleneck)
        opt = torch.optim.Adam(self.net.parameters(), lr=self.lr)
        loss_fn = nn.MSELoss()
        best, best_state, bad = np.inf, None, 0
        self.history_ = []
        for _ in range(self.epochs):
            self.net.train()
            for i in torch.randperm(len(Xt)).split(self.batch_size):
                opt.zero_grad()
                loss = loss_fn(self.net(Xt[i]), Xt[i])
                loss.backward()
                opt.step()
            self.net.eval()
            with torch.no_grad():
                val = loss_fn(self.net(Xv), Xv).item()
            self.history_.append(val)
            if val < best - 1e-5:
                best, bad = val, 0
                best_state = {k: v.clone() for k, v in self.net.state_dict().items()}
            else:
                bad += 1
                if bad >= self.patience:
                    break
        self.net.load_state_dict(best_state)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        self.net.eval()
        with torch.no_grad():
            x = torch.tensor(X, dtype=torch.float32)
            return ((self.net(x) - x) ** 2).mean(dim=1).numpy()
