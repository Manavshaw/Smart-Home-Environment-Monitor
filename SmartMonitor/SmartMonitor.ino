#include <ArduinoBLE.h>
#include <DHT.h>

// === Pin configuration ===
#define DHTPIN   2
#define DHTTYPE  DHT11
#define LDR_PIN  A0
#define BUZZ_PIN 3
#define LED_PIN  LED_BUILTIN  // built-in LED

DHT dht(DHTPIN, DHTTYPE);

// === BLE UUIDs ===
#define SERVICE_UUID     "19B10000-E8F2-537E-4F6C-D104768A1214"
#define SENSOR_UUID      "19B10003-E8F2-537E-4F6C-D104768A1214"
#define CONTROL_UUID     "19B10004-E8F2-537E-4F6C-D104768A1214"

BLEService envService(SERVICE_UUID);
BLEStringCharacteristic sensorChar(SENSOR_UUID, BLERead | BLENotify, 64);
BLECharacteristic ctrlChar(CONTROL_UUID, BLEWrite | BLEWriteWithoutResponse, 32);

unsigned long lastReadMs = 0;
bool muted = false;
unsigned long muteUntil = 0;

const unsigned long READ_PERIOD_MS = 2000;

// === Helper functions ===
void setBuzzer(bool on) {
  digitalWrite(BUZZ_PIN, on ? HIGH : LOW);
}

void setLED(bool on) {
  digitalWrite(LED_PIN, on ? HIGH : LOW);
}

// === BLE command handler ===
void onControlWrite(BLEDevice central, BLECharacteristic characteristic) {
  int len = characteristic.valueLength();
  const uint8_t* data = characteristic.value();
  String cmd = "";
  for (int i = 0; i < len; i++) cmd += (char)data[i];
  cmd.trim();

  Serial.print("Received command: ");
  Serial.println(cmd);

  if (cmd == "BUZZ_ON") {
    if (!muted) {
      setBuzzer(true);
      Serial.println("Buzzer turned ON");
    } else {
      Serial.println("Buzzer muted — command ignored");
    }
  } 
  else if (cmd == "BUZZ_OFF") {
    setBuzzer(false);
    Serial.println("Buzzer turned OFF");
  } 
  else if (cmd == "LED_ON") {
    setLED(true);
    Serial.println("LED turned ON");
  } 
  else if (cmd == "LED_OFF") {
    setLED(false);
    Serial.println("LED turned OFF");
  } 
  else if (cmd.startsWith("MUTE_SEC:")) {
    int sec = cmd.substring(9).toInt();
    if (sec <= 0) sec = 30; // default 5 min
    Serial.print("Muting buzzer for ");
    Serial.print(sec);
    Serial.println(" seconds...");
    setBuzzer(false);
    muted = true;
    muteUntil = millis() + (unsigned long)sec * 1000UL;
  }
}

void setup() {
  pinMode(BUZZ_PIN, OUTPUT);
  pinMode(LED_PIN, OUTPUT);
  setBuzzer(false);
  setLED(false);

  Serial.begin(115200);
  while (!Serial) {}

  if (!BLE.begin()) {
    Serial.println("BLE init failed!");
    while (1);
  }

  dht.begin();

  BLE.setLocalName("SmartMonitor");
  BLE.setAdvertisedService(envService);
  envService.addCharacteristic(sensorChar);
  envService.addCharacteristic(ctrlChar);
  BLE.addService(envService);
  ctrlChar.setEventHandler(BLEWritten, onControlWrite);

  sensorChar.writeValue("{\"t\":null,\"h\":null,\"l\":null}");
  BLE.advertise();
  Serial.println("BLE advertising SmartMonitor...");
}

void loop() {
  BLE.poll();
  unsigned long now = millis();

  // Auto unmute after timeout
  if (muted && now > muteUntil) {
    muted = false;
    Serial.println("Mute expired → buzzer re-enabled");
  }

  // Periodically send sensor data
  if (now - lastReadMs >= READ_PERIOD_MS) {
    lastReadMs = now;

    float t = dht.readTemperature();
    float h = dht.readHumidity();
    int lRaw = analogRead(LDR_PIN);
    int l = map(lRaw, 0, 1023, 0, 1000);

    if (isnan(t) || isnan(h)) return;

    char buf[64];
    snprintf(buf, sizeof(buf), "{\"t\":%.2f,\"h\":%.2f,\"l\":%d}", t, h, l);
    sensorChar.writeValue(buf);
    Serial.print("[DATA] ");
    Serial.println(buf);
  }
}
