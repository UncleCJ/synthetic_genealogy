@echo off
rem Windows: double-click. Starts `sg start` (docs/man/start.1.md) with uv, which
rem brings Python and the packages. Without uv here it is fetched, once, into
rem .uv\ in this folder. Start.command is the same for Mac and Linux: change
rem both, and the version in both. Lines end in CRLF (.gitattributes).
setlocal
set "UV_VERSION=0.14.0"
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
if not exist pyproject.toml goto unpack

set "UV="
where uv >nul 2>nul && set "UV=uv"
if not defined UV if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV=%USERPROFILE%\.local\bin\uv.exe"
if defined UV goto run

rem all of it in this folder: throw the folder away and nothing is left
set "UV_CACHE_DIR=%CD%\.uv\cache"
set "UV_PYTHON_INSTALL_DIR=%CD%\.uv\python"
set "UV_UNMANAGED_INSTALL=%CD%\.uv"
set "UV=%CD%\.uv\uv.exe"
if exist "%UV%" goto run

echo.
echo Första gången hämtas uv (från astral.sh), som sedan hämtar Python och det som
echo behövs, ungefär 300 megabyte. Allt läggs i den här mappen.
echo.
echo The first time, uv is fetched (from astral.sh); it then fetches Python and what
echo is needed, about 300 megabytes. All of it goes into this folder.
echo.
set "ANSWER="
set /p "ANSWER=Enter = ja / yes, n = nej / no: "
if /i "%ANSWER:~0,1%"=="n" goto end
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/%UV_VERSION%/install.ps1 | iex" <nul
if not exist "%UV%" goto nofetch

:run
"%UV%" run --frozen --no-dev sg start %*
rem 130 and -1073741510: stopped by Ctrl-C
if %ERRORLEVEL%==130 goto end
if %ERRORLEVEL%==-1073741510 goto end
if not %ERRORLEVEL%==0 goto wrong
goto end

:unpack
echo.
echo Resten av programmet saknas här. Packa upp hela zip-filen och starta därifrån.
echo The rest of the program is missing here. Unpack the whole zip file and start from there.
goto wait

:nofetch
echo.
echo Det gick inte att hämta uv. Kontrollera internetanslutningen och försök igen.
echo uv could not be fetched. Check the internet connection and try again.
goto wait

:wrong
echo.
echo Något gick fel. Kopiera texten ovan och mejla den till cj.sveningsson+synthetic@gmail.com
echo Something went wrong. Copy the text above and email it to cj.sveningsson+synthetic@gmail.com

:wait
echo.
pause
exit /b 1

:end
endlocal
