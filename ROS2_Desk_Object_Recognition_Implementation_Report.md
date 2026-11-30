# ROS2 Desk Object Recognition 구현 진행 보고서

- 작성일: 2026-11-30
- 저장소: https://github.com/swkim111343/ROS2-Desk-Object-Recognition
- 환경: Windows 11, WSL2 Ubuntu 24.04, ROS 2 Jazzy
- 언어: Python

## 1. 프로젝트 목표

카메라로 책상 위 물체를 인식하고, 사용자가 검지 손가락으로 특정 물체를 가리키면 해당 객체를 선택하는 시스템을 구현한다. 이후 ROS 2 노드와 DDS Topic으로 기능을 분리하고 선택된 객체 정보를 SQLite에 저장하는 것을 목표로 한다.

| 노드 | 역할 | 주요 기능 |
|---|---|---|
| ① Camera Node | 영상 획득 | USB 카메라 영상 수집 및 발행 |
| ② YOLO Node | 객체 인식 | 영상 구독, 객체 검출 및 Bounding Box 발행 |
| ③ MediaPipe Node | 손 추적 | 영상 구독, 손 랜드마크 및 검지 끝 좌표 발행 |
| ④ Object Selection Node | 객체 선택 | YOLO 검출 결과와 검지 좌표를 결합하여 객체 선택 |
| ⑤ Database Node | 데이터 저장 | 선택된 객체 정보를 SQLite에 저장 |

현재는 ROS 2 노드 분리 전 단계로, OpenCV, YOLOv8n, MediaPipe를 하나의 Python 통합 프로그램에서 실행해 핵심 비전 기능을 구현하고 테스트했다.

## 2. 개발 환경 및 기술

| 구분 | 내용 |
|---|---|
| OS | Windows 11 / WSL2 Ubuntu 24.04 |
| ROS 2 | Jazzy (후속 노드 통합 단계에서 사용) |
| 언어 | Python |
| 카메라 | Microsoft LifeCam HD-3000 |
| 영상 처리 | OpenCV |
| 객체 인식 | YOLOv8n |
| 손 추적 | MediaPipe Tasks HandLandmarker |
| 데이터베이스 | SQLite (후속 구현 예정) |
| 노드 통신 | ROS 2 DDS Topic (후속 구현 예정) |

주요 설정:
- 영상 해상도: 320×240
- 카메라 출력: MJPG, 약 10 FPS 설정
- YOLO 입력 크기: 320
- YOLO confidence threshold: 0.35
- YOLO 실행 장치: CPU
- `person` 클래스는 객체 선택 대상에서 제외
- MediaPipe 손 추적: 최대 2개 손
- 검지 끝 기준: Landmark 8
- 객체 선택 확정 시간: 1초
- 검출 실패 시 Bounding Box 유지: 최대 2초

## 3. 구현한 기능

### 3.1 카메라 영상 획득
OpenCV와 V4L2를 이용해 WSL2에서 USB 카메라 영상을 획득한다. MJPG, 320×240 설정으로 영상 처리 부담을 줄였다.

### 3.2 YOLOv8n 객체 검출
YOLOv8n 사전 학습 모델로 객체를 검출하고 클래스 이름, confidence, Bounding Box `(x1, y1, x2, y2)`를 추출한다. `person` 클래스는 제외한다.
<img width="915" height="750" alt="스크린샷 2026-11-30 101741" src="https://github.com/user-attachments/assets/8cae397f-0cc8-46cc-9fd6-9e7a54d4d5ab" />

### 3.3 MediaPipe 손 추적
MediaPipe Tasks HandLandmarker로 손의 21개 랜드마크를 검출한다. 검지 끝 Landmark 8의 정규화 좌표를 영상 픽셀 좌표로 변환한다.
<img width="942" height="737" alt="스크린샷 2026-11-30 102303" src="https://github.com/user-attachments/assets/4a599d9b-a54a-42b4-aab3-6ef213bcbbb9" />

### 3.4 검지 기반 객체 선택
검지 끝 좌표가 객체 Bounding Box 내부에 들어오면 선택 후보로 판단한다. 동일 객체를 1초 이상 연속해서 가리키면 선택을 확정한다.

### 3.5 Bounding Box 임시 유지
손이 물체를 가려 YOLO 검출이 일시적으로 끊기는 상황에 대응하기 위해 마지막 검출 Bounding Box를 최대 2초 유지한다. 실제 검출이 재개되면 새 좌표로 갱신하며, 마지막 실제 검출 시각을 기준으로 유지 시간을 계산한다.






https://github.com/user-attachments/assets/3a203c2d-35cd-4d51-8afc-41385ed1ce05




## 4. 테스트 및 측정 결과

| 테스트 | 측정 결과 |
|---|---:|
| 카메라 단독 | 평균 약 7.79 FPS |
| YOLO 단독 | 평균 약 9.86 FPS |
| MediaPipe 단독 | 평균 약 9.92 FPS |
| YOLO + MediaPipe 통합 | 평균 약 9.84 FPS |
| 통합 테스트 프레임 수 | 5,094 frames |
| 통합 테스트 시간 | 약 517.77초 |

※ 위 값은 현재 수행한 테스트 로그의 측정값이다. 측정 구간과 실행 환경에 따라 FPS는 달라질 수 있으며, 반복 실험을 통한 최종 성능 지표로 단정하지 않는다.

기능 테스트에서는 1초 이상 가리킬 때 선택되는 동작과 YOLO 검출이 끊겼을 때 Bounding Box를 최대 2초 유지하는 동작을 확인했다.

## 5. 발생한 문제점 및 수정 사항

### 문제 1. WSL2에서 USB 카메라 인식
- **문제:** Windows에 연결된 카메라가 WSL2에서 바로 인식되지 않았다.
- **대응:** Windows의 `usbipd`를 이용해 USB 장치를 WSL2에 연결하고, Ubuntu에서 `/dev/video*` 장치와 V4L2 접근을 확인했다.

### 문제 2. 카메라 영상 형식 및 해상도
- **문제:** 영상 형식과 해상도에 따라 획득 안정성과 처리 속도가 달라졌다.
- **대응:** MJPG 형식(USB 전송 대역폭을 절약하기위해)을 적용하고 해상도를 320×240으로 제한했다. 카메라 FPS는 약 10 FPS로 설정했다.

### 문제 3. YOLO와 MediaPipe 동시 실행 부담
- **문제:** 두 모델을 함께 실행하면 CPU 처리 부담과 프레임 처리 지연이 발생할 수 있다.
- **대응:** YOLOv8n 경량 모델, 입력 크기 320, 320×240 카메라 해상도를 사용했다. 통합 실행 테스트에서 평균 약 9.84 FPS를 측정했다.

### 문제 4. 손이 물체를 가리면 YOLO 검출이 끊기는 현상
- **문제:** 손이 물체를 가릴 때 Bounding Box가 사라져 선택 과정이 중단될 수 있었다.
- **대응:** 마지막으로 검출된 Bounding Box를 최대 2초 유지하고, 재검출되면 최신 좌표로 갱신하도록 수정했다.
- **남은 한계:** 이는 실제 물체 이동을 추적하는 알고리즘이 아니다. 가려진 동안 물체가 움직이면 이전 위치에 Bounding Box가 남을 수 있다.

### 문제 5. 의도하지 않은 순간 선택 가능성
- **문제:** 검지가 Bounding Box에 잠깐 들어오는 것만으로 선택되면 오선택이 발생할 수 있다.
- **대응:** 동일 객체를 1초 이상 연속해서 가리킬 때만 선택을 확정하도록 했다.

## 6. 현재 구현 상태

| 기능 | 상태 |
|---|---|
| USB 카메라 영상 획득 | 구현 및 테스트 |
| YOLOv8n 객체 검출 | 구현 및 테스트 |
| MediaPipe 손 추적 | 구현 및 테스트 |
| 검지 끝 좌표 추출 | 구현 및 테스트 |
| 검지 기반 Bounding Box 선택 | 구현 및 테스트 |
| 1초 선택 확정 | 구현 및 테스트 |
| Bounding Box 최대 2초 유지 | 구현 및 테스트 |
| ROS 2 노드별 분리 | 미구현 |
| ROS 2 DDS Topic 통신 | 미구현 |
| 사용자 정의 ROS 2 메시지 | 미구현 |
| SQLite 저장 노드 | 미구현 |
| 전체 ROS 2 통합 테스트 | 미구현 |

현재 구현은 ROS 2 노드 통신 전의 비전 기능 통합 테스트 단계다. ROS 2 노드와 DDS 통신이 이미 구현된 것으로 오해하지 않도록 구분한다.

## 7. 향후 구현 계획

1. **Camera Node:** OpenCV 영상 획득 후 `sensor_msgs/Image`로 `/camera/image` 발행
2. **YOLO Node:** `/camera/image` 구독, 객체 검출 결과 발행
3. **MediaPipe Node:** `/camera/image` 구독, 검지 끝 좌표 발행
4. **Object Selection Node:** 객체 검출 결과와 검지 좌표를 받아 1초 선택 및 2초 Bounding Box 유지 로직 수행
5. **Database Node:** 선택된 객체 정보를 구독해 SQLite에 저장
6. **통합 테스트:** DDS Topic, timestamp 동기화, FPS, 선택 동작 검증

## 8. 결론

OpenCV, YOLOv8n, MediaPipe를 결합해 책상 위 물체 인식과 검지 기반 객체 선택 기능을 구현했다. 검지 끝이 Bounding Box 내부에 1초 이상 위치하면 객체를 선택하며, 손에 의해 YOLO 검출이 일시적으로 중단되는 문제를 완화하기 위해 마지막 Bounding Box를 최대 2초 유지한다.

개별 기능 및 통합 테스트에서 동작을 확인했고, 통합 테스트에서 평균 약 9.84 FPS를 측정했다. 다음 단계에서는 현재 통합 코드를 기준으로 Camera, YOLO, MediaPipe, Object Selection, Database 기능을 ROS 2 노드로 분리하고 DDS Topic 통신을 적용할 예정이다.
