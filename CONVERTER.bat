@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0ferramentas"
set "PY=.venv\Scripts\python.exe"

echo ============================================================
echo    AUDIOTECA  -  livros viram audiolivros
echo ============================================================
echo.

if not exist "%PY%" (
  echo [ERRO] O ambiente do programa nao existe.
  echo Esperado em: ferramentas\.venv\Scripts\python.exe
  echo.
  echo Para recriar, abra o terminal nesta pasta e rode:
  echo   uv venv --python 3.12 .venv
  echo   uv pip install --python .venv\Scripts\python.exe pymupdf edge-tts kokoro soundfile
  echo.
  pause
  exit /b 1
)

where ffmpeg >nul 2>&1
if errorlevel 1 (
  echo [ERRO] ffmpeg nao encontrado no PATH.
  echo Ele e necessario para juntar o audio. Instale e tente de novo.
  echo.
  pause
  exit /b 1
)

if not exist "..\1-entrada" mkdir "..\1-entrada"
if not exist "..\3-saida" mkdir "..\3-saida"

echo Pastas:
echo   entrada  ...\Audioteca\1-entrada
echo   saida    ...\Audioteca\3-saida
echo.

%PY% audioteca.py status
echo.

%PY% audioteca.py gerar %*
set "RC=%ERRORLEVEL%"

echo.
echo ============================================================
if "%RC%"=="0" (
  echo   PRONTO. Os audiolivros estao em 3-saida.
  echo   Cada livro tem um laudo.txt dizendo o que foi conferido.
) else if "%RC%"=="2" (
  echo   ATENCAO: um ou mais livros nao passaram na validacao.
  echo   Abra a pasta do livro em 3-saida e leia o laudo.txt.
  echo   Ele diz exatamente o que esta errado e como corrigir.
) else (
  echo   Nada foi convertido. Veja as mensagens acima.
)
echo ============================================================
echo.

start "" "%~dp0..\3-saida"
pause
