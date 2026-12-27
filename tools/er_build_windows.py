"""Build dist/Erdtree-Garage-Windows.zip on Linux: python tools/er_build_windows.py
Needs pip, x86_64-w64-mingw32-gcc and the whole app folder (engine, vendor, LICENSE, NOTICE, CREDITS.md)."""
import io
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

PY = '3.13.17'
root = Path(__file__).resolve().parent.parent
out = root / 'dist' / 'Erdtree Garage'
shutil.rmtree(out, ignore_errors=True)
skip = shutil.ignore_patterns('__pycache__', '*.pyc')
for folder in ('engine', 'vendor'):
    shutil.copytree(root / folder, out / folder, ignore=skip)
for name in ('LICENSE', 'NOTICE', 'CREDITS.md'):
    shutil.copy(root / name, out / name)

shutil.copytree(root / 'tools/windows', out / 'source-of-launcher', ignore=skip)
(out / 'READ ME.txt').write_text('Unzip the whole folder, then double-click Erdtree Garage.exe.\n'
    'If Windows says it protected your PC: More info, then Run anyway (the app is not signed).\n'
    'If Windows Firewall asks, click Allow, or the PS5 cannot reach it.\n'
    'A modified version of Save Garage by NotHGM (https://github.com/NotHGM/save-garage). GPL-3.0; see LICENSE and NOTICE.\n',
    'utf-8', newline='\r\n')
url = 'https://www.python.org/ftp/python/%s/python-%s-embed-amd64.zip' % (PY, PY)
zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(url).read())).extractall(out / 'python')
(out / 'python' / 'python313._pth').write_text('python313.zip\n.\nLib\\site-packages\n..\\engine\n..\\vendor\nimport site\n')
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--target', str(out / 'python/Lib/site-packages'),
                '--no-deps', '--platform', 'win_amd64', '--python-version', '3.13', '--only-binary=:all:',
                'cryptography>=41,<45', 'psutil>=7,<8', 'pywebview==6.2.1', 'pythonnet', 'bottle',
                'typing_extensions', 'clr_loader', 'cffi', 'pycparser'], check=True)
# proxy_tools is pure Python and only published as source, so it is installed on its own
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--no-deps', '--target', str(out / 'python/Lib/site-packages'),
                'proxy_tools'], check=True)
subprocess.run(['x86_64-w64-mingw32-gcc', '-municode', '-mwindows', '-O2', '-s', '-o', str(out / 'Erdtree Garage.exe'),
                str(root / 'tools/windows/launch.c')], check=True)
shutil.make_archive(str(root / 'dist' / 'Erdtree-Garage-Windows'), 'zip', root / 'dist', 'Erdtree Garage')
