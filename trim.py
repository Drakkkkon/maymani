from pathlib import Path
import shutil
p=Path('runtime/PyQt5')
for f in p.glob('*.pyd'):
 if not f.name.startswith('sip.') and f.stem not in ['_QOpenGLFunctions_2_1','QtCore','QtGui','QtWidgets','QtSvg','sip']:f.unlink()
for f in (p/'Qt5/bin').glob('*'):
 if f.name.lower().startswith('qt5') and f.stem not in ['Qt5Core','Qt5Widgets','Qt5Gui','Qt5Svg']:f.unlink()
for f in (p/'Qt5').iterdir():
 if f.is_dir() and f.name not in ['bin','plugins']:shutil.rmtree(f)
for f in (p/'Qt5/plugins').iterdir():
 if f.is_dir() and f.name not in ['platforms','imageformats','styles','iconengines']:shutil.rmtree(f)
