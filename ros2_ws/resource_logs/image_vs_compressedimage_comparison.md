# ROS 2 영상 토픽 압축 전후 성능 비교 실험

## 1. 실험 목적

ROS 2 책상 위 객체 인식 프로젝트에서 카메라 영상 토픽의 메시지 형식을
기존 `sensor_msgs/msg/Image`에서 JPEG 압축 형식인
`sensor_msgs/msg/CompressedImage`로 변경했을 때의 성능 차이를 비교한다.

비교 항목은 영상 토픽의 평균 전송 대역폭과 메시지 크기, ROS 2 노드별 CPU
사용률, 노드별 메모리 사용량(RSS)이다.

## 2. 실험 환경 및 구성

-   운영체제: Windows 11 + WSL2 Ubuntu 24.04
-   ROS 2: Jazzy
-   카메라: Microsoft LifeCam HD-3000
-   해상도: 320 × 240
-   카메라 입력 형식: MJPG
-   카메라 설정 FPS: 10
-   영상 처리: OpenCV, YOLOv8n, MediaPipe Hands
-   노드: camera, YOLO, MediaPipe, object selection, database,
    visualization 총 6개

### 2.1 기존 Image 방식

카메라 노드가 원본 프레임을 `sensor_msgs/msg/Image` 형식으로
`/camera/image` 토픽에 발행했다.

확인된 메시지 정보: - Encoding: `bgr8` - Width / Height: 320 × 240 -
Step: 960 bytes - Data size: 230,400 bytes/frame

### 2.2 CompressedImage 방식

카메라 노드에서 OpenCV `cv2.imencode()`를 사용해 프레임을 JPEG로 압축한
뒤 `sensor_msgs/msg/CompressedImage` 형식으로 발행했다.

-   JPEG 품질 설정: 80
-   토픽: `/camera/image`
-   메시지 형식: `sensor_msgs/msg/CompressedImage`
-   YOLO, MediaPipe, Visualization 노드는 `cv2.imdecode()`로 JPEG
    데이터를 복원한 뒤 기존 영상 처리 로직을 수행한다.
-   Object Selection 및 Database 노드는 카메라 영상 토픽을 직접 구독하지
    않으므로 변경하지 않았다.

## 3. 측정 방법

### 3.1 토픽 대역폭

``` bash
ros2 topic bw /camera/image
```

### 3.2 CPU 및 메모리

각 노드의 PID를 확인한 뒤 `pidstat`으로 1초 간격, 120회 측정했다.

``` bash
pidstat -u -r -p <camera_pid>,<yolo_pid>,<mediapipe_pid>,<selection_pid>,<database_pid>,<visualization_pid> 1 120
```

측정 로그: - 기존 Image: `resource_logs/image_pipeline_pidstat.txt` -
CompressedImage: `resource_logs/compressed_pipeline_pidstat.txt`

CPU 합계는 6개 노드의 평균 CPU 사용률을 단순 합산한 값이다. RSS 합계는
각 프로세스 RSS의 합이며, 공유 메모리 페이지가 중복 집계될 수 있으므로
시스템 전체의 고유 메모리 사용량과 같지는 않다.

## 4. 실험 결과

### 4.1 토픽 대역폭 및 메시지 크기

  ---------------------------------------------------------------------------------
  측정 항목                          기존 Image                     CompressedImage
  ------------------- ------------------------- -----------------------------------
  토픽 메시지 형식      `sensor_msgs/msg/Image`   `sensor_msgs/msg/CompressedImage`

  평균 대역폭                     약 1,165 KB/s                          약 96 KB/s

  평균 메시지 크기                  약 230.4 KB                         약 19.08 KB
  ---------------------------------------------------------------------------------

대역폭 감소율:

`(1,165 - 96) / 1,165 × 100 ≈ 91.8%`

CompressedImage 적용 후 측정 대역폭은 기존의 약 8.2% 수준으로 감소했다.

### 4.2 노드별 CPU 사용률

  노드                  기존 Image   CompressedImage           변화
  ------------------ ------------- ----------------- --------------
  Camera                     0.82%             1.05%        +0.23%p
  YOLO                     110.94%           155.75%       +44.81%p
  MediaPipe                 10.98%            16.29%        +5.31%p
  Object Selection           0.89%             1.26%        +0.37%p
  Database                   0.17%             0.17%         0.00%p
  Visualization              9.76%             8.93%        -0.83%p
  **전체 합계**        **133.56%**       **183.45%**   **+49.89%p**

6개 노드 CPU 사용률 합계의 상대적 증가는 다음과 같다.

`(183.45 - 133.56) / 133.56 × 100 ≈ 37.4%`

YOLO와 MediaPipe 노드에서 CPU 사용률 증가가 크게 관찰되었다. JPEG 복원
과정이 추가 연산에 기여했을 가능성이 있지만, 현재 결과만으로 CPU 증가분
전체가 디코딩 때문이라고 단정할 수는 없다.

### 4.3 노드별 메모리 사용량(RSS)

단위: KB

  노드                    기존 Image   CompressedImage          변화
  ------------------ --------------- ----------------- -------------
  Camera                     178,596           146,724       -31,872
  YOLO                       831,017           832,073        +1,056
  MediaPipe                  234,108           234,900          +792
  Object Selection            70,596            69,808          -788
  Database                    71,740            71,020          -720
  Visualization              245,460           221,248       -24,212
  **전체 합계**        **1,631,517**     **1,575,773**   **-55,744**

RSS 합계 감소율:

`(1,631,517 - 1,575,773) / 1,631,517 × 100 ≈ 3.4%`

전체 RSS 합계는 약 55,744 KB 감소했다. 다만 RSS는 공유 메모리를 중복
포함할 수 있고, 두 측정은 별도 실행에서 얻은 값이므로 이 차이를 압축
적용에 따른 확정적인 메모리 절감 효과로 해석해서는 안 된다.

## 5. 종합 분석

1.  **전송 대역폭:** 평균 대역폭이 약 1,165 KB/s에서 약 96 KB/s로 감소해
    약 91.8% 절감되었다.
2.  **CPU 사용률:** 6개 노드의 CPU 사용률 합계는 133.56%에서 183.45%로
    증가했다. 특히 YOLO와 MediaPipe 노드에서 증가 폭이 컸다.
3.  **RSS 합계:** 프로세스 RSS 합계는 약 3.4% 감소했으나, 측정 간 변동과
    공유 메모리 중복 집계 가능성을 고려해야 한다.

JPEG 압축 기반 `CompressedImage`는 영상 토픽의 전송 데이터량을 줄이는 데
효과적이지만, 인코딩·디코딩 과정에 따른 CPU 연산 부담이 추가될 수 있다.
따라서 네트워크 대역폭이 제한된 환경에서는 유리할 수 있으나, CPU 자원이
제한된 환경에서는 처리 지연이나 FPS 변화도 함께 평가해야 한다.

## 6. 실험의 한계 및 후속 작업

-   두 방식의 측정 결과는 각각 별도 실행에서 얻은 값이다. 측정 시점의
    시스템 상태와 백그라운드 부하 등이 완전히 동일했는지는 확인되지
    않았다.
-   RSS 합계는 프로세스 간 공유 메모리를 중복 집계할 수 있다.
-   CPU 증가 원인을 JPEG 디코딩 하나로 분리해 검증하지 않았다.
-   이번 결과에는 압축 전후의 실제 처리 FPS 및 end-to-end 지연 시간
    비교가 포함되지 않았다.

후속 검증 항목: 1. 동일한 실행 조건에서 Image와 CompressedImage 측정을
반복한다. 2. 각 방식의 실제 처리 FPS를 측정하고 비교한다. 3. 가능하면
카메라 인코딩, 수신 측 디코딩, 추론 시간을 분리해 측정한다. 4. JPEG 품질
설정을 변경했을 때 대역폭·화질·CPU 사용률 변화를 확인한다.

## 7. 결론

CompressedImage 방식 적용으로 `/camera/image` 토픽의 평균 전송 대역폭을
약 91.8% 줄일 수 있었다. 반면 노드 CPU 사용률 합계는 증가했으며, RSS
합계는 약 3.4% 감소했다. 본 실험은 영상 압축이 전송량 절감에 효과적임을
보여주지만, 전체 시스템 효율을 판단하려면 FPS와 지연 시간, 반복 측정을
통한 추가 검증이 필요하다.
