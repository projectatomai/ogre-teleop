from setuptools import setup
import os
from glob import glob

package_name = 'ogre_teleop'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
        (os.path.join('share', package_name, 'web_interface/templates'), glob('web_interface/templates/*')),
        (os.path.join('share', package_name, 'web_interface/static'), glob('web_interface/static/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Jetson User',
    maintainer_email='user@example.com',
    description='Web-based teleoperation for Project Ogre mecanum drive robot',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'motor_control_node = ogre_teleop.motor_control_node:main',
            'camera_node = ogre_teleop.camera_node:main',
            'web_teleop_node = ogre_teleop.web_teleop_node:main',
        ],
    },
)
