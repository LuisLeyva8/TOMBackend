# Usa una imagen base de Python oficial
FROM python:3.11-slim

# Evita que Python genere archivos .pyc y fuerza que la salida de log se mande directo a la consola
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Establece el directorio de trabajo
WORKDIR /app

# Instala dependencias del sistema necesarias
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copia solo el archivo de requerimientos primero para aprovechar la cache de Docker
COPY requirements.txt .

# Instala las dependencias de Python
RUN pip install --no-cache-dir -r requirements.txt

# Copia el resto del código del servicio
COPY . .

# Expone el puerto por defecto
EXPOSE 8001

# Comando para iniciar la aplicación usando uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
