FROM node:22-bookworm-slim AS frontend
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
COPY shared/ /build/shared/
RUN npm run build

FROM python:3.12-slim AS dependencies
WORKDIR /service
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt

FROM dependencies AS test
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY app/ app/
COPY shared/ shared/
COPY tests/ tests/
COPY --from=frontend /build/frontend/dist static/
CMD ["python", "-m", "pytest", "-q"]

FROM dependencies AS app
COPY app/ app/
COPY shared/ shared/
COPY --from=frontend /build/frontend/dist static/
ENV PYTHONUNBUFFERED=1 METRO_MODE=mock
RUN mkdir /service/index && chown 10001 /service/index
ENV METRO_INDEX=/service/index/rta.sqlite
USER 10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM dependencies AS evaluation
COPY app/ app/
COPY shared/ shared/
COPY evaluation/ evaluation/
ENTRYPOINT ["python", "-m", "evaluation.run"]

FROM app AS final
