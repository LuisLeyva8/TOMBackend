# ServiCore AI Engine — Guía de Inicio

## Cómo iniciar el microservicio

```bash
# 1. Navegar al directorio
cd puntoDeVenta/ai-service

# 2. Crear entorno virtual (recomendado)
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate  # Mac/Linux

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Agregar tu API Key en .env
# Edita el archivo .env y pon tu GEMINI_API_KEY

# 5. Iniciar el servidor
python -m app.main
```

El servicio estará disponible en: **http://localhost:8001**

- Documentación interactiva: http://localhost:8001/docs
- Health check: http://localhost:8001/health
