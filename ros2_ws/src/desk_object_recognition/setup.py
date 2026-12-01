from setuptools import find_packages, setup
from glob import glob
import os

# 프로젝트 루트의 models 디렉터리
package_name = 'desk_object_recognition'

setup(
    name=package_name,
    version='0.0.0',

    packages=find_packages(exclude=['test']),
    data_files=[
        (
            'share/ament_index/resource_index/packages',
            ['resource/' + package_name]
        ),
        (
            'share/' + package_name,
            ['package.xml']
        ),
        (
            os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')
        ),
        (
            os.path.join('share', package_name, 'models'),
            glob('models/*.task')
        ),
    ],
    install_requires=['setuptools'],
    zip_safe=True,

    maintainer='seonwookim',
    maintainer_email='newswdddddd@gmail.com',
    description='ROS 2 based desk object recognition system',
    license='Apache-2.0',

    extras_require={
        'test': [
            'pytest',
        ],
    },

   entry_points={
    'console_scripts': [
        'camera_node = desk_object_recognition.camera_node:main',
        'yolo_node = desk_object_recognition.yolo_node:main',
        'mediapipe_node = desk_object_recognition.mediapipe_node:main',
        'object_selection_node = desk_object_recognition.object_selection_node:main',
        'database_node = desk_object_recognition.database_node:main',
        'visualization_node = desk_object_recognition.visualization_node:main',
    ],
},
)
