@echo off
cd /d "%~dp0"
set GLOG_minloglevel=2
set TF_CPP_MIN_LOG_LEVEL=2
".venv\Scripts\pythonw.exe" main.py
