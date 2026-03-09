# ServiCore-Laravel/ai-service (Microservicio de IA)

## Descripción
Microservicio especializado en Inteligencia Artificial para el sistema ServiCore. Utiliza **FastAPI** y el SDK de **Google Gemini** para ofrecer lógica inteligente de negocios:
- Predicciones de inventario basadas en eventos locales.
- Recomendaciones de menú y pitch para meseros.
- Alertas de desperdicio inteligente.

## Arquitectura
Este servicio expone una API REST consumida principalmente por el **Frontend Angular**. No requiere base de datos persistente, ya que utiliza los datos enviados en los payloads.

## Requisitos
- **Python** 3.10+
- **pip** (manejador de paquetes de Python)
- **Google Gemini API Key** (obtenida en `aistudio.google.com`)

## Variables de entorno (.env)

Debes crear un archivo `.env` basado en `.env.example`:

```bash
cp .env.example .env
```

Variables clave:
- `GEMINI_API_KEY`: Tu clave de API de Google Gemini.
- `PORT`: Puerto donde corre el servicio (ej. `8001`).
- `ALLOWED_ORIGINS`: URLs permitidas por CORS (incluye `http://localhost:4200`).

---

## Configuración para Desarrollo Local

1. Instalar dependencias:
   ```bash
   pip install -r requirements.txt
   ```
2. Ejecutar Servidor:
   ```bash
   python app/main.py
   ```
   El microservicio estará disponible en: `http://localhost:8001`
   Soporta recarga automática (auto-reload) durante el desarrollo.

---

## Uso con Túneles (ngrok / cloudflared)
Si necesitas exponer el microservicio a internet:

1. Ejecuta el túnel:
   ```bash
   cloudflared tunnel --url http://localhost:8001
   ```
2. Toma la URL generada (ej. `https://xxxx.trycloudflare.com`).
3. Actualiza en el **Frontend Angular (environment.ts)** la variable `api.ai` con esta nueva URL.

---

## Configuración para Producción
1. Despliegue con **Docker**:
   ```bash
   docker build -t servicore-ai .
   docker run -p 8001:8001 --env-file .env servicore-ai
   ```
2. O usando **Gunicorn**:
   ```bash
   gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app
   ```

---

## Documentación de API (Swagger)
Una vez ejecutando el servidor, puedes acceder a la documentación interactiva en:
`http://localhost:8001/docs` o `http://localhost:8001/redoc`
