import time

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from desk_object_recognition_msgs.msg import (
    ObjectDetectionArray,
    SelectedObject
)


BBOX_HOLD_SECONDS = 2.0
SELECTION_HOLD_SECONDS = 1.0
OBJECT_DISTANCE_THRESHOLD = 40


class ObjectSelectionNode(Node):

    def __init__(self):
        super().__init__('object_selection_node')

        self.tracked_objects = []

        self.candidate_object = None
        self.candidate_start_time = None
        self.candidate_published = False

        self.subscription_yolo = self.create_subscription(
            ObjectDetectionArray,
            '/yolo/detections',
            self.yolo_callback,
            qos_profile_sensor_data
        )

        self.subscription_hand = self.create_subscription(
            __import__(
                'desk_object_recognition_msgs.msg',
                fromlist=['HandLandmarkArray']
            ).HandLandmarkArray,
            '/mediapipe/hand_landmarks',
            self.hand_callback,
            qos_profile_sensor_data
        )

        self.tracked_publisher = self.create_publisher(
            ObjectDetectionArray,
            '/object/tracked_detections',
            qos_profile_sensor_data
        )

        self.selected_publisher = self.create_publisher(
            SelectedObject,
            '/object/selected',
            10
        )

        self.get_logger().info(
            'Object Selection Node 실행: 선택 1초 / 박스 유지 2초'
        )

    def center(self, obj):

        return (
            (obj['x1'] + obj['x2']) // 2,
            (obj['y1'] + obj['y2']) // 2
        )

    def is_same_object(self, a, b):

        if a['name'] != b['name']:
            return False

        ax, ay = self.center(a)
        bx, by = self.center(b)

        distance = (
            (ax - bx) ** 2 + (ay - by) ** 2
        ) ** 0.5

        return distance <= OBJECT_DISTANCE_THRESHOLD

    def yolo_callback(self, msg):

        now = time.monotonic()

        previous_objects = self.tracked_objects

        updated_objects = []

        matched_indices = set()

        for detection in msg.detections:

            current = {
                'name': detection.name,
                'confidence': detection.confidence,
                'x1': detection.x1,
                'y1': detection.y1,
                'x2': detection.x2,
                'y2': detection.y2,
                'last_seen': now,
                'is_stale': False
            }

            matched_index = None
            min_distance = float('inf')

            for index, previous in enumerate(previous_objects):

                if index in matched_indices:
                    continue

                if previous['name'] != current['name']:
                    continue

                px, py = self.center(previous)
                cx, cy = self.center(current)

                distance = (
                    (px - cx) ** 2 + (py - cy) ** 2
                ) ** 0.5

                if (
                    distance <= OBJECT_DISTANCE_THRESHOLD
                    and distance < min_distance
                ):

                    matched_index = index
                    min_distance = distance

            if matched_index is not None:
                matched_indices.add(matched_index)

            updated_objects.append(current)

        # ------------------------------------------------
        # 현재 검출되지 않은 객체의 Bounding Box 유지
        # ------------------------------------------------

        for index, previous in enumerate(previous_objects):

            if index in matched_indices:
                continue

            elapsed = now - previous['last_seen']

            # 마지막 검출 이후 2초 이내라면 유지
            if elapsed <= BBOX_HOLD_SECONDS:

                previous['is_stale'] = True

                updated_objects.append(previous)

        self.tracked_objects = updated_objects

        # ------------------------------------------------
        # 유지 중인 객체까지 포함하여 발행
        # ------------------------------------------------

        output = ObjectDetectionArray()

        output.header = msg.header

        for obj in self.tracked_objects:

            detection = __import__(
                'desk_object_recognition_msgs.msg',
                fromlist=['ObjectDetection']
            ).ObjectDetection()

            detection.name = obj['name']
            detection.confidence = obj['confidence']

            detection.x1 = obj['x1']
            detection.y1 = obj['y1']
            detection.x2 = obj['x2']
            detection.y2 = obj['y2']

            detection.is_stale = obj['is_stale']

            output.detections.append(detection)

        self.tracked_publisher.publish(output)

    def hand_callback(self, msg):

        now = time.monotonic()

        candidate = None

        # ------------------------------------------------
        # 모든 손의 검지 끝 Landmark 8 검사
        # ------------------------------------------------

        for hand in msg.hands:

            x = int(hand.landmarks_x[8] * 320)
            y = int(hand.landmarks_y[8] * 240)

            for obj in self.tracked_objects:

                if (
                    obj['x1'] <= x <= obj['x2']
                    and obj['y1'] <= y <= obj['y2']
                ):

                    candidate = obj
                    break

            if candidate is not None:
                break

        # ------------------------------------------------
        # 손가락이 어떤 객체도 가리키지 않는 경우
        # ------------------------------------------------

        if candidate is None:

            self.candidate_object = None
            self.candidate_start_time = None
            self.candidate_published = False

            return

        # ------------------------------------------------
        # 새로운 선택 후보인지 확인
        # ------------------------------------------------

        if (
            self.candidate_object is None
            or not self.is_same_object(
                self.candidate_object,
                candidate
            )
        ):

            self.candidate_object = candidate.copy()

            self.candidate_start_time = now

            self.candidate_published = False

            return

        # ------------------------------------------------
        # 동일 객체를 1초 이상 가리키는지 확인
        # ------------------------------------------------

        elapsed = now - self.candidate_start_time

        if (
            elapsed >= SELECTION_HOLD_SECONDS
            and not self.candidate_published
        ):

            self.publish_selected(candidate)

            self.candidate_published = True

    def publish_selected(self, obj):

        msg = SelectedObject()

        msg.header.stamp = self.get_clock().now().to_msg()

        msg.header.frame_id = 'camera'

        msg.name = obj['name']
        msg.confidence = obj['confidence']

        msg.x1 = obj['x1']
        msg.y1 = obj['y1']
        msg.x2 = obj['x2']
        msg.y2 = obj['y2']

        self.selected_publisher.publish(msg)

        self.get_logger().info(
            f'객체 선택 완료: {obj["name"]}'
        )


def main(args=None):

    rclpy.init(args=args)

    node = ObjectSelectionNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()