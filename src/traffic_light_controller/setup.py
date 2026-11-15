from setuptools import setup

package_name = 'traffic_light_controller'

setup(
    name=package_name,
    version='0.0.0',
    packages=[package_name],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Eren',
    maintainer_email='eren@example.com',
    description='Traffic light controller using gazebo set_light_properties',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'controller_node = traffic_light_controller.controller_node:main',
        ],
    },
)

