// Smart Campus Parking - gate camera (AI-Thinker ESP32-CAM)
//
// A small replacement for the CameraWebServer example. It only does what the
// gate needs:  GET /capture  -> one fresh JPEG photo
//              GET /         -> a status line (sensor, format, size)
// No live stream: the stream is what froze the example on this sensor.
//
// Arduino IDE: Board "ESP32 Dev Module", PSRAM "Enabled",
//              Partition "Huge APP", Upload Speed 115200, Port = the camera's COM port.
// Upload: hold IO0, plug the USB in, let go, click Upload. Then replug without IO0.

#include "esp_camera.h"
#include "img_converters.h"
#include <WiFi.h>
#include <WebServer.h>

// Wi-Fi name and password: copy wifi_secrets.example.h to wifi_secrets.h.
#include "wifi_secrets.h"

WebServer server(80);
String cameraInfo = "camera not started";

// AI-Thinker ESP32-CAM pins
bool startCamera(pixformat_t format, framesize_t size, int xclkHz) {
  camera_config_t c = {};
  c.ledc_channel = LEDC_CHANNEL_0;
  c.ledc_timer = LEDC_TIMER_0;
  c.pin_d0 = 5;   c.pin_d1 = 18;  c.pin_d2 = 19;  c.pin_d3 = 21;
  c.pin_d4 = 36;  c.pin_d5 = 39;  c.pin_d6 = 34;  c.pin_d7 = 35;
  c.pin_xclk = 0; c.pin_pclk = 22; c.pin_vsync = 25; c.pin_href = 23;
  c.pin_sccb_sda = 26; c.pin_sccb_scl = 27;
  c.pin_pwdn = 32; c.pin_reset = -1;
  c.xclk_freq_hz = xclkHz;
  c.pixel_format = format;
  c.frame_size = size;
  c.jpeg_quality = 10;
  c.fb_count = 1;
  c.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
  c.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
  esp_err_t err = esp_camera_init(&c);
  if (err != ESP_OK) {
    Serial.printf("Camera start failed (format %d): 0x%x\n", format, err);
    esp_camera_deinit();
    return false;
  }
  return true;
}

void sendPhoto() {
  // With one frame buffer the waiting frame can be old, so throw it away
  // and take a fresh one: the gate needs the car that is there now.
  camera_fb_t* fb = esp_camera_fb_get();
  if (fb) esp_camera_fb_return(fb);
  fb = esp_camera_fb_get();
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.sendHeader("Cache-Control", "no-store");
  if (!fb) {
    server.send(503, "text/plain", "The camera did not return a photo.");
    return;
  }
  if (fb->format == PIXFORMAT_JPEG) {
    server.send_P(200, "image/jpeg", (const char*)fb->buf, fb->len);
    esp_camera_fb_return(fb);
    return;
  }
  // This sensor has no JPEG of its own: convert in software.
  uint8_t* jpg = nullptr;
  size_t jpgLen = 0;
  bool ok = frame2jpg(fb, 80, &jpg, &jpgLen);
  esp_camera_fb_return(fb);
  if (!ok) {
    server.send(500, "text/plain", "Could not turn the photo into a JPEG.");
    return;
  }
  server.send_P(200, "image/jpeg", (const char*)jpg, jpgLen);
  free(jpg);
}

void sendStatus() {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(200, "text/plain", "Gate camera OK - " + cameraInfo + " - photo at /capture\n");
}

void setup() {
  Serial.begin(115200);
  Serial.println();
  Serial.printf("PSRAM: %s\n", psramFound() ? "yes" : "NO (set Tools > PSRAM > Enabled)");

  framesize_t size = psramFound() ? FRAMESIZE_VGA : FRAMESIZE_QVGA;
  // Try the sensor's own JPEG first; if it has none, use RGB565 with a slower clock.
  bool jpeg = startCamera(PIXFORMAT_JPEG, size, 20000000);
  if (!jpeg && !startCamera(PIXFORMAT_RGB565, size, 10000000)) {
    Serial.println("Camera did not start. Check the ribbon cable, then press RST.");
    cameraInfo = "camera failed to start";
  } else {
    sensor_t* s = esp_camera_sensor_get();
    cameraInfo = String("sensor PID 0x") + String(s->id.PID, HEX) +
                 (jpeg ? ", JPEG" : ", RGB565->JPEG") +
                 (size == FRAMESIZE_VGA ? ", 640x480" : ", 320x240");
    Serial.println("Camera: " + cameraInfo);
  }

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // faster, steadier replies
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  Serial.print("WiFi connecting");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  Serial.println("WiFi connected");

  server.on("/", sendStatus);
  server.on("/capture", sendPhoto);
  server.begin();
  Serial.print("Camera Ready! Snapshot URL: http://");
  Serial.print(WiFi.localIP());
  Serial.println("/capture");
}

void loop() {
  server.handleClient();
  delay(2);
}
