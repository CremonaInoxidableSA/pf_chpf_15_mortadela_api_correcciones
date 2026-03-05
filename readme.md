python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

uvicorn mainapp --host 0.0.0.0 --port 8005 --reload --ssl-keyfile .certsservidor.key --ssl-certfile .certsservidor.crt