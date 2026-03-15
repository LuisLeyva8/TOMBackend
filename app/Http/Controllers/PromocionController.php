<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Storage;

/**
 * PromocionController
 *
 * Admin routes:
 *   GET    /api/promociones                       → index()
 *   POST   /api/promociones                       → crear()
 *   POST   /api/promociones/{id}                  → actualizar()
 *   POST   /api/promociones/{id}/aprobar          → aprobar()
 *   POST   /api/promociones/{id}/toggle-visible   → toggleVisible()
 *   DELETE /api/promociones/{id}                  → eliminar()
 *
 * Mesero route:
 *   GET    /api/mesero/promociones                → meseroIndex()
 */
class PromocionController extends Controller
{
    // ── Admin: lista completa ─────────────────────────────────────────────────

    public function index()
    {
        try {
            $rows = DB::table('promociones')
                ->orderByDesc('created_at')
                ->get()
                ->map(function ($p) {
                    $p->imagen_url    = $p->imagen    ? url(Storage::url($p->imagen))    : null;
                    $p->imagen_ai_url = $p->imagen_ai ? url(Storage::url($p->imagen_ai)) : null;
                    return $p;
                });

            return response()->json(['error' => false, 'promociones' => $rows]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    // ── Admin: crear ──────────────────────────────────────────────────────────

    public function crear(Request $request)
    {
        $request->validate([
            'titulo'         => 'required|string|max:150',
            'descripcion'    => 'nullable|string',
            'precio_especial'=> 'nullable|numeric|min:0',
            'imagen'         => 'nullable|image|max:4096',
            'imagen_ai'      => 'nullable|image|max:8192',
            'dias_semana'    => 'nullable|string',   // JSON string "[0,1,2]"
            'todo_el_dia'    => 'nullable|boolean',
            'hora_inicio'    => 'nullable|date_format:H:i',
            'hora_fin'       => 'nullable|date_format:H:i',
        ]);

        try {
            $imagenPath   = null;
            $imagenAiPath = null;

            if ($request->hasFile('imagen')) {
                $imagenPath = $request->file('imagen')->store('promociones', 'public');
            }

            if ($request->hasFile('imagen_ai')) {
                $imagenAiPath = $request->file('imagen_ai')->store('promociones/ai', 'public');
            }

            $todoElDia = filter_var($request->input('todo_el_dia', true), FILTER_VALIDATE_BOOLEAN);

            $id = DB::table('promociones')->insertGetId([
                'titulo'          => $request->titulo,
                'descripcion'     => $request->descripcion ?? '',
                'precio_especial' => $request->precio_especial,
                'imagen'          => $imagenPath,
                'imagen_ai'       => $imagenAiPath,
                'estado'          => 'borrador',
                'visible_mesero'  => 0,
                'dias_semana'     => $request->input('dias_semana'),       // stored as JSON string
                'todo_el_dia'     => $todoElDia,
                'hora_inicio'     => $todoElDia ? null : $request->hora_inicio,
                'hora_fin'        => $todoElDia ? null : $request->hora_fin,
                'created_at'      => now(),
                'updated_at'      => now(),
            ]);

            return response()->json(['error' => false, 'message' => 'Promoción creada.', 'id' => $id]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    // ── Admin: actualizar ─────────────────────────────────────────────────────

    public function actualizar(Request $request, int $id)
    {
        $request->validate([
            'titulo'         => 'required|string|max:150',
            'descripcion'    => 'nullable|string',
            'precio_especial'=> 'nullable|numeric|min:0',
            'imagen'         => 'nullable|image|max:4096',
            'imagen_ai'      => 'nullable|image|max:4096',
            'dias_semana'    => 'nullable|string',
            'todo_el_dia'    => 'nullable|boolean',
            'hora_inicio'    => 'nullable|date_format:H:i',
            'hora_fin'       => 'nullable|date_format:H:i',
        ]);

        try {
            $todoElDia = filter_var($request->input('todo_el_dia', true), FILTER_VALIDATE_BOOLEAN);

            $data = [
                'titulo'          => $request->titulo,
                'descripcion'     => $request->descripcion ?? '',
                'precio_especial' => $request->precio_especial,
                'dias_semana'     => $request->input('dias_semana'),
                'todo_el_dia'     => $todoElDia,
                'hora_inicio'     => $todoElDia ? null : $request->hora_inicio,
                'hora_fin'        => $todoElDia ? null : $request->hora_fin,
                'updated_at'      => now(),
            ];

            // Imagen original
            if ($request->hasFile('imagen')) {
                $old = DB::table('promociones')->where('id', $id)->value('imagen');
                if ($old) Storage::disk('public')->delete($old);
                $data['imagen'] = $request->file('imagen')->store('promociones', 'public');
            }

            // Imagen mejorada por AI
            if ($request->hasFile('imagen_ai')) {
                $old = DB::table('promociones')->where('id', $id)->value('imagen_ai');
                if ($old) Storage::disk('public')->delete($old);
                $data['imagen_ai'] = $request->file('imagen_ai')->store('promociones/ai', 'public');
            }

            DB::table('promociones')->where('id', $id)->update($data);

            return response()->json(['error' => false, 'message' => 'Promoción actualizada.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    // ── Admin: aprobar ────────────────────────────────────────────────────────

    public function aprobar(int $id)
    {
        try {
            DB::table('promociones')->where('id', $id)->update([
                'estado'     => 'aprobada',
                'updated_at' => now(),
            ]);
            return response()->json(['error' => false, 'message' => 'Promoción aprobada.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    // ── Admin: toggle visible al mesero ───────────────────────────────────────

    public function toggleVisible(Request $request, int $id)
    {
        $request->validate(['visible' => 'required|integer|in:0,1']);

        try {
            DB::table('promociones')->where('id', $id)->update([
                'visible_mesero' => $request->visible,
                'updated_at'     => now(),
            ]);
            return response()->json(['error' => false, 'message' => 'Visibilidad actualizada.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    // ── Admin: eliminar ───────────────────────────────────────────────────────

    public function eliminar(int $id)
    {
        try {
            $promo = DB::table('promociones')->where('id', $id)->first();
            if ($promo) {
                if ($promo->imagen)    Storage::disk('public')->delete($promo->imagen);
                if ($promo->imagen_ai) Storage::disk('public')->delete($promo->imagen_ai);
            }
            DB::table('promociones')->where('id', $id)->delete();

            return response()->json(['error' => false, 'message' => 'Promoción eliminada.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    // ── Mesero: solo visible_mesero=1, auto-filtrado por horario y días ─────────

    public function meseroIndex()
    {
        try {
            $now        = now();
            $diaSemana  = (int) $now->format('w'); // 0=Dom, 1=Lun … 6=Sab
            $horaActual = $now->format('H:i:s');

            $rows = DB::table('promociones')
                ->where('visible_mesero', 1)
                ->orderByDesc('created_at')
                ->get()
                ->filter(function ($p) use ($diaSemana, $horaActual) {
                    // ── Filtro de días ──────────────────────────────────────
                    if (!is_null($p->dias_semana)) {
                        $dias = json_decode($p->dias_semana, true);
                        if (is_array($dias) && !empty($dias) && !in_array($diaSemana, $dias)) {
                            return false; // hoy no aplica
                        }
                    }
                    // ── Filtro de horario ───────────────────────────────────
                    if (!$p->todo_el_dia && $p->hora_inicio && $p->hora_fin) {
                        if ($horaActual < $p->hora_inicio || $horaActual > $p->hora_fin) {
                            return false; // fuera de horario
                        }
                    }
                    return true;
                })
                ->map(function ($p) {
                    $p->imagen_url    = $p->imagen    ? url(Storage::url($p->imagen))    : null;
                    $p->imagen_ai_url = $p->imagen_ai ? url(Storage::url($p->imagen_ai)) : null;
                    return $p;
                })
                ->values();

            return response()->json(['error' => false, 'promociones' => $rows]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }
}
