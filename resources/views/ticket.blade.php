<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Ticket de Cuenta</title>
    <style>
        @page { margin: 0; }
        body {
            font-family: 'Courier New', Courier, monospace;
            font-size: 12px;
            width: 58mm; /* 58mm thermal printer width standard */
            margin: 0 auto;
            padding: 5mm;
            color: #000;
            background: #fff;
        }

        .text-center { text-align: center; }
        .text-right { text-align: right; }
        .text-left { text-align: left; }
        .bold { font-weight: bold; }
        
        .header {
            margin-bottom: 10px;
            border-bottom: 1px dashed #000;
            padding-bottom: 10px;
        }

        .header h1 {
            font-size: 16px;
            margin: 0 0 5px 0;
            text-transform: uppercase;
        }

        .header p { margin: 2px 0; font-size: 10px; }

        table {
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 10px;
            font-size: 11px;
        }
        
        th {
            border-bottom: 1px solid #000;
            text-align: left;
            padding: 2px 0;
        }
        
        td { padding: 2px 0; vertical-align: top; }
        
        .totals {
            margin-top: 10px;
            border-top: 1px dashed #000;
            padding-top: 5px;
        }

        .totals table { margin-bottom: 0; }
        
        .footer {
            margin-top: 15px;
            text-align: center;
            font-size: 10px;
            border-top: 1px dashed #000;
            padding-top: 10px;
        }

        .divider { border-top: 1px dashed #000; margin: 5px 0; }

        /* Hide anything else on screen */
        @media screen {
            body { border: 1px solid #ddd; margin-top: 20px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
        }
    </style>
</head>
<body onload="window.print()">

    <div class="header text-center">
        <h1>{{ optional($config)->nombre_negocio ?? 'MI RESTAURANTE' }}</h1>
        <p>{{ optional($config)->direccion ?? '' }}</p>
        <p>Tel: {{ optional($config)->telefono ?? '' }}</p>
        <div class="divider"></div>
        <p class="bold">{{ in_array($orden->estado, ['completada', 'pagada']) ? 'TICKET DE VENTA' : 'TICKET DE PRECUENTA' }}</p>
        <div class="divider"></div>
        <p class="text-left">Mesa: {{ $orden->mesa }}</p>
        <p class="text-left">Mesero: {{ $mesero }}</p>
        <p class="text-left">Folio: #{{ str_pad($orden->id, 5, '0', STR_PAD_LEFT) }}</p>
        <p class="text-left">Fecha: {{ date('d/m/Y H:i', strtotime($orden->fecha)) }}</p>
    </div>

    <table>
        <thead>
            <tr>
                <th>CANT</th>
                <th>DESCRIPCION</th>
                <th class="text-right">IMPORTE</th>
            </tr>
        </thead>
        <tbody>
            @php $subtotalCalculado = 0; @endphp
            @foreach($items as $item)
            @php 
                $importe = $item->cantidad * $item->producto_precio;
                $subtotalCalculado += $importe;
            @endphp
            <tr>
                <td>{{ $item->cantidad }}</td>
                <td>{{ \Illuminate\Support\Str::limit($item->producto_nombre, 15) }}</td>
                <td class="text-right">${{ number_format($importe, 2) }}</td>
            </tr>
            @endforeach
        </tbody>
    </table>

    <div class="totals">
        <table>
            <tr>
                <td class="bold">SUBTOTAL:</td>
                <td class="text-right bold">${{ number_format($subtotalCalculado, 2) }}</td>
            </tr>
            @if($orden->propina_monto > 0)
            <tr>
                <td>PROPINA ({{ $orden->propina_porcentaje ?: 'Monto' }}):</td>
                <td class="text-right">${{ number_format($orden->propina_monto, 2) }}</td>
            </tr>
            <tr>
                <td class="bold">TOTAL A PAGAR:</td>
                <td class="text-right bold">${{ number_format($subtotalCalculado + $orden->propina_monto, 2) }}</td>
            </tr>
            @else
            <tr>
                <td class="bold">TOTAL A PAGAR:</td>
                <td class="text-right bold">${{ number_format($subtotalCalculado, 2) }}</td>
            </tr>
            @endif
        </table>
    </div>

    @if(!empty($orden->pagos_detalle) && $orden->pagos_detalle !== 'null')
    <div class="divider"></div>
    <p class="text-left bold" style="margin:2px 0;">MÉTODOS DE PAGO:</p>
    <table style="margin-top:2px;">
        @php 
            $pagos = json_decode($orden->pagos_detalle, true); 
        @endphp
        @if(is_array($pagos))
            @foreach($pagos as $p)
            <tr>
                <td style="text-transform: capitalize;">{{ $p['metodo'] ?? 'Otro' }}</td>
                <td class="text-right">${{ number_format($p['monto'] ?? 0, 2) }}</td>
            </tr>
            @endforeach
        @endif
    </table>
    @endif
    
    <div class="footer">
        <p class="bold">¡GRACIAS POR SU PREFERENCIA!</p>
        <p>Propina no obligatoria. Solicitela al mesero si desea agregarla.</p>
        <p>-- COMPROBANTE SIN VALOR FISCAL --</p>
    </div>

</body>
</html>
