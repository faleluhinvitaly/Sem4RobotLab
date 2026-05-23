import cv2
import socket
import math
import time

# --- НАСТРОЙКИ ---
ROBOT_IP = "192.168.1.102"
ROBOT_PORT = 5005
CAMERA_ID = 1

QR_TARGET = "coffee"     
QR_BACK = "robotA"       
QR_FRONT = "robotB"      

MAX_ANGLE = 15.0    
MIN_DIST = 50.0    

WORK_TIME = 0.10         
PAUSE_TIME = 0.55   

SEND_RATE = 20          
CACHE_TIME = 1.5         

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
last_sent = ""

def send_to_robot(cmd):
    global last_sent
    sock.sendto(cmd.encode(), (ROBOT_IP, ROBOT_PORT))
    if cmd != last_sent:
        print(f"--> {cmd}")
        last_sent = cmd

def get_center(points):
    x_sum = 0
    y_sum = 0
    for p in points:
        x_sum += p[0]
        y_sum += p[1]
    return (x_sum / len(points), y_sum / len(points))

def calculate_route(p_back, p_front, p_target):
    # Центр робота
    cx = (p_back[0] + p_front[0]) / 2
    cy = (p_back[1] + p_front[1]) / 2

    # Направление робота
    rx = p_front[0] - p_back[0]
    ry = p_front[1] - p_back[1]

    # Направление к цели
    tx = p_target[0] - cx
    ty = p_target[1] - cy

    # Разница углов
    angle = math.atan2(ty, tx) - math.atan2(ry, rx)
    
    while angle > math.pi: 
        angle -= 2 * math.pi
    while angle < -math.pi: 
        angle += 2 * math.pi

    dist = math.sqrt(tx**2 + ty**2)
    return math.degrees(angle), dist

def main():
    cap = cv2.VideoCapture(CAMERA_ID)
    cap.set(3, 1280)
    cap.set(4, 720)
    detector = cv2.QRCodeDetector()
    last_send_time = 0.0
    auto_mode = False 

    qr_cache = {
        QR_TARGET: [None, 0.0],
        QR_BACK: [None, 0.0],
        QR_FRONT: [None, 0.0]
    }

    pulse_step = "wait"
    action_timer = 0.0
    current_cmd = "stop"
    nav_state = "idle"

    print("Управление: A - авто, ПРОБЕЛ - шаг, S - стоп, Q - выход")

    while True:
        ret, frame = cap.read()
        if not ret: 
            continue

        res, texts, points, _ = detector.detectAndDecodeMulti(frame)
        if res and points is not None:
            for i in range(len(texts)):
                val = texts[i].strip()
                if val in qr_cache:
                    qr_cache[val][0] = get_center(points[i])
                    qr_cache[val][1] = time.time()

        now = time.time()
        
        def get_pos(name):
            if qr_cache[name][0] is not None and (now - qr_cache[name][1]) < CACHE_TIME:
                return qr_cache[name][0]
            return None
        
        target = get_pos(QR_TARGET)
        back = get_pos(QR_BACK)
        front = get_pos(QR_FRONT)

        all_visible = (target is not None and back is not None and front is not None)
        angle = 0.0
        dist = 0.0

        if all_visible:
            angle, dist = calculate_route(back, front, target)

        # Логика навигации
        if auto_mode and nav_state != "arrived" and all_visible:
            if pulse_step == "wait":
                if dist < MIN_DIST:
                    if nav_state != "arrived":
                        print("ЦЕЛЬ ДОСТИГНУТА!")
                        nav_state = "arrived"
                    cmd_to_do = "stop"
                elif abs(angle) > MAX_ANGLE:
                    nav_state = "rotate"
                    cmd_to_do = "right" if angle > 0 else "left"
                else:
                    nav_state = "drive"
                    cmd_to_do = "forward"

                if cmd_to_do == "stop":
                    current_cmd = "stop"
                else:
                    pulse_step = "act"
                    action_timer = now + WORK_TIME
                    current_cmd = cmd_to_do

            elif pulse_step == "act":
                if now >= action_timer:
                    pulse_step = "pause"
                    action_timer = now + PAUSE_TIME
                    current_cmd = "stop"

            elif pulse_step == "pause":
                if now >= action_timer:
                    pulse_step = "wait"
                    current_cmd = "stop"
        else:
            current_cmd = "stop"
            pulse_step = "wait"
            if auto_mode and all_visible:
                 if dist < MIN_DIST: 
                     nav_state = "arrived"

        # Отправка команд
        if (now - last_send_time) >= (1.0 / SEND_RATE):
            last_send_time = now
            send_to_robot(current_cmd)

        #Отрисовка на экране
        if all_visible:
            cx = int((back[0] + front[0]) / 2)
            cy = int((back[1] + front[1]) / 2)
            
            # Линия робота
            cv2.line(frame, (int(back[0]), int(back[1])), (int(front[0]), int(front[1])), (0, 255, 0), 2)
            cv2.line(frame, (cx, cy), (int(target[0]), int(target[1])), (255, 0, 0), 2)
            
            cv2.putText(frame, f"Angle: {angle:.1f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
            cv2.putText(frame, f"Dist: {dist:.0f}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        else:
            cv2.putText(frame, "QR ne naideny", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

        cv2.putText(frame, f"State: {nav_state} | Step: {pulse_step}", (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)
        
        if nav_state == "arrived":
            cv2.putText(frame, "FINISH", (500, 350), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 255, 0), 4)

        cv2.imshow("Nav", frame)

        # Обработка кнопок
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or key == ord('Q'): 
            break
        elif key == ord('a') or key == ord('A'):
            auto_mode = True
            print("Включен АВТО режим")
        elif key == ord('s') or key == ord('S'):
            auto_mode = False
            nav_state = "idle"
            pulse_step = "wait"
            send_to_robot("stop")
            print("Остановлено")
        elif key == ord(' '):
            if all_visible and nav_state != "arrived":
                if abs(angle) > MAX_ANGLE:
                    c = "right" if angle > 0 else "left"
                else:
                    c = "forward"
                send_to_robot(c)
                time.sleep(0.3)
                send_to_robot("stop")

    send_to_robot("stop")
    cap.release()
    cv2.destroyAllWindows()
    sock.close()

if __name__ == "__main__":
    main()