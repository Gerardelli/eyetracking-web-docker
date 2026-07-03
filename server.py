import cv2
import mediapipe as mp
import numpy as np
from sklearn.linear_model import RidgeCV
import asyncio
import base64
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import uvicorn

# Constantes de MediaPipe
LEFT_IRIS = [474, 475, 476, 477]
RIGHT_IRIS = [469, 470, 471, 472]
L_CORNER_LEFT, L_CORNER_RIGHT = 362, 263
R_CORNER_LEFT, R_CORNER_RIGHT = 33, 133
NOSE_TIP, FOREHEAD = 4, 10

def extract_features(landmarks, img_w, img_h):
    lm = landmarks.landmark
    def pt(idx): return np.array([lm[idx].x * img_w, lm[idx].y * img_h])
    
    li_center = np.mean([pt(i) for i in LEFT_IRIS], axis=0)
    ri_center = np.mean([pt(i) for i in RIGHT_IRIS], axis=0)
    le_left, le_right = pt(L_CORNER_LEFT), pt(L_CORNER_RIGHT)
    re_left, re_right = pt(R_CORNER_LEFT), pt(R_CORNER_RIGHT)
    
    le_w = np.linalg.norm(le_right - le_left) + 1e-6
    re_w = np.linalg.norm(re_right - re_left) + 1e-6
    le_center, re_center = (le_left + le_right) / 2, (re_left + re_right) / 2
    
    l_rx = (li_center[0] - le_left[0]) / le_w
    l_ry = (li_center[1] - le_center[1]) / le_w
    r_rx = (ri_center[0] - re_left[0]) / re_w
    r_ry = (ri_center[1] - re_center[1]) / re_w
    
    nose = pt(NOSE_TIP)
    eye_dist = np.linalg.norm(le_center - re_center) / img_w
    
    return np.array([l_rx, l_ry, r_rx, r_ry, nose[0]/img_w, nose[1]/img_h, eye_dist, (le_center[1] + re_center[1]) / 2 / img_h])

class GazeBackend:
    def __init__(self):
        # Eliminamos cv2.VideoCapture(). El hardware ahora lo gestiona el navegador.
        self.face_mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1, refine_landmarks=True,
            min_detection_confidence=0.5, min_tracking_confidence=0.5
        )
        
        self.calibrated = False
        self.calibrating = False
        self.calib_idx = 0
        self.calib_points = [(0.12, 0.12), (0.5, 0.12), (0.88, 0.12),
                             (0.12, 0.5),  (0.5, 0.5),  (0.88, 0.5),
                             (0.12, 0.88), (0.5, 0.88), (0.88, 0.88)]
        self.X_data, self.y_data = [], []
        self.current_collection = []
        self.model_x, self.model_y = None, None
        
        self.smooth_x, self.smooth_y = 0.5, 0.5
        self.SMOOTH_ALPHA = 0.25
        self.CALIB_FRAMES = 30
        self.collecting_point = False

    def process_frame(self, frame_bytes):
        # Decodificar el frame en memoria recibido desde el navegador
        nparr = np.frombuffer(frame_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame is None:
            return None, None
        
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(rgb)
        
        feats = None
        if results.multi_face_landmarks:
            feats = extract_features(results.multi_face_landmarks[0], w, h)
        
        return feats, (w, h)

    def train_models(self):
        X = np.array(self.X_data)
        y = np.array(self.y_data)
        alphas = [0.001, 0.01, 0.1, 1, 10, 100]
        self.model_x = RidgeCV(alphas=alphas).fit(X, y[:, 0])
        self.model_y = RidgeCV(alphas=alphas).fit(X, y[:, 1])
        self.calibrated = True
        self.calibrating = False

app = FastAPI()
gaze_tracker = GazeBackend()

@app.get("/")
async def get():
    with open("index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            
            if payload["action"] == "start_calibration":
                gaze_tracker.calibrating = True
                gaze_tracker.calib_idx = 0
                gaze_tracker.X_data, gaze_tracker.y_data = [], []
                gaze_tracker.collecting_point = False
                continue
            
            elif payload["action"] == "collect_point" and gaze_tracker.calibrating:
                gaze_tracker.collecting_point = True
                gaze_tracker.current_collection = []
                continue
                
            elif payload["action"] == "process_frame":
                # Extraer la imagen base64 y procesarla
                img_b64 = payload["image"].split(',')[1] 
                frame_bytes = base64.b64decode(img_b64)
                
                feats, dims = await asyncio.to_thread(gaze_tracker.process_frame, frame_bytes)
                
                response = {
                    "calibrating": gaze_tracker.calibrating,
                    "calibrated": gaze_tracker.calibrated,
                    "gaze": None,
                    "calib_point": None,
                    "collecting": gaze_tracker.collecting_point,
                    "progress": 0
                }

                if gaze_tracker.calibrating:
                    px, py = gaze_tracker.calib_points[gaze_tracker.calib_idx]
                    response["calib_point"] = [px, py]
                    
                    if gaze_tracker.collecting_point and feats is not None:
                        gaze_tracker.current_collection.append(feats)
                        response["progress"] = len(gaze_tracker.current_collection) / gaze_tracker.CALIB_FRAMES
                        
                        if len(gaze_tracker.current_collection) >= gaze_tracker.CALIB_FRAMES:
                            gaze_tracker.X_data.append(np.mean(gaze_tracker.current_collection, axis=0))
                            gaze_tracker.y_data.append([px, py])
                            gaze_tracker.calib_idx += 1
                            gaze_tracker.collecting_point = False
                            
                            if gaze_tracker.calib_idx >= len(gaze_tracker.calib_points):
                                gaze_tracker.train_models()
                
                elif gaze_tracker.calibrated and feats is not None:
                    gx = float(gaze_tracker.model_x.predict(feats.reshape(1, -1))[0])
                    gy = float(gaze_tracker.model_y.predict(feats.reshape(1, -1))[0])
                    
                    gaze_tracker.smooth_x = (gaze_tracker.SMOOTH_ALPHA * gx + (1 - gaze_tracker.SMOOTH_ALPHA) * gaze_tracker.smooth_x)
                    gaze_tracker.smooth_y = (gaze_tracker.SMOOTH_ALPHA * gy + (1 - gaze_tracker.SMOOTH_ALPHA) * gaze_tracker.smooth_y)
                    
                    response["gaze"] = [max(0, min(1, gaze_tracker.smooth_x)), max(0, min(1, gaze_tracker.smooth_y))]

                await websocket.send_text(json.dumps(response))
                
    except WebSocketDisconnect:
        print("Cliente desconectado de forma estándar.")
    except Exception as e:
        print(f"Error interno en el ciclo del WebSocket: {e}")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)