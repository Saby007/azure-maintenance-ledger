# Collector image, built once by an Azure Container Registry task during deployment (infra/modules/collectorimage.bicep).
# The scheduled Container Apps Job runs it with no internet access to GitHub or PyPI.
FROM mcr.microsoft.com/azurelinux/base/python:3.12

WORKDIR /app
COPY requirements.txt .
RUN python3 -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

COPY src/collector ./collector
COPY src/analytics ./analytics
COPY kql ./kql
COPY config ./config
COPY reference ./reference

ENV PYTHONPATH=/app PYTHONUNBUFFERED=1
USER 10001
CMD ["python3", "-m", "collector.job", "collect"]
