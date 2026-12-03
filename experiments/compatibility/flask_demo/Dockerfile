FROM python:3.11-slim

ARG FLASK_VERSION

WORKDIR /experiment

RUN pip install --no-cache-dir \
    Flask==${FLASK_VERSION} \
    Werkzeug==2.3.8 \
    Jinja2==3.1.6 \
    itsdangerous==2.2.0 \
    click==8.1.8 \
    MarkupSafe==3.0.2 \
    blinker==1.9.0

COPY test_compatibility.py .

USER 65534:65534

CMD ["python", "-B", "-m", "unittest", "-v"]
