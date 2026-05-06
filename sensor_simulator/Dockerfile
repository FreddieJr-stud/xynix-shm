# =============================================================================
# Sensor Simulator Dockerfile
# Simulates ESP32-based structural health monitoring sensors
# =============================================================================

FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Run the simulator
CMD ["python", "-m", "sensor_simulator.simulator"]
