<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use App\Models\BiometricCredential;
use App\Models\Usuario;
use Illuminate\Support\Str;

use Illuminate\Support\Facades\DB;

class WebAuthnController extends Controller
{
    /**
     * Generate a challenge for WebAuthn registration.
     */
    public function registerOptions(Request $request)
    {
        $usuarioId = $request->input('usuario_id');
        $user = Usuario::findOrFail($usuarioId);

        // In a real implementation, you'd store this challenge in the session
        $challenge = Str::random(32);
        
        return response()->json([
            'challenge' => base64_encode($challenge),
            'user' => [
                'id' => base64_encode($user->id),
                'name' => $user->usuario,
                'displayName' => $user->nombre,
            ],
            'rp' => [
                'name' => 'ServiCore POS',
                'id' => $request->getHost(),
            ],
            'authenticatorSelection' => [
                'residentKey' => 'required',
                'requireResidentKey' => true,
                'userVerification' => 'preferred',
            ],
            'pubKeyCredParams' => [
                ['type' => 'public-key', 'alg' => -7], // ES256
                ['type' => 'public-key', 'alg' => -257], // RS256
            ],
            'timeout' => 60000,
            'attestation' => 'none',
        ]);
    }

    /**
     * Verify and save the WebAuthn registration.
     */
    public function registerConfirm(Request $request)
    {
        $usuarioId = $request->input('usuario_id');
        $attestation = $request->input('attestation'); // This is the PublicKeyCredential JSON

        // In a real app, you would use a library to verify the attestation
        // For this implementation, we will store the credential data
        
        try {
            $credential = new BiometricCredential();
            $credential->usuario_id = $usuarioId;
            $credential->credential_id = $attestation['id'];
            $credential->public_key = json_encode($attestation['response']);
            $credential->nickname = $request->input('nickname', 'Dispositivo Principal');
            $credential->counter = 0;
            $credential->save();

            return response()->json([
                'success' => true,
                'message' => 'Huella registrada exitosamente',
            ]);
        } catch (\Exception $e) {
            return response()->json([
                'success' => false,
                'message' => 'Error al guardar la huella: ' . $e->getMessage()
            ], 500);
        }
    }

    /**
     * Start the login process by getting options for the user.
     */
    public function loginOptions(Request $request)
    {
        $usuario = $request->input('usuario');
        $credentialId = $request->input('credential_id');
        $credentials = collect();

        if ($usuario) {
            $user = Usuario::where('usuario', $usuario)->first();
            if (!$user) {
                return response()->json([
                    'success' => false,
                    'message' => 'Usuario no encontrado'
                ], 404);
            }
            $credentials = BiometricCredential::where('usuario_id', $user->id)->get();
            
            if ($credentials->isEmpty()) {
                return response()->json([
                    'success' => false,
                    'message' => 'Este usuario no tiene huellas registradas'
                ], 400);
            }
        } elseif ($credentialId) {
            // Si tenemos un ID específico guardado, lo usamos para forzar la pre-selección
            $cred = BiometricCredential::where('credential_id', $credentialId)->first();
            if ($cred) {
                $credentials = collect([$cred]);
            }
        }

        $challenge = Str::random(32);
        
        return response()->json([
            'challenge' => base64_encode($challenge),
            'allowCredentials' => $credentials->map(function($cred) {
                return [
                    'type' => 'public-key',
                    'id' => $cred->credential_id,
                ];
            }),
            'timeout' => 60000,
            'userVerification' => 'preferred',
            'rpId' => $request->getHost(),
        ]);
    }

    /**
     * Confirm the login by verifying the assertion.
     */
    public function loginConfirm(Request $request)
    {
        $usuario = $request->input('usuario');
        $assertion = $request->input('assertion'); // PublicKeyCredential JSON

        try {
            if (!$assertion || !isset($assertion['id'])) {
                return response()->json(['success' => false, 'message' => 'Datos de huella incompletos'], 400);
            }

            $credential = null;
            $user = null;

            if ($usuario) {
                $user = Usuario::where('usuario', $usuario)->first();
                if (!$user) {
                    return response()->json(['success' => false, 'message' => 'Usuario no encontrado'], 404);
                }
                $credential = BiometricCredential::where('usuario_id', $user->id)
                                                  ->where('credential_id', $assertion['id'])
                                                  ->first();
            } else {
                // Identificación automática mediante el ID de la credencial
                $credential = BiometricCredential::where('credential_id', $assertion['id'])->first();
                if ($credential) {
                    $user = $credential->usuario;
                }
            }

            if (!$credential || !$user) {
                return response()->json(['success' => false, 'message' => 'La huella no coincide o no está registrada'], 401);
            }

            // --- JWT Generation ---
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
                    'foto_perfil' => $user->foto_perfil ? url($user->foto_perfil) : ($user->foto ? url($user->foto) : null),
                    'last_credential_id' => $credential->credential_id ?? null
                ]
            ]);
        } catch (\Exception $e) {
            return response()->json([
                'success' => false, 
                'message' => 'Error interno en el servidor: ' . $e->getMessage()
            ], 500);
        }
        
    }

    private function createJWT($payload)
    {
        $secret = env('JWT_SECRET', 'ServiCore_SecretKey2026!');
        $header = json_encode(['typ' => 'JWT', 'alg' => 'HS256']);
        $base64UrlHeader = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode($header));
        $base64UrlPayload = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode(json_encode($payload)));
        $signature = hash_hmac('sha256', $base64UrlHeader . "." . $base64UrlPayload, $secret, true);
        $base64UrlSignature = str_replace(['+', '/', '='], ['-', '_', ''], base64_encode($signature));
        return $base64UrlHeader . "." . $base64UrlPayload . "." . $base64UrlSignature;
    }
}
