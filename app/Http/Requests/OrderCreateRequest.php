<?php

namespace App\Http\Requests;

use Illuminate\Foundation\Http\FormRequest;

class OrderCreateRequest extends FormRequest
{
    /**
     * Determine if the user is authorized to make this request.
     */
    public function authorize(): bool
    {
        return true; // Authorization is handled by the JWT middleware
    }

    /**
     * Get the validation rules that apply to the request.
     *
     * @return array<string, \Illuminate\Contracts\Validation\ValidationRule|array<mixed>|string>
     */
    public function rules(): array
    {
        return [
            'mesa' => 'required|string',
            'comentarios' => 'nullable|string',
            'items' => 'required|array|min:1',
            'items.*.producto_id' => 'nullable|integer|exists:productos,id',
            'items.*.promo_id' => 'nullable|integer|exists:promociones,id',
            'items.*.cantidad' => 'required|integer|min:1',
        ];
    }

    public function messages()
    {
        return [
            'mesa.required' => 'Debe especificar una mesa.',
            'items.required' => 'Debe agregar al menos un producto.',
            'items.min' => 'Debe agregar al menos un producto.',
        ];
    }
}
