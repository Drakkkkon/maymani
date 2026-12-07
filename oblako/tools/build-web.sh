#!/bin/sh
cd "$(dirname "$0")"
sh build-gram.sh && cp dist-gram.js www/gram.js
cat fonts.css src/app.css > www/app.css
cp src/app.js src/index.html www/
echo built
