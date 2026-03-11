<?php

namespace App\Http\Traits;

/**
 * L-03: Trait centralizado para verificación de roles de usuario.
 * Elimina la duplicación de métodos isAdmin(), isCaja(), isMesero(), isCocina()
 * que existían repetidos en CajaController, OrdenController, etc.
 *
 * Roles: 1=Admin, 2=Mesero, 3=Caja, 4=Cocina
 */
trait TieneRoles
{
    protected function isAdmin($user): bool
    {
        if (!$user)
            return false;
        $rol = $user->categoria_id ?? $user->rol ?? null;
        return (int) $rol === 1;
    }

    protected function isMesero($user): bool
    {
        if (!$user)
            return false;
        $rol = $user->categoria_id ?? $user->rol ?? null;
        return (int) $rol === 2;
    }

    protected function isCaja($user): bool
    {
        if (!$user)
            return false;
        $rol = $user->categoria_id ?? $user->rol ?? null;
        return (int) $rol === 3;
    }

    protected function isCocina($user): bool
    {
        if (!$user)
            return false;
        $rol = $user->categoria_id ?? $user->rol ?? null;
        return (int) $rol === 4;
    }

    /**
     * Determina si el usuario tiene alguno de los roles especificados.
     * Ejemplo: $this->tieneAlgunRol($user, [1, 3]) // Admin o Caja
     */
    protected function tieneAlgunRol($user, array $roles): bool
    {
        if (!$user)
            return false;
        $rol = (int) ($user->categoria_id ?? $user->rol ?? 0);
        return in_array($rol, $roles);
    }
}
