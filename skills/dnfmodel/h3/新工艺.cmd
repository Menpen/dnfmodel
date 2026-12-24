@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
if defined XGY_HOME goto own
if not exist "%~dp0..\bin\dnfmodel.cjs" goto own
where node >nul 2>nul || goto own
node "%~dp0..\bin\dnfmodel.cjs" h3 %*
exit /b %errorlevel%
:own
set "Y="
for /d %%D in ("%XGY_HOME%\*" "%~dp0*") do call :mine "%%~fD"
if defined Y goto run
python -c "import sys;sys.exit(sys.version_info<(3,10))" >nul 2>nul && set "Y=python"
if defined Y goto run
py -3 -c "import sys;sys.exit(sys.version_info<(3,10))" >nul 2>nul && set "Y=py"
if defined Y goto run
echo 没有找到 Python 3.10 或更新的版本。请用 dnfmodel h3 运行，它会自己准备 Python。
exit /b 1
:run
"%Y%" -X utf8 "%~dpn0.py" %*
exit /b %errorlevel%
:mine
if exist "%~1\python\python.exe" set "Y=%~1\python\python.exe"
if not defined Y if exist "%~1\python\Scripts\python.exe" set "Y=%~1\python\Scripts\python.exe"
exit /b 0
