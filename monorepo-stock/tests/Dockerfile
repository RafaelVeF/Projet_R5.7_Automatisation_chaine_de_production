FROM python:3.12-slim AS python-tests
WORKDIR /testsuite
RUN apt-get update && apt-get install -y --no-install-recommends libzbar0 && rm -rf /var/lib/apt/lists/*
COPY ambassadeur/requirements.txt /tmp/api.txt
COPY post-traitement/requirements.txt /tmp/vision.txt
RUN pip install --no-cache-dir -r /tmp/api.txt -r /tmp/vision.txt
COPY ambassadeur/main.py ambassadeur/
COPY post-traitement/main.py post-traitement/
COPY tests/test_services.py tests/
COPY examples/ examples/
ARG TEST_RUN
RUN python tests/test_services.py && touch /python-ok

FROM node:24-alpine AS web-tests
WORKDIR /testsuite
COPY web/src/stock.js src/
COPY web/package.json web/stock.test.js ./
ARG TEST_RUN
RUN node --test stock.test.js && touch /web-ok

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS dotnet-tests
WORKDIR /testsuite
COPY datawarehouse/Stock.cs datawarehouse/
COPY tests/StockTests tests/StockTests
ARG TEST_RUN
RUN dotnet run --project tests/StockTests && touch /dotnet-ok

FROM scratch
COPY --from=python-tests /python-ok /
COPY --from=dotnet-tests /dotnet-ok /
COPY --from=web-tests /web-ok /
