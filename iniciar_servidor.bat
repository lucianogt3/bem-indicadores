@echo off
cd /d "C:\Users\meu computador\Projetos\indicadores_webapp"
"C:\Users\meu computador\Projetos\indicadores_webapp\.venv\Scripts\python.exe" -m waitress --listen=127.0.0.1:5010 wsgi:application
