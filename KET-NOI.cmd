@echo off
rem Nhap dup vao file nay de ket noi Claude - ChatGPT - Muse (chi 1 lan).
chcp 65001 >nul
title Ket noi Claude - ChatGPT - Muse
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\ket-noi.ps1" %*
echo.
pause
