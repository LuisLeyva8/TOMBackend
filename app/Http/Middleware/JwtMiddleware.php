<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;
use App\Models\Usuario;
use Illuminate\Support\Facades\Auth;

class JwtMiddleware
{
    private function getSecret(): string
    {
        return env('JWT_SECRET', 'ServiCore_SecretKey2026!');
    }

    public function handle(Request $request, Closure $next): Response
    {
        // Si es consulta de factura con token hex (32 caracteres), permitimos el paso
        if (($request->is('api/caja/facturacion') || $request->is('caja/facturacion')) && $request->has('token')) {
            $token = $request->query('token');
            if (strlen($token) >= 32 && !str_contains($token, '.')) {
                return $next($request);
            }
        }

        $token = $this->getTokenFromRequest($request);

        if (!$token) {
            return response()->json(['success' => false, 'message' => 'Acceso denegado. Token no proporcionado.'], 401);
        }

        $payload = $this->validateJWT($token);

        if (!$payload) {
            return response()->json(['success' => false, 'message' => 'Acceso denegado. Token inválido o expirado.'], 401);
        }

        // "Log in" the user in Laravel's context so $request->user() works
        $user = Usuario::find($payload['user_id']);
        if ($user) {
            Auth::login($user);
            $request->setUserResolver(fn() => $user);
        }

        return $next($request);
    }

    private function getTokenFromRequest(Request $request)
    {
        // 1. Check query parameter (useful for window.open links)
        if ($request->has('token')) {
            return $request->query('token');
        }

        // 2. Check standard headers
        $authHeader = $request->header('Authorization') ?: $request->header('Api-Token');

        if (!$authHeader)
            return null;

        if (preg_match('/Bearer\s(\S+)/', $authHeader, $matches)) {
            return $matches[1];
        }

        return $authHeader;
    }

    private function validateJWT($jwt)
    {
        $secret = $this->getSecret();
        $tokenParts = explode('.', $jwt);
        if (count($tokenParts) != 3)
            return false;

        $base64UrlHeader = $tokenParts[0];
        $base64UrlPayload = $tokenParts[1];
        $signature_provided = $tokenParts[2];

        $signature = hash_hmac('sha256', $base64UrlHeader . "." . $base64UrlPayload, $secret, true);
        $base64UrlSignature = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode($signature));

        if (!hash_equals($base64UrlSignature, $signature_provided))
            return false;

        $payload = base64_decode(str_replace(['-', '_'], ['+', '/'], $base64UrlPayload));
        $payload_data = json_decode($payload, true);

        if (isset($payload_data['exp']) && $payload_data['exp'] < time())
            return false;

        return $payload_data;
    }
}
