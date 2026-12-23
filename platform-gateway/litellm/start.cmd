@echo off
rem Phase 6.1 - start our model gateway on Windows. Works from any folder. Stop it with Ctrl+C.
setlocal
cd /d "%~dp0"
if not exist .env (echo Missing .env with LITELLM_MASTER_KEY in %cd% & exit /b 1)
for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do set "%%a=%%b"
rem Use the price list inside the package, do not download it
set LITELLM_LOCAL_MODEL_COST_MAP=True
set PYTHONUTF8=1
..\.venv\Scripts\litellm.exe --config config.yaml --host 127.0.0.1 --port 4000 --telemetry False
