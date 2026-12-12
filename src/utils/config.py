import json
from pathlib import Path
import keyring
from keyring.errors import KeyringError


class ConfigManager:
    SERVICE_NAME = "Secure8DConverter"
    VT_KEY_USERNAME = "virustotal_api_key"

    def __init__(self, config_dir: Path | None = None):
        # Preferencias no sensibles (ej. último preset usado) en AppData local
        self.config_dir = config_dir or (Path.home() / ".secure_8d_converter")
        self.prefs_file = self.config_dir / "preferences.json"
        self._session_api_key: str | None = None

    # -------------------------------------------------------------------------
    # GESTIÓN DE API KEY (Windows Credential Manager + Fallback en Memoria)
    # -------------------------------------------------------------------------
    def save_vt_api_key(self, api_key: str, persist: bool = True) -> bool:
        """
        Guarda la API Key de VirusTotal.
        - Si persist=True: intenta guardarla cifrada en el almacén de credenciales del SO.
        - Si persist=False o falla keyring: la conserva solo en RAM para la sesión actual.
        """
        clean_key = api_key.strip()
        if not clean_key:
            self.delete_vt_api_key()
            return True

        self._session_api_key = clean_key

        if not persist:
            return True

        try:
            keyring.set_password(self.SERVICE_NAME, self.VT_KEY_USERNAME, clean_key)
            return True
        except KeyringError:
            # Si el entorno no soporta keyring, queda segura en memoria durante la sesión
            return False

    def get_vt_api_key(self) -> str | None:
        """Recupera la API Key desde memoria o desde el almacén de credenciales del SO."""
        if self._session_api_key:
            return self._session_api_key

        try:
            stored_key = keyring.get_password(self.SERVICE_NAME, self.VT_KEY_USERNAME)
            if stored_key:
                self._session_api_key = stored_key
                return stored_key
        except KeyringError:
            pass

        return None

    def delete_vt_api_key(self) -> None:
        """Elimina la API Key tanto de memoria como del almacén del sistema operativo."""
        self._session_api_key = None
        try:
            keyring.delete_password(self.SERVICE_NAME, self.VT_KEY_USERNAME)
        except KeyringError:
            pass

    # -------------------------------------------------------------------------
    # PREFERENCIAS DE USUARIO (No sensibles)
    # -------------------------------------------------------------------------
    def load_preferences(self) -> dict:
        """Carga preferencias visuales o de audio (nunca secretos)."""
        default_prefs = {"default_preset": "8d_classic"}
        if not self.prefs_file.exists():
            return default_prefs

        try:
            with open(self.prefs_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {**default_prefs, **data}
        except (OSError, json.JSONDecodeError):
            return default_prefs

    def save_preferences(self, prefs: dict) -> None:
        """Guarda preferencias no sensibles en formato JSON."""
        # Filtrar por seguridad cualquier intento accidental de guardar claves aquí
        safe_prefs = {k: v for k, v in prefs.items() if "key" not in k.lower() and "token" not in k.lower()}
        self.config_dir.mkdir(parents=True, exist_ok=True)
        with open(self.prefs_file, "w", encoding="utf-8") as f:
            json.dump(safe_prefs, f, indent=2)