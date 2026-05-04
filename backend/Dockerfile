FROM python:3.11-slim

# Install LibreOffice for .doc conversion + shared libs needed by PyMuPDF
RUN apt-get update && apt-get install -y --no-install-recommends \
    libreoffice \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Create temp directories
RUN mkdir -p /tmp/uploads /tmp/processed

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
