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

## 7. Experimento, análisis del boundig box/área útil de rastreo
La imagen Docker despliega un servicio para calibración de dispositivos de seguimiento ocular (para este escenario una cámara web). Un paso antes de implementar el servicio es evaluar el **boundig box** o el área útil de rastreo, es decir, si despues de la calibración de 9 puntos el seguimiento ocular puede llegar a los bordes de de área que será empleada en una página web.

Para ello se realiza el análisis de 15 tomas de las cuatro esquinas que conforman los puntos de referencia del bounding box.

### 7.1 Instrucciones para el Evaluador

1. **Despliegue y Acceso**: Inicie el contenedor Docker y acceda a [http://localhost:8000](http://localhost:8000) utilizando un navegador web basado en Chromium o Safari. Conceda los permisos de cámara.

2. **Estandarización del Viewport (Crítico)**: Antes de iniciar, coloque el navegador en Pantalla Completa (`F11` en Windows, `Cmd + Ctrl + F en macOS` o en su defecto `Cmd + mayus + 5`). Esto garantiza que el área de renderizado HTML coincida con la resolución física del monitor, eliminando la "zona ciega" vertical generada por la barra de tareas del sistema operativo.

3. **Calibración**: Presione la tecla C para iniciar. Siga el punto verde en pantalla y presione la barra espaciadora manteniendo la mirada fija para capturar los 9 puntos de calibración.

4. **Recolección de Datos**: Una vez calibrado el modelo, dirija la mirada de forma aleatoria hacia las 4 esquinas de la pantalla. Se debe mantener una fijación visual constante (entre 150 ms y 1500 ms) en cada zona para registrar la coordenada calculada.

### 7.2 Estructura de Datos Requerida (CSV)

Los datos recolectados deben estructurarse en un archivo llamado `dataset_esquinas.csv` en la raíz del proyecto. Es requisito metodológico registrar exactamente **15 mediciones por cuadrante** para asegurar la validez de la varianza estadística.

**Formato requerido** (`dataset_esquinas.csv`):
```csv
esquina,x,y
Superior Izquierda,0,83
Superior Izquierda,0,0
Superior Izquierda,26,0
...
Superior Derecha,1440,80
Superior Derecha,1107,73
...
Inferior Izquierda,0,780
...
Inferior Derecha,1440,780
```

### 7.3 Script de Análisis Automatizado

Para procesar el CSV y obtener las métricas objetivas (Cobertura del Bounding Box, Dispersión, Error Espacial y Tasa de Saturación/Clamping), ejecute el siguiente script provisto en el repositorio. *Archivo*: `analisis_reproducibilidad.py`.

Para la ejecución de la prueba estadística en su máquina local, asegúrese de tener instaladas las dependencias y ejecute:
```bash
python analisis_reproducibilidad.py
```

# 8 Resultados

### 8.1 Cobertura del Área de Rastreo
*Significado*: Representa el "lienzo" útil donde tu sistema es capaz de ubicar el cursor ocular.
*Interpretación*: El seguimiento horizontal es total (cubre los 1440 píxeles del monitor). El seguimiento vertical se detiene en 780. Esto confirma que el sistema no tiene "zonas muertas" internas; simplemente está mapeando el 100% del espacio HTML disponible (viewport), descontando el espacio que ocupan las barras del sistema operativo y las pestañas del navegador.

### 8.2 Dispersión (Desviación Estándar)
*Significado*: Mide la precisión (o el jittering/temblor) del cursor cuando el evaluador intenta mantener la mirada fija en un solo punto.
*Interpretación*: En las esquinas derechas, la desviación horizontal es alta (86.9 px y 80.88 px). En un experimento de usabilidad, esto significa que el usuario tendrá problemas para activar botones pequeños en el lado derecho de la pantalla, ya que el cursor ocular estará "saltando" en un radio de casi 80 píxeles alrededor del objetivo.

