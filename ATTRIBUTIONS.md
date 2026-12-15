# Attributions & Third-Party Licenses

Este proyecto utiliza datasets, binarios y librerías de código abierto de terceros. A continuación se detallan los créditos y licencias correspondientes a cada componente.

---

## 1. Datasets de Audio Espacial (HRTF)

### MIT KEMAR HRTF Dataset (formato SOFA)
* **Archivo:** `assets/kemar.sofa`
* **Autores originales:** Bill Gardner y Keith Martin — MIT Media Lab (1994).
* **Formato estándar:** AES69 (SOFA — *Spatially Oriented Format for Acoustics*).
* **Uso en el proyecto:** Convolución binaural para el perfil **8D HRTF (audífonos)** en `src/core/hrtf_effect.py`.
* **Licencia / Permiso:** Uso libre para fines académicos, de investigación y proyectos de software citando la fuente original (MIT Media Lab).

---

## 2. Binarios Externos

### FFmpeg
* **Binario:** `ffmpeg.exe` (descargado dinámicamente en CI/CD desde [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds)).
* **Sitio oficial:** https://ffmpeg.org/
* **Uso en el proyecto:** Decodificación de audio crudo, sanitización de metadatos (`-map_metadata -1`) y codificación a MP3.
* **Licencia:** GNU General Public License (GPL) v3.0 / LGPL v2.1+ (según el build compilado).
* **Nota:** FFmpeg es una marca registrada de Fabrice Bellard. Este proyecto no modifica el código fuente de FFmpeg; lo invoca como proceso externo aislado.

---

## 3. Librerías de Python

| Librería | Uso en el proyecto | Licencia |
| :--- | :--- | :--- |
| **[yt-dlp](https://github.com/yt-dlp/yt-dlp)** | Extracción local de pistas de audio desde YouTube | Unlicense |
| **[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter)** | Interfaz gráfica moderna en modo oscuro | MIT |
| **[NumPy](https://numpy.org/)** | Procesamiento numérico de señales de audio (`float32`) | BSD-3-Clause |
| **[SciPy](https://scipy.org/)** | Filtros digitales Butterworth y convolución FFT (`fftconvolve`) | BSD-3-Clause |
| **[h5py](https://www.h5py.org/)** | Lectura del contenedor HDF5 de archivos `.sofa` | BSD-3-Clause |
| **[keyring](https://github.com/jaraco/keyring)** | Almacenamiento cifrado de la API Key en el sistema operativo | MIT |
| **[Requests](https://requests.readthedocs.io/)** | Cliente HTTP para consultas a la API v3 de VirusTotal | Apache-2.0 |

---

## 4. Servicios Externos (Opcionales)

### VirusTotal API v3
* **Proveedor:** VirusTotal (Chronicle / Google).
* **Uso en el proyecto:** Consulta opcional de hashes SHA-256 mediante la API Key personal proporcionada por el usuario.
* **Términos:** El uso de la API está sujeto a los [Términos de Servicio de VirusTotal](https://docs.virustotal.com/docs/terms-of-service). Este proyecto no redistribuye claves ni está afiliado oficialmente a VirusTotal.