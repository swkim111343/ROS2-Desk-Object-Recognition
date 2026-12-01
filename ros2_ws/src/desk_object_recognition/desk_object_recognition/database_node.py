import sqlite3

from pathlib import Path
from datetime import datetime

import rclpy
from rclpy.node import Node

from desk_object_recognition_msgs.msg import SelectedObject


class DatabaseNode(Node):

    def __init__(self):
        super().__init__('database_node')

        database_dir = (
            Path(__file__).resolve().parents[3]
            / 'database'
        )

        database_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        database_path = database_dir / 'objects.db'

        self.connection = sqlite3.connect(
            str(database_path)
        )

        self.cursor = self.connection.cursor()

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS selected_objects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                object_name TEXT,
                confidence REAL,
                x1 INTEGER,
                y1 INTEGER,
                x2 INTEGER,
                y2 INTEGER,
                selected_at TEXT
            )
        """)

        self.connection.commit()

        self.subscription = self.create_subscription(
            SelectedObject,
            '/object/selected',
            self.selected_callback,
            10
        )

        self.get_logger().info(
            f'SQLite 연결 완료: {database_path}'
        )

    def selected_callback(self, msg):

        if not msg.name:
            return

        selected_at = datetime.now().isoformat(
            timespec='seconds'
        )

        self.cursor.execute("""
            INSERT INTO selected_objects (
                object_name,
                confidence,
                x1, y1, x2, y2,
                selected_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            msg.name,
            msg.confidence,
            msg.x1,
            msg.y1,
            msg.x2,
            msg.y2,
            selected_at
        ))

        self.connection.commit()

        self.get_logger().info(
            f'DB 저장 완료: {msg.name}'
        )

    def destroy_node(self):

        self.connection.close()

        super().destroy_node()


def main(args=None):

    rclpy.init(args=args)

    node = DatabaseNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()