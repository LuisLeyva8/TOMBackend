<?php

use Illuminate\Support\Facades\Route;
use App\Http\Controllers\AuthController;
use App\Http\Controllers\DashboardController;
use App\Http\Controllers\OrdenController;
use App\Http\Controllers\ProductoController;
use App\Http\Controllers\ReporteController;
use App\Http\Controllers\EmpleadoController;
use App\Http\Controllers\MesaController;
use App\Http\Controllers\ReservacionController;
use App\Http\Controllers\CocinaController;
use App\Http\Controllers\CajaController;
use App\Http\Controllers\InventarioController;
use App\Http\Controllers\RendimientoController;
use App\Http\Controllers\ConfiguracionController;
use App\Http\Controllers\ChefSuggestionController;
use App\Http\Controllers\PromocionController;
use App\Http\Controllers\CustomerRequestController;
use App\Http\Controllers\WebAuthnController;

/* |============================================================================= | ServiCore — routes/api.php | | Equivalencias exactas: |   POST /api/login              ← /api/login_angular.php |   GET  /api/logout             ← /logout.php |   GET  /api/dashboard/stats    ← /api/get_dashboard_stats.php |   GET  /api/ordenes            ← /api/get_ordenes.php |   GET  /api/mesero/mesas       ← /api/mesero.php?action=get_mesas |   GET  /api/mesero/productos   ← /api/mesero.php?action=get_productos |   ... |============================================================================= */

// ─── Rutas públicas ──────────────────────────────────────────────────────────
Route::post('/login', [AuthController::class, 'login']);
Route::get('/logout', [AuthController::class, 'logout']);
Route::get('/menu/{slug}', [\App\Http\Controllers\PublicMenuController::class, 'getMenu']);
Route::get('/public/info/{token}', [CustomerRequestController::class, 'getPublicTableInfo']);
Route::get('/public/tables', function() {
    return response()->json([
        'error' => false,
        'mesas' => \Illuminate\Support\Facades\DB::table('mesas')
                    ->where('estado', '!=', 'mantenimiento')
                    ->select('id', 'numero')
                    ->orderBy('numero')
                    ->get()
    ]);
});

// ─── Rutas protegidas (Manejadas por JWT legacy) ─────────────────────────────
Route::middleware('jwt')->group(function () {
    Route::post('/refresh-token', [AuthController::class, 'refresh']);

    // ── Dashboard ────────────────────────────────────────────────────────────
    // Migra: /api/get_dashboard_stats.php
    Route::get('/dashboard/stats', [DashboardController::class, 'stats']);

    // ── Módulo Admin — Órdenes ────────────────────────────────────────────────
    // Migra: /api/get_ordenes.php
    Route::get('/ordenes', [OrdenController::class, 'index']);

    // ── Módulo Mesero ─────────────────────────────────────────────────────────
    // Migra: /api/mesero.php?action=*
    Route::prefix('mesero')->group(
        function () {
            Route::get('/mesas', [OrdenController::class, 'getMesas']);
            Route::get('/productos', [OrdenController::class, 'getProductos']);
            Route::get('/mis-ordenes', [OrdenController::class, 'getMisOrdenes']);
            Route::get('/activas', [OrdenController::class, 'activas']);
            Route::post('/limpiar-historial', [OrdenController::class, 'limpiarHistorial']);
            Route::get('/mesas/disponibles', [MesaController::class, 'getDisponibles']);
            Route::get('/mesas/{id}/qr', [CustomerRequestController::class, 'getTableQrImage']);
            Route::post('/mesas/{id}/generar-qr', [CustomerRequestController::class, 'generateTableQrToken']);
            Route::post('/abrir-mesa', [MesaController::class, 'abrirMesa']);
            Route::post('/cambiar-mesa', [MesaController::class, 'cambiarMesa']);
            Route::get('/promociones', [PromocionController::class, 'meseroIndex']);
        }
    );

    // Orden individual (CRUD + acciones)
    Route::get('/ordenes/{id}', [OrdenController::class, 'detalle']);
    Route::post('/ordenes', [OrdenController::class, 'crear']);
    Route::post('/ordenes/{id}/cancelar', [OrdenController::class, 'cancelar']);
    Route::post('/ordenes/{id}/completar', [OrdenController::class, 'completar']);
    Route::post('/ordenes/{id}/agregar-items', [OrdenController::class, 'agregarItems']);
    Route::post('/ordenes/{id}/generar-precuenta', [OrdenController::class, 'generarPrecuenta']);
    Route::post('/ordenes/{id}/capturar-pago', [OrdenController::class, 'capturarPago']);
    Route::post('/ordenes/{id}/cobrar', [OrdenController::class, 'cobrar']);
    Route::post('/ordenes/{id}/cancelar-item', [OrdenController::class, 'cancelarItem']);
    Route::post('/ordenes/{id}/cerrar-cuenta', [OrdenController::class, 'cerrarCuenta']);
    Route::post('/ordenes/{id}/dividir-cuenta', [OrdenController::class, 'dividirCuenta']);
    Route::post('/ordenes/{id}/entregar-item', [OrdenController::class, 'entregarItem']);
    Route::post('/ordenes/{id}/entregar-todo', [OrdenController::class, 'entregarTodo']);
    Route::post('/ordenes/{id}/acusar-notificacion', [OrdenController::class, 'acusarNotificacion']);

    // Métodos de pago disponibles
    Route::get('/payment-methods', [OrdenController::class, 'getMetodosPago']);

    // ── Productos ─────────────────────────────────────────────────────────────
    // Migra: /api/productos.php
    Route::get('/productos', [ProductoController::class, 'index']);
    Route::post('/productos', [ProductoController::class, 'crear']);
    Route::post('/productos/{id}', [ProductoController::class, 'actualizar']);
    Route::post('/productos/{id}/toggle', [ProductoController::class, 'toggle']);
    Route::post('/productos/{id}/toggle-menu', [ProductoController::class, 'toggleMenu']);
    Route::delete('/productos/{id}', [ProductoController::class, 'eliminar']);

    // ── Reportes ──────────────────────────────────────────────────────────────
    // Migra: /api/generar_reporte.php
    Route::get('/reportes', [ReporteController::class, 'generar']);
    Route::get('/reporte_directo.php', [ReporteController::class, 'exportarPDF']);

    // ── Empleados ─────────────────────────────────────────────────────────────
    // Migra: /api/empleados.php
    Route::get('/empleados', [EmpleadoController::class, 'index']);
    Route::post('/empleados', [EmpleadoController::class, 'crear']);
    Route::put('/empleados/{id}', [EmpleadoController::class, 'actualizar']);
    Route::delete('/empleados/{id}', [EmpleadoController::class, 'eliminar']);
    Route::get('/empleados/login-logs', [EmpleadoController::class, 'loginLogs']);

    // ── Rendimiento ───────────────────────────────────────────────────────────
    Route::get('/rendimiento', [RendimientoController::class, 'getEstadisticas']);

    // ── Mesas ─────────────────────────────────────────────────────────────────
    // Migra: /api/mesas.php
    Route::get('/mesas', [MesaController::class, 'index']);
    Route::post('/mesas', [MesaController::class, 'crear']);
    Route::post('/mesas/{id}/estado', [MesaController::class, 'actualizarEstado']);
    Route::post('/mesas/{id}/asignar', [MesaController::class, 'asignarMesero']);
    Route::post('/mesas/{id}/reasignar', [MesaController::class, 'reasignarMesero']);
    Route::delete('/mesas/{id}', [MesaController::class, 'eliminar']);

    // ── Reservaciones ─────────────────────────────────────────────────────────
    // Migra: /api/reservaciones.php
    Route::get('/reservaciones', [ReservacionController::class, 'index']);
    Route::post('/reservaciones', [ReservacionController::class, 'crear']);
    Route::post('/reservaciones/{id}/estado', [ReservacionController::class, 'actualizarEstado']);
    Route::put('/reservaciones/{id}', [ReservacionController::class, 'actualizar']);
    Route::delete('/reservaciones/{id}', [ReservacionController::class, 'eliminar']);

    // ── Cocina ────────────────────────────────────────────────────────────────
    // Migra: /api/cocina.php
    Route::get('/cocina', [CocinaController::class, 'getData']);
    Route::post('/cocina/estado', [CocinaController::class, 'actualizarEstado']);
    Route::post('/cocina/rechazar-item', [CocinaController::class, 'rechazarItem']);
    Route::post('/cocina/marcar-items', [CocinaController::class, 'marcarItems']);
    Route::post('/cocina/revertir-item', [CocinaController::class, 'revertirItem']);

    // ── Caja / Cajero ─────────────────────────────────────────────────────────
    Route::get('/caja', [CajaController::class, 'getData']);
    Route::post('/caja/abrir', [CajaController::class, 'abrirCaja']);
    Route::post('/caja/corte', [CajaController::class, 'generarCorte']);
    Route::get('/caja/corte/{id}', [CajaController::class, 'getCorteDetalle']);
    Route::get('/caja/facturacion', [CajaController::class, 'getFacturacion']);
    Route::post('/caja/facturacion', [CajaController::class, 'guardarFacturacion']);
    Route::post('/caja/toggle-qr', [CajaController::class, 'toggleQR']);
    Route::post('/caja/revalidar-admin', [CajaController::class, 'revalidarAdmin'])
        ->middleware('throttle:5,1'); // L-05: Max 5 intentos por minuto

    // ── Configuracion ────────────────────────────────────────────────────────
    Route::get('/negocio', [ConfiguracionController::class, 'getNegocio']);
    Route::post('/negocio', [ConfiguracionController::class, 'updateNegocio']);
    Route::get('/perfil', [ConfiguracionController::class, 'getPerfil']);
    Route::post('/perfil', [ConfiguracionController::class, 'updatePerfil']);

    // ── Inventario ────────────────────────────────────────────────────────────
    Route::get('/inventario', [InventarioController::class, 'index']);
    Route::get('/inventario/categorias', [InventarioController::class, 'categorias']);
    Route::get('/inventario/{id}', [InventarioController::class, 'show']);
    Route::get('/inventario/{id}/historial', [InventarioController::class, 'historial']);
    Route::post('/inventario', [InventarioController::class, 'crear']);
    Route::put('/inventario/{id}', [InventarioController::class, 'actualizar']);
    Route::delete('/inventario/{id}', [InventarioController::class, 'eliminar']);
    Route::patch('/inventario/movimiento', [InventarioController::class, 'registrarMovimiento']);

    // ── Chef Suggestions ──────────────────────────────────────────────────────
    Route::get('/suggestions', [ChefSuggestionController::class, 'index']);
    Route::post('/suggestions', [ChefSuggestionController::class, 'store']);
    Route::post('/suggestions/{id}/accept', [ChefSuggestionController::class, 'accept']);
    Route::post('/suggestions/{id}/reject', [ChefSuggestionController::class, 'reject']);

    // ── Customer Requests ─────────────────────────────────────────────────────
    Route::get('/mesero/requests', [CustomerRequestController::class, 'index']);
    Route::patch('/mesero/requests/{id}', [CustomerRequestController::class, 'updateStatus']);
    Route::post('/admin/usuario/{id}/qr-token', [CustomerRequestController::class, 'generateQrToken']);
    Route::post('/admin/mesa/{id}/qr-token', [CustomerRequestController::class, 'generateTableQrToken']);
    Route::delete('/admin/mesa/{id}/qr-token', [CustomerRequestController::class, 'clearTableQrToken']);

    // ── Promociones ──────────────────────────────────────────────────────────
    Route::get('/promociones', [PromocionController::class, 'index']);
    Route::post('/promociones', [PromocionController::class, 'crear']);
    Route::post('/promociones/{id}', [PromocionController::class, 'actualizar']);
    Route::post('/promociones/{id}/aprobar', [PromocionController::class, 'aprobar']);
    Route::post('/promociones/{id}/toggle-visible', [PromocionController::class, 'toggleVisible']);
    Route::delete('/promociones/{id}', [PromocionController::class, 'eliminar']);

    // ── WebAuthn (Huella) ─────────────────────────────────────────────────────
    Route::post('/webauthn/register-options', [WebAuthnController::class, 'registerOptions']);
    Route::post('/webauthn/register-confirm', [WebAuthnController::class, 'registerConfirm']);
});

// ─── Rutas públicas de WebAuthn Login ────────────────────────────────────────
Route::post('/webauthn/login-options', [WebAuthnController::class, 'loginOptions']);
Route::post('/webauthn/login-confirm', [WebAuthnController::class, 'loginConfirm']);

// ─── Rutas públicas de Customer Requests ─────────────────────────────────────
Route::post('/public/request/{token}', [\App\Http\Controllers\CustomerRequestController::class, 'publicStore'])
    ->middleware('throttle:10,1'); // Rate limit: 10 requests per minute per IP


// ─── Rutas de compatibilidad con nombres PHP (opcional) ───────────────────────
// Descomenta si el Angular sigue apuntando a las URLs .php originales
/*
Route::middleware('auth:sanctum')->group(function () {
    Route::get('/get_dashboard_stats.php',  [DashboardController::class, 'stats']);
    Route::get('/get_ordenes.php',          [OrdenController::class, 'index']);
    Route::post('/login_angular.php',       [AuthController::class, 'login']);
    Route::get('/logout.php',               [AuthController::class, 'logout']);
    Route::get('/generar_reporte.php',      [ReporteController::class, 'generar']);
    Route::any('/mesero.php',               [OrdenController::class, 'phpCompat']);
    Route::any('/cajero.php',               [CajaController::class, 'phpCompat']);
    Route::any('/cocina.php',               [CocinaController::class, 'phpCompat']);
    Route::any('/mesas.php',                [MesaController::class,   'phpCompat']);
    Route::any('/productos.php',            [ProductoController::class,'phpCompat']);
    Route::any('/empleados.php',            [EmpleadoController::class,'phpCompat']);
    Route::any('/inventario.php',           [InventarioController::class,'phpCompat']);
    Route::any('/reservaciones.php',        [ReservacionController::class,'phpCompat']);
});
*/
