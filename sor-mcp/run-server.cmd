@echo off
rem Self-locating launcher for the axworks-sor MCP server (Windows). Mirrors run-server.sh.
setlocal
set "HERE=%~dp0"
set "PYTHONPATH=%HERE%src"
set "AXWORKS_SOR_CONFIG=%HERE%config.yaml"
"%HERE%.venv\Scripts\python.exe" -m axworks_sor.server
