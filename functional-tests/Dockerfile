FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium chromium-driver \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tests

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY conftest.py test_shop_workflows.py ./

ENV CHROME_BINARY=/usr/bin/chromium \
    CHROMEDRIVER=/usr/bin/chromedriver \
    REPORT_DIR=/reports

CMD ["pytest", "-v", "--junitxml=/reports/functional-junit.xml", \
     "--html=/reports/functional-report.html", "--self-contained-html"]
