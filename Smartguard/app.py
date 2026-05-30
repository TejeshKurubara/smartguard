import cv2
import os
import numpy as np
from flask import Flask, render_template, Response, jsonify, request
from werkzeug.utils import secure_filename
from backend.database import init_db, get_incidents, get_stats
from backend.report   import generate_pdf_report

app = Flask(__name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

init_db()



@app.route("/")
def index():
    return render_template("dashboard.html")

@app.route("/video_feed")
def video_feed():
    from backend.detect import get_latest_frame
    def generate():
        import time
        while True:
            frame = get_latest_frame()
            if frame is None:
                # Show a waiting frame and sleep to prevent pinning CPU
                time.sleep(0.1)
                blank = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(blank, "No video uploaded...", (150, 240),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 0), 2)
                _, buf = cv2.imencode(".jpg", blank)
            else:
                _, buf = cv2.imencode(".jpg", frame,
                                      [cv2.IMWRITE_JPEG_QUALITY, 75])
            yield (b"--frame\r\n"
                   b"Content-Type: image/jpeg\r\n\r\n" +
                   buf.tobytes() + b"\r\n")
    return Response(generate(),
                    mimetype="multipart/x-mixed-replace; boundary=frame")

@app.route("/api/incidents")
def api_incidents():
    return jsonify(get_incidents(limit=20))

@app.route("/api/stats")
def api_stats():
    return jsonify(get_stats())

@app.route("/api/report", methods=["POST"])
def api_report():
    try:
        filename = generate_pdf_report()
        return jsonify({"url": f"/static/reports/{filename}",
                        "filename": filename})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/upload_video", methods=["POST"])
def api_upload_video():
    if 'video' not in request.files:
        return jsonify({"error": "No video file part"}), 400
    
    file = request.files['video']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    if file:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        from backend.detect import stop_detection, start_detection
        stop_detection()
        
        import time
        time.sleep(1.0)
        
        start_detection(source=filepath)
        
        return jsonify({"message": "Video uploaded and detection started successfully", "filename": filename})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)