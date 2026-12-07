import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from src.core.security import SecurityManager, SecurityException


@pytest.fixture
def sec_manager(tmp_path: Path) -> SecurityManager:
    """Instancia de SecurityManager apuntando a una carpeta Descargas temporal para tests."""
    fake_downloads = tmp_path / "Downloads" # tmp_path is a temporary directory provided by pytest, we create a subdirectory "Downloads" to simulate the user's Downloads folder
    return SecurityManager(downloads_dir=fake_downloads)


# -----------------------------------------------------------------------------
# 1. PRUEBAS DE ALLOWLIST DE URLS (Anti-SSRF / Dominios no autorizados)
# -----------------------------------------------------------------------------
@pytest.mark.parametrize("valid_url", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ",
    "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
    "  https://m.youtube.com/watch?v=dQw4w9WgXcQ  ",
])
def test_validate_youtube_url_accepts_legitimate_domains(sec_manager, valid_url):
    assert sec_manager.validate_youtube_url(valid_url) == valid_url.strip()


@pytest.mark.parametrize("malicious_url", [
    "",
    "   ",
    "ftp://www.youtube.com/watch?v=123",
    "file:///C:/Windows/System32/calc.exe",
    "https://evil-youtube.com/watch?v=123",
    "https://youtube.com.attacker.com/malware.exe",
    "http://169.254.169.254/latest/meta-data/",
])
def test_validate_youtube_url_blocks_malicious_inputs(sec_manager, malicious_url):
    with pytest.raises(SecurityException):
        sec_manager.validate_youtube_url(malicious_url)


# -----------------------------------------------------------------------------
# 2. PRUEBAS DE SANITIZACIÓN DE NOMBRES (Anti Path-Traversal)
# -----------------------------------------------------------------------------
def test_sanitize_filename_neutralizes_path_traversal(sec_manager):
    # Simulamos un título malicioso de YouTube intentando escapar de Descargas
    malicious_title = "../../Windows/System32/evil_payload.exe"
    clean = sec_manager.sanitize_filename(malicious_title)
    
    assert ".." not in clean
    assert "/" not in clean
    assert "\\" not in clean
    assert clean == "evil_payload.exe"


def test_sanitize_filename_removes_illegal_windows_chars(sec_manager):
    dirty_title = 'Canción <8D> | "Oficial" : *? / \\ 2026'
    clean = sec_manager.sanitize_filename(dirty_title)
    
    for char in '<>:"/\\|?*':
        assert char not in clean
    assert clean == "Canción 8D Oficial 2026"


# -----------------------------------------------------------------------------
# 3. PRUEBAS DE MAGIC BYTES (Detección de ejecutables disfrazados)
# -----------------------------------------------------------------------------
def test_verify_magic_bytes_accepts_valid_webm_and_mp3(sec_manager, tmp_path):
    # Simular archivo WebM válido (cabecera 1A 45 DF A3 + relleno)
    webm_file = tmp_path / "audio.webm"
    webm_file.write_bytes(b"\x1a\x45\xdf\xa3" + b"\x00" * 32)
    assert sec_manager.verify_magic_bytes(webm_file, expected_type="raw_audio") == "webm_matroska"

    # Simular archivo MP3 válido con cabecera ID3
    mp3_file = tmp_path / "song_8d.mp3"
    mp3_file.write_bytes(b"ID3\x03\x00" + b"\x00" * 32)
    assert sec_manager.verify_magic_bytes(mp3_file, expected_type="mp3") == "mp3_id3"


def test_verify_magic_bytes_blocks_disguised_executable(sec_manager, tmp_path):
    # Un .exe de Windows (cabecera MZ) renombrado a .webm
    fake_audio = tmp_path / "trojan.webm"
    fake_audio.write_bytes(b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 32)

    with pytest.raises(SecurityException, match="Firma binaria inválida"):
        sec_manager.verify_magic_bytes(fake_audio, expected_type="raw_audio")


# -----------------------------------------------------------------------------
# 4. PRUEBAS DE VIRUSTOTAL API (Simulando respuestas con Mock)
# -----------------------------------------------------------------------------
def test_virustotal_blocks_malicious_hash(sec_manager):
    fake_hash = "a" * 64
    fake_api_key = "b" * 64

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "data": {
            "attributes": {
                "last_analysis_stats": {"malicious": 5, "suspicious": 1}
            }
        }
    }

    with patch("src.core.security.requests.get", return_value=mock_response):
        with pytest.raises(SecurityException, match="Amenaza detectada por VirusTotal"):
            sec_manager.check_virustotal_hash(fake_hash, fake_api_key)


def test_virustotal_allows_clean_or_unknown_hash(sec_manager):
    fake_hash = "c" * 64
    fake_api_key = "d" * 64

    # Caso 404 (archivo recién creado/desconocido en VT)
    mock_404 = MagicMock(status_code=404)
    with patch("src.core.security.requests.get", return_value=mock_404):
        result = sec_manager.check_virustotal_hash(fake_hash, fake_api_key)
        assert result["status"] == "unknown_hash"


# -----------------------------------------------------------------------------
# 5. PRUEBAS DE CUARENTENA Y LIBERACIÓN ATÓMICA
# -----------------------------------------------------------------------------
def test_sandbox_lifecycle_and_release(sec_manager):
    sandbox = sec_manager.create_sandbox()
    assert sandbox.exists()

    # Crear archivo simulado dentro del sandbox
    processed_file = sandbox / "mi_cancion_8D.mp3"
    processed_file.write_bytes(b"ID3" + b"\x00" * 32)

    # Liberar a Descargas
    final_path = sec_manager.release_to_downloads(processed_file)
    assert final_path.exists()
    assert final_path.parent == sec_manager.downloads_dir

    # Destruir sandbox y verificar limpieza total
    sec_manager.destroy_sandbox(sandbox)
    assert not sandbox.exists()