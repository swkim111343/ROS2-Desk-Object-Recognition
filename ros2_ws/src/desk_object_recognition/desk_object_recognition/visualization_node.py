import cv2
import numpy as np
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from sensor_msgs.msg import CompressedImage

from desk_object_recognition_msgs.msg import (
    ObjectDetectionArray,
    HandLandmarkArray,
    SelectedObject
)


HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]


class VisualizationNode(Node):

    def __init__(self):
        super().__init__('visualization_node')

        self.frame = None

        self.detections = []
        self.hands = []

        self.selected_object = None

        self.last_frame_time = None
        self.fps = 0.0

        self.create_subscription(
            CompressedImage,
            '/camera/image',
            self.image_callback,
            qos_profile_sensor_data
        )

        self.create_subscription(
            ObjectDetectionArray,
            '/object/tracked_detections',
            self.detection_callback,
            qos_profile_sensor_data
        )

        self.create_subscription(
            HandLandmarkArray,
            '/mediapipe/hand_landmarks',
            self.hand_callback,
            qos_profile_sensor_data
        )

        self.create_subscription(
            SelectedObject,
            '/object/selected',
            self.selected_callback,
            10
        )

        self.timer = self.create_timer(
            0.03,
            self.display
        )

        self.get_logger().info(
            'Visualization Node 실행'
        )

    def image_callback(self, msg):

        # JPEG 압축 데이터를 OpenCV 이미지로 디코딩
        self.frame = cv2.imdecode(
            np.frombuffer(
                msg.data,
                dtype=np.uint8
            ),
            cv2.IMREAD_COLOR
        )

        if self.frame is None:
            self.get_logger().warning(
                'JPEG 이미지 디코딩 실패'
            )
            return

        now = time.monotonic()

        if self.last_frame_time is not None:

            dt = now - self.last_frame_time

            if dt > 0:
                current_fps = 1.0 / dt

                self.fps = (
                    0.8 * self.fps
                    + 0.2 * current_fps
                    if self.fps > 0
                    else current_fps
                )

        self.last_frame_time = now

    def detection_callback(self, msg):

        self.detections = msg.detections

    def hand_callback(self, msg):

        self.hands = msg.hands

    def selected_callback(self, msg):

        self.selected_object = msg

    def is_selected(self, detection):

        if self.selected_object is None:
            return False

        if detection.name != self.selected_object.name:
            return False

        dx = (
            detection.x1 + detection.x2
        ) // 2

        dy = (
            detection.y1 + detection.y2
        ) // 2

        sx = (
            self.selected_object.x1
            + self.selected_object.x2
        ) // 2

        sy = (
            self.selected_object.y1
            + self.selected_object.y2
        ) // 2

        distance = (
            (dx - sx) ** 2
            + (dy - sy) ** 2
        ) ** 0.5

        return distance <= 40

    def draw_detections(self, frame):

        for detection in self.detections:

            x1 = detection.x1
            y1 = detection.y1
            x2 = detection.x2
            y2 = detection.y2

            if self.is_selected(detection):

                color = (0, 0, 255)

                label = 'SELECTED: ' + detection.name

            elif detection.is_stale:

                color = (0, 165, 255)

                label = 'HOLD: ' + detection.name

            else:

                color = (0, 255, 0)

                label = detection.name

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
                0.45,
                color,
                1
            )

    def draw_hands(self, frame):

        height, width, _ = frame.shape

        for hand in self.hands:

            points = []

            for i in range(21):

                x = int(hand.landmarks_x[i] * width)

                y = int(hand.landmarks_y[i] * height)

                points.append((x, y))

            for start, end in HAND_CONNECTIONS:

                cv2.line(
                    frame,
                    points[start],
                    points[end],
                    (255, 255, 0),
                    2
                )

            for point in points:

                cv2.circle(
                    frame,
                    point,
                    3,
                    (0, 255, 255),
                    -1
                )

            # 검지 끝 Landmark 8
            fingertip = points[8]

            cv2.circle(
                frame,
                fingertip,
                7,
                (0, 0, 255),
                -1
            )

            cv2.putText(
                frame,
                'INDEX',
                (fingertip[0] + 5, fingertip[1] - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (0, 0, 255),
                1
            )

    def draw_status(self, frame):

        cv2.putText(
            frame,
            f'FPS: {self.fps:.2f}',
            (10, 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1
        )

        if self.selected_object is not None:

            text = (
                'SELECTED: '
                + self.selected_object.name
            )

            cv2.putText(
                frame,
                text,
                (10, 45),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 0, 255),
                2
            )

    def display(self):

        if self.frame is None:
            return

        frame = self.frame.copy()

        self.draw_detections(frame)

        self.draw_hands(frame)

        self.draw_status(frame)

        cv2.imshow(
            'ROS2 Desk Object Recognition',
            frame
        )

        key = cv2.waitKey(1) & 0xFF

        if key == ord('q'):

            self.get_logger().info(
                'Visualization 종료 요청'
            )

            rclpy.shutdown()

    def destroy_node(self):

        cv2.destroyAllWindows()

        super().destroy_node()


def main(args=None):

    rclpy.init(args=args)

    node = VisualizationNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()