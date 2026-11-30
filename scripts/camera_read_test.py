import cv2
import time

cap = cv2.VideoCapture(0, cv2.CAP_V4L2)

# MJPG 포맷 지정
cap.set(
    cv2.CAP_PROP_FOURCC,
    cv2.VideoWriter_fourcc(*"MJPG")
)

# 해상도 및 FPS 설정
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
cap.set(cv2.CAP_PROP_FPS, 10)

print("Camera opened:", cap.isOpened())

print("Width:", cap.get(cv2.CAP_PROP_FRAME_WIDTH))
print("Height:", cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
print("FPS:", cap.get(cv2.CAP_PROP_FPS))

count = 0
start = time.time()

while count < 30:
    ret, frame = cap.read()

    if not ret:
        print("Frame receive failed")
        break

    count += 1

    print(f"Frame {count}: {frame.shape}")

    cv2.imshow("LifeCam Test", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

elapsed = time.time() - start

print(f"Received frames: {count}")
print(f"Elapsed time: {elapsed:.2f}s")
print(f"Average FPS: {count / elapsed:.2f}")

cap.release()
cv2.destroyAllWindows()
