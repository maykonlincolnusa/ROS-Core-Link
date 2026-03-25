from setuptools import find_packages, setup

package_name = "intelligent_security_system"

setup(
    name=package_name,
    version="1.0.0",
    packages=find_packages(exclude=["test"]),
    include_package_data=True,
    zip_safe=False,
    install_requires=["setuptools"],
    description="Distributed ROS 2 intelligent security system package.",
    license="Apache-2.0",
)
