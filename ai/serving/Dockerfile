FROM python:3.12-slim
WORKDIR /app
COPY ai/serving/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
ARG INSTALL_TORCH=false
RUN if [ "$INSTALL_TORCH" = "true" ]; then pip install --no-cache-dir torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu; fi
COPY ai /app/ai
CMD ["uvicorn", "ai.serving.app:app", "--host", "0.0.0.0", "--port", "8000"]
