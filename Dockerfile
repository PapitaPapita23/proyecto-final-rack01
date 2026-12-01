FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY servicio ./servicio
COPY datos/catalogo.json ./datos/catalogo.json
# El servicio no corre como root y solo puede escribir en /bd.
RUN useradd --uid 1000 --no-create-home app && mkdir /bd && chown app /bd
USER app
ENV RUTA_BD=/bd/rack01.db
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/salud')"]
CMD ["uvicorn", "servicio.app:app", "--host", "0.0.0.0", "--port", "8000"]
