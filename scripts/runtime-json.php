<?php
// Writes a runtime's runtime.json, run by the PHP just built: php -n scripts/runtime-json.php <target> <file>
// (the same on every system, so the workflow's shells never quote PHP code).
[, $target, $file] = $argv + [null, null, null];
if (!$target || !$file) {
    fwrite(STDERR, "runtime-json.php <target> <file>\n");
    exit(2);
}
$info = [
    'version' => PHP_VERSION,
    'extensions' => array_map('strtolower', get_loaded_extensions()),
    'kind' => 'static',
    'target' => $target,
];
file_put_contents($file, json_encode($info, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES) . "\n");
echo file_get_contents($file);
