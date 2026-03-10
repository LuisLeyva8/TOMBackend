# ServiCore-Laravel (Backend Principal)

## Descripción
El motor principal del sistema ServiCore, construido en **Laravel 11** con **MariaDB**, encargado de la lógica de negocio, control de inventario, gestión de órdenes y autenticación segura con **Sanctum**.

## Arquitectura
Este backend expone una API REST consumida principalmente por el **Frontend Angular**.
Se conecta a la base de datos MariaDB para persistencia de datos.

## Requisitos
- **PHP** 8.2+
- **Composer** 2.6+
- **MariaDB** 10.11+
- **Docker** (opcional para ejecutar con docker-compose)

## Variables de entorno (.env)

Debes crear un archivo `.env` basado en `.env.example`:

```bash
cp .env.example .env
php artisan key:generate
```

Variables clave:
- `DB_HOST`: Host de tu MariaDB (ej. `localhost` o `db` si usas Docker).
- `FRONTEND_URL`: URL donde corre tu Angular (ej. `http://localhost:4200`).
- `AI_SERVICE_URL`: URL del microservicio de IA (ej. `http://localhost:8001`).

---

## Configuración para Desarrollo Local

1. Instalar dependencias:
   ```bash
   composer install
   ```
2. Configurar Base de Datos:
   - Crea la base de datos en MariaDB (ej. `pos_restaurante`).
   - Configura las credenciales en tu `.env`.
3. Ejecutar Migraciones y Seeds:
   ```bash
   php artisan migrate --seed
   ```
4. Ejecutar Servidor:
   ```bash
   php artisan serve --port=8000
   ```
   El backend estará disponible en: `http://localhost:8000`

---

## Uso con Túneles (ngrok / cloudflared)
Si necesitas exponer el backend a internet:

1. Ejecuta el túnel:
   ```bash
   cloudflared tunnel --url http://localhost:8000
   cloudflared tunnel --url http://localhost:8001
   ```
2. Toma la URL generada (ej. `https://xxxx.trycloudflare.com`).
3. Actualiza en el **Frontend Angular (environment.ts)** la variable `apiUrl` con esta nueva URL.
4. Actualiza en este backend el `.env`:
   ```bash
   SANCTUM_STATEFUL_DOMAINS=tu-dominio-frontend.com
   CORS_ALLOWED_ORIGINS=https://tu-dominio-frontend.com
   ```

---

## Configuración para Producción
1. Configura `APP_ENV=production` y `APP_DEBUG=false`.
2. Ejecuta: `php artisan config:cache && php artisan route:cache`.
3. Configura Nginx o Apache para servir la carpeta `/public`.
4. Asegúrate de configurar un cron job para `php artisan schedule:run`.

---

## Ejecución con Docker (Simplificado)
Este proyecto incluye un `docker-compose.yml` que levanta el Backend, la Base de Datos y el Microservicio de IA:

```bash
docker compose up -d


docker exec pos_backend_laravel php artisan migrate
docker compose exec backend php artisan migrate
docker exec -it pos_backend_laravel php artisan migrate
docker exec pos_backend_laravel php artisan db:seed
docker exec pos_backend_laravel php artisan migrate:status
docker exec pos_backend_laravel php artisan migrate:fresh --seed


```
Nota: Requiere que tengas Docker y Docker Compose instalados.
