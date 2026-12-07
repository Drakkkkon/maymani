#!/bin/sh
cd "$(dirname "$0")"
sh build-gram.sh && cp dist-gram.js ../web/gram.js
cat fonts.css src/app.css > ../web/app.css
cp src/app.js src/index.html ../web/
echo built
