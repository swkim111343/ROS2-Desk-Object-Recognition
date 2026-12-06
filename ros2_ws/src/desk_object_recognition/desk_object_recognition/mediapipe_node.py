import cv2
import time
import numpy as np
import mediapipe as mp

from pathlib import Path

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from sensor_msgs.msg import CompressedImage
from ament_index_python.packages import get_package_share_directory
from desk_object_recognition_msgs.msg import (
    HandLandmark,
    HandLandmarkArray
)


class MediaPipeNode(Node):

    def __init__(self):
        super().__init__('mediapipe_node')

        model_path = (
            Path(get_package_share_directory('desk_object_recognition'))
            / 'models'
            / 'hand_landmarker.task'
        )

        base_options = mp.tasks.BaseOptions(
            model_asset_path=str(model_path)
        )

        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=2
        )

        self.detector = (
            mp.tasks.vision.HandLandmarker.create_from_options(
                options
            )
        )

        self.last_timestamp = 0

        self.subscription = self.create_subscription(
            CompressedImage,
            '/camera/image',
            self.image_callback,
            qos_profile_sensor_data
        )

        self.publisher = self.create_publisher(
            HandLandmarkArray,
            '/mediapipe/hand_landmarks',
            qos_profile_sensor_data
        )

        self.get_logger().info(
            'MediaPipe Node 실행: 최대 2개 손 검출'
        )

    def image_callback(self, msg):

        # JPEG 압축 데이터를 OpenCV 이미지로 디코딩
        frame = cv2.imdecode(
            np.frombuffer(
                msg.data,
                dtype=np.uint8
            ),
            cv2.IMREAD_COLOR
        )

        if frame is None:
            self.get_logger().warning(
                'JPEG 이미지 디코딩 실패'
            )
            return

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb_frame
        )

        timestamp_ms = max(
            self.last_timestamp + 1,
            int(time.monotonic() * 1000)
        )

        self.last_timestamp = timestamp_ms

        results = self.detector.detect_for_video(
            mp_image,
            timestamp_ms
        )

        output = HandLandmarkArray()

        output.header = msg.header

        if results.hand_landmarks:

            for hand_index, landmarks in enumerate(
                results.hand_landmarks
            ):

                hand = HandLandmark()

                # 손 방향과 신뢰도
                if (
                    results.handedness
                    and hand_index < len(results.handedness)
                ):

                    category = results.handedness[hand_index][0]

                    hand.handedness = category.category_name
                    hand.confidence = float(category.score)

                # 고정 크기 배열이므로 append() 사용 금지
                for i, landmark in enumerate(landmarks):

                    hand.landmarks_x[i] = float(landmark.x)

                    hand.landmarks_y[i] = float(landmark.y)


                output.hands.append(hand)

        self.publisher.publish(output)

    def destroy_node(self):

        self.detector.close()

        super().destroy_node()


def main(args=None):

    rclpy.init(args=args)

    node = MediaPipeNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()