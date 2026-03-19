python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

uvicorn main:app --host 0.0.0.0 --port 8005 --reload --ssl-keyfile ./certs/servidor.key --ssl-certfile ./certs/servidor.crt
uvicorn main:app --host 0.0.0.0 --port 8005 --reload