# Arquitectura

En esta sección se explica cuál es el motivo detrás de cada archivo usado en el desarrollo de este software.

``` text
secure-8d-converter/
├── .github/
│   └── workflows/
│       └── build-release.yml      # Compila .exe con PyInstaller y genera checksums.txt
├── src/
│   ├── core/
│   │   ├── pipeline.py            # Orquestador de estados y manejo de hilos/colas
│   │   ├── downloader.py          # Wrapper seguro de yt-dlp (solo audio, sin scripts)
│   │   ├── audio_processor.py     # Motor FFmpeg + registro de presets (8D, Reverb, etc.)
│   │   ├── spatial_effects.py
│   │   ├── hrtf_effect.py
│   │   └── security.py            # Cuarentena UUID, Magic Bytes, SHA-256, VirusTotal API
│   ├── ui/
│   │   ├── app.py                 # Ventana principal CustomTkinter
│   │   └── components.py          # Barra de progreso de 3 fases, modal de API Key
│   └── utils/
│       ├── config.py              # Gestión segura de configuración (API Key en keyring/local)
│       └── paths.py               # Resolución de rutas para entorno dev vs PyInstaller (_MEIPASS)
├── bin/                           # Carpeta ignorada en git (descargada en CI/CD) para ffmpeg.exe
├── tests/
│   └── test_security.py           # Pruebas unitarias de Magic Bytes y sanitización de nombres
├── main.py                        # Punto de entrada limpio
├── requirements.txt
├── README.md
└── SECURITY.md                    # Política de divulgación, flujo de datos y manejo de falsos positivos
```

## Sección Sources (src):

``` text
[UI] ──(URL + Preset + API Key)──> [pipeline.py]
                                        │
        ┌───────────────────────────────┼───────────────────────────────┐
        ▼                               ▼                               ▼
 1. security.py                2. downloader.py            3. security.py
 - Valida URL (Allowlist)    - Descarga solo audio      - Magic Bytes (contenedor)
 - Crea sandbox/<UUID>/      - Reporta % a la cola      - Hash SHA-256 + VirusTotal
                                                                        │
        ┌───────────────────────────────────────────────────────────────┘
        ▼
 4. audio_processor.py           5. security.py
 - Aplica FFmpeg (8D)            - Valida Magic Bytes del MP3 final
 - Borra metadatos               - Mueve a Descargas (atómico)
 - Parsea progreso en vivo       - Destruye sandbox/<UUID>/ (finally)
```
### bin
#### `ffmpeg.exe`

> Ejecutable usado para procesra, convertir, grabar y transmitir audio. De esta manera se obtienen los diferentes formatos de audio

### assets
#### `kemar.sofa`

> Usado para un mayor realismo de audio (especialmente en el modo HRTF) y crea un efecto de giro alrededor de la cabeza al usar audífonos 

### Core
#### `security.py`

> Es el módulo más crítico y el primero y último en intervenir. Sus responsabilidades son:

- **Validación de Entrada**: Verifica con regex estrictas que la URL pertenezca únicamente a dominios legítimos de YouTube (`youtube.com`, `youtu.be`, `music.youtube.com`) y evita que `yt-dlp` sea usado como proxy para descargar archivos arbitrarios de servidores desconocidos.

- **Gestión de Cuarentena (Workspace)**: Crea un directorio único en `%TEMP%/8d_converter/<uuid4>/`, el uso del UUID es para evitar colisiones. Ningún archivo toca la carpeta Descargas hasta pasar todas las pruebas.

- **Sanitización de Nombres**: Limpia el título del video descargado eliminando caracteres peligrosos o intentos de Path Traversal (`../`, `\`, `:`, etc.) antes de guardar o mover archivos.

- **Inspección Binaria (Magic Bytes)**: Lee los primeros bytes del archivo descargado para confirmar que realmente es audio/contenedor multimedia válido (ej. cabecera WebM `1A 45 DF A3` o M4A ftyp) antes de que FFmpeg intente leerlo.

- **Inteligencia de Amenazas (VirusTotal API v3)**: Calcula el SHA-256 por bloques (chunks de 64 KB) para evitar saturación de la RAM y consulta el hash en VirusTotal si el usuario configuró su API Key, además de *rate limits*.

#### `downloader.py`
> Este módulo actúa como un wrapper seguro de `yt-dlp`, esta librería se encarga exclusivamente de obtener el archivo de audio crudo dentro del directorio de cuarentena.

- **Configuración Endurecida**: Ejecuta `yt-dlp` como librería de Python (evitando problemas de inyección en consola) con opciones estrictas: `format: 'bestaudio/best'`, `noplaylist: True` (en caso de colocar un vídeo que pertenece a una lista de reproducción solo descarga el video), `restrictfilenames: True` y deshabilitando la ejecución de scripts externos.

- **Límite de Tamaño**: Bloque descargas absurdas (ej. videos de 10 horas) antes de que llenen el disco del usuario

- **Hooks de Progreso**: Usa el parámetro `progress_hooks` de `yt-dlp` para capturar el porcentaje descargado en tiempo real y enviarlo al `pipeline.py` (mapeado del 5% al 45% de la barra total).

#### `audio_processor.py`
> Aquí se encuentra el Motor FFmpeg escalable, que está diseñado bajo el Patrón Strategy para que añadir Slowed + Reverb, Bass Boost en el futuro sea agregar una sola línea de configuración.

- **Invocación Segura**: Llama al binario local `bin/ffmpeg.exe` (resuelto mediante utils/paths.py) usando `subprocess.Popen` con una lista de argumentos y `shell=False`.

- **Sanitización de Metadatos**: Incluye obligatoriamente `-map_metadata -1` para purgar etiquetas ocultas o comentarios del archivo original.

- **Lectura de Progreso en Tiempo Real**: FFmpeg no arroja porcentajes nativos; escribe líneas como `time=00:01:15.40` en stderr. `audio_processor.py` lee stderr línea por línea, compara ese tiempo contra la duración total de la canción y emite el porcentaje real hacia la UI (ej. mapeado del 55% al 95% de la barra).

- **Catálogo de Presets:** Un dicciomario `AUDIO_PRESETS` permite agregar varios algoritmos de música para que cada algoritmo nuevo sea agregar una entrada sin tocar la lógica de ejecución.

#### `spatial_effects.py`
- Crea un efecto de giro de sonido alrededor de la cabeza. El sonido llega unas fracciones de milisegundo antes al oído más cercano.

- **Sombra en la cabeza**: El oído lejano recibe menos agudos, pero nunca se queda mudo.

- **Bajos al centro**: Evita que el bombo y el bajo mareen

- **Reverb distinta en cada oído**: Da la sensación de estar dentro de un espacio

#### `hrtf_effect.py`
- Uso de archivo SOFA para tomar medidas más realistas de cambio de sonido al momento de crear un efecto diferente.

#### `pipeline.py`
> Une todas las piezas y garantiza que la aplicación nunca deje basura en el disco ni deje hilos colgados.

- **Emisión de Eventos**: Recibe un `progress_queue: queue.Queue` y publica mensajes estandarizados. Por ejemplo:
``` JSON
{"stage": "downloading", "progress": 0.32, "message": "Descargando pista de audio (68%)..."}
```

- **Manejo de Errores y Limpieza Garantizada**: Envuelve todo el flujo en un bloque `try ... except ... finally`. Si falla la red, si VirusTotal detecta un hash malicioso, o si el usuario cierra la ventana a mitad del proceso, el bloque `finally` ordena a `security.py` destruir inmediatamente la carpeta `sandbox/<uuid4>/`.

### Utils
#### `paths.py`
- Este archivo tiene el propósito de que `audio_processor.py` nunca dependa de rutas relativas frágiles ni del `PATH` global del sistema operativo. Por eso aqui el sistema tiene acceso al binario FFmpeg y el archivo kemar

#### `config.py`
- **Sin texto plano**: Cumple con el principio de no guardar secretos en texto plano dentro del directorio de la aplicación, por eso se usa la librería `keyring` para almacenar la API key de VirusTotal en el Administrador de Credenciales nativo de Windows. 
- **Fallback seguro en memoria**: Si el SO o entorno restringido no tiene un backend de keyring disponible entonces mantiene la clave únicamente en RAM durante la sesión activa sin escribirla en disco.

### UI
#### `components.py`
> Aquí se aisla el indicador visual de 3 fases (Descarga -> Seguridad -> Audio 8D) y el modal de configuración de API Key, evitando saturar la ventana principal.

- **Privacidad en ventana de API Key:** La privacidad de la API es lo más importante, por eso los 64 caracteres se ocultan incluso al copiar la API en esta sección y se envía directo al backend del SO o RAM si no existe en tal caso.

#### `app.py`
> Aquí se encuentra la ventana principal con todos los componentes armados, para ello se usa `CustomTkinter` para conectar directamente con `ConversionPipeline`

- **Sin bloqueo de cierre de ventana:** Se usa `threading.Thread` y `queue.Queue` para conectar `ConversionPipeline` y `CustomTkinter`

> Crear un ATTIRBUTIONS.md acreditando origen de archivo de sofa. 
> Crear el archivo README.md explicando que hace el proyecto. 
> Compilar el archivo desde GitHub Actions