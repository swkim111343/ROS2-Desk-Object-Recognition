cmake_minimum_required(VERSION 3.8)
project(desk_object_recognition_msgs)

# GCC 또는 Clang 컴파일러 사용 시 경고 옵션 활성화
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# ROS 2 빌드 시스템 의존성
find_package(ament_cmake REQUIRED)

# 사용자 정의 메시지(.msg) 파일을 생성하기 위한 패키지
find_package(rosidl_default_generators REQUIRED)

# 메시지에서 사용하는 표준 메시지 패키지
# ObjectDetectionArray.msg와 SelectedObject.msg에서 std_msgs/Header 사용
find_package(std_msgs REQUIRED)

# 사용자 정의 메시지 인터페이스 등록
rosidl_generate_interfaces(${PROJECT_NAME}
  # YOLO가 검출한 객체 하나의 정보
  "msg/ObjectDetection.msg"

  # 한 프레임에서 검출된 여러 객체의 정보
  "msg/ObjectDetectionArray.msg"

  # 사용자가 최종 선택한 객체의 정보
  "msg/SelectedObject.msg"
  "msg/HandLandmark.msg"
  "msg/HandLandmarkArray.msg"
  # 사용자 정의 메시지에서 사용하는 외부 의존성
  DEPENDENCIES std_msgs
)

# 다른 패키지에서도 생성된 메시지를 사용할 수 있도록 의존성 내보내기
ament_export_dependencies(rosidl_default_runtime)

# ROS 2 패키지 설정 완료
ament_package()
