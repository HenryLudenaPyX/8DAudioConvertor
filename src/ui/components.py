import customtkinter as ctk
import webbrowser


class StageIndicatorFrame(ctk.CTkFrame):
    """Barra visual de 3 etapas claras para usuarios no técnicos."""

    STAGES = [
        ("download", "1. Descarga Segura"),
        ("security", "2. Auditoría & VirusTotal"),
        ("audio", "3. Conversión 8D"),
    ]

    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.labels: dict[str, ctk.CTkLabel] = {}

        for idx, (key, title) in enumerate(self.STAGES):
            self.grid_columnconfigure(idx, weight=1)
            lbl = ctk.CTkLabel(
                self,
                text=f"○ {title}",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#7A828E",
            )
            lbl.grid(row=0, column=idx, padx=6, pady=4)
            self.labels[key] = lbl

    def reset(self) -> None:
        for key, title in self.STAGES:
            self.labels[key].configure(text=f"○ {title}", text_color="#7A828E")

    def update_stage(self, current_stage: str) -> None:
        order = ["init", "download", "security", "audio", "finalizing", "completed"]
        if current_stage not in order:
            return

        curr_idx = order.index(current_stage)
        stage_positions = {"download": 1, "security": 2, "audio": 3}

        for key, title in self.STAGES:
            pos = stage_positions[key]
            if curr_idx > pos or current_stage == "completed":
                self.labels[key].configure(text=f"✔ {title}", text_color="#2ECC71")
            elif curr_idx == pos:
                self.labels[key].configure(text=f"⏳ {title}...", text_color="#3B8ED0")
            else:
                self.labels[key].configure(text=f"○ {title}", text_color="#7A828E")


class ApiKeyDialog(ctk.CTkToplevel):
    """Ventana modal para configurar la API Key de VirusTotal en el Keyring del SO."""

    def __init__(self, master, current_key: str | None, on_save_callback):
        super().__init__(master)
        self.title("Configuración de Seguridad - VirusTotal")
        self.geometry("460x260")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        self.on_save_callback = on_save_callback

        ctk.CTkLabel(
            self,
            text="API Key de VirusTotal (Opcional)",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(pady=(18, 6))

        ctk.CTkLabel(
            self,
            text=(
                "Se almacena de forma cifrada en el Administrador de Credenciales de Windows.\n"
                "Si lo dejas vacío, se aplicará solo validación local (Magic Bytes + Sandbox)."
            ),
            font=ctk.CTkFont(size=12),
            text_color="#A0A8B4",
            justify="center",
        ).pack(pady=(0, 12), padx=20)

        self.key_entry = ctk.CTkEntry(
            self,
            width=390,
            placeholder_text="Pega tu API Key hexadecimal de 64 caracteres...",
            show="•",
        )
        self.key_entry.pack(pady=6)
        if current_key:
            self.key_entry.insert(0, current_key)

        self.persist_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            self,
            text="Recordar de forma segura en este equipo",
            variable=self.persist_var,
            font=ctk.CTkFont(size=12),
        ).pack(pady=8)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=12)

        ctk.CTkButton(
            btn_frame,
            text="Guardar",
            width=120,
            command=self._save,
        ).pack(side="left", padx=8)

        ctk.CTkButton(
            btn_frame,
            text="Borrar Clave",
            width=120,
            fg_color="#C0392B",
            hover_color="#962D22",
            command=self._clear,
        ).pack(side="left", padx=8)

    def _save(self) -> None:
        self.on_save_callback(self.key_entry.get().strip(), self.persist_var.get())
        self.destroy()

    def _clear(self) -> None:
        self.on_save_callback("", True)
        self.destroy()
        
class AlertDialog(ctk.CTkToplevel):
    """Popup modal con estilo oscuro para mostrar errores o advertencias críticas."""

    def __init__(self, master, title: str, message: str):
        super().__init__(master)
        self.title(title)
        self.geometry("440x210")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        ctk.CTkLabel(
            self,
            text=f"⚠️ {title}",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#E74C3C",
        ).pack(pady=(20, 10))

        ctk.CTkLabel(
            self,
            text=message,
            font=ctk.CTkFont(size=13),
            wraplength=390,
            justify="center",
        ).pack(pady=(0, 18), padx=20)

        ctk.CTkButton(
            self,
            text="Entendido",
            width=120,
            command=self.destroy,
        ).pack(pady=(0, 16))


class VirusTotalGuideDialog(ctk.CTkToplevel):
    """Guía rápida paso a paso para obtener la API Key gratuita de VirusTotal."""

    VT_URL = "https://www.virustotal.com/gui/home/"

    def __init__(self, master):
        super().__init__(master)
        self.title("¿Cómo obtener tu API Key de VirusTotal?")
        self.geometry("500x310")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        ctk.CTkLabel(
            self,
            text="Obtener tu API Key Gratuita",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(pady=(18, 10))

        steps_frame = ctk.CTkFrame(self, corner_radius=10)
        steps_frame.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        # Paso 1 con enlace clicable
        step1_row = ctk.CTkFrame(steps_frame, fg_color="transparent")
        step1_row.pack(anchor="w", padx=14, pady=(12, 4))

        ctk.CTkLabel(
            step1_row,
            text="1. Ingresar al link: ",
            font=ctk.CTkFont(size=13),
        ).pack(side="left")

        link_lbl = ctk.CTkLabel(
            step1_row,
            text="www.virustotal.com/gui/home/",
            font=ctk.CTkFont(size=13, underline=True),
            text_color="#3B8ED0",
            cursor="hand2",
        )
        link_lbl.pack(side="left")
        link_lbl.bind("<Button-1>", lambda _e: webbrowser.open(self.VT_URL))

        # Pasos 2, 3 y 4
        remaining_steps = (
            "2. Ir a la sección Sign In o Iniciar Sesión en la esquina superior derecha y crear una cuenta.\n\n"
            "3. Seleccionar tu nombre de usuario y en el menú desplegable elegir API Key.\n\n"
            "4. Copiar el código de 64 caracteres y pegarlo en esta aplicación en la sección \"API VirusTotal\"."
        )

        ctk.CTkLabel(
            steps_frame,
            text=remaining_steps,
            font=ctk.CTkFont(size=13),
            wraplength=430,
            justify="left",
        ).pack(anchor="w", padx=14, pady=(4, 12))

        ctk.CTkButton(
            self,
            text="Cerrar",
            width=120,
            command=self.destroy,
        ).pack(pady=(0, 16))