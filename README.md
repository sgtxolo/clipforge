# ClipForge

ClipForge convierte vídeos largos (podcasts, directos, entrevistas, clases) en clips cortos listos para TikTok, Reels y Shorts. Funciona **en tu propio PC**: el vídeo nunca sale de tu ordenador y todo lo esencial es gratuito.

> Uso personal. Procesa solo vídeos que sean tuyos o sobre los que tengas derechos.

---

## Funciones (fase 1)

- **Entrada**: sube un archivo de vídeo o pega un enlace.
- **Opciones de procesado**: duración de los clips, formato, estilo de subtítulos, etc.
- **Transcripción con marcas de tiempo por palabra** usando [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (GPU si hay CUDA, CPU si no).
- **Selección de clips autocontenidos**: cada clip se entiende por sí solo, incluyendo el contexto necesario (no empieza a mitad de idea ni corta la conclusión).
- **Puntuaciones de 0 a 100**, cada una con su explicación:
  - **Gancho**: fuerza de los primeros segundos.
  - **Fluidez**: ritmo, muletillas, silencios, cortes limpios.
  - **Valor**: si aporta información, humor, emoción o una idea útil.
  - **Tendencia**: *es una estimación* basada en el tema y el lenguaje; **no usa datos reales de tendencias**.
- **Textos para publicar**: títulos, descripción y hashtags sugeridos.
- **Reencuadre 9:16, 1:1 y 16:9** siguiendo a la persona que habla, con diseños:
  - una persona,
  - dos personas (pantalla dividida),
  - pantalla + cámara (captura de pantalla con la cara del presentador).
- **Subtítulos animados** con la palabra actual resaltada, en varios estilos.
- **Galería** de clips ordenada por puntuación.
- **Exportación MP4 1080p**.
- **Descartar con motivo**: cuando descartas un clip indicas por qué, y ese motivo ajusta la selección en vídeos futuros.
- **Seguimiento de visualizaciones reales**: apunta las vistas que consigue cada clip publicado y compáralas con la puntuación que le dio ClipForge.

---

## Arquitectura

```
  Navegador (interfaz React)
  - http://127.0.0.1:8000          (servida por el propio backend)
  - o https://<usuario>.github.io/<repo>/  (GitHub Pages)
            |
            |  HTTP (API REST) a http://127.0.0.1:8000
            v
  +--------------------------------------------------------------+
  |  Backend FastAPI (backend/app)  -- corre en TU PC            |
  |                                                              |
  |  Descarga / subida --> FFmpeg (extraer audio)                |
  |        |                                                     |
  |        v                                                     |
  |  faster-whisper (CTranslate2, GPU CUDA o CPU)                |
  |  -> transcripción con tiempos por palabra                    |
  |        |                                                     |
  |        v                                                     |
  |  Selección de clips + puntuación (reglas;                    |
  |  opcional: Ollama local o API de Claude)                     |
  |        |                                                     |
  |        v                                                     |
  |  Detección de caras (MediaPipe u OpenCV) -> reencuadre       |
  |        |                                                     |
  |        v                                                     |
  |  Render FFmpeg (h264_nvenc o libx264) + subtítulos animados  |
  +--------------------------------------------------------------+
            |
            v
  Carpeta de datos (por defecto E:\ClipForge):
  vídeos originales, clips, miniaturas y base de datos SQLite
```

---

## Requisitos

- Windows 10/11.
- **Python 3.11** (instalado en `%LOCALAPPDATA%\Programs\Python\Python311\`, la ruta por defecto de "instalar solo para mí").
- **Node.js 20 LTS** (para compilar la interfaz web).
- **FFmpeg** en el PATH.
- Opcional: GPU NVIDIA con drivers recientes (acelera transcripción y render).
- Espacio en disco para los vídeos (configurable en `.env`, por defecto `E:\ClipForge`).

---

## Instalación

1. Instala Python 3.11, Node.js 20 y FFmpeg.
2. Haz doble clic en **`instalar.bat`**. Este script:
   - crea el entorno virtual `backend\.venv` con Python 3.11 (si no existe),
   - instala las dependencias de `backend\requirements.txt`,
   - copia `.env.example` a `.env` (si `.env` no existe),
   - compila la interfaz web (`frontend\dist`).
3. Revisa `.env` y ajusta lo que necesites (carpeta de datos, modelo de Whisper, proveedor de IA...).
   `.env` contiene secretos (por ejemplo la clave de la API de Claude) y **nunca se sube a GitHub**.

## Uso

1. Haz doble clic en **`iniciar.bat`**.
2. Se arranca el servidor en `http://127.0.0.1:8000` y se abre el navegador automáticamente.
3. Sube un vídeo o pega un enlace, elige opciones y espera a que se generen los clips.
4. Revisa la galería, ajusta, exporta en MP4 1080p o descarta indicando el motivo.
5. Para detener ClipForge, cierra la ventana negra del servidor (o pulsa `Ctrl+C`).

---

## Versión online (GitHub Pages)

El repositorio incluye un workflow (`.github/workflows/pages.yml`) que publica la interfaz en GitHub Pages en cada push a `main`.

- La web de GitHub Pages es **solo la interfaz**. Se conecta al **servidor local de tu PC** (`http://127.0.0.1:8000`).
- **El procesado siempre ocurre en tu PC**: los vídeos no se suben a GitHub ni a ningún servidor externo.
- Si el servidor local está apagado, la web muestra un **modo demo** con datos de ejemplo.
- Para usarla: ejecuta `iniciar.bat` y luego abre la URL de GitHub Pages.

**Nota para Chrome**: al abrir la web de GitHub Pages, el navegador puede pedir permiso para **acceder a dispositivos de tu red local**. Acéptalo; es lo que permite que la página hable con el servidor de tu PC.

---

## Notas de hardware

Probado en **AMD FX-8350 (sin AVX2) + NVIDIA GTX 1050 Ti**.

- MediaPipe y las versiones recientes de `ctranslate2` y `onnxruntime` requieren instrucciones **AVX2**, que el FX-8350 no tiene.
- Por eso el proyecto fija:
  - `ctranslate2==4.4.0` (con **cuDNN 8**, `nvidia-cudnn-cu12==8.9.7.29`); 4.5+ exige AVX2 y cuDNN 9.
  - `onnxruntime==1.19.2`.
- Si MediaPipe no se puede cargar, ClipForge usa **detección de caras de OpenCV** para el reencuadre.
- En una GTX 1050 Ti (4 GB) el modelo de Whisper `small` es un buen equilibrio entre calidad y velocidad.

---

## Costes

| Componente | Coste |
|---|---|
| ClipForge (este proyecto) | Gratis |
| Transcripción (faster-whisper, local) | Gratis |
| Selección y puntuación por reglas | Gratis |
| Reencuadre y render (OpenCV / MediaPipe / FFmpeg) | Gratis |
| Ollama (IA local opcional, `LLM_PROVIDER=ollama`) | Gratis (usa tu hardware) |
| API de Claude (opcional, `LLM_PROVIDER=anthropic`) | De pago, según uso de tokens |
| GitHub Pages (interfaz online) | Gratis |

Por defecto `LLM_PROVIDER=none`: todo funciona sin ningún servicio de pago.

---

## Hoja de ruta

- [x] **Fase 1**: pipeline completo local (transcripción, selección, puntuación, reencuadre, subtítulos, exportación, feedback y seguimiento de vistas).
- [ ] **Fase 2**: *pendiente*.
- [ ] **Fase 3**: *pendiente*.
- [ ] **Fase 4**: *pendiente*.

---

## Limitaciones conocidas

<!-- TODO: completar por el desarrollador principal -->
- TODO
- TODO
- TODO

---

## Aviso legal

ClipForge es una herramienta de uso personal. **Procesa únicamente vídeos que sean tuyos o sobre los que tengas derechos** (o permiso explícito del titular). Descargar o redistribuir contenido de terceros sin autorización puede vulnerar derechos de autor y los términos de servicio de las plataformas. El usuario es el único responsable del uso que haga de la herramienta.
