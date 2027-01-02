# phpxe-runtimes

Static PHP builds for [phpxe-desktop](https://github.com/acidtumbleweed/phpxe-desktop) apps: one self-contained
`php` binary per version and machine (Linux x86_64 and aarch64, Windows x86_64), with the extensions in
[extensions.txt](extensions.txt) compiled in (Windows without `pcntl` and `posix`, which PHP doesn't have there, and
without `intl` before PHP 8.4, whose ICU headers need C++17 that 8.3's Windows build files don't ask for),
built with [static-php-cli](https://github.com/crazywhalecc/static-php-cli), plus the libraries in
[libs.txt](libs.txt): `gd` reads and writes JPEG and WebP and draws text only with them (runtimes up to build 2 of
8.3.38 and 8.4.29 had PNG and GIF only). A build that can't write a JPEG and read it back isn't published
(`scripts/check-runtime.php`).

Apps built with `"build": {"mode": "fetched"}` carry no PHP. When they start, phpxe-desktop uses the newest PHP
already on the computer that fits the app (version and extensions); only when none does, it downloads the one the
app was built with from here, checks its sha256 and keeps it for every app that fits it. Bundled apps carry these
same runtimes inside their file.

## index.json

The list phpxe-desktop reads (`https://raw.githubusercontent.com/acidtumbleweed/phpxe-runtimes/main/index.json`):

```json
{
  "format": 1,
  "updated": "2026-12-14T16:30:00Z",
  "runtimes": [
    {
      "name": "php-8.4.28-b1-static-linux-x86_64",
      "php": "8.4.28", "build": 1, "kind": "static", "target": "x86_64-linux",
      "extensions": ["bcmath", "ctype", "…"],
      "requested": ["bcmath", "ctype", "…"],
      "url": "https://github.com/acidtumbleweed/phpxe-runtimes/releases/download/php-8.4.28-b1/php-8.4.28-b1-static-linux-x86_64.tar.gz",
      "sha256": "…", "size": 23518118, "published": "2026-12-14"
    }
  ]
}
```

Each runtime is a release tagged `php-<version>-b<build>`; its files are `php-<version>-b<build>-static-<os>-<arch>.tar.gz`
(`target` = `<arch>-<os>`, as phpxe-desktop names machines), each a `bin/php` (`bin/php.exe` on Windows) and
`runtime.json`. **A published file never changes**: apps pin the one they
were built with by its sha256, so building the same PHP again makes a new build number with new file names.

## Publishing

Only this repository's own workflow publishes ([.github/workflows/runtimes.yml](.github/workflows/runtimes.yml)),
with its own short-lived token:

- every Monday it asks php.net for the newest release of each minor in [minors.txt](minors.txt) and builds those
  not published yet (Linux x86_64 and aarch64, Windows x86_64; each system is planned on its own, so a missing
  Windows build doesn't rebuild Linux);
- by hand: Actions → Runtimes → Run workflow (people with write access; "force" makes a new build of the same PHP);
- when `minors.txt` or `extensions.txt` changes on main.

There's no pull-request trigger, and the workflow does nothing in a fork. To add a PHP minor or an extension, change
the text file and push to main.

`scripts/runtimes.py plan [--os linux|windows]` shows what a run would build; `scripts/runtimes.py extensions <target>`
the extensions a target gets; `scripts/runtimes.py publish <folder> --dry` what it would publish.
