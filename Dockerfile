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