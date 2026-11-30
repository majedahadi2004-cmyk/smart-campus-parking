# ESP32-CAM setup

Goal: the camera joins your Wi-Fi and serves a **photo** at `http://<camera-ip>/capture` and a **live video** at `http://<camera-ip>:81/stream`. The web app's Gate tab uses both.

These steps are for the common **AI-Thinker ESP32-CAM** board (the small board with an OV2640 camera and a white flash LED). If yours is different (ESP32-S3-CAM, M5Stack, Freenove…), only step 4's camera model line changes.

## What you need

- The ESP32-CAM board.
- A way to program it: an **ESP32-CAM-MB** board (the small USB base it plugs into), or a USB-to-serial adapter set to 5 V.
- A USB cable that carries **data**, not just power.
- A **2.4 GHz** Wi-Fi network that your laptop is also on. A phone hotspot works. A campus network with a sign-in web page usually does **not** work, because the camera cannot log in.

The separate plain **ESP32** board is for the sensors and barrier later. Nothing to do with it yet.

## 1. Install the Arduino tools

1. Install **Arduino IDE 2** from arduino.cc.
2. Open **File → Preferences**. In **Additional boards manager URLs**, add:
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
3. Open **Tools → Board → Boards Manager**, search **esp32**, and install **esp32 by Espressif Systems**.

## 2. Connect the board

1. Plug the ESP32-CAM into the MB base, and the base into the laptop.
2. In **Tools → Port** a new **COM** port should appear. If none appears, install the **CH340** USB driver (the chip on the MB base), then unplug and plug in again.

## 3. Open the camera example

**File → Examples → ESP32 → Camera → CameraWebServer**. Save it in the vault as `Smart Campus Parking/hardware/CameraWebServer/` so it stays with the project.

## 4. Edit two things in `CameraWebServer.ino`

1. **Camera model.** Near the top, put `//` in front of the model that is on, and remove `//` from:
   ```cpp
   #define CAMERA_MODEL_AI_THINKER // Has PSRAM
   ```
2. **Wi-Fi.** Fill in your network:
   ```cpp
   const char *ssid = "your-wifi-name";
   const char *password = "your-wifi-password";
   ```
   Do not commit this file with the password in it.

## 5. Upload

1. **Tools → Board → esp32 → AI Thinker ESP32-CAM**, and pick the COM port.
2. Click **Upload**.
3. If it stops at `Connecting....` or says `Failed to connect`: hold the **IO0 / BOOT** button on the MB base, tap **RST**, let go of IO0, and upload again.

## 6. Find the camera's address

1. **Tools → Serial Monitor**, speed **115200**.
2. Press **RST** on the board. After a few seconds you should see:
   `Camera Ready! Use 'http://192.168.x.x' to connect`
3. Write down that address. That is `<camera-ip>`.

## 7. Check it in a browser

On the laptop, open:

| Address | You should see |
|---|---|
| `http://<camera-ip>` | The camera's own settings page |
| `http://<camera-ip>/capture` | One photo |
| `http://<camera-ip>:81/stream` | Live video |

On the settings page, set **Resolution** to **SVGA (800×600)** or **XGA (1024×768)**: big enough to read a plate, small enough to stay fast.

## 8. Connect it to the web app

1. Start the app (`npm start` in the vault) and sign in as admin.
2. Open **Gate → Camera settings**:
   - **MJPEG stream URL:** `http://<camera-ip>:81/stream`
   - **Snapshot URL:** `http://<camera-ip>/capture`
   - **Demo mode:** off
3. Click **Save and test**. The status should say **Connected** and the live video should appear.
4. Click **Capture and check**. The photo arrives and shows as "Last capture". The next step will say the **plate reading is not installed yet**. That is expected until the Python service's Phase 2 is built.

## If something goes wrong

| Problem | Fix |
|---|---|
| `Brownout detector was triggered` in the Serial Monitor | Not enough power. Use a shorter or better USB cable, a different USB port, or a powered hub. |
| Never connects to Wi-Fi | Check the name and password; make sure the network is 2.4 GHz, not 5 GHz only. |
| Camera page works, but the app says "Not connected" | The laptop and camera must be on the same network. Check the address has no typo. |
| Photo appears in the browser but "Capture and check" says the camera is not reachable | The app could not read the photo (cross-site rules). Tell Claude; the camera code needs one header added. |
| The address changes after a restart | Give the camera a fixed address in your router (DHCP reservation), or check the Serial Monitor each time. |
| Photo is dark or blurry | Turn on the flash LED on the camera settings page, and twist the lens slightly to focus. For the model lot, about 20–40 cm from the plate works. |
