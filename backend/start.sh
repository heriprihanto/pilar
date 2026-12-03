cd /home/herry/1_Project/2026/PILAR/backend
uv run uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000 --no-access-log