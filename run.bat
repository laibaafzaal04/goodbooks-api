@echo off
echo Starting GoodBooks API...

REM Check if .env exists
if not exist .env (
    echo .env file not found!
    echo Please create .env from .env.example
    exit /b 1
)

REM Build and start containers
echo Building and starting containers...
docker compose up --build -d

REM Wait for services
echo Waiting for services to be ready...
timeout /t 10 /nobreak > nul

REM Check if API is running
curl -s http://localhost:8000/healthz > nul
if %errorlevel% equ 0 (
    echo API is running!
    echo.
    echo Access the API:
    echo   - API Documentation: http://localhost:8000/docs
    echo   - API Base URL: http://localhost:8000
    echo   - Health Check: http://localhost:8000/healthz
    echo.
    echo View logs:
    echo   docker compose logs -f api
    echo.
    echo Stop the API:
    echo   docker compose down
) else (
    echo API failed to start. Check logs:
    echo   docker compose logs api
    exit /b 1
)

pause