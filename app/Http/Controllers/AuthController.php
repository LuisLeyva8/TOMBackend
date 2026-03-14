<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use App\Models\Usuario as User;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\DB;

class AuthController extends Controller
{
    private function getSecret(): string
    {
        return env('JWT_SECRET', 'ServiCore_SecretKey2026!');
    }

    public function login(Request $request)
    {
        $request->validate([
            'usuario' => 'required|string',
            'password' => 'required|string',
        ]);

        $user = DB::table('usuarios')->where('usuario', $request->usuario)->first();

        if (!$user) {
            // Registrar intento fallido (sin usuario_id ya que no existe)
            DB::table('login_logs')->insert([
                'usuario_id' => null,
                'fecha' => now(),
                'ip' => $request->ip(),
                'user_agent' => $request->userAgent(),
                'estado' => 'failed'
            ]);

            return response()->json([
                'success' => false,
                'message' => 'Credenciales incorrectas'
            ], 401);
        }

        // Verificar contraseña: soporta bcrypt (nuevo) y MD5 legacy (sistema PHP original)
        $passwordMatches = (
            Hash::check($request->password, $user->password)
            || $user->password === md5($request->password)
        );

        if (!$passwordMatches) {
            // Registrar intento fallido
            DB::table('login_logs')->insert([
                'usuario_id' => $user->id,
                'fecha' => now(),
                'ip' => $request->ip(),
                'user_agent' => $request->userAgent(),
                'estado' => 'failed'
            ]);

            return response()->json([
                'success' => false,
                'message' => 'Credenciales incorrectas'
            ], 401);
        }

        // Duración de 8 horas (480 min) para mayor comodidad operativa
        $duracion = 8 * 60 * 60;

        $payload = [
            "user_id" => $user->id,
            "usuario" => $user->usuario,
            "categoria_id" => (int) ($user->categoria_id ?? 2),
            "iat" => time(),
            "exp" => time() + $duracion
        ];

        $token = $this->createJWT($payload);

        // Registrar login exitoso
        DB::table('login_logs')->insert([
            'usuario_id' => $user->id,
            'fecha' => date('Y-m-d H:i:s'),
            'ip' => $request->ip(),
            'user_agent' => $request->userAgent(),
            'estado' => 'success'
        ]);

        return response()->json([
            'success' => true,
            'token' => $token,
            'usuario' => $user->usuario,
            'categoria_id' => (int) ($user->categoria_id ?? 2),
            'user' => [
                'id' => $user->id,
                'nombre' => $user->nombre_completo ?? $user->nombre,
                'rol' => $user->categoria_id ?? 2,
                'usuario' => $user->usuario,
                'foto_perfil' => $user->foto_perfil ? url($user->foto_perfil) : ($user->foto ? url($user->foto) : null)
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
            "categoria_id" => (int) ($user->categoria_id ?? 2),
            "iat" => time(),
            "exp" => time() + (8 * 60 * 60)
        ];

        $token = $this->createJWT($payload);

        return response()->json([
            'success' => true,
            'token' => $token
        ]);
    }

    private function createJWT($payload)
    {
        $secret = $this->getSecret();
        $header = json_encode(['typ' => 'JWT', 'alg' => 'HS256']);
        $base64UrlHeader = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode($header));
        $base64UrlPayload = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode(json_encode($payload)));
        $signature = hash_hmac('sha256', $base64UrlHeader . "." . $base64UrlPayload, $secret, true);
        $base64UrlSignature = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode($signature));
        return $base64UrlHeader . "." . $base64UrlPayload . "." . $base64UrlSignature;
    }

    public function logout(Request $request)
    {
        // Registrar el token en la tabla de blacklist para invalidarlo
        $authHeader = $request->header('Authorization', '');
        if (str_starts_with($authHeader, 'Bearer ')) {
            $token = substr($authHeader, 7);
            // Extraer expiración del payload para saber cuándo limpiar
            try {
                $parts = explode('.', $token);
                if (count($parts) === 3) {
                    $payload = json_decode(base64_decode(str_replace(['-', '_'], ['+', '/'], $parts[1])), true);
                    $exp = $payload['exp'] ?? (time() + 3600);
                    DB::table('jwt_blacklist')->insert([
                        'token' => hash('sha256', $token),
                        'expires_at' => date('Y-m-d H:i:s', $exp),
                        'created_at' => now(),
                    ]);
                }
            } catch (\Throwable $e) {
                // No bloquear el logout si hay error al guardar en blacklist
            }
        }

        return response()->json([
            'success' => true,
            'message' => 'Sesión cerrada correctamente'
        ]);
    }
}
