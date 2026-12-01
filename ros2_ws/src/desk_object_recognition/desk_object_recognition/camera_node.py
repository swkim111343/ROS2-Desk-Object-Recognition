import cv2

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from sensor_msgs.msg import Image


class CameraNode(Node):

    def __init__(self):
        super().__init__('camera_node')

        self.publisher = self.create_publisher(
            Image,
            '/camera/image',
            qos_profile_sensor_data
        )

        self.camera = cv2.VideoCapture(
            0,
            cv2.CAP_V4L2
        )

        self.camera.set(
            cv2.CAP_PROP_FOURCC,
            cv2.VideoWriter_fourcc(*'MJPG')
        )

        self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
        self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
        self.camera.set(cv2.CAP_PROP_FPS, 10)

        self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        if not self.camera.isOpened():
            raise RuntimeError('카메라를 열 수 없습니다.')

        self.timer = self.create_timer(
            1.0 / 10.0,
            self.publish_frame
        )

        self.get_logger().info(
            'Camera Node 실행: 320x240 / MJPG / 10 FPS'
        )

    def publish_frame(self):

        ret, frame = self.camera.read()

        if not ret:
            self.get_logger().warning(
                '카메라 프레임 수신 실패'
            )
            return

        height, width, _ = frame.shape

        msg = Image()

        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'camera'

        msg.height = height
        msg.width = width

        msg.encoding = 'bgr8'
        msg.is_bigendian = 0
        msg.step = width * 3

        msg.data = frame.tobytes()

        self.publisher.publish(msg)

    def destroy_node(self):

        if self.camera.isOpened():
            self.camera.release()

        super().destroy_node()


def main(args=None):

    rclpy.init(args=args)

    node = CameraNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()