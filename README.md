# 🎧 Secure 8D Audio Converter

Convierte tus canciones favoritas de YouTube a **audio envolvente 8D** directamente en tu computadora: sin anuncios, sin páginas web sospechosas y con protección integrada para tus descargas.

> 💡 **Consejo:** Ponte audífonos para disfrutar al máximo el efecto espacial alrededor de tu cabeza.

---

<!-- Reemplaza esta línea con una captura real de tu ventana principal -->
![Captura de Secure 8D Converter](assets/main_screenshot.png)

## ✨ ¿Qué hace esta aplicación?

A diferencia de los conversores web gratuitos llenos de publicidad engañosa o descargas dudosas, **Secure 8D Audio Converter** funciona **100% de forma local** en tu equipo:

* **Sin anuncios ni rastreadores:** Todo se procesa directamente en tu PC.
* **Audio 8D realista:** No es solo volumen de izquierda a derecha; incluye modelado espacial y soporte **HRTF** para que el sonido realmente gire alrededor de tus audífonos.
* **Descargas verificadas:** Cada archivo pasa por una carpeta temporal aislada, se comprueba que realmente sea audio limpio y, si lo deseas, se verifica automáticamente con **VirusTotal** antes de llegar a tu carpeta de Descargas.
* **Sencilla y clara:** Barra de progreso en 3 pasos para que siempre sepas qué está pasando.

---

## 🎵 Modos de Audio Disponibles

Puedes elegir el estilo que prefieras antes de convertir:

| Perfil | ¿Cómo se escucha? |
| :--- | :--- |
| **8D Inmersivo** | Giro suave y equilibrado alrededor de la cabeza manteniendo los bajos firmes al centro. |
| **8D Sala Amplia** | Giro más lento con eco envolvente, como si escucharas la canción en un concierto o salón grande. |
| **8D HRTF (audífonos)** | Efecto esférico realista basado en acústica de cabeza humana. Recomendado especialmente para audífonos. |

---

## 🚀 Cómo descargar y usar

No necesitas instalar Python ni saber programación.

1. Ve a la sección de **[Releases](https://github.com/HenryLudenaPyX/8DAudioConvertor.git/releases)** en este repositorio y descarga el archivo **`Secure8DConverter-Windows-x64.zip`** más reciente.
2. **Descomprime todo el contenido del archivo ZIP** en una carpeta de tu computadora *(importante: no saques el `.exe` solo, mantenlo junto a sus carpetas para que funcione correctamente)*.
3. Abre **`Secure8DConverter.exe`**.
4. Pega el enlace de la canción de YouTube en el recuadro principal.
5. Elige tu **Perfil de Audio** favorito.
6. Haz clic en **"Convertir a 8D de Forma Segura"**.
7. Cuando la barra llegue al 100%, haz clic en **"📂 Abrir Ubicación"** para ir directo a tu archivo MP3 en la carpeta **Descargas**.

---

## 🛡️ Protección Extra con VirusTotal (Opcional)

La aplicación ya valida automáticamente tus archivos de forma local. Si además quieres que consulte cada descarga en **VirusTotal**:

1. Haz clic en el botón **`🔑 API VirusTotal`** en la esquina superior derecha de la app.
2. Si no tienes una clave gratuita, haz clic en el botón **`?`** junto al aviso de seguridad dentro de la misma aplicación para ver la guía paso a paso de cómo obtenerla en menos de 2 minutos.
3. Pega tu clave y guarda. Se almacenará de forma cifrada en el Administrador de Credenciales de Windows.

---

## ❓ ¿Windows Defender mostró una advertencia al abrirlo?

Al ser una aplicación independiente y gratuita sin un certificado comercial de pago, Windows SmartScreen puede mostrar el aviso *"Windows protegió su PC"* la primera vez que la abres.

* Puedes verificar que el archivo no ha sido alterado comparando su código con el archivo `checksums.txt` publicado junto a cada descarga.
* Todos los ejecutables se compilan de forma automática y transparente desde este código fuente mediante GitHub Actions.
* Si quieres conocer en detalle cómo se protegen tus archivos y tu privacidad, revisa nuestro documento **[SECURITY.md](SECURITY.md)**.

---

<details>
<summary><b>👨‍💻 ¿Eres desarrollador y quieres ejecutarlo desde el código fuente?</b></summary>

1. Clona el repositorio:
   ```bash
   git clone https://github.com/HenryLudenaPyX/8DAudioConvertor.git
   cd <tu-repositorio>
   ```
2. Instala las dependencias
    ``` bash
    pip install -r requirements.txt
    ```
3. Coloca el binario ffmpeg.exe dentro de la carpeta `bin/` y asegúrate de tener `assets/kemar.sofa`.
4. Ejecuta la aplicación
    ``` bash
    python main.py
    ```
5. (Opcional) Ejecuta las pruebas unitarias de seguridad:
    ``` bash
    pytest -v
    ```

</details>

## Documentación, Licencia y Créditos

- Arquitectura y Seguridad: Consulta [SECURITY.md](SECURITY.md) para ver el diagrama interno, el pipeline de cuarentena y el diseño de ingeniería defensiva.

- Atribuciones de Terceros: Los créditos de FFmpeg, el dataset MIT KEMAR (kemar.sofa) y librerías utilizadas se encuentran en [ATTRIBUTIONS.md](ATTRIBUTIONS.md).

- Licencia: Distribuido bajo la licencia MIT (ver [LICENSE](LICENSE)).