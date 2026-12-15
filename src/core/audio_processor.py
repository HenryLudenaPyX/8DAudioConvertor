import subprocess
import sys
from pathlib import Path
from typing import Callable

import numpy as np

from src.utils.paths import get_ffmpeg_path, get_sofa_path
from .hrtf_effect import HRTF8D
from .spatial_effects import Binaural8D


class AudioProcessingException(Exception):
    """Excepción controlada para errores durante la conversión de audio."""


class AudioProcessor:
    SAMPLE_RATE = 44100

    HRTF_FILE = get_sofa_path("kemar.sofa")

    # Para añadir un efecto: crea una subclase de AudioEffect y regístrala aquí.
    AUDIO_PRESETS: dict[str, dict] = {
        "8d_classic": {
            "name": "8D Inmersivo",
            "effect": Binaural8D(),
            "bitrate": "320k",
        },
        "8d_deep_reverb": {
            "name": "8D Sala Amplia",
            "effect": Binaural8D(period_s=12.0, spread_deg=45.0, reverb_mix=0.35, rt60=2.4),
            "bitrate": "320k",
        },
        "8d_hrtf": {
            "name": "8D HRTF (audífonos)",
            "effect": HRTF8D(HRTF_FILE),
            "bitrate": "320k",
        },
    }

    def __init__(self, ffmpeg_path: Path | None = None):
        self.ffmpeg_path = ffmpeg_path or get_ffmpeg_path()

    def _run_ffmpeg(self, args: list[str], data: bytes | None = None) -> bytes:
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        cmd = [str(self.ffmpeg_path), "-y", "-hide_banner", "-loglevel", "error", *args]
        try:
            result = subprocess.run(
                cmd, input=data, capture_output=True, shell=False, creationflags=flags
            )
        except FileNotFoundError:
            raise AudioProcessingException("No se pudo ejecutar el binario de FFmpeg.")
        if result.returncode != 0:
            detail = result.stderr.decode("utf-8", errors="replace")[-500:]
            raise AudioProcessingException(
                f"FFmpeg finalizó con código {result.returncode}. Detalle: {detail}"
            )
        return result.stdout

    def process(
        self,
        input_path: Path,
        output_path: Path,
        preset_name: str = "8d_classic",
        on_progress: Callable[[float], None] | None = None,
    ) -> Path:
        """Decodifica, aplica el efecto del preset y codifica a MP3 sin metadatos."""
        if not input_path.exists():
            raise AudioProcessingException("El archivo de entrada no existe en el sandbox.")
        preset = self.AUDIO_PRESETS.get(preset_name)
        if not preset:
            raise AudioProcessingException(f"Preset de audio no soportado: '{preset_name}'.")

        report = on_progress or (lambda _: None)
        pcm_format = ["-f", "f32le", "-ac", "2", "-ar", str(self.SAMPLE_RATE)]
        try:
            raw = self._run_ffmpeg(["-i", str(input_path), "-vn", *pcm_format, "pipe:1"])
            audio = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
            if len(audio) == 0:
                raise AudioProcessingException("El archivo no contiene audio.")
            report(0.2)

            if isinstance(preset["effect"], HRTF8D) and not preset["effect"].sofa_path.exists():
                raise AudioProcessingException(
                "No se encontró el archivo 'assets/kemar.sofa' necesario para el modo 8D HRTF."
                )
            
            processed = preset["effect"].apply(
                audio, self.SAMPLE_RATE, on_progress=lambda p: report(0.2 + p * 0.6)
            )

            self._run_ffmpeg(
                [*pcm_format, "-i", "pipe:0", "-map_metadata", "-1",
                 "-codec:a", "libmp3lame", "-b:a", preset["bitrate"], str(output_path)],
                data=processed.astype(np.float32).tobytes(),
            )
            if not output_path.exists() or output_path.stat().st_size == 0:
                raise AudioProcessingException("FFmpeg no generó un archivo de salida válido.")
            report(1.0)
            return output_path
        except AudioProcessingException:
            raise
        except Exception as e:
            raise AudioProcessingException(f"Error inesperado procesando el audio: {e}")