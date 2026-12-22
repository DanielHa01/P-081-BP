@echo off
setlocal
pushd "%~dp0" || exit /b 1

set "mvpEnv=.venv\mvp-docker\demo.env"
set "mvpProject=gsm08-mvp-deepseek"
if not exist "%mvpEnv%" (
    echo Khong tim thay cau hinh demo local: %mvpEnv%
    goto :failed
)

where docker.exe >nul 2>&1 || goto :dockerRequired
docker ps -q >nul 2>&1
if errorlevel 1 (
    echo Dang khoi dong Docker Desktop...
    docker desktop start --timeout 120 || goto :failed
)
docker ps -q >nul || goto :failed

rem Bake the commit into the image so /ready shows which code is running.
set "GSM_RELEASE_SHA=unknown"
for /f "delims=" %%S in ('git rev-parse --short^=12 HEAD 2^>nul') do set "GSM_RELEASE_SHA=%%S"
git diff --quiet HEAD -- >nul 2>&1 || set "GSM_RELEASE_SHA=%GSM_RELEASE_SHA%-dirty"
for /f "delims=" %%T in ('powershell.exe -NoProfile -NonInteractive -Command "(Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')"') do set "GSM_RELEASE_BUILT_AT=%%T"
echo Ban phat hanh: %GSM_RELEASE_SHA%

echo Dang khoi dong MVP DeepSeek...
call :compose up -d --build --wait --wait-timeout 180 || goto :failed
call :compose run --rm --no-deps migrate python -m src.gsm.db seed || goto :failed

set "mvpAddress="
for /f "delims=" %%A in ('docker compose --env-file "%mvpEnv%" -p "%mvpProject%" -f compose.pilot.yml -f compose.mvp.yml port api 5173') do set "mvpAddress=%%A"
if not defined mvpAddress goto :failed
set "mvpUrl=http://%mvpAddress%/dev/login"

echo Dang cho giao dien tai %mvpUrl% ...
powershell.exe -NoProfile -NonInteractive -Command "$deadline = (Get-Date).AddSeconds(60); do { try { $r = Invoke-WebRequest -Uri $env:mvpUrl -UseBasicParsing -TimeoutSec 3; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 2 } while ((Get-Date) -lt $deadline); exit 1" || goto :failed
start "" "%mvpUrl%" || goto :failed
popd
exit /b 0

:compose
docker compose --env-file "%mvpEnv%" -p "%mvpProject%" -f compose.pilot.yml -f compose.mvp.yml %*
exit /b %ERRORLEVEL%

:dockerRequired
echo Khong tim thay Docker CLI. Hay cai Docker Desktop.
:failed
echo Khong khoi dong duoc demo. Kiem tra thong bao phia tren.
pause
popd
exit /b 1
