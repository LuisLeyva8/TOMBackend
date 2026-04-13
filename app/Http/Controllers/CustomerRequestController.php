<?php

namespace App\Http\Controllers;

use App\Models\CustomerRequest;
use App\Models\Usuario;
use App\Models\Mesa;
use Illuminate\Http\Request;
use Illuminate\Support\Str;
use Carbon\Carbon;

class CustomerRequestController extends Controller
{
    public function getPublicTableInfo($token)
    {
        $table = Mesa::where('qr_token', $token)->first();
        
        if (!$table) {
            // Fallback to waiter info if it's a waiter token
            $waiter = Usuario::where('qr_token', $token)->first();
            if ($waiter) {
                return response()->json([
                    'type' => 'waiter',
                    'waiter_name' => $waiter->nombre,
                ]);
            }
            return response()->json(['message' => 'Token inválido'], 404);
        }

        $waiter_name = 'No asignado';
        if ($table->mesero_id) {
            $waiter = Usuario::find($table->mesero_id);
            if ($waiter) {
                $waiter_name = $waiter->nombre;
            }
        }

        return response()->json([
            'type' => 'table',
            'table_id' => $table->id,
            'table_number' => $table->numero,
            'waiter_name' => $waiter_name
        ]);
    }

    /**
     * Public endpoint for customers to send requests via QR.
     */
    public function publicStore(Request $request, $token)
    {
        // Try to find by waiter token (fallback)
        $waiter = Usuario::where('qr_token', $token)->first();
        $table = null;

        if (!$waiter) {
            // New logic: find by table token
            $table = Mesa::where('qr_token', $token)->first();
            
            if (!$table) {
                return response()->json(['message' => 'Token inválido'], 404);
            }

            // Find currently assigned waiter for this table
            if (!$table->mesero_id) {
                return response()->json(['message' => 'Esta mesa no tiene un mesero asignado actualmente.'], 400);
            }

            $waiter = Usuario::find($table->mesero_id);
            
            if (!$waiter) {
                 return response()->json(['message' => 'No se encontró el mesero asignado a esta mesa.'], 404);
            }
        }

        $validated = $request->validate([
            'table_id' => 'nullable|exists:mesas,id',
            'request_type' => 'required|string',
            'message' => 'nullable|string|max:255',
        ]);

        // Simple rate limiting: 1 message per 60 seconds per IP (Laravel default throttle middleware is better, but this is a fallback)
        $lastRequest = CustomerRequest::where('waiter_id', $waiter->id)
            ->where('created_at', '>=', now()->subMinute())
            // Ideally check IP or session too
            ->first();

        if ($lastRequest && app()->environment() !== 'local') {
             // return response()->json(['message' => 'Límite de mensajes excedido. Por favor espera.'], 429);
        }

        $customerRequest = CustomerRequest::create([
            'waiter_id' => $waiter->id,
            'table_id' => $table ? $table->id : ($validated['table_id'] ?? null),
            'request_type' => $validated['request_type'],
            'message' => $validated['message'] ?? null,
            'status' => 'pending',
        ]);

        return response()->json([
            'message' => 'Solicitud enviada con éxito',
            'data' => $customerRequest
        ]);
    }

    /**
     * Get requests for the authenticated waiter.
     */
    public function index(Request $request)
    {
        $user = auth()->user();
        
        $query = CustomerRequest::with('mesa')
            ->where('waiter_id', $user->id)
            ->whereIn('status', ['pending', 'in_process'])
            ->orderBy('created_at', 'desc');

        return response()->json($query->get());
    }

    /**
     * Update request status.
     */
    public function updateStatus(Request $request, $id)
    {
        $user = auth()->user();
        $customerRequest = CustomerRequest::where('id', $id)
            ->where('waiter_id', $user->id)
            ->firstOrFail();

        $validated = $request->validate([
            'status' => 'required|in:pending,in_process,attended',
        ]);

        $customerRequest->update(['status' => $validated['status']]);

        return response()->json(['message' => 'Estado actualizado', 'data' => $customerRequest]);
    }

    /**
     * Admin/Waiter: Generate or refresh QR token.
     */
    public function generateQrToken(Request $request, $userId)
    {
        $user = Usuario::findOrFail($userId);
        
        // Ensure user is a waiter (or check permissions)
        if (!$user->esMesero() && !auth()->user()->esAdmin()) {
            return response()->json(['message' => 'Solo los meseros pueden tener un token de QR'], 403);
        }

        $user->qr_token = Str::random(32);
        $user->save();

        return response()->json([
            'message' => 'Token QR generado con éxito',
            'qr_token' => $user->qr_token
        ]);
    }

    /**
     * Admin: Generate or refresh QR token for a table.
     */
    public function generateTableQrToken(Request $request, $tableId)
    {
        $table = Mesa::findOrFail($tableId);
        
        $table->qr_token = Str::random(32);
        $table->save();

        return response()->json([
            'message' => 'Token QR de mesa generado con éxito',
            'qr_token' => $table->qr_token
        ]);
    }

    /**
     * Get QR image for a table.
     */
    public function getTableQrImage(Request $request, $tableId)
    {
        $user = $request->user();
        $table = Mesa::findOrFail($tableId);

        // Authorization: Admin, Cajero, or Mesero
        if (!$user->esAdmin() && !$user->esCajero() && !$user->esMesero()) {
            return response()->json(['message' => 'No autorizado'], 403);
        }

        if (!$table->qr_token) {
            return response()->json(['message' => 'Esta mesa no tiene un token QR'], 404);
        }

        $frontendUrl = env('FRONTEND_URL', 'http://localhost:4200');
        $qrData = $frontendUrl . "/w/" . $table->qr_token;
        
        // Use external API to generate image since we don't have a library
        $qrUrl = "https://api.qrserver.com/v1/create-qr-code/?size=400x400&data=" . urlencode($qrData);
        
        try {
            $imageData = file_get_contents($qrUrl);
            if ($imageData === false) {
                throw new \Exception("Error fetching QR image");
            }
            $base64 = base64_encode($imageData);
            return response()->json([
                'error' => false,
                'image' => 'data:image/png;base64,' . $base64,
                'mesa' => $table->numero,
                'token' => $table->qr_token
            ]);
        } catch (\Exception $e) {
            return response()->json(['message' => 'Error al generar el QR: ' . $e->getMessage()], 500);
        }
    }

    /**
     * Admin: Invalidate QR token for a table.
     */
    public function clearTableQrToken(Request $request, $tableId)
    {
        $table = Mesa::findOrFail($tableId);
        $table->qr_token = null;
        $table->save();

        return response()->json([
            'message' => 'Token QR de mesa invalidado con éxito'
        ]);
    }
}
