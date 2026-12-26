FROM python:3.12-alpine
WORKDIR /app
COPY app/app.py app/index.html /app/
RUN addgroup -g 1000 ordo && adduser -D -u 1000 -G ordo ordo \
 && mkdir -p /app/data && chown -R ordo:ordo /app
ENV PORT=8787 ORDO_DATA=/app/data PYTHONUNBUFFERED=1
EXPOSE 8787
USER 1000:1000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python3 -c "import urllib.request;urllib.request.urlopen('http://localhost:8787/health')"
CMD ["python3","/app/app.py"]
