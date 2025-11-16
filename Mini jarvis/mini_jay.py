import os
import asyncio
import edge_tts
import pygame
import speech_recognition as sr
import webbrowser
import threading
import tkinter as tk
import time
import random
from ctypes import POINTER, cast
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume, EDataFlow, ERole
import datetime
import paho.mqtt.client as mqtt 

# --- MQTT CONFIGURATION ---
MQTT_BROKER = "test.mosquitto.org"
MQTT_PORT = 1883
MQTT_TOPIC = "mini_jay/commands"


mqtt_client = mqtt.Client(client_id="MiniJayClient", callback_api_version=1)

try:
    mqtt_client.connect(MQTT_BROKER, MQTT_PORT)
    mqtt_client.loop_start()
    MQTT_ENABLED = True
    print("MQTT connected.")
except Exception as e:
    print(f"MQTT connection failed: {e}")
    MQTT_ENABLED = False

# --- ฟังก์ชันส่งข้อความ ---
def send_mqtt_message(message):
    if MQTT_ENABLED:
        try:
            mqtt_client.publish(MQTT_TOPIC, message)
            print(f"Sent MQTT message: {message}")
        except Exception as e:
            print(f"Error sending MQTT message: {e}")



WAKE_WORD = "jay"
TTS_FILE = "reply.mp3"

pygame.init()

#พี่เเชท ---------------------------------------------------
# --- Tkinter GUI ---
root = tk.Tk()
root.title("Mini Jay Assistant")
root.geometry("500x200")
root.configure(bg="#35354a")  # Dark background

# --- Frames ---
top_frame = tk.Frame(root, bg="#2e2e3f")
top_frame.pack(pady=20, padx=20, fill="x")

status_label = tk.Label(
    top_frame, text="Jarvis offline",
    font=("Nunito Sans", 22, "bold"),
    fg="#00ffcc", bg="#2e2e3f"
)
status_label.pack(pady=10)

anim_frame = tk.Frame(root, bg="#1e1e2f")
anim_frame.pack(pady=10, fill="x")

# -- Animation Canvas
CANVAS_WIDTH = 280
CANVAS_HEIGHT = 80
indicator_canvas = tk.Canvas(
    anim_frame, width=CANVAS_WIDTH, height=CANVAS_HEIGHT,
    bg="#1e1e2f", highlightthickness=0
)
indicator_canvas.pack()

NUM_BARS = 12
BAR_WIDTH = 15
BAR_SPACING = 5
START_X = 20
BARS = []
CENTER_Y = CANVAS_HEIGHT // 2
MAX_HEIGHT = 20

# สร้าง bars
for i in range(NUM_BARS):
    x1 = START_X + i * (BAR_WIDTH + BAR_SPACING)
    x2 = x1 + BAR_WIDTH
    bar = indicator_canvas.create_rectangle(
        x1, CENTER_Y, x2, CENTER_Y,
        fill="#c1c1ff", outline="#c1c1ff"
    )
    BARS.append(bar)

#Status
CURRENT_STATUS = "Jarvis offline"

def update_status(text):
    global CURRENT_STATUS
    CURRENT_STATUS = text
    status_label.config(text=text)
    root.update_idletasks()

#Animate Wave
def animate_wave():
    offset = [0] * NUM_BARS
    while True:
        try:
            if CURRENT_STATUS == "Thinking...":
            
                for i in range(NUM_BARS - 1):
                    offset[i] = offset[i + 1]
                offset[-1] = random.randint(-MAX_HEIGHT, MAX_HEIGHT)

              
                for i, bar in enumerate(BARS):
                    y1 = CENTER_Y - offset[i]
                    y2 = CENTER_Y + offset[i]
                    coords = indicator_canvas.coords(bar)
                    indicator_canvas.coords(bar, coords[0], y1, coords[2], y2)
                    indicator_canvas.itemconfig(bar, fill="#5b8def", outline="#5b8def")
            else:
                
                for bar in BARS:
                    coords = indicator_canvas.coords(bar)
                    indicator_canvas.coords(bar, coords[0], CENTER_Y, coords[2], CENTER_Y)
                    indicator_canvas.itemconfig(bar, fill="#c1c1ff", outline="#c1c1ff")
            
            # ใช้ root.after เพื่อให้ทำงานใน Main Thread ของ Tkinter (ดีกว่า Thread.sleep)
            root.after(0, lambda: indicator_canvas.update()) 
            time.sleep(0.05)
        except Exception:
            break

threading.Thread(target=animate_wave, daemon=True).start()

#พี่เเชท ---------------------------------------------------

# --- TTS ---
async def tts_to_mp3(text, filename=TTS_FILE):
    
    communicate = edge_tts.Communicate(text, "en-US-JennyNeural")
    await communicate.save(filename)

def play_tts(text):
    update_status("Thinking...")
    loop = asyncio.new_event_loop()
    loop.run_until_complete(tts_to_mp3(text))
    loop.close()
    if os.path.exists(TTS_FILE):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            sound = pygame.mixer.Sound(TTS_FILE)
            channel = sound.play()
            while channel.get_busy():
                pygame.time.Clock().tick(10) 
        except pygame.error as e:
            print(f"Pygame audio error: {e}")
        finally:
            try: os.remove(TTS_FILE)
            except PermissionError: pass

#Speak
def listen_for_command():
    r = sr.Recognizer()
    with sr.Microphone() as source:
        update_status("Listening for command...")
        r.adjust_for_ambient_noise(source, duration=0.5)
        try:         
            audio = r.listen(source, timeout=3) 
            command = r.recognize_google(audio)
            update_status(f"You said: {command}")
            print(f"You said: {command}")
            return command.lower()
        except sr.UnknownValueError:
            play_tts("Sorry, I didn't understand.")
            return ""
        except sr.WaitTimeoutError:
            return "" 
        except sr.RequestError:
            play_tts("Network error.")
            return ""

def listen_for_wake_word(wake_word=WAKE_WORD):
    r = sr.Recognizer()
    with sr.Microphone() as source:
        update_status(f"Waiting for '{wake_word}'...")
        r.adjust_for_ambient_noise(source, duration=0.3) 
        while True:
            try:              
                audio = r.listen(source, timeout=2, phrase_time_limit=2) 
                wake_attempt = r.recognize_google(audio).lower()
                if wake_word in wake_attempt:
                    print(f"WAKE WORD DETECTED: {wake_attempt}")
                    play_tts("Yes?")
                    return True
            except (sr.UnknownValueError, sr.WaitTimeoutError):
                update_status(f"Waiting for '{wake_word}'...")
                continue
            except sr.RequestError:
                update_status("Network error, waiting...")
                time.sleep(2)
                continue
            except Exception:
                return False

#Volume มันเป็นไรรรรรรรรร งงงโว้ยย
try:
    default_device = AudioUtilities.GetDefaultAudioEndpoint(EDataFlow.eRender, ERole.eConsole)
    interface = default_device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    volume = cast(interface, POINTER(IAudioEndpointVolume))
    def get_volume(): return int(volume.GetMasterVolumeLevelScalar()*100)
    def set_volume(level):
        level = max(0, min(level, 100))/100
        volume.SetMasterVolumeLevelScalar(level, None)
    def increase_volume(step=10): set_volume(get_volume()+step)
    def decrease_volume(step=10): set_volume(get_volume()-step)
except:
    def get_volume(): return 50
    def set_volume(level): pass
    def increase_volume(step=10): update_status("Volume unavailable")
    def decrease_volume(step=10): update_status("Volume unavailable")


def play_music(file_path, loop=True):
    if os.path.exists(file_path):
        pygame.mixer.music.load(file_path)
        pygame.mixer.music.play(-1 if loop else 0)
    else: play_tts("Music file not found")
def stop_music(): pygame.mixer.music.stop()

def google_search(query):
    play_tts(f"Searching Google for {query}")
    webbrowser.open(f"https://www.google.com/search?q={query}")

def set_reminder(seconds, message):
    play_tts(f"Okay, I will remind you about {message} in {seconds} seconds.")
    threading.Timer(seconds, lambda: play_tts(f"Reminder: {message}")).start()

#Command ----------------
def process_command(command):
    if "hi" in command or "hello" in command:
        play_tts("Hello! I am Mini Jay, may I help you today?")
    
    elif "youtube" in command:
        play_tts("Opening YouTube")
        send_mqtt_message("opening yt")
        webbrowser.open("https://www.youtube.com")
    elif "notion" in command:
        play_tts("Opening Notion")
        webbrowser.open("https://www.notion.so")
    
    elif "turn on the light" in command:
        play_tts("Turning on the light")
        send_mqtt_message("light_on")
    elif "turn off the light" in command:
        play_tts("Turning off the light")
        send_mqtt_message("light_off")
    
    elif "play music" in command:
        play_tts("Playing music")
        play_music(r"F:\Project\Mini jarvis\NGdream01.mp3") 
    elif "stop music" in command:
        play_tts("Stopping music")
        stop_music()
    elif "volume up" in command or "turn up volume" in command:
        play_tts(f"Increasing volume to {min(get_volume()+10,100)}%")
        increase_volume(10)
    elif "volume down" in command or "turn down volume" in command:
        play_tts(f"Decreasing volume to {max(get_volume()-10,0)}%")
        decrease_volume(10)
    
    elif "time" in command or "what time" in command:
        now = datetime.datetime.now()
        current_time = now.strftime("%I:%M %p") 
        play_tts(f"The time is {current_time}")
    
    elif "tell me a joke" in command:
        jokes = ["Why don't scientists trust atoms? Because they make up everything!", "What do you call a fish with no eyes? Fsh."]
        play_tts(random.choice(jokes))
    
    elif "who are you" in command:
        play_tts("I am Mini Jay, your personal assistant, ready to assist.")
    
    elif "set a reminder" in command:
        set_reminder(10, "check the schedule") 
    
    elif "search for" in command:
        query = command.split("search for", 1)[1].strip()
        google_search(query)
    
    elif "exit" in command or "quit" in command or "close yourself" in command or "good bye" in command:
        play_tts("Goodbye!")
        send_mqtt_message("stop_working")
        stop_music()
        mqtt_client.loop_stop() 
        root.destroy()
        return False
        
    elif len(command.split()) > 2: 
        play_tts("I can't perform that action, but I will search for it for you.")
        google_search(command)
        
    else:
        play_tts("Sorry, I can't do that.")
        
    return True

#main
INACTIVITY_TIMEOUT = 3 
command_buffer = []

def jarvis_loop():
    play_tts("Hi! Jay here, ready to assist.")
    send_mqtt_message("start_up")
    while True:
        if listen_for_wake_word():
            last_call_time = time.time()
            while True:
                cmd = listen_for_command()
                if cmd:
                    if not process_command(cmd):
                         return
                    last_call_time = time.time()
                
                if time.time() - last_call_time > INACTIVITY_TIMEOUT:
                    play_tts("Call me if you need me.")
                    break
        else:
            break

threading.Thread(target=jarvis_loop, daemon=True).start()
root.mainloop()