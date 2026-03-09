<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use App\Models\Usuario as User;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\DB;

class AuthController extends Controller
{
    private $jwt_secret = "ServiCore_SecretKey2026!";

    public function login(Request $request)
    {
        $request->validate([
            'usuario' => 'required|string',
            'password' => 'required|string',
        ]);

        $user = DB::table('usuarios')->where('usuario', $request->usuario)->first();

        if (!$user) {
            return response()->json([
                'success' => false,
                'message' => 'Credenciales incorrectas'
            ], 401);
        }

        // Compatibilidad con password MD5 heredado del sistema PHP original
        $passwordMatches = ($user->password === md5($request->password) || Hash::check($request->password, $user->password) || $user->password === $request->password);

        if (!$passwordMatches) {
            return response()->json([
                'success' => false,
                'message' => 'Credenciales incorrectas'
            ], 401);
        }

        // Duración fija de 15 minutos para todos los tokens
        $duracion = 15 * 60; 

        $payload = [
            "user_id" => $user->id,
            "usuario" => $user->usuario,
            "categoria_id" => (int)($user->categoria_id ?? 2),
            "iat" => time(),
            "exp" => time() + $duracion
        ];

        $token = $this->createJWT($payload);

        return response()->json([
            'success' => true,
            'token' => $token,
            'usuario' => $user->usuario,
            'categoria_id' => (int)($user->categoria_id ?? 2),
            'user' => [
                'id' => $user->id,
                'nombre' => $user->nombre_completo ?? $user->nombre,
                'rol' => $user->categoria_id ?? 2,
                'usuario' => $user->usuario
            ]
        ]);
    }

    public function refresh(Request $request)
    {
        $user = $request->user();
        if (!$user) {
            return response()->json(['success' => false, 'message' => 'No autenticado'], 401);
        }

        $payload = [
            "user_id" => $user->id,
            "usuario" => $user->usuario,
            "categoria_id" => (int)($user->categoria_id ?? 2),
            "iat" => time(),
            "exp" => time() + (15 * 60)
        ];

        $token = $this->createJWT($payload);

        return response()->json([
            'success' => true,
            'token' => $token
        ]);
    }

    private function createJWT($payload)
    {
        $header = json_encode(['typ' => 'JWT', 'alg' => 'HS256']);
        $base64UrlHeader = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode($header));
        $base64UrlPayload = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode(json_encode($payload)));
        $signature = hash_hmac('sha256', $base64UrlHeader . "." . $base64UrlPayload, $this->jwt_secret, true);
        $base64UrlSignature = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode($signature));
        return $base64UrlHeader . "." . $base64UrlPayload . "." . $base64UrlSignature;
    }

    public function logout(Request $request)
    {
        return response()->json([
            'success' => true,
            'message' => 'Sesión cerrada correctamente'
        ]);
    }
}
