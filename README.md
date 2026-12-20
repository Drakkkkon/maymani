# Fluent Desktop 0.1.0
Windows x64 · 7 UI prototypes. Demo data only. GPL-3.0. Icons by Lucide.
Extract FluentSource.zip. Use Python 3.12 on Windows, pip install PyQt5==5.15.11 then python src/start.py iMaterial for development.
To package, extract official python-3.12.10-embed-amd64.zip into runtime. Install PyQt5==5.15.11 PyQt5-Qt5==5.15.2 PyQt5-sip==12.20.2 with pip --target runtime using Python 3.12 x64. Run python trim.py then python build.py with NSIS 3.11 on PATH.
Publish future MasterInstaller.exe under tag fluent-vX.Y.Z, then set updates.json in fluent-desktop to version and sha256. Update version constants in start.py and build.py before building.
