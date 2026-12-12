import re
import subprocess
import sys
from pathlib import Path
from typing import Callable
from src.utils.paths import get_ffmpeg_path


class AudioProcessingException(Exception):
    """Excepción controlada para errores durante la conversión de audio con FFmpeg."""
    pass


class AudioProcessor:
    # Catálogo escalable de presets (Patrón Strategy)
    # Para añadir futuros efectos (Slowed + Reverb, Bass Boost), basta con agregar una entrada aquí.
    AUDIO_PRESETS: dict[str, dict[str, str]] = {
        "8d_classic": {
            "name": "8D Clásico (Envolvente)",
            "filter_chain": (
                "apulsator=mode=sine:hz=0.125:width=1:offset_l=0:offset_r=0.5,"
                "aecho=0.8:0.88:60:0.4"
            ),
            "bitrate": "320k",
        },
        "8d_deep_reverb": {
            "name": "8D Sala Amplia (Eco Profundo)",
            "filter_chain": (
                "apulsator=mode=sine:hz=0.10:width=1:offset_l=0:offset_r=0.5,"
                "aecho=0.8:0.9:100|180:0.35|0.25"
            ),
            "bitrate": "320k",
        },
    }

    # Expresiones regulares para extraer duración total y tiempo actual desde stderr de FFmpeg
    _DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
    _TIME_RE = re.compile(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)")

    def __init__(self, ffmpeg_path: Path | None = None):
        self.ffmpeg_path = ffmpeg_path or get_ffmpeg_path()

    @staticmethod
    def _to_seconds(hours: str, minutes: str, seconds: str) -> float:
        return int(hours) * 3600 + int(minutes) * 60 + float(seconds)

    def process(
        self,
        input_path: Path,
        output_path: Path,
        preset_name: str = "8d_classic",
        on_progress: Callable[[float], None] | None = None,
    ) -> Path:
        """
        Procesa el audio crudo validado aplicando el preset seleccionado y eliminando metadatos.

        Args:
            input_path: Ruta del archivo descargado (ya verificado por SecurityManager).
            output_path: Ruta de destino dentro del mismo sandbox temporal.
            preset_name: Clave del preset dentro de AUDIO_PRESETS.
            on_progress: Callback que recibe progreso normalizado (0.0 a 1.0).
        """
        if not input_path.exists():
            raise AudioProcessingException("El archivo de entrada no existe en el sandbox.")

        preset = self.AUDIO_PRESETS.get(preset_name)
        if not preset:
            raise AudioProcessingException(f"Preset de audio no soportado: '{preset_name}'.")

        # Construcción segura de argumentos (lista explícita, nunca string concatenado)
        cmd = [
            str(self.ffmpeg_path),
            "-y",                           # Sobrescribir salida en sandbox si existiera
            "-hide_banner",
            "-i", str(input_path),
            "-vn",                          # Ignorar cualquier pista de video o portada incrustada
            "-map_metadata", "-1",          # Sanitización: eliminar todos los metadatos originales
            "-af", preset["filter_chain"],
            "-codec:a", "libmp3lame",
            "-b:a", preset["bitrate"],
            str(output_path),
        ]

        # Evitar que aparezca una ventana negra de CMD al ejecutar el .exe en Windows
        creation_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

        total_duration: float | None = None
        last_error_lines: list[str] = []

        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,                # Crítico: previene Command Injection
                creationflags=creation_flags,
            )

            assert process.stderr is not None

            for line in process.stderr:
                line_clean = line.strip()
                if line_clean:
                    last_error_lines.append(line_clean)
                    if len(last_error_lines) > 10:
                        last_error_lines.pop(0)

                # 1. Capturar duración total al inicio del stream
                if total_duration is None:
                    dur_match = self._DURATION_RE.search(line)
                    if dur_match:
                        total_duration = self._to_seconds(*dur_match.groups())

                # 2. Capturar avance en tiempo real y emitir porcentaje
                if total_duration and total_duration > 0 and on_progress:
                    time_match = self._TIME_RE.search(line)
                    if time_match:
                        current_time = self._to_seconds(*time_match.groups())
                        ratio = min(max(current_time / total_duration, 0.0), 1.0)
                        on_progress(ratio)

            return_code = process.wait()

            if return_code != 0:
                tail = " | ".join(last_error_lines[-3:])
                raise AudioProcessingException(
                    f"FFmpeg finalizó con código de error {return_code}. Detalle: {tail}"
                )

            if not output_path.exists() or output_path.stat().st_size == 0:
                raise AudioProcessingException("FFmpeg no generó un archivo de salida válido.")

            if on_progress:
                on_progress(1.0)

            return output_path

        except FileNotFoundError:
            raise AudioProcessingException("No se pudo ejecutar el binario de FFmpeg.")
        except AudioProcessingException:
            raise
        except Exception as e:
            raise AudioProcessingException(f"Error inesperado procesando el audio: {e}")