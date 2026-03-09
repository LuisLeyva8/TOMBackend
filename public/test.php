<?php
require __DIR__.'/../vendor/autoload.php';
$app = require_once __DIR__.'/../bootstrap/app.php';
$kernel = $app->make(Illuminate\Contracts\Http\Kernel::class);
$request = Illuminate\Http\Request::capture();
$kernel->handle($request);
$user = Illuminate\Support\Facades\DB::table('usuarios')->where('usuario', 'admin')->first();
echo "MD5 match: " . ($user->password === md5('password') ? 'Y' : 'N') . "\n";
echo "Hash::check match: " . (Illuminate\Support\Facades\Hash::check('password', $user->password) ? 'Y' : 'N') . "\n";
echo "Exact match: " . ($user->password === 'password' ? 'Y' : 'N') . "\n";
