@echo off
title Monster Screener
cd /d "%~dp0"
python -m streamlit run app.py
pause
