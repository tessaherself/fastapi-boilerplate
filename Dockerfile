# Use the official pyhton base image
FROM python:3.13

# Set the working directory in the container
WORKDIR /app

# Copy the requirements file to the working directory
COPY ./requirements.txt ./requirements.txt

# Install the Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# IF needed you can install additional system dependencies here
# RUN apt-get update && apt-get install ffmpeg libsm6 libxext6 poppler-utils tesseract-ocr  -y

# Copy the rest of the application code to the working directory
COPY ./ .

# Expose the port on which the application will run
EXPOSE $PORT

RUN pip install gunicorn

# Set the command to run the application
CMD gunicorn -k uvicorn.workers.UvicornWorker --access-logfile - --workers 2 --threads 1 -b 0.0.0.0:$PORT --timeout 3600 app.main:app
