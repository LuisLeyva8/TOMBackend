FROM php:8.4-apache

# ─── Sistema ────────────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y \
    libpng-dev libonig-dev libxml2-dev \
    zip unzip curl git \
    && rm -rf /var/lib/apt/lists/*

# ─── Extensiones PHP ────────────────────────────────────────────────────────
RUN docker-php-ext-install pdo_mysql mbstring exif pcntl bcmath gd

# ─── Composer ───────────────────────────────────────────────────────────────
COPY --from=composer:latest /usr/bin/composer /usr/bin/composer

# ─── Apache: apuntar a public/ y habilitar .htaccess ────────────────────────
ENV APACHE_DOCUMENT_ROOT=/var/www/html/public

RUN sed -ri -e 's!/var/www/html!${APACHE_DOCUMENT_ROOT}!g' \
        /etc/apache2/sites-available/*.conf \
        /etc/apache2/apache2.conf \
        /etc/apache2/conf-available/*.conf \
    && rm -f /etc/apache2/mods-enabled/mpm_event.load /etc/apache2/mods-enabled/mpm_event.conf \
    && rm -f /etc/apache2/mods-enabled/mpm_worker.load /etc/apache2/mods-enabled/mpm_worker.conf \
    && a2enmod mpm_prefork rewrite \
    && printf '<Directory ${APACHE_DOCUMENT_ROOT}>\n    AllowOverride All\n    Require all granted\n</Directory>\n' \
       >> /etc/apache2/apache2.conf

# ─── Directorio de trabajo ──────────────────────────────────────────────────
WORKDIR /var/www/html

# Instalar dependencias primero (aprovecha cache de layers)
COPY composer.json composer.lock* ./
RUN composer install --no-interaction --prefer-dist --optimize-autoloader --no-scripts

# ─── Código fuente completo ──────────────────────────────────────────────────
COPY . .

# Ejecutar scripts post-install ahora que el código está presente
RUN composer run-script post-autoload-dump --no-interaction 2>/dev/null || true

# ─── Permisos ───────────────────────────────────────────────────────────────
RUN mkdir -p storage/framework/views \
             storage/framework/cache \
             storage/framework/sessions \
             storage/logs \
             bootstrap/cache \
    && chown -R www-data:www-data storage bootstrap/cache \
    && chmod -R 775              storage bootstrap/cache

EXPOSE 80
CMD ["apache2-foreground"]
