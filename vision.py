"""Camera and MediaPipe worker. Only the most recent result is retained."""
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Thread
from time import monotonic
from queue import SimpleQueue, Empty
from framerate import FramePriority

MODEL = Path(__file__).resolve().parent / "model/hand_landmarker.task"


@dataclass
class Frame:
    at: float
    rgb: object
    points: tuple
    fps: float


def landmarker():
    from mediapipe.tasks.python import vision, BaseOptions
    options = vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL), delegate=BaseOptions.Delegate.CPU),
        running_mode=vision.RunningMode.VIDEO, num_hands=1,
        min_hand_detection_confidence=.60, min_hand_presence_confidence=.60,
        min_tracking_confidence=.55)
    return vision.HandLandmarker.create_from_options(options)


def detect(model, rgb, ms):
    import mediapipe as mp
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = model.detect_for_video(image, ms)
    if not result.hand_landmarks:
        return ()
    return tuple((lm.x, lm.y, lm.z) for lm in result.hand_landmarks[0])


def camera(index):
    import cv2
    cap = cv2.VideoCapture(index, cv2.CAP_V4L2)
    if not cap.isOpened():
        cap.release()
        raise RuntimeError("Kamera açılamadı. Kamerayı kullanan diğer uygulamaları kapatıp tekrar dene.")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


class Stream(Thread):
    def __init__(self, index):
        super().__init__(daemon=True)
        self.index = index
        self.fixed_fps = True
        self.can_adjust = False
        self.stop = Event()
        self._frames = SimpleQueue()
        self.error = None

    def read(self):
        try:
            return self._frames.get_nowait()
        except Empty:
            return None

    def run(self):
        import traceback
        try:
            import cv2
            cv2.setNumThreads(1)
            with landmarker() as model:
                if self.stop.is_set():
                    return
                cap = camera(self.index)
                priority = FramePriority(self.index)
                try:
                    last_ms = -1
                    prev = fps = 0.
                    while not self.stop.is_set():
                        priority.set_fixed(self.fixed_fps)
                        self.can_adjust = priority.device is not None
                        ok, bgr = cap.read()
                        at = monotonic()
                        if not ok or bgr is None:
                            raise RuntimeError("Kameradan görüntü alınamadı. Kamerayı kontrol et.")
                        rgb = cv2.cvtColor(cv2.flip(bgr, 1), cv2.COLOR_BGR2RGB)
                        last_ms = max(last_ms+1, int(at*1000))
                        points = detect(model, rgb, last_ms)
                        if prev:
                            sample = min(60., 1/max(.001, at-prev))
                            fps = .88*fps+.12*sample if fps else sample
                        prev = at
                        self.read()
                        self._frames.put(Frame(at, rgb, points, fps))
                finally:
                    priority.close()
                    cap.release()
        except Exception as e:
            traceback.print_exc()
            self.error = str(e) if isinstance(e, RuntimeError) and "Kamera" in str(e) else (
                "El modeli başlatılamadı. Kurulumu ve model dosyasını kontrol et.")
