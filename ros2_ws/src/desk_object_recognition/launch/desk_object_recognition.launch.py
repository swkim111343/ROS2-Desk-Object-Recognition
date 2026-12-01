from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    return LaunchDescription([

        # 1. USB 카메라 영상 발행
        Node(
            package='desk_object_recognition',
            executable='camera_node',
            name='camera_node',
            output='screen'
        ),

        # 2. YOLO 객체 인식
        Node(
            package='desk_object_recognition',
            executable='yolo_node',
            name='yolo_node',
            output='screen'
        ),

        # 3. MediaPipe 손 추적
        Node(
            package='desk_object_recognition',
            executable='mediapipe_node',
            name='mediapipe_node',
            output='screen'
        ),

        # 4. 객체 선택 판단
        Node(
            package='desk_object_recognition',
            executable='object_selection_node',
            name='object_selection_node',
            output='screen'
        ),

        # 5. SQLite 데이터베이스 저장
        Node(
            package='desk_object_recognition',
            executable='database_node',
            name='database_node',
            output='screen'
        ),

        # 6. 영상 및 인식 결과 시각화
        Node(
            package='desk_object_recognition',
            executable='visualization_node',
            name='visualization_node',
            output='screen'
        ),

    ])
