FROM python:3.12-slim
WORKDIR /app
COPY python/requirements.txt /app/python/requirements.txt
RUN pip install --no-cache-dir -r /app/python/requirements.txt && useradd --create-home --uid 10001 voxmora
COPY --chown=voxmora:voxmora python /app/python
COPY --chown=voxmora:voxmora public /app/public
RUN mkdir /app/data && chown voxmora:voxmora /app/data
USER voxmora
ENV HOST=0.0.0.0 PORT=8000 NODE_ENV=production PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=2)"
CMD ["python","python/app.py"]
