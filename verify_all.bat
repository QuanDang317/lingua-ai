@echo off
chcp 65001 >nul
title LinguaAI - Master Verification Suite (Phases 1-6)
echo ============================================================================
echo   LINGUAAI - MASTER FULL-STACK VERIFICATION SUITE (PHASES 1 TO 6)
echo ============================================================================
echo.

cd /d "%~dp0apps\api"
set "PY_EXE=python"
if exist ".venv\Scripts\python.exe" set "PY_EXE=.venv\Scripts\python.exe"

echo [1/4] Running Backend Unit/Integration Tests (pytest -q)...
call "%PY_EXE%" -m pytest -q
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Backend pytest verification failed!
    exit /b %ERRORLEVEL%
)

echo.
echo [2/4] Running Backend End-to-End Tests across all 6 Phases...
call "%PY_EXE%" -m tests.run_all_e2e
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Backend E2E verification failed!
    exit /b %ERRORLEVEL%
)

echo.
echo [3/4] Running Frontend Strict TypeScript Verification (npx tsc --noEmit)...
cd /d "%~dp0apps\web"
call npx tsc --noEmit
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Frontend TypeScript verification failed!
    exit /b %ERRORLEVEL%
)

echo.
echo [4/4] Running Frontend Production Build (npm run build)...
call npm run build
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Frontend production build failed!
    exit /b %ERRORLEVEL%
)

echo.
echo ============================================================================
echo   SUCCESS: ALL 6 PHASES (BACKEND + FRONTEND) VERIFIED 100%% PASS!
echo ============================================================================
cd /d "%~dp0"
