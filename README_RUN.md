# Guia rápido para rodar o app (Streamlit)

## Requisitos
- Python 3.9 a 3.12 instalado (confira com `python --version` ou `python3 --version`).
- Permissões para executar scripts no seu sistema.

## Passo a passo (Windows PowerShell)
```powershell
cd .\app
.\setup_venv.bat          # cria .venv e instala dependências
.un_app.bat             # inicia o app
```
Se o navegador não abrir automaticamente, copie e cole a URL que aparecer (ex.: http://localhost:8501).

## Passo a passo (macOS / Linux)
```bash
cd ./app
bash setup_venv.sh        # cria .venv e instala dependências
bash run_app.sh           # inicia o app
```
Se o navegador não abrir, acesse manualmente: http://localhost:8501

## Dicas e solução de problemas
1) **"streamlit: command not found"**  
   O ambiente virtual não foi ativado. Rode novamente `setup_venv.bat` (Windows) ou `setup_venv.sh` (Linux/macOS).

2) **A página não abre / fica em branco**  
   - Verifique se há mensagem no terminal ("Running on local URL: ...").  
   - Abra a URL manualmente no navegador.  
   - Se a porta 8501 estiver ocupada, use:  
     - Windows: `.un_app.bat 8502`  
     - Linux/macOS: `bash run_app.sh 8502`

3) **Erro ao instalar `lxml` ou `reportlab` em Linux**  
   Atualize pip e instale pré-requisitos:
   ```bash
   sudo apt-get update
   sudo apt-get install -y build-essential libxml2-dev libxslt1-dev zlib1g-dev libjpeg-dev
   ```
   Em seguida: `pip install -r requirements.txt`

4) **Limite de upload (2 GB) só funciona localmente**  
   Plataformas hospedadas (Streamlit Cloud, etc.) podem impor limite de 200 MB. Rodando localmente com o arquivo `.streamlit/config.toml` incluso, o limite é de 2048 MB.

5) **Python incompatível**  
   Use Python 3.9–3.12. Se estiver com 3.13, crie um ambiente com 3.11/3.12.

## Comandos úteis
- Rodar em outra porta:
  ```bash
  streamlit run main.py --server.port 8502
  ```
- Limpar cache do Streamlit:
  ```bash
  streamlit cache clear
  ```
