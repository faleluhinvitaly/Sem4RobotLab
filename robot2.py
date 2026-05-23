import RPi.GPIO as GPIO
import socket
import time

ENA = 6
IN1 = 12
IN2 = 13
IN3 = 20
IN4 = 21
ENB = 26

def init_motors():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    for pin in [ENA, IN1, IN2, IN3, IN4, ENB]:
        GPIO.setup(pin, GPIO.OUT)
        GPIO.output(pin, 0)
    
    #!!!!!!
    GPIO.output(ENA, 1)
    GPIO.output(ENB, 1)

def move_robot(direction):
    if direction == "stop":
        GPIO.output(IN1, 0)
        GPIO.output(IN2, 0)
        GPIO.output(IN3, 0)
        GPIO.output(IN4, 0)
    elif direction == "forward":
        GPIO.output(IN1, 1)
        GPIO.output(IN2, 0)
        GPIO.output(IN3, 0)
        GPIO.output(IN4, 1)
    elif direction == "backward":
        GPIO.output(IN1, 0)
        GPIO.output(IN2, 1)
        GPIO.output(IN3, 1)
        GPIO.output(IN4, 0)
    elif direction == "left":
        GPIO.output(IN1, 0)
        GPIO.output(IN2, 1)
        GPIO.output(IN3, 0)
        GPIO.output(IN4, 1)
    elif direction == "right":
        GPIO.output(IN1, 1)
        GPIO.output(IN2, 0)
        GPIO.output(IN3, 1)
        GPIO.output(IN4, 0)

# Настройка сети
udp_ip = "0.0.0.0"
udp_port = 5005
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((udp_ip, udp_port))
sock.setblocking(False)

init_motors()
print(f"Робот запущен. Порт: {udp_port}")

current_cmd = "stop"
last_time = time.time()

try:
    while True:
        try:
            while True:
                msg, addr = sock.recvfrom(1024)
                text = msg.decode('utf-8').strip()
                
                if text in ["stop", "forward", "backward", "left", "right"]:
                    current_cmd = text
                    last_time = time.time()
                    print("Команда:", current_cmd)
        except BlockingIOError:
            pass

        # Таймаут связи
        if (time.time() - last_time) > 1.0:
            if current_cmd != "stop":
                print("Связь потеряна, остановка.")
                current_cmd = "stop"

        move_robot(current_cmd)
        time.sleep(0.05)

except KeyboardInterrupt:
    print("\nВыход...")
except Exception as e:
    print("\nОшибка:", e)
finally:
    move_robot("stop")
    GPIO.output(ENA, 0)
    GPIO.output(ENB, 0)
    GPIO.cleanup()
    sock.close()
    print("Готово.")