import cv2
import time
import mediapipe as mp

from pathlib import Path
from ultralytics import YOLO


# ============================================================
# 1. 기본 설정
# ============================================================

CAMERA_ID = 0

FRAME_WIDTH = 320
FRAME_HEIGHT = 240
CAMERA_FPS = 10

YOLO_MODEL = "yolov8n.pt"
YOLO_IMAGE_SIZE = 320
YOLO_CONFIDENCE = 0.35

# 검지 끝이 동일 객체를 가리키는 시간
SELECTION_HOLD_SECONDS = 1.0

# YOLO 검출 실패 시 이전 Bounding Box 유지 시간
BBOX_HOLD_SECONDS = 2.0

# 동일 객체 판단 시 중심점 간 최대 거리
OBJECT_DISTANCE_THRESHOLD = 40

HAND_MODEL = (
    Path(__file__).resolve().parent.parent
    / "models"
    / "hand_landmarker.task"
)


# ============================================================
# 2. MediaPipe 손 랜드마크 연결 정보
# ============================================================

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]


# ============================================================
# 3. 카메라 초기화
# ============================================================

def open_camera():

    camera = cv2.VideoCapture(CAMERA_ID, cv2.CAP_V4L2)

    camera.set(
        cv2.CAP_PROP_FOURCC,
        cv2.VideoWriter_fourcc(*"MJPG")
    )

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
    camera.set(cv2.CAP_PROP_FPS, CAMERA_FPS)

    if not camera.isOpened():
        raise RuntimeError("카메라를 열 수 없습니다.")

    return camera


# ============================================================
# 4. YOLO 객체 검출
# ============================================================

def detect_objects(model, frame):

    results = model.predict(
        frame,
        imgsz=YOLO_IMAGE_SIZE,
        conf=YOLO_CONFIDENCE,
        device="cpu",
        verbose=False
    )

    detections = []

    for result in results:

        for box in result.boxes:

            class_id = int(box.cls[0])
            class_name = model.names[class_id]

            # 사람은 검출 대상에서 제외
            if class_name == "person":
                continue

            confidence = float(box.conf[0])

            x1, y1, x2, y2 = map(
                int,
                box.xyxy[0].tolist()
            )

            detections.append({
                "name": class_name,
                "confidence": confidence,
                "bbox": (x1, y1, x2, y2)
            })

    return detections


# ============================================================
# 5. MediaPipe 손 검출
# ============================================================

def detect_hands(hand_detector, frame, timestamp_ms):

    rgb_frame = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2RGB
    )

    mp_image = mp.Image(
        image_format=mp.ImageFormat.SRGB,
        data=rgb_frame
    )

    results = hand_detector.detect_for_video(
        mp_image,
        timestamp_ms
    )

    return results


# ============================================================
# 6. 손 랜드마크 및 검지 끝 좌표 표시
# ============================================================

def draw_hands(frame, hand_results):

    height, width, _ = frame.shape

    fingertip_positions = []

    if not hand_results.hand_landmarks:
        return fingertip_positions

    for hand_landmarks in hand_results.hand_landmarks:

        points = []

        for landmark in hand_landmarks:

            x = int(landmark.x * width)
            y = int(landmark.y * height)

            points.append((x, y))

        # 손가락 연결선 표시
        for start_idx, end_idx in HAND_CONNECTIONS:

            start_point = points[start_idx]
            end_point = points[end_idx]

            cv2.line(
                frame,
                start_point,
                end_point,
                (255, 255, 0),
                2
            )

        # 랜드마크 표시
        for point in points:

            cv2.circle(
                frame,
                point,
                3,
                (0, 255, 255),
                -1
            )

        # 검지 끝: Landmark 8
        fingertip = points[8]

        fingertip_positions.append(fingertip)

        cv2.circle(
            frame,
            fingertip,
            7,
            (0, 0, 255),
            -1
        )

        cv2.putText(
            frame,
            "INDEX",
            (fingertip[0] + 5, fingertip[1] - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.4,
            (0, 0, 255),
            1
        )

    return fingertip_positions


# ============================================================
# 7. 동일 객체 판단
# ============================================================

def is_same_object(object_a, object_b):

    if object_a["name"] != object_b["name"]:
        return False

    ax1, ay1, ax2, ay2 = object_a["bbox"]
    bx1, by1, bx2, by2 = object_b["bbox"]

    center_ax = (ax1 + ax2) // 2
    center_ay = (ay1 + ay2) // 2

    center_bx = (bx1 + bx2) // 2
    center_by = (by1 + by2) // 2

    distance = (
        (center_ax - center_bx) ** 2
        + (center_ay - center_by) ** 2
    ) ** 0.5

    return distance <= OBJECT_DISTANCE_THRESHOLD


# ============================================================
# 8. Bounding Box 유지 및 객체 추적
# ============================================================

def update_object_tracking(
    detections,
    previous_objects,
    current_time
):

    updated_objects = []

    matched_previous_indices = set()

    # 현재 검출된 객체를 이전 객체와 비교
    for detection in detections:

        matched_index = None
        min_distance = float("inf")

        dx1, dy1, dx2, dy2 = detection["bbox"]

        detection_center = (
            (dx1 + dx2) // 2,
            (dy1 + dy2) // 2
        )

        for index, previous in enumerate(previous_objects):

            if index in matched_previous_indices:
                continue

            if previous["name"] != detection["name"]:
                continue

            px1, py1, px2, py2 = previous["bbox"]

            previous_center = (
                (px1 + px2) // 2,
                (py1 + py2) // 2
            )

            distance = (
                (detection_center[0] - previous_center[0]) ** 2
                + (detection_center[1] - previous_center[1]) ** 2
            ) ** 0.5

            if distance <= OBJECT_DISTANCE_THRESHOLD:
                if distance < min_distance:
                    min_distance = distance
                    matched_index = index

        # 기존 객체와 매칭된 경우
        if matched_index is not None:

            matched_previous_indices.add(matched_index)

        # 현재 검출 정보를 기준으로 갱신
        updated_objects.append({
            "name": detection["name"],
            "confidence": detection["confidence"],
            "bbox": detection["bbox"],
            "last_seen": current_time,
            "is_stale": False
        })

    # 현재 검출되지 않은 기존 객체는 최대 2초 유지
    for index, previous in enumerate(previous_objects):

        if index in matched_previous_indices:
            continue

        elapsed = current_time - previous["last_seen"]

        if elapsed <= BBOX_HOLD_SECONDS:

            updated_objects.append({
                "name": previous["name"],
                "confidence": previous["confidence"],
                "bbox": previous["bbox"],
                "last_seen": previous["last_seen"],
                "is_stale": True
            })

    return updated_objects


# ============================================================
# 9. 검지 끝이 객체 Bounding Box 안에 있는지 확인
# ============================================================

def select_object(detections, fingertip_positions):

    for detection in detections:

        x1, y1, x2, y2 = detection["bbox"]

        for fingertip in fingertip_positions:

            x, y = fingertip

            if x1 <= x <= x2 and y1 <= y <= y2:

                return detection

    return None


# ============================================================
# 10. 객체 Bounding Box 표시
# ============================================================

def draw_objects(frame, detections, selected_object):

    for detection in detections:

        x1, y1, x2, y2 = detection["bbox"]

        # 선택된 객체
        if (
            selected_object is not None
            and is_same_object(detection, selected_object)
        ):

            color = (0, 0, 255)
            label = "SELECTED: " + detection["name"]

        # YOLO 검출이 끊겨 임시 유지 중인 객체
        elif detection["is_stale"]:

            color = (0, 165, 255)
            label = "HOLD: " + detection["name"]

        # 현재 YOLO가 정상 검출한 객체
        else:

            color = (0, 255, 0)
            label = detection["name"]

        cv2.rectangle(
            frame,
            (x1, y1),
            (x2, y2),
            color,
            2
        )

        cv2.putText(
            frame,
            label,
            (x1, max(y1 - 8, 15)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            color,
            2
        )


# ============================================================
# 11. 메인 실행
# ============================================================

def main():

    print("YOLO 모델 로딩 중...")

    model = YOLO(YOLO_MODEL)

    print("MediaPipe 모델 로딩 중...")

    base_options = mp.tasks.BaseOptions(
        model_asset_path=str(HAND_MODEL)
    )

    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=2
    )

    hand_detector = (
        mp.tasks.vision.HandLandmarker.create_from_options(
            options
        )
    )

    camera = open_camera()

    print("카메라 실행 완료")
    print("1초 이상 가리키면 객체가 선택됩니다.")
    print("YOLO 검출 실패 시 Bounding Box는 최대 2초 유지됩니다.")
    print("종료하려면 Q 키를 누르세요.")

    # 객체 추적 상태
    tracked_objects = []

    # 선택 후보 상태
    candidate_object = None
    candidate_start_time = None

    # 최종 선택 객체
    selected_object = None

    # FPS 계산
    frame_count = 0
    fps_start_time = time.perf_counter()
    fps = 0.0

    # MediaPipe 영상 타임스탬프
    timestamp_ms = 0

    try:

        while True:

            ret, frame = camera.read()

            if not ret:
                print("카메라 프레임을 가져오지 못했습니다.")
                break

            current_time = time.perf_counter()

            timestamp_ms += 1

            # --------------------------------------------
            # YOLO 객체 검출
            # --------------------------------------------

            detections = detect_objects(
                model,
                frame
            )

            # --------------------------------------------
            # Bounding Box 최대 2초 유지
            # --------------------------------------------

            tracked_objects = update_object_tracking(
                detections,
                tracked_objects,
                current_time
            )

            # --------------------------------------------
            # MediaPipe 손 검출
            # --------------------------------------------

            hand_results = detect_hands(
                hand_detector,
                frame,
                timestamp_ms
            )

            fingertip_positions = draw_hands(
                frame,
                hand_results
            )

            # --------------------------------------------
            # 검지 끝과 객체 Bounding Box 비교
            # --------------------------------------------

            current_candidate = select_object(
                tracked_objects,
                fingertip_positions
            )

            # --------------------------------------------
            # 1초 이상 가리키면 객체 선택
            # --------------------------------------------

            if current_candidate is not None:

                if (
                    candidate_object is None
                    or not is_same_object(
                        candidate_object,
                        current_candidate
                    )
                ):

                    candidate_object = current_candidate
                    candidate_start_time = current_time

                    selected_object = None

                else:

                    elapsed = (
                        current_time - candidate_start_time
                    )

                    if elapsed >= SELECTION_HOLD_SECONDS:

                        selected_object = current_candidate

            else:

                candidate_object = None
                candidate_start_time = None

            # --------------------------------------------
            # 선택된 객체의 최신 Bounding Box 갱신
            # --------------------------------------------

            if selected_object is not None:

                matching_object = None

                for tracked in tracked_objects:

                    if is_same_object(
                        selected_object,
                        tracked
                    ):
                        matching_object = tracked
                        break

                if matching_object is not None:
                    selected_object = matching_object

                else:
                    selected_object = None

            # --------------------------------------------
            # 객체 표시
            # --------------------------------------------

            draw_objects(
                frame,
                tracked_objects,
                selected_object
            )

            # --------------------------------------------
            # 선택 진행 상태 표시
            # --------------------------------------------

            if candidate_object is not None:

                elapsed = (
                    current_time - candidate_start_time
                )

                if elapsed < SELECTION_HOLD_SECONDS:

                    remaining = max(
                        0,
                        SELECTION_HOLD_SECONDS - elapsed
                    )

                    status_text = (
                        f"Selecting: {remaining:.1f}s"
                    )

                    status_color = (0, 255, 255)

                else:

                    status_text = "OBJECT SELECTED"

                    status_color = (0, 0, 255)

                cv2.putText(
                    frame,
                    status_text,
                    (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    status_color,
                    2
                )

            # --------------------------------------------
            # FPS 계산
            # --------------------------------------------

            frame_count += 1

            elapsed_fps = (
                current_time - fps_start_time
            )

            if elapsed_fps >= 1.0:

                fps = frame_count / elapsed_fps

                frame_count = 0
                fps_start_time = current_time

            cv2.putText(
                frame,
                f"FPS: {fps:.2f}",
                (10, 55),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                2
            )

            # --------------------------------------------
            # 화면 출력
            # --------------------------------------------

            cv2.imshow(
                "YOLO + MediaPipe Object Recognition",
                frame
            )

            key = cv2.waitKey(1) & 0xFF

            if key == ord("q"):
                break

    finally:

        camera.release()
        cv2.destroyAllWindows()
        hand_detector.close()

        print("프로그램을 종료했습니다.")


# ============================================================
# 12. 프로그램 시작
# ============================================================

if __name__ == "__main__":
    main()