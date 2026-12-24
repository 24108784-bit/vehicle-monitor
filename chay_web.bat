@echo off
cd /d "%~dp0"
start "Server" cmd /k python server.py
timeout /t 2 >nul
start "Web" cmd /k python web.py
start "Xe CAR01" cmd /k python car.py CAR01
start "Xe CAR02" cmd /k python car.py CAR02
start "Xe CAR03" cmd /k python car.py CAR03
start "Xe CAR04" cmd /k python car.py CAR04
start "Xe CAR05" cmd /k python car.py CAR05
timeout /t 2 >nul
start http://localhost:8080
