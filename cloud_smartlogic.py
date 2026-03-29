import paho.mqtt.client as mqtt, json, time, os

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
BASE = os.getenv("TOPIC_BASE", "ifn649/proj_1")

TOPIC_IN  = f"{BASE}/sensors/all"
CTRL_BUZZ = f"{BASE}/control/buzzer"
CTRL_MUTE = f"{BASE}/control/mute_sec"
CTRL_LED  = f"{BASE}/control/led"

# Thresholds
humid_high = 75
temp_high  = 28
light_low  = 100

# State tracking
humTemp_dur = 0
light_dur = 0
mute_active = False
mute_timer = 0

def on_message(client, userdata, msg):
    global hum_dur, light_dur, mute_active, mute_timer
    data = json.loads(msg.payload.decode("utf-8"))
    t, h, l = data.get("t"), data.get("h"), data.get("l")

    print(f"[DATA] T={t:.1f}°C H={h:.1f}% L={l}")

    # --- Light Monitoring ---
    if l < light_low:
        light_dur += 1
        if light_dur >= 3:  # 6s at 2 s sampling
            print("[ALERT] Low lighting detected → LED ON")
            client.publish(CTRL_LED, "on")       
            light_dur = 0
    else:
        if light_dur != 0:
            print("[INFO] Lighting restored → LED OFF")
            client.publish(CTRL_LED, "off")      
        light_dur = 0

    # --- Shower Detection ---
    if h > humid_high and t > temp_high:
        humTemp_dur += 1
    elif h > humid_high and t < temp_high:
        hum_dur +=1
    else:
        humTemp_dur = 0
        hum_dur = 0

    # --- Smart logic for buzzer ---
    if t > 40:
        print("[ALERT] CRITICAL TEMP → Buzzer ON")
        client.publish(CTRL_BUZZ, "on")
    elif humTemp_dur > 10 and not mute_active:
        print("[INFO] Shower detected → Muting buzzer 5 min")
        client.publish(CTRL_MUTE, "30")         
        mute_active = True
        mute_timer = time.time()
    elif hum_dur >= 3 and not mute_active:
        print("[ALERT] CRITICAL Humidity → Buzzer ON")
        client.publish(CTRL_BUZZ, "on")
        hum_dur = 0
    elif mute_active and time.time() - mute_timer > 30:
        mute_active = False
        print("[INFO] Mute expired → Resuming normal buzzer control")

def main():
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.connect(MQTT_HOST, 1883, 60)
    c.on_message = on_message                   
    c.subscribe(TOPIC_IN)
    print("[Cloud] Smart logic active. Waiting for data...")
    c.loop_forever()

if __name__ == "__main__":
    main()