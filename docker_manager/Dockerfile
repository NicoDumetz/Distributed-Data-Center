FROM python:3.13-slim
WORKDIR /manager
COPY docker_manager/requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY docker_manager ./docker_manager
CMD ["uvicorn", "docker_manager.main:app", "--host", "0.0.0.0", "--port", "19090"]
