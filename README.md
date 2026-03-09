# ServiCore-Laravel | Backend & IA Infrastructure

Este repositorio contiene el núcleo lógico de la plataforma ¡TomaPedidos!, incluyendo el motor de base de datos, la API RESTful y el microservicio de Inteligencia Artificial.

## 🏗️ Arquitectura Técnica

### 1. Backend (Laravel 11)
*   **Lenguaje:** PHP 8.2+
*   **Framework:** Laravel 11
*   **Autenticación:** JWT (JSON Web Tokens) personalizada con soporte para sesiones persistentes y revalidación administrativa.
*   **Responsabilidades:** Gestión de inventarios, procesamiento de órdenes, lógica de facturación electrónica y comunicación con el frontend.

### 2. Base de Datos (MariaDB 10.11)
*   **Motor:** MariaDB administrado vía Docker.
*   **Puerto de acceso local:** `3317` (mapeado desde el 3306 interno).
*   **Esquema:** Basado en un diseño relacional optimizado para restaurantes con 25 tablas core (Usuarios, Mesas, Órdenes, Facturación, Inventarios, etc.).

### 3. IA Service (Microservicio Python)
*   **Framework:** FastAPI.
*   **Ubicación:** `./ai-service`.
*   **Tecnologías:** LangChain, OpenAI/Gemini (dependiendo de configuración).
*   **Túnel:** Utiliza `Cloudflared` para exposición segura de la API de IA.

---

## 🚀 Despliegue con Docker (Recomendado)

El sistema está orquestado para levantarse completamente con un solo comando:

```bash
docker compose up -d --build
```

### Servicios incluidos:
*   **pos_backend_laravel:** Servidor web en `http://localhost:8000`.
*   **pos_db_laravel:** Servidor MariaDB.
*   **pos_ia_laravel:** Microservicio de IA en `http://localhost:8001`.
*   **pos_tunnel_backend / pos_tunnel_ai:** Puentes de comunicación segura vía Cloudflare.

---

## 🌐 Túneles Cloudflare

El sistema incluye soporte nativo para **Cloudflare Tunnels**, permitiendo exponer la API y el servicio de IA a internet de forma segura sin abrir puertos en el router.

### Configuración de Túneles
1.  En la raíz de `ServiCore-Laravel/`, asegúrate de tener tu archivo `.env`.
2.  Agrega los tokens proporcionados por tu panel de Cloudflare (Zero Trust):
    ```env
    TUNNEL_BACKEND_TOKEN=tu_token_aqui
    TUNNEL_AI_TOKEN=tu_token_aqui
    ```
3.  Reinicia los servicios: `docker compose up -d`.

### Cómo obtener las URLs
Si configuraste los túneles en el panel de Cloudflare, las URLs serán las que definiste (ej: `api.tu-restaurante.com`). 

Para verificar que los túneles se han conectado correctamente, revisa los logs de los contenedores de túnel:
```bash
# Para el túnel del Backend
docker logs pos_tunnel_backend

# Para el túnel de la IA
docker logs pos_tunnel_ai
```
Si el log muestra `Connected`, el servicio ya es accesible desde el exterior.

---

## 🧠 Microservicio de IA (Python)

El microservicio de IA se encuentra en `./ai-service`. Funciona de forma independiente pero está integrado en la red de Docker.


---

## 🗄️ Gestión de la Base de Datos

### Migraciones Core
El proyecto utiliza migraciones de Laravel para mantener la integridad del esquema SQL. Si instalas el proyecto por primera vez, ejecuta:

```bash
docker exec pos_backend_laravel php artisan migrate
```

### Tablas Críticas
*   **facturacion:** Almacena datos CFDI y tokens de acceso público.
*   **inventario:** Control de stock y maestros de productos.
*   **usuarios:** Roles (Admin, Mesero, Cajero, Cocinero) y logs de limpieza de historial.

---

## 🔐 Seguridad y API

*   **Rutas Protegidas:** La mayoría de las rutas `/api/` requieren un token Bearer JWT.
*   **Excepción de Facturación:** La ruta `api/caja/facturacion?token=...` permite acceso público sin JWT mediante validación de token hexadecimal único, permitiendo la consulta de facturas externas.

---

## 🛠️ Comandos de Mantenimiento

*   **Limpiar Cache:** `docker exec pos_backend_laravel php artisan cache:clear`
*   **Verificar Tablas:** `docker exec pos_backend_laravel php artisan list_tables.php` (vía script de utilidad).
*   **Reiniciar IA:** `docker compose restart ai-service`
