import os
import json
import time
from datetime import datetime
import paho.mqtt.client as mqtt

# ==== CONFIG ====
MQTT_HOST = os.getenv("MQTT_HOST", "172.31.111.130")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
TOPIC = os.getenv("TOPIC_BASE", "ifn649/proj_1") + "/#"

# ANSI colors for terminal output
C_END = "\033[0m"
C_GREEN = "\033[92m"
C_RED = "\033[91m"
C_YELLOW = "\033[93m"
C_BLUE = "\033[94m"
C_GRAY = "\033[90m"

def fmt_time():
    return datetime.now().strftime("%H:%M:%S")

# ==== CALLBACKS ====
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print(f"{C_GREEN}[{fmt_time()}] Connected to MQTT broker {MQTT_HOST}:{MQTT_PORT}{C_END}")
        client.subscribe(TOPIC)
        print(f"{C_BLUE}Subscribed to topic: {TOPIC}{C_END}")
    else:
        print(f"{C_RED}Failed to connect, return code {rc}{C_END}")

def on_message(client, userdata, msg):
    topic = msg.topic
    payload = msg.payload.decode("utf-8", "ignore").strip()

    if topic.endswith("/alert"):
        print(f"{C_YELLOW}[{fmt_time()}] ALERT: {payload}{C_END}")
    elif topic.endswith("/control/buzzer"):
        print(f"{(C_RED if 'on' in payload else C_GRAY)}[{fmt_time()}] BUZZER: {payload.upper()}{C_END}")
    elif topic.endswith("/sensors/json"):
        try:
            data = json.loads(payload)
            t, h, l = data.get("t"), data.get("h"), data.get("l")
            print(f"{C_BLUE}[{fmt_time()}] SENSOR -> Temp: {t}°C | Hum: {h}% | Light: {l}{C_END}")
        except:
            print(f"{C_BLUE}[{fmt_time()}] SENSOR: {payload}{C_END}")
    else:
        print(f"{C_GRAY}[{fmt_time()}] {topic}: {payload}{C_END}")

# ==== MAIN ====
if __name__ == "__main__":
    print(f"{C_GRAY}Starting MQTT subscriber...{C_END}")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message

    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print(f"{C_RED}\n[{fmt_time()}] Subscriber stopped by user.{C_END}")