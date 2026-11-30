import cv2
import time
from ultralytics import YOLO


def main():
    # =====================================
    # 1. YOLO 모델 로딩
    # =====================================
    print("YOLOv8n 모델 로딩 중...")

    model = YOLO("yolov8n.pt")

    print("YOLO 모델 로딩 완료")

    # =====================================
    # 2. 카메라 초기화
    # =====================================
    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)

    # MJPG 포맷 설정
    cap.set(
        cv2.CAP_PROP_FOURCC,
        cv2.VideoWriter_fourcc(*"MJPG")
    )

    # 해상도 및 FPS 설정
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
    cap.set(cv2.CAP_PROP_FPS, 10)

    if not cap.isOpened():
        print("카메라 연결 실패")
        return

    print("카메라 연결 성공")
    print("Width:", cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    print("Height:", cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print("FPS:", cap.get(cv2.CAP_PROP_FPS))

    print("\nYOLO 객체 인식 시작")
    print("종료하려면 Q를 누르세요.")

    # =====================================
    # 3. FPS 측정 변수
    # =====================================
    frame_count = 0
    start_time = time.perf_counter()
    fps = 0.0

    try:
        # =====================================
        # 4. 실시간 객체 인식
        # =====================================
        while True:

            # 카메라 프레임 수신
            ret, frame = cap.read()

            if not ret:
                print("영상 수신 실패")
                break

            frame_count += 1

            # =================================
            # 5. YOLO 객체 추론
            # =================================
            results = model(
                frame,
                imgsz=320,
                device="cpu",
                verbose=False
            )

            # 객체 인식 결과 시각화
            annotated_frame = results[0].plot()

            # =================================
            # 6. FPS 계산
            # =================================
            elapsed = time.perf_counter() - start_time

            if elapsed > 0:
                fps = frame_count / elapsed

            cv2.putText(
                annotated_frame,
                f"FPS: {fps:.2f}",
                (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2
            )

            # =================================
            # 7. 화면 출력
            # =================================
            cv2.imshow(
                "YOLOv8n Desk Object Recognition",
                annotated_frame
            )

            # Q 키를 누르면 종료
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    finally:
        # =====================================
        # 8. 자원 해제
        # =====================================
        cap.release()
        cv2.destroyAllWindows()

        elapsed = time.perf_counter() - start_time

        print("\n========== 테스트 결과 ==========")
        print(f"총 처리 프레임: {frame_count}")
        print(f"총 소요 시간: {elapsed:.2f}초")

        if elapsed > 0:
            print(f"평균 FPS: {frame_count / elapsed:.2f}")

        print("카메라 및 프로그램 종료")


if __name__ == "__main__":
    main()
