@echo off
REM Cross-platform Python launcher for AI log hooks (Windows cmd.exe).
REM Skips Microsoft Store WindowsApps stubs and probes standard install paths.

for /f "delims=" %%P in ('where py 2^>nul') do (
  echo %%P | findstr /i "WindowsApps" >nul || (
    "%%P" -3 %*
    exit /b %ERRORLEVEL%
  )
)

for /f "delims=" %%P in ('where python 2^>nul') do (
  echo %%P | findstr /i "WindowsApps" >nul || (
    "%%P" %*
    exit /b %ERRORLEVEL%
  )
)

for /f "delims=" %%D in ('dir /b /ad "%LOCALAPPDATA%\Programs\Python\Python*" 2^>nul') do (
  if exist "%LOCALAPPDATA%\Programs\Python\%%D\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\%%D\python.exe" %*
    exit /b %ERRORLEVEL%
  )
)

exit /b 0
