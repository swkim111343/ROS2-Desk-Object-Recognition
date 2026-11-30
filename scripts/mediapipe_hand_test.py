import cv2
import mediapipe as mp
import time

from pathlib import Path


# =========================================
# 1. 모델 경로 설정
# =========================================

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "hand_landmarker.task"


# =========================================
# 2. 손 랜드마크 연결 정보
# =========================================

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]


# =========================================
# 3. 메인 함수
# =========================================

def main():

    if not MODEL_PATH.exists():
        print("MediaPipe 모델 파일을 찾을 수 없습니다.")
        return

    # =====================================
    # 4. MediaPipe Hand Landmarker 설정
    # =====================================

    BaseOptions = mp.tasks.BaseOptions
    HandLandmarker = mp.tasks.vision.HandLandmarker
    HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
    RunningMode = mp.tasks.vision.RunningMode

    options = HandLandmarkerOptions(
        base_options=BaseOptions(
            model_asset_path=str(MODEL_PATH)
        ),
        running_mode=RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5
    )

    # =====================================
    # 5. 카메라 초기화
    # =====================================

    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)

    cap.set(
        cv2.CAP_PROP_FOURCC,
        cv2.VideoWriter_fourcc(*"MJPG")
    )

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
    cap.set(cv2.CAP_PROP_FPS, 10)

    if not cap.isOpened():
        print("카메라 연결 실패")
        return

    print("카메라 연결 성공")
    print("MediaPipe Hand Landmarker 시작")
    print("종료하려면 Q를 누르세요.")

    landmarker = None

    frame_count = 0
    start_time = time.perf_counter()
    fps = 0.0

    try:

        with HandLandmarker.create_from_options(options) as landmarker:

            # =================================
            # 6. 실시간 손 검출
            # =================================

            while True:

                ret, frame = cap.read()

                if not ret:
                    print("영상 수신 실패")
                    break

                frame_count += 1

                height, width, _ = frame.shape

                # BGR -> RGB 변환
                rgb_frame = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                # MediaPipe 입력 이미지 생성
                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb_frame
                )

                # VIDEO 모드용 타임스탬프
                timestamp_ms = int(
                    (time.perf_counter() - start_time) * 1000
                )

                # 손 검출 수행
                results = landmarker.detect_for_video(
                    mp_image,
                    timestamp_ms
                )

                # =================================
                # 7. 손 랜드마크 처리
                # =================================

                if results.hand_landmarks:

                    for hand_idx, hand_landmarks in enumerate(
                        results.hand_landmarks
                    ):

                        points = []

                        # 정규화 좌표 -> 픽셀 좌표
                        for landmark in hand_landmarks:

                            x = int(landmark.x * width)
                            y = int(landmark.y * height)

                            points.append((x, y))

                        # 손 관절 연결선
                        for start_idx, end_idx in HAND_CONNECTIONS:

                            cv2.line(
                                frame,
                                points[start_idx],
                                points[end_idx],
                                (0, 255, 0),
                                2
                            )

                        # 21개 랜드마크 표시
                        for idx, (x, y) in enumerate(points):

                            cv2.circle(
                                frame,
                                (x, y),
                                4,
                                (255, 0, 0),
                                -1
                            )

                        # =================================
                        # 8. 검지 끝 좌표 추출
                        # =================================

                        index_x, index_y = points[8]

                        # 검지 끝 강조 표시
                        cv2.circle(
                            frame,
                            (index_x, index_y),
                            9,
                            (0, 0, 255),
                            -1
                        )

                        cv2.putText(
                            frame,
                            f"Index: ({index_x}, {index_y})",
                            (10, 55 + hand_idx * 25),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.5,
                            (0, 0, 255),
                            2
                        )

                        # 30프레임마다 좌표 출력
                        if frame_count % 30 == 0:

                            print(
                                f"Hand {hand_idx + 1} | "
                                f"Index Tip: ({index_x}, {index_y})"
                            )

                else:

                    cv2.putText(
                        frame,
                        "No Hand Detected",
                        (10, 55),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 0, 255),
                        2
                    )

                # =================================
                # 9. FPS 계산
                # =================================

                elapsed = time.perf_counter() - start_time

                if elapsed > 0:
                    fps = frame_count / elapsed

                cv2.putText(
                    frame,
                    f"FPS: {fps:.2f}",
                    (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

                # =================================
                # 10. 화면 출력
                # =================================

                cv2.imshow(
                    "MediaPipe Hand Tracking",
                    frame
                )

                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

    except KeyboardInterrupt:
        print("\n사용자에 의해 테스트가 중단되었습니다.")

    finally:

        cap.release()
        cv2.destroyAllWindows()

        elapsed = time.perf_counter() - start_time

        print("\n========== MediaPipe 테스트 결과 ==========")
        print(f"총 처리 프레임: {frame_count}")
        print(f"총 실행 시간: {elapsed:.2f}초")

        if elapsed > 0:
            print(f"평균 FPS: {frame_count / elapsed:.2f}")

        print("테스트 종료")


if __name__ == "__main__":
    main()
