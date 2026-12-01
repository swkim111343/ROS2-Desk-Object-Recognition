# ROS 2 기반 책상 위 물체 인식 및 선택 정보 저장 시스템 개발 보고서

- **프로젝트명:** ROS 2 Desk Object Recognition
- **개발 기간:** 2026년 11월 ~ 2026년 12월
- **개발 환경:** Windows 11, WSL2 Ubuntu 24.04.1 LTS, ROS 2 Jazzy
- **주요 기술:** Python, ROS 2, DDS, OpenCV, YOLOv8n, MediaPipe Hands, SQLite
- **저장소:** https://github.com/swkim111343/ROS2-Desk-Object-Recognition

---

# 1. 프로젝트 개요

## 1.1 프로젝트 목적

본 프로젝트는 책상 위에 놓인 물체를 실시간으로 인식하고, 사용자의 손가락 위치를 추적하여 특정 물체를 선택하면 해당 객체의 정보를 데이터베이스에 저장하는 시스템을 구현하는 것을 목표로 한다.

단순히 카메라 영상에서 물체를 인식하는 것에 그치지 않고, 객체 인식과 손 추적 기능을 별도의 ROS 2 노드로 분리하여 구현하였다.

YOLOv8n을 이용해 책상 위 물체를 인식하고, MediaPipe Hands를 이용해 사용자의 손과 검지 끝 위치를 추적한다. 이후 검지 끝이 특정 객체의 바운딩 박스 안에 일정 시간 머무르면 해당 객체를 선택한 것으로 판단한다.

선택된 객체의 이름, 신뢰도, 바운딩 박스 좌표 및 선택 시간을 SQLite 데이터베이스에 저장하도록 구성하였다.

## 1.2 주요 기능

1. USB 카메라를 통한 실시간 영상 획득
2. YOLOv8n 기반 책상 위 물체 인식
3. MediaPipe Hands 기반 손 랜드마크 추적
4. 검지 끝 위치와 객체 바운딩 박스를 이용한 객체 선택
5. 선택된 객체 정보의 SQLite 데이터베이스 저장
6. 영상, 객체 인식 결과, 손 랜드마크 및 선택 상태의 실시간 시각화

## 1.3 전체 시스템 처리 과정

전체 시스템의 데이터 처리 흐름은 다음과 같다.

```text
                    USB Camera
                         |
                         v
                  Camera Node
                         |
                  /camera/image
                         |
              +----------+----------+
              |                     |
              v                     v
          YOLO Node            MediaPipe Node
              |                     |
              v                     v
      /yolo/detections     /mediapipe/hand_landmarks
              |                     |
              +----------+----------+
                         |
                         v
              Object Selection Node
                         |
                  /object/selected
                         |
              +----------+----------+
              |                     |
              v                     v
         Database Node       Visualization Node
              |                     ^
              v                     |
           SQLite DB          영상 및 처리 결과
```

실제 구조에서는 Visualization Node가 카메라 영상, YOLO 인식 결과, MediaPipe 손 추적 결과, 최종 객체 선택 결과를 각각 구독한다.

각 노드는 독립적으로 실행되며 ROS 2 토픽을 통해 데이터를 주고받는다.

---

# 2. 개발 환경 및 하드웨어 구성

## 2.1 운영체제 및 개발 환경

| 항목 | 설정 |
|---|---|
| Host OS | Windows 11 |
| 가상화 환경 | WSL2 |
| Linux | Ubuntu 24.04.1 LTS |
| ROS 2 | ROS 2 Jazzy |
| 프로그래밍 언어 | Python |
| 카메라 처리 | OpenCV |
| 객체 인식 | YOLOv8n |
| 손 추적 | MediaPipe Hands |
| 데이터베이스 | SQLite |
| ROS 2 빌드 시스템 | colcon |

ROS 2 Jazzy를 Ubuntu 24.04.1 LTS 환경에 설치하여 사용하였다.

개발 과정에서 Windows 11과 WSL2 Ubuntu 환경을 함께 사용하였으며, USB 카메라는 Windows에서 인식한 후 WSL2 환경으로 연결하였다.

## 2.2 USB 카메라 연결

사용한 카메라는 Microsoft LifeCam HD-3000이다.

WSL2에서는 USB 장치가 기본적으로 직접 연결되지 않기 때문에 Windows의 `usbipd-win`을 이용하여 USB 카메라를 Ubuntu 환경에 전달하였다.

전체 연결 구조는 다음과 같다.

```text
Microsoft LifeCam HD-3000
          |
          v
      Windows 11
          |
          v
       usbipd
          |
          v
        WSL2
          |
          v
   Ubuntu /dev/video0
          |
          v
       OpenCV
          |
          v
      Camera Node
```

Windows PowerShell 관리자 권한에서 USB 장치 공유 및 연결 작업을 수행하였다.

```powershell
usbipd list
usbipd attach --wsl --busid 2-3
```

USB 장치가 연결되면 Ubuntu에서 `/dev/video0`, `/dev/video1` 장치를 확인할 수 있다.

## 2.3 카메라 해상도 및 프레임 설정

초기에는 카메라의 해상도와 프레임 설정에 따라 영상 수신 성능 차이가 발생하였다.

V4L2를 이용하여 카메라의 출력 형식을 조정하였다.

최종 카메라 테스트에서 사용한 주요 설정은 다음과 같다.

| 항목 | 설정 |
|---|---|
| 카메라 | Microsoft LifeCam HD-3000 |
| 해상도 | 320 × 240 |
| 픽셀 포맷 | MJPG |
| FPS 설정 | 10 FPS |
| 장치 | `/dev/video0` |

설정 명령어는 다음과 같다.

```bash
v4l2-ctl -d /dev/video0 \
  --set-fmt-video=width=320,height=240,pixelformat=MJPG

v4l2-ctl -d /dev/video0 --set-parm=10
```

설정 후 카메라 정보 확인 결과 320×240 해상도, MJPG 포맷, 10 FPS 설정이 적용된 것을 확인하였다.

## 2.4 카메라 테스트 결과

카메라 연결 과정에서는 다음과 같은 문제가 발생하였다.

- 초기 640×480 설정에서 낮은 FPS 발생
- V4L2 카메라 수신 과정에서 timeout 발생
- JPEG 프레임 손상 메시지 발생
- OpenCV 영상 수신 속도와 카메라 설정 FPS 사이에 차이 발생

해상도를 320×240으로 낮추고 MJPG 포맷을 적용한 후 카메라 수신 테스트를 진행하였다.

| 테스트 항목 | 결과 |
|---|---:|
| 설정 해상도 | 320 × 240 |
| 설정 FPS | 10 |
| 카메라 연결 | 성공 |
| OpenCV 프레임 수신 | 성공 |
| 별도 카메라 테스트 평균 FPS | 약 7.5 FPS |
| 장시간 YOLO 카메라 테스트 평균 FPS | 9.86 FPS |

장시간 YOLO 카메라 테스트에서는 총 14,286프레임을 처리하였으며, 총 소요 시간은 1,448.83초였다.

평균 처리 속도는 약 9.86 FPS로 측정되었다.

다만 해당 결과는 ROS 2의 6개 노드를 모두 실행한 통합 성능 측정값이 아니라, 별도의 카메라 및 YOLO 테스트 결과이다.

---

# 3. ROS 2 시스템 아키텍처 설계

## 3.1 노드 분리의 필요성

초기 시스템은 카메라 영상 획득, 객체 인식, 손 추적, 객체 선택, 데이터베이스 저장 및 화면 출력 기능을 하나의 프로그램에서 처리하는 방식으로 접근하였다.

하지만 각 기능을 하나의 프로그램에 집중시키면 다음과 같은 문제가 발생할 수 있다.

- 기능별 독립적인 테스트가 어려움
- 특정 기능에서 오류가 발생하면 전체 프로그램에 영향을 줄 수 있음
- 객체 인식과 손 추적의 처리 과정을 독립적으로 관리하기 어려움
- 기능 추가 및 수정 시 코드 간 의존성이 증가함

이를 해결하기 위해 시스템을 총 6개의 ROS 2 노드로 분리하였다.

각 노드는 하나의 기능을 담당하고, 노드 간 데이터 전달은 ROS 2 Topic 통신을 이용하도록 설계하였다.

## 3.2 전체 노드 구성

| 번호 | 노드 | 주요 역할 |
|---|---|---|
| 1 | Camera Node | USB 카메라 영상 획득 및 발행 |
| 2 | YOLO Node | 영상에서 객체 인식 |
| 3 | MediaPipe Node | 손 및 손가락 랜드마크 추적 |
| 4 | Object Selection Node | 검지 위치 기반 객체 선택 |
| 5 | Database Node | 선택된 객체 정보를 SQLite에 저장 |
| 6 | Visualization Node | 영상과 처리 결과 시각화 |

## 3.3 ROS 2 Topic 통신 구조

각 노드에서 사용하는 주요 토픽은 다음과 같다.

| 발행 노드 | 토픽 | 메시지 타입 | 구독 노드 |
|---|---|---|---|
| Camera Node | `/camera/image` | `sensor_msgs/msg/Image` | YOLO, MediaPipe, Visualization |
| YOLO Node | `/yolo/detections` | `desk_object_recognition_msgs/msg/ObjectDetectionArray` | Object Selection, Visualization |
| MediaPipe Node | `/mediapipe/hand_landmarks` | `desk_object_recognition_msgs/msg/HandLandmarkArray` | Object Selection, Visualization |
| Object Selection Node | `/object/selected` | `desk_object_recognition_msgs/msg/SelectedObject` | Database, Visualization |

ROS 2 Topic 통신은 DDS(Data Distribution Service)를 기반으로 동작한다.

따라서 별도의 영상 전송용 TCP 서버와 클라이언트를 구현하는 대신 ROS 2 Publisher와 Subscriber를 이용하여 노드 간 데이터를 전달하도록 구성하였다.

카메라 영상은 Camera Node에서 ROS 2 Image 메시지로 발행하고, YOLO Node와 MediaPipe Node가 해당 토픽을 각각 구독한다.

---

# 4. ROS 2 패키지 구성 및 커스텀 메시지 설계

## 4.1 패키지 구성

프로젝트는 두 개의 주요 ROS 2 패키지로 구성하였다.

```text
ros2_ws/
└── src/
    ├── desk_object_recognition_msgs/
    │   ├── msg/
    │   │   ├── ObjectDetection.msg
    │   │   ├── ObjectDetectionArray.msg
    │   │   ├── SelectedObject.msg
    │   │   ├── HandLandmark.msg
    │   │   └── HandLandmarkArray.msg
    │   ├── CMakeLists.txt
    │   └── package.xml
    │
    └── desk_object_recognition/
        ├── desk_object_recognition/
        │   ├── camera_node.py
        │   ├── yolo_node.py
        │   ├── mediapipe_node.py
        │   ├── object_selection_node.py
        │   ├── database_node.py
        │   └── visualization_node.py
        │
        ├── launch/
        │   └── desk_object_recognition.launch.py
        │
        ├── models/
        │   └── hand_landmarker.task
        │
        ├── package.xml
        └── setup.py
```

`desk_object_recognition_msgs`는 노드 간 데이터 전달에 필요한 사용자 정의 메시지를 관리한다.

`desk_object_recognition`은 실제 기능을 수행하는 6개 Python 노드를 관리한다.

## 4.2 커스텀 메시지를 사용하는 이유

ROS 2에서 기본 제공하는 메시지 타입만으로도 영상이나 단순한 데이터를 전달할 수 있지만, 객체 인식 결과와 손 랜드마크처럼 여러 정보를 함께 전달해야 하는 경우에는 별도의 메시지 구조가 필요하다.

따라서 프로젝트에서 사용하는 데이터 구조에 맞춰 커스텀 메시지를 정의하였다.

커스텀 메시지는 `desk_object_recognition_msgs` 패키지에서 관리하며, 다른 노드에서는 해당 메시지를 Import하여 사용한다.

## 4.3 ObjectDetection.msg

하나의 객체에 대한 정보를 전달하는 메시지이다.

```text
string name
float32 confidence
int32 x1
int32 y1
int32 x2
int32 y2
bool is_stale
```

각 필드의 역할은 다음과 같다.

| 필드 | 자료형 | 설명 |
|---|---|---|
| name | string | 인식된 객체 이름 |
| confidence | float32 | 객체 인식 신뢰도 |
| x1 | int32 | 바운딩 박스 좌측 상단 X |
| y1 | int32 | 바운딩 박스 좌측 상단 Y |
| x2 | int32 | 바운딩 박스 우측 하단 X |
| y2 | int32 | 바운딩 박스 우측 하단 Y |
| is_stale | bool | 이전 인식 결과의 유지 여부 |

`is_stale` 필드는 객체 인식 결과가 새롭게 검출된 것인지, 이전 검출 결과를 유지하고 있는 것인지 구분하기 위해 추가하였다.

## 4.4 ObjectDetectionArray.msg

한 프레임에서 검출된 여러 객체의 정보를 배열 형태로 전달하는 메시지이다.

```text
std_msgs/Header header
ObjectDetection[] detections
```
```
ObjectDetectionArray
│
├── header
│
└── detections[]
     │
     ├── ObjectDetection[0]
     │    ├── name: cup
     │    ├── confidence: 0.92
     │    └── bbox: (100, 50, 200, 180)
     │
     ├── ObjectDetection[1]
     │    ├── name: cell phone
     │    ├── confidence: 0.88
     │    └── bbox: (250, 80, 310, 160)
     │
     └── ObjectDetection[2]
          ├── name: mouse
          ├── confidence: 0.95
          └── bbox: (350, 150, 430, 220)
```

YOLO Node에서 검출된 객체들을 하나의 배열에 담아 `/yolo/detections` 토픽으로 발행한다.

`header`에는 메시지의 시간 및 프레임 관련 정보를 저장하고, `detections`에는 개별 객체 정보가 저장된다.

## 4.5 SelectedObject.msg

Object Selection Node에서 최종적으로 선택된 객체의 정보를 전달하는 메시지이다.

```text
std_msgs/Header header
string name
float32 confidence
int32 x1
int32 y1
int32 x2
int32 y2
```

검지 끝 위치가 특정 객체의 바운딩 박스 안에 일정 시간 유지되면 해당 객체의 정보를 `SelectedObject` 메시지로 구성한다.

이 메시지는 `/object/selected` 토픽으로 발행되며 Database Node에서 구독한다.

## 4.6 HandLandmark.msg

MediaPipe에서 검출한 하나의 손에 대한 랜드마크 정보를 전달한다.

```text
string handedness
float32 confidence
float32[21] landmarks_x
float32[21] landmarks_y
float32[21] landmarks_z
```

MediaPipe Hands는 한 손에 대해 총 21개의 랜드마크를 제공한다.

각 랜드마크의 X, Y, Z 좌표를 배열로 저장한다.

| 필드 | 설명 |
|---|---|
| handedness | 왼손 또는 오른손 정보 |
| confidence | 손 검출 신뢰도 |
| landmarks_x | 21개 랜드마크의 X 좌표 |
| landmarks_y | 21개 랜드마크의 Y 좌표 |
| landmarks_z | 21개 랜드마크의 Z 좌표 |

실제 저장 형태
```
landmarks_x = [
    0.52,  # 0번
    0.48,  # 1번
    0.45,  # 2번
    0.42,  # 3번
    0.39,  # 4번
    0.50,  # 5번
    0.47,  # 6번
    0.44,  # 7번
    0.41,  # 8번
    # ...
    0.35   # 20번
]
```
## 4.7 HandLandmarkArray.msg

한 프레임에서 검출된 손의 랜드마크 정보를 배열 형태로 전달한다.

```text
std_msgs/Header header
HandLandmark[] hands
```

MediaPipe Node에서 검출한 손 정보를 배열에 담아 `/mediapipe/hand_landmarks` 토픽으로 발행한다.

## 4.8 메시지 패키지 빌드 설정

커스텀 메시지를 생성하기 위해 `desk_object_recognition_msgs` 패키지는 `ament_cmake` 기반으로 구성하였다.

주요 의존성은 다음과 같다.

- `rosidl_default_generators`:.msg 파일(단순한 텍스트파일)을 ROS 2에서 사용할 수 있는 메시지 자료형으로 변환해 주는 역할
- `std_msgs`
- `rosidl_default_runtime`  생성된 메시지를 실행 환경에서 사용하는 역할

`CMakeLists.txt`에서 `rosidl_generate_interfaces()`를 이용하여 메시지 파일을 등록하였다.
```
rosidl_generate_interfaces(
  ${PROJECT_NAME}
  "msg/ObjectDetection.msg"
  "msg/ObjectDetectionArray.msg"
  "msg/SelectedObject.msg"
  "msg/HandLandmark.msg"
  "msg/HandLandmarkArray.msg"
  DEPENDENCIES std_msgs
)
```
이 함수는 커스텀 작성한 메시지 파일들을 ROS 2 메시지 자료형으로 생성하도록 등록하는 역할을 함

메시지 파일을 추가한 이후에는 다음 명령어로 빌드하였다.

```bash
colcon build --packages-select desk_object_recognition_msgs --cmake-clean-cache
```

빌드 이후 ROS 2 인터페이스 목록에서 사용자 정의 메시지가 등록된 것을 확인하였다.

```bash
ros2 interface list
```

이후 `ObjectDetection`에 `is_stale` 필드를 추가하고, 손 랜드마크 메시지 2종을 포함하여 총 5종의 커스텀 메시지 구조로 확장하였다.

---

# 5. 개별 ROS 2 노드 구현

# 5.1 Camera Node

## 역할

Camera Node는 USB 카메라에서 영상을 획득하는 역할을 담당한다.

OpenCV를 이용하여 `/dev/video0` 장치에 접근하고, 카메라에서 읽어온 영상을 ROS 2 Image 메시지로 변환하여 발행한다.

## 데이터 흐름

```text
USB Camera
    |
    v
  OpenCV
    |
    v
 Camera Node
    |
    v
/camera/image
    |
    +----> YOLO Node
    |
    +----> MediaPipe Node
    |
    +----> Visualization Node
```

## 주요 설정

| 항목 | 설정 |
|---|---|
| 카메라 장치 | `/dev/video0` |
| 해상도 | 320 × 240 |
| 픽셀 포맷 | MJPG |
| FPS | 10 |
| 발행 토픽 | `/camera/image` |
| 메시지 타입 | `sensor_msgs/msg/Image` |

카메라에서 획득한 프레임을 ROS 2 메시지로 구성하여 발행하도록 구현하였다.

## 테스트

ROS 2 환경에서 카메라 장치 접근 및 프레임 획득을 확인하였다.

초기에는 USB 카메라 연결 오류가 발생하였지만, usbipd를 통한 WSL2 연결과 V4L2 설정을 조정하여 카메라 영상을 수신할 수 있었다.

최종적으로 Launch 실행 로그에서 Camera Node가 다음 설정으로 실행되는 것을 확인하였다.

```text
320x240 / MJPG / 10 FPS
```

---

# 5.2 YOLO Node

## 역할

YOLO Node는 Camera Node에서 발행한 영상 데이터를 구독하여 책상 위 물체를 인식한다.

객체 인식에는 YOLOv8n 모델을 사용하였다.

인식 결과는 객체 이름, 신뢰도, 바운딩 박스 좌표로 구성하여 `/yolo/detections` 토픽으로 발행한다.

## 데이터 흐름

```text
/camera/image
      |
      v
   YOLO Node
      |
      v
   YOLOv8n
      |
      v
 Object Detection
      |
      v
/yolo/detections
```

## 모델 설정

| 항목 | 설정 |
|---|---|
| 모델 | YOLOv8n |
| 모델 파일 | `yolov8n.pt` |
| 입력 이미지 크기 | 320 |
| Confidence | 0.35 |
| 실행 장치 | CPU |
| 발행 토픽 | `/yolo/detections` |
| 메시지 타입 | `ObjectDetectionArray` |

YOLO 추론 과정에서 다음 설정을 사용하였다.

```python
imgsz=320
conf=0.35
device='cpu'
verbose=False
```

## 객체 필터링

초기에는 YOLO가 검출한 객체를 그대로 전달하는 방식이었지만, 시스템 목적과 관계없는 객체를 제외하기 위해 클래스 필터링을 적용하였다.

현재 제외하도록 설정한 클래스는 다음과 같다.

- `person`
- `dining table`

따라서 사람이나 식탁 자체가 객체 선택 대상으로 전달되지 않도록 처리하였다.

## 이전 검출 결과 유지

객체가 한 프레임에서 검출되지 않았다고 해서 이전 바운딩 박스 정보를 즉시 삭제하면 객체 선택 과정에서 불안정성이 발생할 수 있다.

이를 고려하여 `is_stale` 필드를 커스텀 메시지에 추가하였다.

또한 객체가 검출되지 않는 경우에도 빈 검출 배열을 발행하도록 구성하여 Object Selection Node가 객체 유지 시간과 상태를 판단할 수 있도록 하였다.

## 영상 데이터 변환

`cv_bridge`를 사용하지 않고 ROS Image 메시지를 NumPy 배열로 직접 변환하는 방식을 사용하였다.

이는 현재 Python 가상환경의 NumPy 2.x와 ROS 2의 `cv_bridge` 사이에서 발생한 바이너리 호환성 문제를 피하기 위한 것이다.

사용한 변환 방식은 다음과 같다.

```python
frame = np.frombuffer(
    msg.data,
    dtype=np.uint8
).reshape(msg.height, msg.width, 3)

frame = frame.copy()
```

## 테스트

YOLO 모델 파일을 불러오고 카메라 영상에서 객체를 검출하는 테스트를 진행하였다.

별도 장시간 카메라 테스트에서 다음 결과를 확인하였다.

| 항목 | 결과 |
|---|---:|
| 처리 프레임 | 14,286 |
| 총 소요 시간 | 1,448.83초 |
| 평균 FPS | 9.86 |

ROS 2 노드 구성 과정에서는 다음 오류도 발생하였다.

```text
ObjectDetection has no attribute 'is_stale'
```

이는 Python 노드에서 사용하는 메시지 필드와 기존에 빌드된 커스텀 메시지 정의가 서로 달랐기 때문이다.

`ObjectDetection.msg`에 `is_stale`을 추가한 후 메시지 패키지를 다시 빌드하여 해결하였다.

---

# 5.3 MediaPipe Node

## 역할

MediaPipe Node는 카메라 영상에서 사용자의 손을 검출하고 21개의 손 랜드마크 좌표를 추출한다.

객체 선택 과정에서는 검지 끝의 위치가 중요하므로, MediaPipe가 제공하는 손 랜드마크 중 검지 끝 좌표를 이용하도록 구성하였다.

## 데이터 흐름

```text
/camera/image
      |
      v
 MediaPipe Node
      |
      v
 MediaPipe Hands
      |
      v
 21 Hand Landmarks
      |
      v
/mediapipe/hand_landmarks
```

## 주요 설정

| 항목 | 설정 |
|---|---|
| 라이브러리 | MediaPipe |
| 모델 파일 | `hand_landmarker.task` |
| 손 랜드마크 | 21개 |
| 발행 토픽 | `/mediapipe/hand_landmarks` |
| 메시지 타입 | `HandLandmarkArray` |

MediaPipe에서 추출한 랜드마크는 X, Y, Z 좌표로 구성한다.

이후 커스텀 메시지인 `HandLandmark`에 좌표 배열을 저장하고, 여러 손의 정보를 `HandLandmarkArray`로 묶어 발행한다.

## 모델 파일 경로 설정

초기에는 MediaPipe 모델 파일을 실행 경로 기준으로 찾도록 구성하였다.

하지만 ROS 2 패키지 설치 후 실행되는 환경에서는 소스 디렉터리와 실행 디렉터리가 달라 모델 파일을 찾지 못하는 문제가 발생하였다.

실제 오류는 다음과 같았다.

```text
FileNotFoundError:
hand_landmarker.task
```

이를 해결하기 위해 모델 파일을 패키지 내부에 배치하였다.

```text
desk_object_recognition/
├── models/
│   └── hand_landmarker.task
```

또한 `setup.py`에서 모델 파일을 설치 경로에 포함하도록 설정하고, `ament_index_python`의 `get_package_share_directory()`를 사용하여 설치된 패키지의 모델 파일을 찾도록 수정하였다.

모델 파일의 최종 경로 탐색 방식은 다음과 같다.

```python
model_path = (
    Path(get_package_share_directory('desk_object_recognition'))
    / 'models'
    / 'hand_landmarker.task'
)
```

이 방식은 ROS 2 패키지 설치 위치가 달라져도 패키지 공유 디렉터리를 기준으로 모델 파일을 찾을 수 있도록 한다.

## 테스트 및 오류 해결

최초 통합 실행 과정에서 모델 파일을 찾지 못하는 오류가 발생하였다.

이후 모델 파일을 패키지 내부에 복사하고 `setup.py`의 `data_files`에 등록하는 방식으로 수정하였다.

모델 파일은 약 7.5MB이며, 소스 패키지 내부에 존재하는 것을 확인하였다.

다만 모델 경로 수정 이후 실제 MediaPipe 노드의 최종 정상 실행 및 랜드마크 발행까지 완료되었는지는 별도의 통합 테스트를 통해 최종 확인해야 한다.

---

# 5.4 Object Selection Node

## 역할

Object Selection Node는 YOLO Node에서 전달받은 객체의 바운딩 박스와 MediaPipe Node에서 전달받은 검지 끝 좌표를 비교하여 사용자가 선택한 객체를 판단한다.

단순히 검지 끝이 객체 영역에 들어가는 순간 선택하는 것이 아니라, 일정 시간 동안 해당 객체를 가리키고 있을 때 선택하도록 구성하였다.

## 입력 및 출력

| 구분 | 토픽 | 메시지 타입 |
|---|---|---|
| 입력 1 | `/yolo/detections` | `ObjectDetectionArray` |
| 입력 2 | `/mediapipe/hand_landmarks` | `HandLandmarkArray` |
| 출력 | `/object/selected` | `SelectedObject` |

## 객체 선택 과정

```text
YOLO Detection
      |
      v
Bounding Box
      |
      +----------------+
                       |
                       v
                 Object Selection
                       ^
                       |
      +----------------+
      |
MediaPipe Hand Landmark
      |
      v
 Index Fingertip
```

검지 끝 좌표가 객체의 바운딩 박스 안에 위치하는지 확인한다.

바운딩 박스 내부에 검지 끝이 일정 시간 유지되면 해당 객체를 선택한 것으로 판단한다.

## 주요 선택 조건

| 항목 | 설정 |
|---|---|
| 객체 선택 유지 시간 | 1초 |
| 바운딩 박스 유지 시간 | 2초 |
| 동일 객체 매칭 허용 거리 | 40px |
| 입력 객체 정보 | YOLO Detection |
| 입력 손 정보 | MediaPipe Hand Landmark |
| 출력 | SelectedObject |

### ① 검지 위치 확인

MediaPipe에서 제공하는 21개 랜드마크 중 검지 끝의 좌표를 이용한다.

### ② 바운딩 박스 내부 확인

검지 끝 좌표가 다음 조건을 만족하는지 확인한다.

```text
x1 <= fingertip_x <= x2
y1 <= fingertip_y <= y2
```

### ③ 1초 유지 조건

검지 끝이 특정 객체의 바운딩 박스 내부에 1초 동안 유지되면 객체를 선택한 것으로 판단한다.

### ④ 바운딩 박스 유지

YOLO가 일시적으로 객체를 검출하지 못하는 경우를 고려하여 이전 바운딩 박스를 최대 2초 동안 유지하도록 구성하였다.

### ⑤ 동일 객체 매칭

객체가 다시 검출되었을 때 기존 객체와 동일한 객체인지 판단하기 위해 40px 기준의 위치 매칭 조건을 사용한다.

이를 통해 일시적인 검출 누락이나 바운딩 박스의 작은 위치 변화로 인해 객체 선택 상태가 불필요하게 초기화되는 문제를 줄이고자 하였다.

## 출력

객체가 최종 선택되면 다음 정보를 `SelectedObject` 메시지에 담는다.

- 객체 이름
- 객체 신뢰도
- 바운딩 박스 좌표
- 메시지 Header

해당 메시지는 `/object/selected` 토픽으로 발행한다.

---

# 5.5 Database Node

## 역할

Database Node는 Object Selection Node에서 최종 선택된 객체 정보를 구독하고 SQLite 데이터베이스에 저장한다.

객체 인식 결과 전체를 저장하는 것이 아니라, 사용자가 선택한 객체 정보를 저장하는 방식이다.

## 데이터 흐름

```text
/object/selected
        |
        v
  Database Node
        |
        v
      SQLite
        |
        v
    objects.db
```

## 데이터베이스 구성

데이터베이스 파일명은 다음과 같다.

```text
objects.db
```

테이블 이름은 다음과 같다.

```text
selected_objects
```

테이블의 컬럼 구조는 다음과 같다.

| 컬럼 | 자료형 | 설명 |
|---|---|---|
| id | INTEGER | 기본키, 자동 증가 |
| object_name | TEXT | 객체 이름 |
| confidence | REAL | 객체 신뢰도 |
| x1 | INTEGER | 바운딩 박스 좌측 상단 X |
| y1 | INTEGER | 바운딩 박스 좌측 상단 Y |
| x2 | INTEGER | 바운딩 박스 우측 하단 X |
| y2 | INTEGER | 바운딩 박스 우측 하단 Y |
| selected_at | TEXT | 객체 선택 시간 |

데이터베이스 테이블은 다음과 같은 SQL을 이용하여 생성한다.

```sql
CREATE TABLE IF NOT EXISTS selected_objects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    object_name TEXT,
    confidence REAL,
    x1 INTEGER,
    y1 INTEGER,
    x2 INTEGER,
    y2 INTEGER,
    selected_at TEXT
);
```

## 데이터 저장 과정

Database Node는 `/object/selected` 토픽을 구독한다.

객체 이름이 비어 있지 않은 경우 현재 시간을 기록하고, 객체 정보를 SQLite에 INSERT한다.

저장 후에는 데이터베이스 변경 사항을 commit한다.

## 실제 데이터베이스 확인

프로젝트 진행 중 데이터베이스 파일이 두 위치에서 확인되었다.

### ① ROS 2 설치 경로의 데이터베이스

```text
ros2_ws/install/desk_object_recognition/lib/database/objects.db
```

확인 결과:

```text
33 records
```

### ② 프로젝트 루트 경로의 데이터베이스

```text
database/objects.db
```

확인 결과:

```text
55 records
```

두 데이터베이스는 서로 다른 파일이며, 데이터가 합쳐진 상태가 아니다.

현재 Database Node가 실행 경로를 기준으로 생성한 데이터베이스는 ROS 2 패키지 설치 경로에 있는 파일이다.

따라서 실제 프로그램에서 저장한 데이터를 확인할 때는 다음 파일을 기준으로 확인한다.

```text
ros2_ws/install/desk_object_recognition/lib/database/objects.db
```

두 파일을 합치거나 기존 파일을 삭제하지 않고 각각 유지하였다.

## 테스트 결과

SQLite 데이터베이스 파일이 생성된 것을 확인하였다.

또한 VS Code의 SQLite 확장 기능을 이용하여 테이블과 저장된 데이터를 직접 확인하였다.

확인 당시 설치 경로의 데이터베이스에는 총 33개의 레코드가 저장되어 있었다.

---

# 5.6 Visualization Node

## 역할

Visualization Node는 전체 시스템에서 처리되는 결과를 하나의 화면에 표시하는 역할을 담당한다.

카메라 영상과 객체 인식 결과, 손 랜드마크, 최종 선택 객체 정보를 각각 구독하여 화면에 표시하도록 설계하였다.

## 구독 토픽

| 토픽 | 메시지 타입 | 역할 |
|---|---|---|
| `/camera/image` | `sensor_msgs/msg/Image` | 원본 카메라 영상 |
| `/yolo/detections` | `ObjectDetectionArray` | 객체 바운딩 박스 |
| `/mediapipe/hand_landmarks` | `HandLandmarkArray` | 손 랜드마크 |
| `/object/selected` | `SelectedObject` | 최종 선택 객체 |

## 시각화 항목

1. 카메라 원본 영상
2. YOLO 객체 바운딩 박스
3. 객체 이름 및 신뢰도
4. MediaPipe 손 랜드마크
5. 검지 끝 위치
6. 최종 선택 객체 이름
7. FPS 정보

Visualization Node는 다른 노드에서 발행한 데이터를 구독하여 화면에 표시하는 역할을 담당한다.

객체 인식이나 손 추적 알고리즘을 직접 수행하지 않고, 각 노드에서 처리된 결과를 받아 통합적으로 표시하는 구조이다.

---

# 6. ROS 2 Launch 시스템 구성

## 6.1 Launch 파일을 사용하는 이유

6개 노드를 각각 별도의 터미널에서 실행하면 노드 실행 순서와 환경 설정을 반복해야 한다.

또한 전체 시스템을 테스트할 때 여러 터미널을 관리해야 하는 불편함이 있다.

이를 해결하기 위해 ROS 2 Launch 기능을 사용하여 6개 노드를 한 번에 실행할 수 있도록 구성하였다.

## 6.2 Launch 파일 위치

```text
desk_object_recognition/
└── launch/
    └── desk_object_recognition.launch.py
```

## 6.3 실행 대상

Launch 파일에는 다음 6개 노드를 등록하였다.

```text
camera_node
yolo_node
mediapipe_node
object_selection_node
database_node
visualization_node
```

## 6.4 실행 명령어

환경 설정과 패키지 빌드가 완료된 상태에서 다음 명령어로 전체 시스템을 실행하도록 구성하였다.

```bash
ros2 launch desk_object_recognition desk_object_recognition.launch.py
```

## 프로젝트 시연 영상

[ROS2 프로젝트 시연 영상](recordings/ros2_demo_20261201.mp4)

## 6.5 Python 가상환경 및 ROS 2 환경 설정

현재 프로젝트는 ROS 2 Jazzy와 별도의 Python 가상환경을 함께 사용한다.

가상환경에는 YOLO, MediaPipe, OpenCV 등의 라이브러리가 설치되어 있다.

실행 전 환경 설정은 다음과 같다.

```bash
source /opt/ros/jazzy/setup.bash

source ~/ROS2-Desk-Object-Recognition/ros2_ws/install/setup.bash

source ~/ros2_vision_env/bin/activate

export PYTHONPATH="$VIRTUAL_ENV/lib/python3.12/site-packages:$PYTHONPATH"
```

현재 가상환경의 주요 버전은 다음과 같다.

| 항목 | 버전 |
|---|---|
| Python | 3.12.3 |
| NumPy | 2.5.5 |
| MediaPipe | 1.2.3 |
| Ultralytics | 8.4.222 |
| OpenCV | 5.1.0.95 |

## 6.6 cv_bridge 호환성 문제

개발 과정에서 `cv_bridge`를 사용하려 했으나 ROS 2 Jazzy에 설치된 `cv_bridge`가 NumPy 1.x 기반으로 빌드되어 있는 반면, 가상환경에서는 NumPy 2.5.5를 사용하고 있었다.

이로 인해 바이너리 호환성 문제가 발생하였다.

따라서 현재 프로젝트에서는 `cv_bridge`에 의존하지 않고 NumPy를 이용해 ROS Image 메시지를 직접 변환하는 방식을 사용하였다.

---

# 7. 빌드 및 테스트 과정

## 7.1 패키지 빌드

프로젝트는 `colcon`을 이용하여 빌드한다.

메시지 패키지와 Python 노드 패키지를 함께 빌드하는 기본 명령어는 다음과 같다.

```bash
deactivate 2>/dev/null || true

unset PYTHONPATH
unset VIRTUAL_ENV

source /opt/ros/jazzy/setup.bash

cd ~/ROS2-Desk-Object-Recognition/ros2_ws

colcon build --packages-up-to desk_object_recognition
```

Python 노드 패키지만 수정한 경우에는 다음 명령어를 이용한다.

```bash
colcon build --packages-select desk_object_recognition
```

## 7.2 메시지 패키지 테스트

커스텀 메시지 3종을 먼저 생성하고 빌드하였다.

이후 `is_stale` 필드와 손 랜드마크 메시지 2종을 추가하여 총 5종으로 확장하였다.

메시지 패키지 빌드가 정상적으로 완료되었으며, ROS 2 인터페이스 목록에서 생성된 메시지를 확인하였다.

## 7.3 YOLO 테스트

YOLOv8n 모델 파일을 불러오고 카메라 영상을 이용한 객체 인식 테스트를 진행하였다.

별도 장시간 카메라 테스트에서 평균 9.86 FPS를 확인하였다.

이후 ROS 2 YOLO Node에서 객체 인식 결과를 커스텀 메시지로 구성하도록 수정하였다.

마지막으로 `person`, `dining table` 클래스 제외 조건을 적용하고 Python 패키지를 다시 빌드하였다.

확인된 빌드 결과:

```text
Starting >>> desk_object_recognition
Finished <<< desk_object_recognition [2.44s]

Summary: 1 package finished
```

## 7.4 MediaPipe 테스트 및 모델 경로 수정

MediaPipe 모델 파일이 ROS 2 패키지 설치 경로에 포함되지 않아 실행 중 FileNotFoundError가 발생하였다.

이를 해결하기 위해 모델 파일을 패키지 내부에 복사하고 `setup.py`의 `data_files`에 등록하였다.

또한 `get_package_share_directory()`를 이용하여 설치된 패키지의 모델 경로를 가져오도록 변경하였다.

## 7.5 데이터베이스 테스트

Database Node에서 SQLite 파일이 생성되는 것을 확인하였다.

설치 경로에 생성된 데이터베이스를 VS Code에서 열어 실제 저장된 레코드를 확인하였다.

확인 당시 총 33개의 레코드가 저장되어 있었다.

## 7.6 Launch 실행 테스트

6개 노드를 하나의 Launch 파일에 등록하였다.

최초 실행에서는 다음 두 가지 문제가 발생하였다.

1. MediaPipe Node에서 `hand_landmarker.task` 파일을 찾지 못함
2. YOLO Node에서 `ObjectDetection` 메시지의 `is_stale` 필드를 찾지 못함

각 문제의 원인을 확인하고 다음과 같이 수정하였다.

| 오류 | 원인 | 수정 |
|---|---|---|
| MediaPipe 모델 파일 오류 | 모델 파일이 설치 경로에 포함되지 않음 | setup.py에 모델 파일 등록 및 패키지 공유 경로 사용 |
| is_stale 속성 오류 | 메시지 정의와 Python 코드의 필드 불일치 | ObjectDetection.msg 수정 및 메시지 재빌드 |

이후 Python 패키지 재빌드를 완료하였다.

다만 수정 이후 6개 노드 전체의 최종 실행 및 데이터 흐름이 모두 정상적으로 동작하는지는 추가 통합 테스트가 필요하다.

---

# 8. 주요 오류 및 해결 내용

| 번호 | 문제 | 원인 | 해결 방법 |
|---|---|---|---|
| 1 | WSL2에서 USB 카메라 접근 불가 | USB 장치 전달 문제 | usbipd-win으로 USB 연결 |
| 2 | 카메라 FPS 저하 | 해상도 및 픽셀 포맷 설정 | 320×240 MJPG, 10 FPS 설정 |
| 3 | JPEG 손상 및 영상 수신 오류 | 카메라 프레임 수신 과정의 불안정성 | V4L2 및 OpenCV 설정 조정 |
| 4 | cv_bridge 호환성 오류 | NumPy 2.x와 기존 cv_bridge 바이너리 호환성 | NumPy 직접 변환 방식 적용 |
| 5 | MediaPipe 모델 파일 오류 | ROS 2 설치 경로에 모델 파일 누락 | setup.py data_files 및 패키지 공유 경로 사용 |
| 6 | is_stale 속성 오류 | 커스텀 메시지 정의와 노드 코드 불일치 | 메시지 정의 수정 및 재빌드 |
| 7 | 데이터베이스 파일 위치 혼동 | 실행 파일 기준 상대 경로 사용 | 실제 활성 DB 경로 확인 |
| 8 | 이전 워크스페이스 경고 | 기존 install 경로의 stale underlay 참조 | 현재 패키지 빌드 및 실행 상태와 구분하여 확인 |

---

# 9. 현재까지의 구현 및 테스트 결과

## 9.1 구현 현황

| 구성 요소 | 구현 내용 | 확인 상태 |
|---|---|---|
| USB 카메라 | WSL2 연결 및 OpenCV 영상 획득 | 확인 |
| Camera Node | ROS Image 발행 구조 | 구현 및 실행 로그 확인 |
| YOLO Node | YOLOv8n 객체 인식 및 메시지 발행 | 구현, 개별 카메라 테스트 확인 |
| MediaPipe Node | 손 랜드마크 추출 및 메시지 발행 | 구현, 모델 경로 수정 |
| Object Selection Node | 1초 선택, 2초 박스 유지, 40px 매칭 | 구현 및 Launch 로그 확인 |
| Database Node | SQLite 저장 | 데이터베이스 생성 및 33개 레코드 확인 |
| Visualization Node | 영상 및 처리 결과 표시 | 구현 |
| Custom Messages | 사용자 정의 메시지 5종 | 빌드 완료 |
| Launch | 6개 노드 실행 구성 | 파일 구성 및 초기 실행 오류 확인 후 수정 |

## 9.2 확인된 주요 수치

| 항목 | 결과 |
|---|---:|
| 카메라 해상도 | 320 × 240 |
| 카메라 설정 FPS | 10 |
| 별도 카메라 테스트 평균 FPS | 약 7.5 |
| 장시간 YOLO 카메라 테스트 FPS | 9.86 |
| YOLO 입력 이미지 크기 | 320 |
| YOLO Confidence | 0.35 |
| 객체 선택 유지 시간 | 1초 |
| 바운딩 박스 유지 시간 | 2초 |
| 동일 객체 매칭 거리 | 40px |
| SQLite 활성 데이터베이스 레코드 | 33개 |
| 커스텀 메시지 종류 | 5종 |
| 전체 ROS 2 노드 | 6개 |

위 수치는 각각의 개별 설정 및 테스트에서 확인된 값이며, 6개 노드가 동시에 실행되는 최종 통합 성능을 의미하지 않는다.

---

# 10. 향후 작업 및 추가 검증

현재까지 노드 구조, 커스텀 메시지, 토픽 통신 구조, 데이터베이스 및 Launch 파일 구성을 진행하였다.

향후에는 각 노드의 독립적인 동작뿐 아니라 전체 시스템이 연결된 상태에서 데이터가 정상적으로 전달되는지 확인해야 한다.

## 10.1 각 노드의 토픽 통신 확인

다음 토픽들이 실제로 발행되는지 확인한다.

```bash
ros2 topic list -t
```

확인 대상:

```text
/camera/image
/yolo/detections
/mediapipe/hand_landmarks
/object/selected
```

각 토픽의 메시지 수신 여부는 다음 명령어로 확인한다.

```bash
ros2 topic echo /yolo/detections
```

```bash
ros2 topic echo /mediapipe/hand_landmarks
```

```bash
ros2 topic echo /object/selected
```

## 10.2 객체 선택 기능 검증

다음 조건을 중심으로 검증한다.

- 검지 끝이 객체 바운딩 박스 내부에 진입하는지
- 1초 유지 조건이 정상적으로 적용되는지
- 객체를 선택하지 않고 이동할 경우 잘못된 선택이 발생하지 않는지
- YOLO 검출이 일시적으로 누락되어도 2초 동안 바운딩 박스가 유지되는지
- 동일 객체 매칭에서 40px 기준이 정상적으로 적용되는지
- 여러 객체가 동시에 검출될 때 올바른 객체가 선택되는지

## 10.3 SQLite 저장 검증

객체 선택 이벤트가 발생했을 때 다음 항목을 확인한다.

- 객체 이름
- 신뢰도
- 바운딩 박스 좌표
- 선택 시간
- 중복 저장 여부

또한 프로그램 실행 중 발생한 선택 이벤트가 실제 데이터베이스에 정상적으로 기록되는지 확인한다.

## 10.4 시각화 검증

Visualization Node에서 다음 정보가 정상적으로 표시되는지 확인한다.

- 원본 카메라 영상
- YOLO 바운딩 박스
- 객체 이름
- 손 랜드마크
- 검지 끝 위치
- 선택된 객체 이름
- FPS

## 10.5 전체 시스템 성능 검증

최종적으로 6개 노드를 동시에 실행한 상태에서 다음 항목을 측정할 필요가 있다.

- 전체 시스템 평균 FPS
- YOLO 추론 시간
- MediaPipe 처리 시간
- 노드 간 메시지 전달 지연
- CPU 사용률
- 메모리 사용량
- 장시간 실행 안정성

개별 YOLO 테스트에서 확인한 9.86 FPS와 전체 시스템 실행 FPS는 구분하여 평가해야 한다.

---

# 11. 결론

본 프로젝트에서는 ROS 2 기반의 책상 위 물체 인식 및 선택 정보 저장 시스템을 구현하기 위해 전체 기능을 6개의 독립적인 노드로 분리하였다.

Camera Node는 USB 카메라 영상을 획득하고, YOLO Node는 객체를 인식하며, MediaPipe Node는 손 랜드마크를 추출한다.

Object Selection Node는 검지 끝 좌표와 객체 바운딩 박스를 비교하여 사용자가 선택한 객체를 판단한다. Database Node는 선택된 객체 정보를 SQLite에 저장하고, Visualization Node는 전체 처리 결과를 화면에 표시하도록 구성하였다.

또한 노드 간 데이터 전달을 위해 총 5종의 커스텀 메시지를 정의하고 ROS 2 Topic 통신 구조를 구축하였다.

개발 과정에서는 WSL2 USB 카메라 연결, 카메라 프레임 수신 성능, NumPy와 cv_bridge의 호환성, 커스텀 메시지 필드 불일치, MediaPipe 모델 파일 설치 경로 등 여러 문제를 확인하고 수정하였다.

현재까지 USB 카메라 연결, YOLO 카메라 테스트, 커스텀 메시지 빌드, SQLite 데이터 저장 및 6개 노드의 Launch 구성 작업을 진행하였다.

향후에는 전체 노드를 동시에 실행하여 영상 획득부터 객체 선택, 데이터베이스 저장 및 시각화까지 이어지는 전체 데이터 흐름을 검증하고, 시스템의 실시간 처리 성능과 장시간 실행 안정성을 평가할 예정이다.
