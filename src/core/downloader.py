from pathlib import Path
from typing import Callable
import yt_dlp
from src.core.security import SecurityManager
import re


class DownloadException(Exception):
    """Excepción controlada para fallos durante la extracción del audio."""
    pass


class AudioDownloader:
    def __init__(self, max_filesize_mb: int = 150):
        # Límite preventivo de 150 MB para evitar saturación de disco con videos de varias horas
        self.max_filesize_bytes = max_filesize_mb * 1024 * 1024

    def download(
        self,
        url: str,
        output_dir: Path,
        on_progress: Callable[[float], None] | None = None,
    ) -> tuple[Path, str]:
        """
        Descarga la mejor pista de audio disponible dentro del directorio sandbox.

        Args:
            url: URL previamente validada por SecurityManager.
            output_dir: Ruta del sandbox aislado (workspace/<uuid>/).
            on_progress: Callback que recibe un float entre 0.0 y 1.0.

        Returns:
            Tupla con (Path del archivo crudo descargado, título sanitizado para el archivo final).
        """
        if not output_dir.exists() or not output_dir.is_dir():
            raise DownloadException("El directorio de cuarentena no existe.")

        def _progress_hook(d: dict) -> None:
            if not on_progress:
                return

            status = d.get("status")
            if status == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                downloaded = d.get("downloaded_bytes", 0)
                if total and total > 0:
                    ratio = min(max(downloaded / total, 0.0), 1.0)
                    on_progress(ratio)
            elif status == "finished":
                on_progress(1.0)

        # Plantilla fija dentro del sandbox para evitar conflictos de caracteres especiales
        output_template = str(output_dir / "raw_input.%(ext)s")

        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": output_template,
            "noplaylist": True,               # Solo descargar el video individual, no playlists completas
            "max_filesize": self.max_filesize_bytes,
            "quiet": True,                    # Silenciar salida por consola (necesario para .exe sin consola)
            "no_warnings": True,
            "noprogress": True,
            "restrictfilenames": True,
            "progress_hooks": [_progress_hook],
            "socket_timeout": 15,
            "retries": 3,
            # Deshabilitar post-procesadores automáticos de yt-dlp (todo pasa primero por security.py y sigue flujo de arquitectura)
            "postprocessors": [],
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)

                if not info:
                    raise DownloadException("No se pudo obtener información del enlace proporcionado.")

                # Verificar si es una transmisión en vivo activa
                if info.get("is_live"):
                    raise DownloadException("No se pueden convertir transmisiones en vivo.")

                raw_title = info.get("title", "audio_8d")
                safe_title = SecurityManager.sanitize_filename(raw_title)

                # Localizar el archivo descargado en el sandbox (ej. raw_input.webm o raw_input.m4a)
                downloaded_files = [
                    f for f in output_dir.iterdir()
                    if f.is_file() and f.name.startswith("raw_input.") and not f.name.endswith(".part")
                ]

                if not downloaded_files:
                    raise DownloadException(
                        "La descarga no generó ningún archivo (posiblemente excede el límite de tamaño)."
                    )

                return downloaded_files[0], safe_title

        except yt_dlp.utils.DownloadError as e:
            raise DownloadException(f"Error al descargar desde YouTube: {self._clean_ytdlp_error(str(e))}")
        except DownloadException:
            raise
        except Exception as e:
            raise DownloadException(f"Fallo inesperado en el módulo de descarga: {e}")

    @staticmethod
    def _clean_ytdlp_error(raw_error: str) -> str:
        """Limpia códigos de color ANSI o trazas internas de yt-dlp para mostrar un mensaje claro al usuario."""
        clean = re.sub(r"\x1b\[[0-9;]*m", "", raw_error)
        return clean.replace("ERROR:", "").strip()