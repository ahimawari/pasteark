@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  python -m venv .venv || exit /b 1
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt || exit /b 1
cargo build --manifest-path ..\..\Cargo.toml --release --locked || exit /b 1
set "PYTHONPATH=..\..\bindings\python"
"%PY%" -c "from pasteark.engine import install,DEFAULT;install(DEFAULT,dest='build/astrlink-guard')" || exit /b 1
"%PY%" make_icon.py || exit /b 1
"%PY%" -c "from comtypes.client import GetModule; u=GetModule('UIAutomationCore.dll'); print(u.CUIAutomation,u.IUIAutomationTextPattern); import windows,settings" || exit /b 1
"%PY%" -m PyInstaller --clean --noconfirm --windowed --disable-windowed-traceback --onedir --name PasteArk --icon ark.ico --add-data "ark.ico;." --paths "..\..\bindings\python" --collect-all onnxruntime --collect-all tokenizers --add-data "build\astrlink-guard;astrlink-guard" --add-binary "..\..\target\release\pasteark_core.dll;." --collect-submodules comtypes.gen --hidden-import win32timezone --hidden-import win32com.client --collect-submodules comtypes app.pyw || exit /b 1
echo Built dist\PasteArk\PasteArk.exe
