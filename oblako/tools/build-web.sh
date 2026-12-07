#!/bin/sh
cd "$(dirname "$0")"
sh build-gram.sh && cp dist-gram.js www/gram.js
sh build-viewers.sh >/dev/null && cp dist-viewers.js www/viewers.js && cp dist-pdf.worker.mjs www/pdf.worker.mjs
cat fonts.css src/app.css > www/app.css
cp src/app.js src/index.html www/
echo built
