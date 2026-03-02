FROM python:3.12-slim

# Pin exact versions to minimize variance
WORKDIR /app

# Install only what the task strictly requires
# RUN pip install --no-cache-dir <dep>==<ver>

# Copy task source files
COPY . /app/

# Default: sleep so Harbor can exec commands
CMD ["sleep", "infinity"]
