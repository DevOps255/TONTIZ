FROM python:3.12-slim
WORKDIR /srv/api
COPY apps/api ./
RUN pip install --no-cache-dir .
USER nobody
CMD ["uvicorn", "tontine.main:app", "--host", "0.0.0.0", "--port", "8000"]
