import queue
from dataclasses import dataclass
from src.core.security import SecurityManager, SecurityException
from src.core.downloader import AudioDownloader
from src.core.audio_processor import AudioProcessor

@dataclass
class JobRequest:
    url: str
    preset: str = "8d_classic"
    vt_api_key: str | None = None

class ConversionPipeline:
    def __init__(self, event_queue: queue.Queue):
        self.queue = event_queue
        self.security = SecurityManager()
        self.downloader = AudioDownloader()
        self.processor: AudioProcessor | None = None

    def _emit(self, stage: str, progress: float, message: str, **extra):
        self.queue.put({
            "stage": stage,
            "progress": progress,
            "message": message,
            **extra
        })

    def run(self, job: JobRequest):
        sandbox_dir = None
        try:
            if self.processor is None:
                self.processor = AudioProcessor()
            # 0. Validación de URL y creación de cuarentena
            self._emit("init", 0.05, "Validando enlace y preparando entorno seguro...")
            self.security.validate_youtube_url(job.url)
            sandbox_dir = self.security.create_sandbox()

            # 1. Descarga aislada (5% -> 45%)
            raw_file, safe_title = self.downloader.download(
                url=job.url,
                output_dir=sandbox_dir,
                on_progress=lambda p: self._emit("download", 0.05 + (p * 0.40), f"Descargando audio: {int(p*100)}%...")
            )

            # 2. Auditoría de Seguridad Pre-FFmpeg (45% -> 55%)
            self._emit("security", 0.48, "Verificando firma binaria (Magic Bytes)...")
            self.security.verify_magic_bytes(raw_file, expected_type="raw_audio")
            
            file_hash = self.security.calculate_sha256(raw_file)
            if job.vt_api_key:
                self._emit("security", 0.52, "Consultando hash SHA-256 en VirusTotal...")
                self.security.check_virustotal_hash(file_hash, job.vt_api_key)

            # 3. Procesamiento 8D con FFmpeg (55% -> 95%)
            output_sandbox_file = sandbox_dir / f"{safe_title}_8D.mp3"
            self.processor.process(
                input_path=raw_file,
                output_path=output_sandbox_file,
                preset_name=job.preset,
                on_progress=lambda p: self._emit("audio", 0.55 + (p * 0.40), f"Renderizando audio 8D: {int(p*100)}%...")
            )

            # 4. Validación final y liberación atómica a Descargas (95% -> 100%)
            self._emit("finalizing", 0.97, "Verificando integridad del archivo final...")
            self.security.verify_magic_bytes(output_sandbox_file, expected_type="mp3")
            final_path = self.security.release_to_downloads(output_sandbox_file)

            self._emit("completed", 1.0, "¡Conversión segura completada!", output_path=str(final_path), sha256=file_hash)

        except SecurityException as sec_err:
            self._emit("error", 0.0, f"Bloqueado por seguridad: {sec_err}")
        except Exception as err:
            self._emit("error", 0.0, f"Error en el proceso: {err}")
        finally:
            # Limpieza garantizada: el archivo crudo y la cuarentena siempre desaparecen
            if sandbox_dir:
                self.security.destroy_sandbox(sandbox_dir)