// Copy this file to wifi_secrets.h (same folder) and fill it in.
// wifi_secrets.h is private: it is in .gitignore, never commit it or paste it in chat.
#pragma once

// The Wi-Fi the laptop running the gate service is on (2.4 GHz).
const char* WIFI_NAME = "your-network";
const char* WIFI_PASSWORD = "your-password";

// The gate service on the laptop: its address on that Wi-Fi and port 8000,
// e.g. "http://192.168.1.20:8000" (find it with ipconfig, "IPv4 Address").
// Start the service with --host 0.0.0.0 so other devices can reach it.
const char* SERVICE_URL = "http://192.168.1.20:8000";

// The same value as DEVICE_KEY in python/.env (any long random text).
const char* DEVICE_KEY = "paste-the-same-key-as-in-python-env";
