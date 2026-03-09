<?php

return [
    /*
     |--------------------------------------------------------------------------
     | CORS (Cross-Origin Resource Sharing)
     | Permite que el frontend Angular haga peticiones al backend Laravel
     |--------------------------------------------------------------------------
     */

    'paths' => ['api/*', 'sanctum/csrf-cookie'],

    'allowed_methods' => ['*'],

    'allowed_origins' => [
        env('CORS_ALLOWED_ORIGINS', 'http://localhost:4200'),
        'http://localhost:4200', // Angular dev server
        'http://localhost:3000',
        'http://127.0.0.1:4200',
        'https://spoken-creating-incentive-experiences.trycloudflare.com',
        'https://vf0n1rkr-4200.usw3.devtunnels.ms'
    ],

    'allowed_origins_patterns' => [],

    'allowed_headers' => ['*'],

    'exposed_headers' => [],

    'max_age' => 0,

    /*
     | Con credentials = false para Bearer tokens (Sanctum API tokens)
     | Angular usa: { headers: { Authorization: "Bearer <token>" } }
     | No necesita credentials con sesión de cookie
     */
    'supports_credentials' => true,
];
