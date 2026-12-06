import cv2
import numpy as np

from pathlib import Path
from ultralytics import YOLO

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from sensor_msgs.msg import CompressedImage

from desk_object_recognition_msgs.msg import (
    ObjectDetection,
    ObjectDetectionArray
)


class YoloNode(Node):

    def __init__(self):
        super().__init__('yolo_node')

        model_path = (
            Path(__file__).resolve().parents[3]
            / 'yolov8n.pt'
        )

        self.model = YOLO(str(model_path))

        self.subscription = self.create_subscription(
            CompressedImage,
            '/camera/image',
            self.image_callback,
            qos_profile_sensor_data
        )

        self.publisher = self.create_publisher(
            ObjectDetectionArray,
            '/yolo/detections',
            qos_profile_sensor_data
        )

        self.get_logger().info(
            'YOLO Node 실행: imgsz=320, conf=0.35, CPU'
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

        results = self.model.predict(
            frame,
            imgsz=320,
            conf=0.35,
            device='cpu',
            verbose=False
        )

        output = ObjectDetectionArray()

        output.header = msg.header

        for result in results:

            for box in result.boxes:

                class_id = int(box.cls[0])

                class_name = self.model.names[class_id]

                if class_name in ('person', 'dining table'):
                    continue

                detection = ObjectDetection()

                detection.name = class_name

                detection.confidence = float(
                    box.conf[0]
                )

                x1, y1, x2, y2 = map(
                    int,
                    box.xyxy[0].tolist()
                )

                detection.x1 = x1
                detection.y1 = y1
                detection.x2 = x2
                detection.y2 = y2

                detection.is_stale = False

                output.detections.append(detection)

        # 검출 결과가 없어도 빈 메시지를 발행해야
        # Object Selection Node에서 2초 유지 처리가 가능함.
        self.publisher.publish(output)


def main(args=None):

    rclpy.init(args=args)

    node = YoloNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()