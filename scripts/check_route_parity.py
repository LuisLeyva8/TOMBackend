"""Verifica que cada ruta del inventario Laravel exista en la app FastAPI.

Uso: .venv\\Scripts\\python.exe scripts\\check_route_parity.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from app.main import app
except Exception as exc:
    import traceback
    print("ERROR: no se pudo importar la app FastAPI:")
    traceback.print_exc()
    raise SystemExit(2) from exc

EXPECTED: list[tuple[str, str]] = [
    ("POST", "/api/login"), ("GET", "/api/logout"), ("POST", "/api/refresh-token"),
    ("GET", "/api/menu/{slug}"),
    ("GET", "/api/public/info/{token}"), ("POST", "/api/public/request/{token}"),
    ("GET", "/api/public/tables"),
    ("POST", "/api/webauthn/login-options"), ("POST", "/api/webauthn/login-confirm"),
    ("POST", "/api/webauthn/register-options"), ("POST", "/api/webauthn/register-confirm"),
    ("GET", "/api/dashboard/stats"),
    ("GET", "/api/ordenes"), ("GET", "/api/ordenes/{id}"), ("POST", "/api/ordenes"),
    ("POST", "/api/ordenes/{id}/agregar-items"), ("POST", "/api/ordenes/{id}/cancelar"),
    ("POST", "/api/ordenes/{id}/cancelar-item"), ("POST", "/api/ordenes/{id}/cerrar-cuenta"),
    ("POST", "/api/ordenes/{id}/dividir-cuenta"), ("POST", "/api/ordenes/{id}/completar"),
    ("POST", "/api/ordenes/{id}/generar-precuenta"), ("POST", "/api/ordenes/{id}/capturar-pago"),
    ("POST", "/api/ordenes/{id}/cobrar"), ("POST", "/api/ordenes/{id}/entregar-item"),
    ("POST", "/api/ordenes/{id}/entregar-todo"), ("POST", "/api/ordenes/{id}/acusar-notificacion"),
    ("GET", "/api/payment-methods"),
    ("GET", "/api/mesero/mesas"), ("GET", "/api/mesero/productos"),
    ("GET", "/api/mesero/mis-ordenes"), ("POST", "/api/mesero/limpiar-historial"),
    ("GET", "/api/mesero/activas"), ("GET", "/api/mesero/mesas/disponibles"),
    ("GET", "/api/mesero/mesas/{id}/qr"), ("POST", "/api/mesero/mesas/{id}/generar-qr"),
    ("POST", "/api/mesero/abrir-mesa"), ("POST", "/api/mesero/cambiar-mesa"),
    ("GET", "/api/mesero/promociones"), ("GET", "/api/mesero/requests"),
    ("PATCH", "/api/mesero/requests/{id}"),
    ("GET", "/api/productos"), ("POST", "/api/productos"), ("POST", "/api/productos/{id}"),
    ("POST", "/api/productos/{id}/toggle"), ("POST", "/api/productos/{id}/toggle-menu"),
    ("DELETE", "/api/productos/{id}"),
    ("GET", "/api/empleados"), ("POST", "/api/empleados"), ("PUT", "/api/empleados/{id}"),
    ("DELETE", "/api/empleados/{id}"),
    ("GET", "/api/mesas"), ("POST", "/api/mesas"), ("POST", "/api/mesas/{id}/estado"),
    ("POST", "/api/mesas/{id}/asignar"), ("POST", "/api/mesas/{id}/reasignar"),
    ("DELETE", "/api/mesas/{id}"),
    ("GET", "/api/reservaciones"), ("POST", "/api/reservaciones"),
    ("POST", "/api/reservaciones/{id}/estado"), ("PUT", "/api/reservaciones/{id}"),
    ("DELETE", "/api/reservaciones/{id}"),
    ("GET", "/api/cocina"), ("POST", "/api/cocina/estado"), ("POST", "/api/cocina/rechazar-item"),
    ("POST", "/api/cocina/marcar-items"), ("POST", "/api/cocina/revertir-item"),
    ("GET", "/api/caja"), ("POST", "/api/caja/abrir"), ("POST", "/api/caja/corte"),
    ("GET", "/api/caja/corte/{id}"), ("GET", "/api/caja/facturacion"),
    ("POST", "/api/caja/facturacion"), ("POST", "/api/caja/toggle-qr"),
    ("POST", "/api/caja/revalidar-admin"),
    ("GET", "/api/negocio"), ("POST", "/api/negocio"), ("GET", "/api/perfil"), ("POST", "/api/perfil"),
    ("GET", "/api/reportes"), ("GET", "/api/ordenes/{orden_id}/ticket"),
    ("GET", "/api/inventario"), ("GET", "/api/inventario/categorias"), ("GET", "/api/inventario/{id}"),
    ("GET", "/api/inventario/{id}/historial"), ("POST", "/api/inventario"),
    ("PUT", "/api/inventario/{id}"), ("DELETE", "/api/inventario/{id}"),
    ("PATCH", "/api/inventario/movimiento"),
    ("GET", "/api/rendimiento"),
    ("GET", "/api/suggestions"), ("POST", "/api/suggestions"),
    ("POST", "/api/suggestions/{id}/accept"), ("POST", "/api/suggestions/{id}/reject"),
    ("GET", "/api/promociones"), ("POST", "/api/promociones"), ("POST", "/api/promociones/{id}"),
    ("POST", "/api/promociones/{id}/aprobar"), ("POST", "/api/promociones/{id}/toggle-visible"),
    ("DELETE", "/api/promociones/{id}"),
    ("POST", "/api/admin/usuario/{id}/qr-token"), ("POST", "/api/admin/mesa/{id}/qr-token"),
    ("DELETE", "/api/admin/mesa/{id}/qr-token"),
]


def normalize(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{id}", path)


def main() -> int:
    actual: set[tuple[str, str]] = set()
    for route in app.routes:
        methods = getattr(route, "methods", None) or set()
        path = getattr(route, "path", "")
        for method in methods - {"HEAD", "OPTIONS"}:
            actual.add((method, normalize(path)))

    missing = [(m, p) for m, p in EXPECTED if (m, normalize(p)) not in actual]
    if missing:
        print(f"FALTAN {len(missing)} rutas:")
        for m, p in missing:
            print(f"  {m:7} {p}")
        # Debug: show what routes ARE registered
        print(f"\nDEBUG — {len(actual)} rutas encontradas en app.routes:")
        for method, path in sorted(actual)[:30]:
            print(f"  {method:7} {path}")
        from app.api.routers import ALL_ROUTERS
        print(f"DEBUG — ALL_ROUTERS tiene {len(ALL_ROUTERS)} router(s)")
        import pkgutil, app.api.routers as _pkg
        found = [m.name for m in pkgutil.iter_modules(_pkg.__path__)]
        print(f"DEBUG — pkgutil encontró: {found}")
        return 1
    print(f"OK — las {len(EXPECTED)} rutas del inventario Laravel existen en FastAPI.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
