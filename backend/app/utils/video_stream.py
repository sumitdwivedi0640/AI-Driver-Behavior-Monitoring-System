import cv2


class VideoCaptureSource:
    def __init__(self, source=0):
        self.cap = cv2.VideoCapture(source)

        if not self.cap.isOpened():
            raise RuntimeError("❌ Cannot open camera")

    def frames(self):
        while True:
            success, frame = self.cap.read()
            if not success:
                continue

            # Resize for performance
            frame = cv2.resize(frame, (640, 480))

            # Encode frame to JPEG
            ret, buffer = cv2.imencode(".jpg", frame)
            if not ret:
                continue

            yield buffer.tobytes()
