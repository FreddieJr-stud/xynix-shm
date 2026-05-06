#!/bin/bash
# =============================================================================
# Generate Mosquitto Password File
# Run this script to create the password file for MQTT authentication
# =============================================================================

set -e

# Default values
USERNAME="${MQTT_USERNAME:-shm_user}"
PASSWORD="${MQTT_PASSWORD:-shm_secure_password_2024}"
OUTPUT_FILE="./config/mosquitto/password.txt"

echo "Generating Mosquitto password file..."
echo "Username: $USERNAME"

# Create the password file directory if it doesn't exist
mkdir -p "$(dirname "$OUTPUT_FILE")"

# Generate password using docker (mosquitto_passwd)
docker run --rm -v "$(pwd)/config/mosquitto:/mosquitto/config" \
    eclipse-mosquitto:2.0 \
    mosquitto_passwd -b -c /mosquitto/config/password.txt "$USERNAME" "$PASSWORD"

echo "Password file created at: $OUTPUT_FILE"
echo "Done!"
