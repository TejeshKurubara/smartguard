import cv2
import time
import os
import threading
import traceback
from ultralytics import YOLO
from backend.alert    import play_alert
from backend.database import log_incident

MODEL_PATH = os.path.join(os.path.dirname(__file__), '..', 'models', 'yolov8n.pt')

_frame_lock    = threading.Lock()
_latest_frame  = None
_running       = False
_cap           = None
_camera_status = "initializing"
_detection_thread = None

def interruptible_sleep(seconds):
    start = time.time()
    while _running and (time.time() - start) < seconds:
        time.sleep(0.05)

def _save_screenshot(frame, incident_type):
    shots_dir = os.path.join(os.path.dirname(__file__), '..', 'static', 'screenshots')
    os.makedirs(shots_dir, exist_ok=True)
    filename = f"{incident_type.replace(' ','_')}_{int(time.time())}.jpg"
    path     = os.path.join(shots_dir, filename)
    cv2.imwrite(path, frame)
    return f"static/screenshots/{filename}"

SEVERITY = {
    "Fall Detected":   "High",
    "Fire Detected":   "High",
    "Restricted Area": "High",
    "No Helmet":       "Medium",
    "No Safety Vest":  "Medium",
    "Accident Detected": "High",
}

def calculate_iou(box1, box2):
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    
    if x1 >= x2 or y1 >= y2:
        return 0.0
    
    intersection = (x2 - x1) * (y2 - y1)
    area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
    area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
    
    union = area1 + area2 - intersection
    if union == 0:
        return 0.0
    return intersection / union

def _detection_loop(source=None):
    global _latest_frame, _running, _cap, _camera_status

    try:
        model = YOLO(MODEL_PATH)
    except Exception as e:
        traceback.print_exc()
        print(f"Failed to load YOLO model: {e}")
        _camera_status = "offline"
        _running = False
        return

    _last_logged = {}
    _person_history = {}

    while _running:
        try:
            if _cap is None or not _cap.isOpened():
                _camera_status = "initializing"
                
                if isinstance(source, str) and os.path.exists(source):
                    cap = cv2.VideoCapture(source)
                    if cap.isOpened():
                        _cap = cap
                        print(f"Video file opened successfully: {source}")
                        _camera_status = "online"
                    else:
                        print(f"Error: Could not open video file: {source}")
                        _camera_status = "offline"
                        _running = False
                        break
                else:
                    print(f"Error: Invalid or missing video source path: {source}")
                    _camera_status = "offline"
                    _running = False
                    break

            ret, frame = _cap.read()
            if not ret:
                _cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            incidents_this_frame = []
            vehicle_boxes = []
            results = model(frame, verbose=False)[0]

            for box in results.boxes:
                cls   = int(box.cls[0])
                label = model.names[cls]
                conf  = float(box.conf[0])

                x1, y1, x2, y2 = map(int, box.xyxy[0])
                w = x2 - x1
                h = y2 - y1
                area = w * h

                if label in ["car", "bus", "truck", "motorcycle"]:
                    if conf < 0.45: continue
                    vehicle_boxes.append((x1, y1, x2, y2))
                    color = (0, 165, 255)
                elif label in ["fire", "smoke"]:
                    if conf < 0.45: continue
                    incidents_this_frame.append("Fire Detected")
                    color = (0, 0, 220)
                elif label == "person":
                    if conf < 0.6: 
                        continue
                    if w > 500: 
                        continue
                    
                    cx = (x1 + x2) // 2
                    cy = (y1 + y2) // 2
                    
                    key = cx // 100
                    
                    if key not in _person_history:
                        _person_history[key] = {
                            'y_history': [],
                            'fall_frames': 0,
                            'last_area': area
                        }
                    
                    hist = _person_history[key]
                    
                    area_diff_ratio = abs(area - hist['last_area']) / (hist['last_area'] + 1e-5)
                    hist['last_area'] = area
                    
                    hist['y_history'].append(cy)
                    if len(hist['y_history']) > 10:
                        hist['y_history'].pop(0)

                    hist['y_history'].append(cy)
                    if len(hist['y_history']) > 10:
                        hist['y_history'].pop(0)

                    is_fall = False
                    aspect_ratio = w / (h + 1e-5)
                    
                    # Improved Fall Detection Logic:
                    # 1. Person is wider than they are tall (aspect ratio > 1.0) -> fallen on ground
                    # 2. OR person center dropped rapidly by 30+ pixels over 3-4 frames
                    rapid_drop = len(hist['y_history']) >= 4 and (cy - hist['y_history'][-4]) > 30
                    
                    if aspect_ratio > 1.0 or rapid_drop:
                        hist['fall_frames'] += 1
                    else:
                        # Decay slowly rather than instant reset to prevent flickering
                        hist['fall_frames'] = max(0, hist['fall_frames'] - 1)

                    if hist['fall_frames'] >= 5:
                        is_fall = True

                    if is_fall:
                        incidents_this_frame.append("Fall Detected")
                        color = (0, 0, 255)
                        cv2.putText(frame, "FALL DETECTED", (x1, y1 - 20),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
                    else:
                        color = (80, 200, 80)
                else:
                    if conf < 0.45: continue
                    color = (200, 200, 80)

                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, f"{label} {conf:.2f}",
                            (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

            for i in range(len(vehicle_boxes)):
                for j in range(i + 1, len(vehicle_boxes)):
                    iou = calculate_iou(vehicle_boxes[i], vehicle_boxes[j])
                    if iou > 0.3:
                        incidents_this_frame.append("Accident Detected")
                        cv2.putText(frame, "ACCIDENT DETECTED", (50, 50),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 3)

            now = time.time()
            for inc in set(incidents_this_frame):
                if now - _last_logged.get(inc, 0) > 15:
                    _last_logged[inc] = now
                    shot = _save_screenshot(frame, inc)
                    log_incident(inc, severity=SEVERITY.get(inc, "Medium"), screenshot=shot)
                    play_alert(inc)

            cv2.putText(frame, "SmartGuard Live", (10, frame.shape[0] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)

            with _frame_lock:
                _latest_frame = frame.copy()

        except Exception as e:
            traceback.print_exc()
            print(f"Detection loop crashed: {e}. Restarting in 2 seconds...")
            _camera_status = "offline"
            interruptible_sleep(2)

    if _cap is not None:
        _cap.release()
        _cap = None
        _camera_status = "offline"

def get_latest_frame():
    with _frame_lock:
        return _latest_frame.copy() if _latest_frame is not None else None

def start_detection(source=None):
    global _running, _detection_thread
    if _running:
        return
    _running = True
    _detection_thread = threading.Thread(target=_detection_loop, args=(source,), daemon=True)
    _detection_thread.start()

def stop_detection():
    global _running, _detection_thread
    _running = False
    if _detection_thread is not None:
        _detection_thread.join(timeout=3.0)
        _detection_thread = None