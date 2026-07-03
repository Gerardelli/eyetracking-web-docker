# Eye Gaze Tracker — Entorno de Pruebas y Arquitectura Cloud-Ready

Este documento detalla el proceso de diseño, refactorización y despliegue del sistema Eye Gaze Tracker. El proyecto transita desde un prototipo de escritorio acoplado al hardware local hacia una arquitectura cliente-servidor distribuida, *Cloud-Ready* y contenerizada.

## 1. Contexto y Replicabilidad en la Investigación

Este desarrollo forma parte de la infraestructura tecnológica para la tesis *Adaptación de UI a partir de interacción ocular*. Uno de los principales retos en la investigación de usabilidad e Interacción Humano-Computadora (HCI) es proveer un entorno de pruebas estable donde los usuarios interactúen con interfaces adaptativas utilizando sus datos oculares como insumo.

**El Problema:** Un problema detectado en el desarrollo de los proyectos de investigación es la replicación y flexibilidad de los entornos. La ejecución de proyectos de seguimiento ocular enfrenta severas barreras de compatibilidad entre sistemas operativos y dependencias de hardware. La necesidad de pensar en las características del equipo del evaluador, instalar librerías específicas y buscar soluciones particulares para cada entorno fragmenta el proceso.

**La Solución:** Crear un entorno autocontenido, preconfigurado y fácilmente compartible. Aunque esta versión es un primer avance, establecer la arquitectura mediante contenedores (Docker) traza un camino viable y estandarizado para garantizar la replicabilidad de los experimentos: desde la fase de pruebas con usuarios, hasta la obtención, procesamiento y análisis de datos.

## 2. Evolución Arquitectónica y Selección de Tecnología

El proyecto fue desarrollado utilizando **Python 3.11.15** y ha pasado por una iteración arquitectónica crítica para cumplir con los objetivos de replicabilidad.

### Arquitectura Original (Desktop)
* **Características:** Interfaz gráfica renderizada directamente en el sistema operativo host.
* **Librerías principales:** `tkinter`, `pyautogui`, `opencv-python`, `mediapipe`, `numpy`, `scikit-learn`, `pillow`.
* **Limitación estructural:** Librerías como `tkinter` y `pyautogui` están diseñadas exclusivamente para interactuar con la Interfaz Gráfica de Usuario (GUI) del sistema operativo local. Estas herramientas no pueden renderizarse en un navegador ni operar en entornos de servidor (headless).

### Transición Web y Framework
Para lograr la independencia del sistema operativo, era necesario migrar a una arquitectura donde el procesamiento ocurra en el servidor y la interfaz opere sobre HTTP/WebSockets. 
* Se evaluaron frameworks como Dash, Flask y FastAPI. 
* **Decisión:** Se optó por **FastAPI** (junto al servidor ASGI `uvicorn`). A diferencia de otros frameworks, FastAPI ofrece soporte nativo y altamente eficiente para operaciones asíncronas, un requisito técnico indispensable para manejar la transmisión bidireccional y de baja latencia (streaming de frames y coordenadas por WebSockets) sin bloquear el hilo principal de procesamiento de visión artificial.

## 3. Pruebas Locales y Gestión de Hardware (macOS)

Durante las pruebas iniciales de la primera versión web, se validó la comunicación entre el navegador (frontend) y Python (backend). 

Sin embargo, surgió un conflicto de hardware en el entorno de desarrollo (macOS): la funcionalidad *Continuity Camera* del ecosistema de Apple reasignaba el índice de captura de video (índice `0` de OpenCV) a la cámara del dispositivo móvil (iPhone), dejando inaccesible la cámara web de la computadora. Este detalle técnico obligó a aislar el entorno desactivando temporalmente la cámara remota para lograr una calibración exitosa, evidenciando los riesgos de depender de la gestión de periféricos del sistema operativo host.

## 4. Arquitectura "Cloud-Ready"

Para resolver definitivamente los conflictos de hardware y preparar la aplicación para Docker (especialmente en macOS y Windows, donde la virtualización no permite el "passthrough" de webcams locales), se invirtió el flujo de captura de video.

* **Captura delegada:** En lugar de que el servidor (Python) intente acceder a la cámara, el navegador del usuario (cliente) solicita los permisos mediante la API nativa `navigator.mediaDevices.getUserMedia`.
* **Procesamiento:** El navegador extrae los frames y los envía comprimidos al backend a través del WebSocket. Python procesa los *features* biométricos y devuelve las coordenadas espaciales.
* **Trade-offs:** Si bien esta arquitectura maximiza la flexibilidad y permite que el sistema corra en cualquier dispositivo, se observó una ligera pérdida de precisión en la calibración espacial periférica. Alcanzar los extremos de la pantalla demanda mayor movimiento de cabeza por parte del usuario, atribuible a la compresión web de la imagen y al campo de visión manejado por el navegador. Esto se ha observado en proyectos como WebGazer en el que dentro de una aplicación web se accede a esta librería de JavaScript para ejecutar procesos de seguimiento ocular como la obtención de datos, mapear la mirada a elementos en la interfaz gráfica.

## 5. Contenerización y Depuración (Docker)

El último paso fue la consolidación del entorno en una imagen de Docker, seleccionando `python:3.11.15-slim` como base.


### Proceso y Resolución de Errores
1. **Construcción Inicial:** Se reemplazó la dependencia gráfica de OpenCV por `opencv-python-headless` para optimizar el contenedor.
2. **Fallo de Ejecución:** Al instanciar el contenedor en el puerto `8000`, la aplicación arrojó el error `ImportError: libxcb.so.1: cannot open shared object file`.
3. **Diagnóstico y Corrección:** A pesar de solicitar la versión *headless* de OpenCV, la librería `mediapipe` fuerza la instalación de binarios que buscan el sistema de ventanas X11 de Linux. Para resolverlo sin romper las dependencias internas de Python, se modificó el `Dockerfile` para instalar las librerías dinámicas del sistema requeridas:
   ```dockerfile
        # Utilizar una imagen oficial de Python ligera
        FROM python:3.11.15-slim

        # Evitar que Python escriba archivos .pyc y forzar salida estándar sin buffer
        ENV PYTHONDONTWRITEBYTECODE=1
        ENV PYTHONUNBUFFERED=1

        # Instalar dependencias base del sistema que requiere MediaPipe
        # Instalar dependencias del sistema necesarias para MediaPipe y OpenCV
        RUN apt-get update && apt-get install -y \
            libgl1 \
            libglib2.0-0 \
            libsm6 \
            libxext6 \
            libxrender-dev \
            libxcb1 \
            && rm -rf /var/lib/apt/lists/*

        # Establecer el directorio de trabajo en el contenedor
        WORKDIR /app

        # Copiar el archivo de requerimientos e instalarlos
        COPY requirements.txt .
        RUN pip install --no-cache-dir --upgrade pip && \
            pip install --no-cache-dir -r requirements.txt

        # Copiar el código fuente y el frontend
        COPY server.py .
        COPY index.html .

        # Exponer el puerto del servidor web
        EXPOSE 8000

        # Comando por defecto al iniciar el contenedor
        CMD ["python3", "server.py"]
    ```


## 6. Ejecución de contenedor

El arranque del contenedor se realiza de la siguiente manera:

```BASH
    docker run -d -p 8000:8000 --name et-container eyetracking-web
```

Para probar el entorno debemos ver en que dirección se inicializó, si bien con el comando anterior sabemos que está en el puerto 8000, lo podemos verificar de la siguiente forma:

``` bash
    docker logs -f et-container 
```
El acceso será con la dirección localhost:8000