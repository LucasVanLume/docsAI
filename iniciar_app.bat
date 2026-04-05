@echo off
echo ========================================================
echo Iniciando DocsAI: Backend, Frontend e Docker Containers
echo ========================================================

echo.
echo [1/4] Subindo container local via Docker Compose...
docker compose up -d

echo.
echo [2/4] Verificando e efetuando puxada dos modelos locais...
echo (Isso pode demorar a primeira vez caso a imagem do modelo seja rebaixada.)
docker exec docsai_ollama ollama pull llama3.2
docker exec docsai_ollama ollama pull mxbai-embed-large

echo.
echo [3/4] Inicializando a API do Backend...
start "Backend - Uvicorn (FastAPI)" cmd /c "uvicorn app.api.main:app --host 0.0.0.0 --port 8000 --reload"

echo.
echo [4/4] Inicializando a Interface (Streamlit)...
start "Frontend - (Streamlit)" cmd /c "streamlit run app\ui\streamlit_app.py"

echo.
echo ========================================================
echo Pronto! Seus componentes estao rodando.
echo Duas janelas simultaneas foram abertas rodando Back e Front isoladamente.
echo.
pause
