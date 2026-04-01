\
@echo off
set PORT=%1
if "%PORT%"=="" set PORT=8501
call .\.venv\Scripts\activate
streamlit run main.py --server.port %PORT%
