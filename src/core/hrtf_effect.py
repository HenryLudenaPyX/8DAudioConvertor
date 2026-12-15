"""8D con HRTF medidas (archivo SOFA, convención SimpleFreeFieldHRIR)."""
from dataclasses import dataclass
from math import gcd
from pathlib import Path

import h5py
import numpy as np
from scipy.signal import fftconvolve, resample_poly

from .spatial_effects import AudioEffect, _filter, _room_impulse


def load_horizontal_hrirs(path: Path, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Devuelve (azimuts ordenados 0..360, HRIRs [M, 2, taps]) del plano horizontal."""
    with h5py.File(path, "r") as f:
        ir = np.asarray(f["Data.IR"], dtype=np.float64)          # [M, oído, taps]
        pos = np.asarray(f["SourcePosition"], dtype=np.float64)  # az, el (grados), radio
        file_sr = int(round(float(np.ravel(f["Data.SamplingRate"])[0])))
        delay = np.asarray(f["Data.Delay"]) if "Data.Delay" in f else np.zeros((1, 2))

    delay = np.rint(np.broadcast_to(delay, (len(ir), 2))).astype(int)
    if delay.any():  # algunos archivos guardan el retardo aparte de la respuesta
        full = np.zeros((len(ir), 2, ir.shape[2] + delay.max()))
        for m in range(len(ir)):
            for ear in range(2):
                full[m, ear, delay[m, ear]:delay[m, ear] + ir.shape[2]] = ir[m, ear]
        ir = full

    mask = np.abs(pos[:, 1]) < 1.0
    if not mask.any():
        raise ValueError("El archivo SOFA no tiene medidas en el plano horizontal.")
    az, index = np.unique(np.mod(pos[mask, 0], 360.0), return_index=True)
    ir = ir[mask][index]

    if file_sr != sr:
        g = gcd(sr, file_sr)
        ir = resample_poly(ir, sr // g, file_sr // g, axis=2) * (file_sr / sr)

    ir /= np.sqrt(np.mean(np.sum(ir**2, axis=2)))  # volumen consistente entre bases de datos
    return az, ir.astype(np.float32)


@dataclass(frozen=True)
class HRTF8D(AudioEffect):
    sofa_path: Path
    period_s: float = 9.0
    spread_deg: float = 30.0
    reverb_mix: float = 0.15
    rt60: float = 1.2
    bass_hz: float = 150.0

    def apply(self, audio: np.ndarray, sr: int, on_progress=None) -> np.ndarray:
        az, hrirs = load_horizontal_hrirs(self.sofa_path, sr)
        bass = _filter(audio, sr, self.bass_hz, "lowpass")
        upper = audio - bass

        hop, size, taps = 1024, 2048, hrirs.shape[2]
        window = np.hanning(size + 1)[:-1].astype(np.float32)  # suma 1 al solapar 50 %
        padded = np.pad(upper, ((hop, size), (0, 0)))
        out = np.zeros((len(padded) + taps, 2), dtype=np.float32)

        for start in range(0, len(audio) + hop, hop):
            # Posición de la órbita en el centro del bloque (0 = frente, + = derecha)
            orbit = 360.0 * (start + size / 2 - hop) / (sr * self.period_s)
            for ch, offset in enumerate((-self.spread_deg, self.spread_deg)):
                target = (-(orbit + offset)) % 360.0           # SOFA: + es izquierda
                i = int(np.searchsorted(az, target)) % len(az)
                lo = i - 1
                gap = (az[i] - az[lo]) % 360.0 or 360.0
                t = ((target - az[lo]) % 360.0) / gap
                h = (1 - t) * hrirs[lo] + t * hrirs[i]
                block = padded[start:start + size, ch] * window
                wet = fftconvolve(block[None, :], h, axes=1)
                out[start:start + wet.shape[1]] += wet.T.astype(np.float32)
                # Reporte de progreso cada 20 bloques (~0.5 s a 44.1 kHz) 
                if on_progress and (start // hop) % 20 == 0:
                    on_progress(min(start / len(audio), 1.0))
        out = out[hop:hop + len(audio)] * 0.7

        # El bajo no pasa por la HRTF: se retrasa igual que ella para que no se desfase
        front = np.abs(hrirs[0]).max(axis=0)
        lag = int(np.argmax(front > 0.2 * front.max()))
        bass = np.pad(bass, ((lag, 0), (0, 0)))[: len(audio)]

        ir = _room_impulse(sr, self.rt60)
        send = upper.mean(axis=1)
        tail = np.stack(
            [fftconvolve(send, ir[:, c])[: len(audio)] for c in (0, 1)], axis=1
        ).astype(np.float32)

        mix = bass + out * (1.0 - 0.5 * self.reverb_mix) + tail * self.reverb_mix
        peak = float(np.max(np.abs(mix)))
        return mix * (0.97 / peak) if peak > 0.97 else mix
    
        