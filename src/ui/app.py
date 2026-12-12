import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
import customtkinter as ctk

from src.core.audio_processor import AudioProcessor
from src.core.pipeline import ConversionPipeline, JobRequest
from src.ui.components import AlertDialog, ApiKeyDialog, StageIndicatorFrame, VirusTotalGuideDialog
from src.utils.paths import get_ffmpeg_path
from src.utils.config import ConfigManager


class Secure8DApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Configuración general de apariencia (Modo Oscuro limpio)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("Secure 8D Audio Converter")
        self.geometry("620x440")
        self.resizable(False, False)

        # Servicios y estado de concurrencia
        self.config_manager = ConfigManager()
        self.event_queue: queue.Queue = queue.Queue()
        self.is_processing = False
        self.last_output_path: Path | None = None

        # Mapeo de nombres visibles -> claves internas de AudioProcessor.AUDIO_PRESETS
        self.preset_map = {
            meta["name"]: key for key, meta in AudioProcessor.AUDIO_PRESETS.items()
        }

        self._build_ui()
        self._refresh_security_badge()

        # Iniciar el bucle de escucha de eventos desde el hilo trabajador (cada 100 ms)
        self.after(100, self._poll_pipeline_events)

    def _build_ui(self) -> None:
        # --- Encabezado + Botón de Configuración de Seguridad ---
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", padx=24, pady=(20, 10))

        title_box = ctk.CTkFrame(header_frame, fg_color="transparent")
        title_box.pack(side="left")

        ctk.CTkLabel(
            title_box,
            text="Conversor de Audio 8D Seguro",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(anchor="w")

        self.sec_badge = ctk.CTkLabel(
            title_box,
            text="",
            font=ctk.CTkFont(size=12),
        )
        self.sec_badge.pack(anchor="w")
        
        badge_row = ctk.CTkFrame(title_box, fg_color="transparent")
        badge_row.pack(anchor="w", pady=(2, 0))

        self.sec_badge = ctk.CTkLabel(
            badge_row,
            text="",
            font=ctk.CTkFont(size=12),
        )
        self.sec_badge.pack(side="left")

        # Pequeña viñeta circular junto al aviso de VirusTotal
        self.vt_help_btn = ctk.CTkButton(
            badge_row,
            text="?",
            width=20,
            height=20,
            corner_radius=10,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#3A414E",
            hover_color="#4E5869",
            command=self._open_vt_guide,
        )
        self.vt_help_btn.pack(side="left", padx=(6, 0))

        ctk.CTkButton(
            header_frame,
            text="🔑 API VirusTotal",
            width=130,
            fg_color="#2B303A",
            hover_color="#3A414E",
            command=self._open_api_dialog,
        ).pack(side="right", pady=4)

        # --- Tarjeta Principal de Entrada ---
        card = ctk.CTkFrame(self, corner_radius=12)
        card.pack(fill="x", padx=24, pady=10)

        ctk.CTkLabel(
            card,
            text="Enlace de YouTube:",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=18, pady=(16, 4))

        self.url_entry = ctk.CTkEntry(
            card,
            placeholder_text="https://www.youtube.com/watch?v=...",
            height=38,
        )
        self.url_entry.pack(fill="x", padx=18, pady=(0, 12))

        # Selector de Efecto / Preset (Escalable automáticamente desde AUDIO_PRESETS)
        preset_row = ctk.CTkFrame(card, fg_color="transparent")
        preset_row.pack(fill="x", padx=18, pady=(0, 16))

        ctk.CTkLabel(
            preset_row,
            text="Perfil de Audio:",
            font=ctk.CTkFont(size=13),
        ).pack(side="left", padx=(0, 10))

        prefs = self.config_manager.load_preferences()
        saved_key = prefs.get("default_preset", "8d_classic")
        default_label = next(
            (name for name, k in self.preset_map.items() if k == saved_key),
            list(self.preset_map.keys())[0],
        )

        self.preset_menu = ctk.CTkOptionMenu(
            preset_row,
            values=list(self.preset_map.keys()),
            width=240,
            command=self._on_preset_changed,
        )
        self.preset_menu.set(default_label)
        self.preset_menu.pack(side="left")

        # --- Sección de Progreso en 3 Etapas ---
        self.stage_indicator = StageIndicatorFrame(self)
        self.stage_indicator.pack(fill="x", padx=24, pady=(10, 4))

        self.progress_bar = ctk.CTkProgressBar(self, height=14)
        self.progress_bar.pack(fill="x", padx=24, pady=6)
        self.progress_bar.set(0.0)

        self.status_label = ctk.CTkLabel(
            self,
            text="Listo. Pega un enlace de YouTube para iniciar.",
            font=ctk.CTkFont(size=12),
            text_color="#A0A8B4",
        )
        self.status_label.pack(pady=(2, 14))

        # --- Botones de Acción ---
        action_frame = ctk.CTkFrame(self, fg_color="transparent")
        action_frame.pack(fill="x", padx=24, pady=(0, 20))

        self.convert_btn = ctk.CTkButton(
            action_frame,
            text="Convertir a 8D de Forma Segura",
            height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._start_conversion,
        )
        self.convert_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.open_folder_btn = ctk.CTkButton(
            action_frame,
            text="📂 Abrir Ubicación",
            height=42,
            width=150,
            fg_color="#2ECC71",
            hover_color="#27AE60",
            text_color="#111111",
            font=ctk.CTkFont(size=13, weight="bold"),
            state="disabled",
            command=self._open_output_location,
        )
        self.open_folder_btn.pack(side="right")

    # -------------------------------------------------------------------------
    # MANEJO DE CONFIGURACIÓN Y EVENTOS DE USUARIO
    # -------------------------------------------------------------------------
    def _refresh_security_badge(self) -> None:
        has_key = bool(self.config_manager.get_vt_api_key())
        if has_key:
            self.sec_badge.configure(
                text="🛡️ Protección Activa: Sandbox + Magic Bytes + VirusTotal API",
                text_color="#2ECC71",
            )
        else:
            self.sec_badge.configure(
                text="🛡️ Protección Local: Sandbox + Magic Bytes (Sin API Key VT)",
                text_color="#F39C12",
            )

    def _open_api_dialog(self) -> None:
        ApiKeyDialog(
            master=self,
            current_key=self.config_manager.get_vt_api_key(),
            on_save_callback=self._on_api_key_saved,
        )
        
    def _open_vt_guide(self) -> None:
        VirusTotalGuideDialog(master=self)

    def _on_api_key_saved(self, new_key: str, persist: bool) -> None:
        self.config_manager.save_vt_api_key(new_key, persist=persist)
        self._refresh_security_badge()

    def _on_preset_changed(self, selected_label: str) -> None:
        preset_key = self.preset_map.get(selected_label, "8d_classic")
        self.config_manager.save_preferences({"default_preset": preset_key})

    # -------------------------------------------------------------------------
    # EJECUCIÓN EN SEGUNDO PLANO Y POLLING DE COLA (THREAD-SAFE)
    # -------------------------------------------------------------------------
    def _start_conversion(self) -> None:
        if self.is_processing:
            return
        
        try:
            get_ffmpeg_path()
        except FileNotFoundError:
            AlertDialog(
                master=self,
                title="Componente FFmpeg no encontrado",
                message=(
                    "No se encontró el archivo 'ffmpeg.exe' dentro de la carpeta 'bin/'.\n\n"
                    "Si descargaste la aplicación, asegúrate de haber descomprimido "
                    "todos los archivos del ZIP juntos sin mover el ejecutable."
                ),
            )
            return

        url = self.url_entry.get().strip()
        preset_key = self.preset_map[self.preset_menu.get()]
        vt_key = self.config_manager.get_vt_api_key()

        # Bloquear interfaz durante la ejecución
        self.is_processing = True
        self.last_output_path = None
        self.convert_btn.configure(state="disabled", text="Procesando en entorno seguro...")
        self.open_folder_btn.configure(state="disabled")
        self.url_entry.configure(state="disabled")
        self.stage_indicator.reset()
        self.progress_bar.set(0.02)

        job = JobRequest(url=url, preset=preset_key, vt_api_key=vt_key)

        # Hilo trabajador aislado: nunca toca widgets directamente, solo escribe en event_queue
        worker = threading.Thread(
            target=self._run_pipeline_worker,
            args=(job,),
            daemon=True,
        )
        worker.start()

    def _run_pipeline_worker(self, job: JobRequest) -> None:
        pipeline = ConversionPipeline(event_queue=self.event_queue)
        pipeline.run(job)

    def _poll_pipeline_events(self) -> None:
        """Consume todos los eventos pendientes en la cola y actualiza la UI de forma segura."""
        try:
            while True:
                event = self.event_queue.get_nowait()
                stage = event.get("stage", "")
                progress = event.get("progress", 0.0)
                message = event.get("message", "")

                self.progress_bar.set(progress)
                self.stage_indicator.update_stage(stage)

                if stage == "completed":
                    self.is_processing = False
                    self.last_output_path = Path(event["output_path"])
                    sha_short = event.get("sha256", "")[:12]
                    self.status_label.configure(
                        text=f"✔ Guardado en Descargas ({self.last_output_path.name}) | SHA256: {sha_short}...",
                        text_color="#2ECC71",
                    )
                    self._restore_controls(enable_open_btn=True)

                elif stage == "error":
                    self.is_processing = False
                    self.progress_bar.set(0.0)
                    self.status_label.configure(text=f"✖ {message}", text_color="#E74C3C")
                    self._restore_controls(enable_open_btn=False)

                else:
                    self.status_label.configure(text=message, text_color="#D0D7DE")

        except queue.Empty:
            pass
        finally:
            self.after(100, self._poll_pipeline_events)

    def _restore_controls(self, enable_open_btn: bool) -> None:
        self.convert_btn.configure(state="normal", text="Convertir a 8D de Forma Segura")
        self.url_entry.configure(state="normal")
        if enable_open_btn:
            self.open_folder_btn.configure(state="normal")

    def _open_output_location(self) -> None:
        """Abre el Explorador de Archivos seleccionando directamente el MP3 generado."""
        if not self.last_output_path or not self.last_output_path.exists():
            return

        if sys.platform == "win32":
            # Selecciona el archivo exacto dentro del Explorador de Windows
            subprocess.Popen(["explorer", "/select,", str(self.last_output_path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(self.last_output_path)])
        else:
            os.startfile(self.last_output_path.parent)