ARG FROM_REPO_URI=python:3.13
FROM $FROM_REPO_URI

# Create a non-root user for security
RUN groupadd -r appuser && useradd -r -g appuser appuser

WORKDIR /app

# Install dependencies as root
COPY requirements.txt /app/
RUN pip3 install -r requirements.txt

# Copy application code
COPY ./src /app

# Create necessary directories and set permissions
RUN mkdir -p /app/src/data/results /app/uploads && \
    chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

ENTRYPOINT ["python3"]
CMD ["app.py"]