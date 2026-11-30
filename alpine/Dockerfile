FROM python:3.11-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home alpine
COPY service service
COPY catalog catalog
COPY design design
RUN mkdir -p /srv/data && chown alpine:alpine /srv/data
USER alpine
CMD ["python","-m","uvicorn","service.app:app","--host","0.0.0.0","--port","8000"]
