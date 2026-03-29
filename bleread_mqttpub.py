import asyncio, json, os, time
from bleak import BleakScanner, BleakClient
import paho.mqtt.client as mqtt
from collections import deque

# Environment configuration
TARGET_NAME_FRAGMENT = os.getenv("BLE_NAME", "SmartMonitor")
MQTT_HOST = os.getenv("MQTT_HOST", "YOUR_EC2_PUBLIC_DNS")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
BASE = os.getenv("TOPIC_BASE", "ifn649/proj_1")

# Topics
TOPIC_JSON = f"{BASE}/sensors/all"
CTRL_TOPIC = f"{BASE}/control/#"

# BLE characteristic UUIDs
SENSOR_UUID = "19B10003-E8F2-537E-4F6C-D104768A1214"
CTRL_UUID   = "19B10004-E8F2-537E-4F6C-D104768A1214"

# Timing
READ_PERIOD = 2.0

# Queue for BLE writes
pending_cmds = deque()


# ------------------------------------------------------------
# BLE Device Finder
# ------------------------------------------------------------
async def find_device():
    devices = await BleakScanner.discover(timeout=5.0)
    for d in devices:
        if d.name and TARGET_NAME_FRAGMENT in d.name:
            return d
    return None


# ------------------------------------------------------------
# MQTT callback — queue commands safely
# ------------------------------------------------------------
def on_message(client, userdata, msg):
    payload = msg.payload.decode("utf-8", "ignore").strip()
    topic = msg.topic
    print("[CTRL]", topic, payload)

    if topic.endswith("/buzzer"):
        cmd = "BUZZ_ON" if payload == "on" else "BUZZ_OFF"
    elif topic.endswith("/led"):
        cmd = "LED_ON" if payload == "on" else "LED_OFF"
    elif topic.endswith("/mute_sec"):
        cmd = payload
    else:
        cmd = payload

    pending_cmds.append(cmd)   # store for sending later


# ------------------------------------------------------------
# Main asynchronous loop
# ------------------------------------------------------------
async def main():
    loop = asyncio.get_running_loop()
    dev = await find_device()
    if not dev:
        raise SystemExit("BLE device not found")
    addr = dev.address
    print(f"[BLE] Connected to {dev.name} ({addr})")

    # MQTT setup
    mqttc = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    mqttc.on_message = on_message
    mqttc.connect(MQTT_HOST, MQTT_PORT, 60)
    mqttc.subscribe(CTRL_TOPIC)
    mqttc.loop_start()

    # BLE connection
    async with BleakClient(addr) as c:
        print("[BLE] Connected, streaming data...")
        while True:
            try:
                # Send any pending BLE commands (from cloud)
                if pending_cmds:
                    cmd = pending_cmds.popleft()
                    await c.write_gatt_char(CTRL_UUID, cmd.encode("utf-8"), response=True)
                    print(f"[BLE→Arduino] {cmd}")

                # Read sensor data
                raw = await c.read_gatt_char(SENSOR_UUID)
                s = raw.decode("utf-8", "ignore").strip()
                print("[BLE→MQTT]", s)
                mqttc.publish(TOPIC_JSON, s)

                await asyncio.sleep(READ_PERIOD)

            except Exception as e:
                print("[BLE-ERROR]", e)
                await asyncio.sleep(2.0)


# ------------------------------------------------------------
# Entry point
# ------------------------------------------------------------
if __name__ == "__main__":
    asyncio.run(main())