@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0ferramentas"
set "PY=.venv\Scripts\python.exe"

echo ============================================================
echo    AUDIOTECA  -  so o plano (nao gera audio)
echo ============================================================
echo.
echo Mostra quantos episodios cada livro vai virar e com que
echo duracao. Serve para conferir antes de gastar uma hora
echo de maquina gerando o audio.
echo.

if not exist "%PY%" (
  echo [ERRO] ambiente nao encontrado em ferramentas\.venv
  pause
  exit /b 1
)

%PY% audioteca.py planejar %*

echo.
pause
