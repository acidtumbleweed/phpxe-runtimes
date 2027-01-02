<?php
// Run by the PHP just built (php -n scripts/check-runtime.php): fails the build when the runtime lacks what
// libs.txt is there for. A runtime that lists gd but can't read a JPEG must never be published.
$need = [];
if (extension_loaded('gd'))
    $need = ['imagecreatefromjpeg', 'imagejpeg', 'imagecreatefromwebp', 'imagewebp', 'imagecreatefrompng', 'imagettftext'];
$missing = array_values(array_filter($need, fn($f) => !function_exists($f)));
if ($missing) {
    fwrite(STDERR, 'This PHP lacks: ' . implode(', ', $missing) . " (libs.txt's libraries weren't compiled in).\n");
    exit(1);
}
if (extension_loaded('gd')) {
    // A real round trip, not only the function names.
    $im = imagecreatetruecolor(8, 6);
    ob_start();
    imagejpeg($im, null, 90);
    $jpeg = ob_get_clean();
    $back = @imagecreatefromstring($jpeg);
    if (!$back || imagesx($back) !== 8) {
        fwrite(STDERR, "This PHP can't write a JPEG and read it back.\n");
        exit(1);
    }
}
echo "Runtime check passed.\n";
