#!/bin/sh
cd "$(dirname "$0")"
ALIAS=""
for m in net tls fs os path util stream http https zlib dns child_process readline url events assert constants timers string_decoder punycode querystring vm tty dgram worker_threads perf_hooks module cluster v8; do ALIAS="$ALIAS --alias:$m=./shims/$m.js"; done
npx esbuild src/tg-entry.js --bundle --minify --platform=browser --format=iife --define:process.env.NODE_ENV='"production"' --define:global=globalThis --inject:src/process-shim.js $ALIAS --alias:crypto=./node_modules/telegram/crypto/crypto.js --log-level=warning --outfile=dist-gram.js
