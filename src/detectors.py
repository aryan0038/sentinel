"""Detector classes kept in their own module so saved models load from anywhere."""
import numpy as np
from sklearn.neural_network import MLPRegressor

SEED = 0
STD_FLOOR = 0.3


class AE:
    """Autoencoder = MLP trained to reproduce its input through a narrow middle layer."""

    def __init__(self):
        self.net = MLPRegressor(hidden_layer_sizes=(16, 8, 16), activation="relu", max_iter=400,
                                random_state=SEED, early_stopping=True, n_iter_no_change=15)
        self.mu = self.sd = None

    def scale(self, X):
        return (np.asarray(X, float) - self.mu) / self.sd

    def fit(self, X):
        X = np.asarray(X, float)
        self.mu = X.mean(0)
        self.sd = np.maximum(X.std(0), STD_FLOOR)
        Z = self.scale(X)
        self.net.fit(Z, Z)
        return self

    def errors(self, X):  # per-feature squared reconstruction error
        Z = self.scale(X)
        return (self.net.predict(Z) - Z) ** 2

    def score(self, X):
        return self.errors(X).mean(1)
