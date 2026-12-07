#!/bin/sh
cd "$(dirname "$0")"
npx esbuild src/viewers-entry.js --bundle --minify --platform=browser --format=iife --target=chrome80 --define:process.env.NODE_ENV='"production"' --log-level=warning --outfile=dist-viewers.js && cp node_modules/pdfjs-dist/legacy/build/pdf.worker.min.mjs dist-pdf.worker.mjs && ls -l dist-viewers.js dist-pdf.worker.mjs
