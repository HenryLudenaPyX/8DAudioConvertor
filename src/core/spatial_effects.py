"""Efectos de audio espacial (Patrón Strategy). Trabajan sobre arrays estéreo float32 (N, 2)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt, sosfiltfilt

HEAD_RADIUS_M = 0.0875
SPEED_OF_SOUND = 343.0


class AudioEffect(ABC):
    """Contrato común: cada algoritmo nuevo solo implementa apply()."""

    @abstractmethod
    def apply(self, audio: np.ndarray, sr: int) -> np.ndarray: ...


def _filter(x: np.ndarray, sr: int, hz: float, kind: str, zero_phase: bool = True) -> np.ndarray:
    sos = butter(2, hz, btype=kind, fs=sr, output="sos")
    func = sosfiltfilt if zero_phase else sosfilt
    return func(sos, x, axis=0).astype(np.float32)


def _render_source(mono: np.ndarray, azimuth: np.ndarray, sr: int) -> np.ndarray:
    """Coloca una fuente móvil alrededor de la cabeza (0 = frente, +pi/2 = derecha)."""
    n = np.arange(len(mono), dtype=np.float64)
    side = np.sin(azimuth).astype(np.float32)          # -1 izquierda, +1 derecha
    rear = np.maximum(-np.cos(azimuth), 0).astype(np.float32)

    # Detrás de la cabeza se pierden agudos (clave para no oír solo "izquierda-derecha")
    highs = _filter(mono, sr, 4000, "highpass")
    mono = (mono - 0.6 * rear * highs) * (1.0 - 0.15 * rear)

    # ITD (fórmula de Woodworth): el sonido llega antes al oído más cercano
    lateral = np.arcsin(np.clip(np.sin(azimuth), -1, 1))
    itd = HEAD_RADIUS_M / SPEED_OF_SOUND * (lateral + np.sin(lateral)) * sr

    muffled = _filter(mono, sr, 1500, "lowpass")
    ears = []
    for sign in (-1, 1):                               # izquierdo, derecho
        far = np.maximum(-sign * side, 0)              # cuánto queda "a la sombra"
        near = np.maximum(sign * side, 0)
        # Sombra de la cabeza: el oído lejano pierde agudos, pero NUNCA se queda mudo
        ear = muffled + (mono - muffled) * (1.0 - 0.7 * far)
        ear = ear * (1.0 - 0.3 * far + 0.15 * near)
        delay = np.maximum(-sign * itd, 0)             # solo se retrasa el oído lejano
        ears.append(np.interp(n - delay, n, ear).astype(np.float32))
    return np.stack(ears, axis=1)


def _room_impulse(sr: int, rt60: float) -> np.ndarray:
    """Reverb sintética: ruido distinto en cada oído que decae 60 dB en rt60 segundos."""
    length = int(sr * rt60)
    rng = np.random.default_rng(8)
    t = np.arange(length) / sr
    ir = rng.standard_normal((length, 2)) * np.exp(-6.9 * t / rt60)[:, None]
    ir = _filter(ir, sr, 5000, "lowpass", zero_phase=False)
    ir /= np.sqrt(np.sum(ir**2, axis=0))
    predelay = np.zeros((int(0.025 * sr), 2), dtype=np.float32)
    return np.concatenate([predelay, ir]).astype(np.float32)


@dataclass(frozen=True)
class Binaural8D(AudioEffect):
    period_s: float = 9.0       # segundos por vuelta completa
    spread_deg: float = 35.0    # separación entre los canales L y R originales
    reverb_mix: float = 0.18
    rt60: float = 1.2
    bass_hz: float = 150.0      # por debajo de esto, el bajo queda centrado

    def apply(self, audio: np.ndarray, sr: int) -> np.ndarray:
        bass = _filter(audio, sr, self.bass_hz, "lowpass")
        upper = audio - bass

        angle = 2 * np.pi * np.arange(len(audio)) / (sr * self.period_s)
        spread = np.radians(self.spread_deg)
        orbit = (_render_source(upper[:, 0], angle - spread, sr)
                 + _render_source(upper[:, 1], angle + spread, sr)) * 0.75

        ir = _room_impulse(sr, self.rt60)
        send = upper.mean(axis=1)
        tail = np.stack(
            [fftconvolve(send, ir[:, ch])[: len(audio)] for ch in (0, 1)], axis=1
        ).astype(np.float32)

        out = bass + orbit * (1.0 - 0.5 * self.reverb_mix) + tail * self.reverb_mix
        peak = float(np.max(np.abs(out)))
        return out * (0.97 / peak) if peak > 0.97 else out