import sys
from pathlib import Path


def get_project_root() -> Path:
    """Devuelve la raíz del proyecto en desarrollo o la carpeta temporal _MEIPASS en PyInstaller."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    # En desarrollo: src/utils/paths.py -> subir 2 niveles hasta la raíz
    return Path(__file__).resolve().parents[2]


def get_ffmpeg_path() -> Path:
    """Localiza el ejecutable binario de FFmpeg empaquetado en bin/."""
    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    ffmpeg_bin = get_project_root() / "bin" / exe_name

    if not ffmpeg_bin.exists():
        raise FileNotFoundError(
            f"No se encontró el binario de FFmpeg en '{ffmpeg_bin}'. "
            "Asegúrate de colocar ffmpeg.exe dentro de la carpeta bin/."
        )
    return ffmpeg_bin

def get_sofa_path(filename: str = "kemar.sofa") -> Path:
    """Devuelve la ruta esperada del archivo HRTF (.sofa) dentro de assets/."""
    return get_project_root() / "assets" / filename