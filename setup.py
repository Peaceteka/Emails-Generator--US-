from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="email-verification-tester",
    version="0.1.0",
    author="Your Name",
    author_email="your.email@example.com",
    description="A production-quality end-to-end test system for user registration and email verification testing",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/Peaceteka/Emails-Generator--US-",
    packages=find_packages(),
    classifiers=[
        "Programming Language :: Python :: 3.10",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.10",
    install_requires=[
        "aiohttp>=3.9.1",
        "beautifulsoup4>=4.12.2",
        "faker>=19.3.0",
        "python-dotenv>=1.0.0",
        "requests>=2.31.0",
    ],
    entry_points={
        "console_scripts": [
            "generate-accounts=generate_accounts:main",
        ],
    },
)
