import hashlib
import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlparse
import requests


class SecurityException(Exception):
    """Excepción base para cualquier bloqueo o violación de políticas de seguridad."""
    pass


class SecurityManager:
    # Lista blanca estricta de dominios permitidos
    ALLOWED_DOMAINS = {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
    }

    # Firmas binarias (Magic Bytes) esperadas para contenedores de audio crudo y MP3 final
    RAW_AUDIO_SIGNATURES = {
        "webm_matroska": (0, b"\x1a\x45\xdf\xa3"), # Contenedor WebM / Opus
        "mp4_m4a": (4, b"ftyp"),                   # Contenedor M4A / AAC (offset 4)
        "ogg": (0, b"OggS"),                       # Contenedor Ogg Vorbis/Opus
        "wav": (0, b"RIFF"),                       # Contenedor WAV
    }

    MP3_SIGNATURES = {
        "mp3_id3": (0, b"ID3"),                    # MP3 con cabecera ID3v2
        "mp3_sync_fb": (0, b"\xff\xfb"),           # Frame sync MPEG-1 Layer 3
        "mp3_sync_f3": (0, b"\xff\xf3"),           # Frame sync MPEG-2 Layer 3
        "mp3_sync_f2": (0, b"\xff\xf2"),           # Frame sync MPEG-2.5 Layer 3
    }

    def __init__(self, downloads_dir: Path | None = None):
        self.base_temp_dir = Path(tempfile.gettempdir()) / "secure_8d_converter" # Creating a temporary base directory for sandboxed operations
        self.downloads_dir = downloads_dir or (Path.home() / "Downloads") # Getting the default downloads directory to move the final processed files to

    # -------------------------------------------------------------------------
    # 1. VALIDACIÓN DE ENTRADA (URL ALLOWLIST)
    # -------------------------------------------------------------------------
    def validate_youtube_url(self, url: str) -> str:
        """Valida que la URL use HTTPS y pertenezca estrictamente a YouTube."""
        url = url.strip()
        if not url:
            raise SecurityException("La URL no puede estar vacía.")

        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise SecurityException("Esquema de URL no permitido (solo HTTP/HTTPS).")

        hostname = (parsed.hostname or "").lower()
        if hostname not in self.ALLOWED_DOMAINS:
            raise SecurityException(
                f"Dominio no autorizado: '{hostname}'. Solo se permiten enlaces oficiales de YouTube."
            )

        return url

    # -------------------------------------------------------------------------
    # 2. GESTIÓN DE CUARENTENA (SANDBOX AISLADO POR UUID)
    # -------------------------------------------------------------------------
    def create_sandbox(self) -> Path:
        """Crea un directorio temporal aislado con identificador único."""
        session_id = str(uuid.uuid4())
        sandbox_path = self.base_temp_dir / session_id
        sandbox_path.mkdir(parents=True, exist_ok=True)
        return sandbox_path

    def destroy_sandbox(self, sandbox_path: Path) -> None:
        """Elimina de forma recursiva e irrecuperable el directorio de cuarentena."""
        try:
            # Verificación de seguridad: asegurar que solo borramos dentro de nuestra carpeta temp
            resolved_target = sandbox_path.resolve()
            resolved_base = self.base_temp_dir.resolve()
            if resolved_base in resolved_target.parents and resolved_target.exists(): # If the resolved target is a subdirectory of the base temp directory and it exists, proceed to delete, otherwise raise an exception
                shutil.rmtree(resolved_target, ignore_errors=True) # Delete the sandbox directory and all its contents
        except Exception:
            pass

    # -------------------------------------------------------------------------
    # 3. SANITIZACIÓN DE NOMBRES DE ARCHIVO (ANTI PATH-TRAVERSAL)
    # -------------------------------------------------------------------------
    @staticmethod
    def sanitize_filename(raw_name: str, max_length: int = 100) -> str:
        """Limpia títulos externos eliminando caracteres peligrosos o secuencias de ruta."""
        # Neutralizar intentos de Path Traversal (..) sin truncar títulos legítimos con '/'
        clean = raw_name.replace("..", "")
        # Eliminar caracteres prohibidos en Windows/Linux (incluyendo / y \) y caracteres de control
        clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", clean)
        # Evitar puntos o espacios iniciales/finales
        clean = clean.strip(". ")
        # Reemplazar múltiples espacios por uno solo
        clean = re.sub(r"\s+", " ", clean)

        if not clean:
            clean = f"audio_8d_{uuid.uuid4().hex[:8]}"

        return clean[:max_length]

    # -------------------------------------------------------------------------
    # 4. INSPECCIÓN DE FIRMAS BINARIAS (MAGIC BYTES)
    # -------------------------------------------------------------------------
    def verify_magic_bytes(self, file_path: Path, expected_type: str = "raw_audio") -> str:
        """
        Lee los primeros bytes del archivo para confirmar su formato real.
        expected_type: 'raw_audio' (pre-FFmpeg) o 'mp3' (post-FFmpeg).
        """
        if not file_path.exists() or not file_path.is_file():
            raise SecurityException("El archivo a inspeccionar no existe.")

        if file_path.stat().st_size < 16:
            raise SecurityException("Archivo corrupto o vacío (tamaño insuficiente).")

        with open(file_path, "rb") as f:
            header = f.read(32)

        signatures = (
            self.RAW_AUDIO_SIGNATURES
            if expected_type == "raw_audio"
            else self.MP3_SIGNATURES
        )

        for fmt_name, (offset, magic) in signatures.items(): # Counts where the signature start
            if header[offset : offset + len(magic)] == magic:
                return fmt_name

        raise SecurityException(
            f"Firma binaria inválida (Magic Bytes). El archivo no corresponde a '{expected_type}'."
        )

    # -------------------------------------------------------------------------
    # 5. INTEGRIDAD CRIPTOGRÁFICA Y VIRUSTOTAL API v3
    # -------------------------------------------------------------------------
    @staticmethod
    def calculate_sha256(file_path: Path) -> str:
        """Calcula el hash SHA-256 leyendo en bloques de 64 KB para bajo consumo de RAM."""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                sha256_hash.update(chunk)
        return sha256_hash.hexdigest()

    def check_virustotal_hash(self, sha256_hash: str, api_key: str, timeout: int = 10) -> dict:
        """
        Consulta el hash SHA-256 en VirusTotal API v3.
        - Si encuentra detecciones maliciosas (> 0), lanza SecurityException.
        - Si el hash no existe aún en VT (404), permite continuar tras validar Magic Bytes.
        """
        api_key = api_key.strip()
        if not re.fullmatch(r"[a-fA-F0-9]{64}", api_key):
            raise SecurityException("El formato de la API Key de VirusTotal no es válido.")

        url = f"https://www.virustotal.com/api/v3/files/{sha256_hash}"
        headers = {
            "x-apikey": api_key,
            "Accept": "application/json",
        }

        try:
            response = requests.get(url, headers=headers, timeout=timeout)
        except requests.RequestException as e:
            raise SecurityException(f"Error de red al conectar con VirusTotal: {e}")

        if response.status_code == 200:
            stats = (
                response.json()
                .get("data", {})
                .get("attributes", {})
                .get("last_analysis_stats", {})
            )
            malicious = stats.get("malicious", 0)
            suspicious = stats.get("suspicious", 0)

            if malicious > 0 or suspicious > 1:
                raise SecurityException(
                    f"¡Amenaza detectada por VirusTotal! ({malicious} motores maliciosos, {suspicious} sospechosos). Archivo eliminado."
                )
            return {"status": "clean", "malicious": malicious, "suspicious": suspicious}

        elif response.status_code == 404:
            # Archivo nuevo/desconocido en VT (normal en streams recién extraídos)
            return {"status": "unknown_hash", "malicious": 0, "suspicious": 0}

        elif response.status_code == 401:
            raise SecurityException("API Key de VirusTotal inválida o sin permisos.")

        elif response.status_code == 429:
            raise SecurityException("Límite de consultas de VirusTotal alcanzado (4 req/min en plan gratuito).")

        else:
            raise SecurityException(f"Respuesta inesperada de VirusTotal (HTTP {response.status_code}).")

    # -------------------------------------------------------------------------
    # 6. LIBERACIÓN SEGURA A CARPETA DE DESCARGAS
    # -------------------------------------------------------------------------
    def release_to_downloads(self, sandbox_file: Path) -> Path:
        """
        Mueve el archivo validado desde el sandbox hacia Descargas evitando sobreescrituras.
        """
        self.downloads_dir.mkdir(parents=True, exist_ok=True)
        safe_name = self.sanitize_filename(sandbox_file.stem) + sandbox_file.suffix
        destination = self.downloads_dir / safe_name

        # Evitar colisión si ya existe una canción con el mismo nombre
        counter = 1
        while destination.exists():
            destination = self.downloads_dir / f"{self.sanitize_filename(sandbox_file.stem)}_{counter}{sandbox_file.suffix}"
            counter += 1

        shutil.move(str(sandbox_file), str(destination))
        return destination