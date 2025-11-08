# Use the official python base image
FROM python:3.13

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Set the working directory in the container
WORKDIR /app

# Copy the pyproject.toml and uv.lock files
COPY ./pyproject.toml ./uv.lock ./

# Install dependencies using uv
RUN uv sync --frozen --no-cache --no-dev

# IF needed you can install additional system dependencies here
# RUN apt-get update && apt-get install ffmpeg libsm6 libxext6 poppler-utils tesseract-ocr  -y

# Copy the rest of the application code to the working directory
COPY ./ .

# Expose the port on which the application will run
EXPOSE $PORT

# Set the command to run the application using uv
CMD uv run gunicorn -k uvicorn.workers.UvicornWorker --access-logfile - --workers 2 --threads 1 -b 0.0.0.0:$PORT --timeout 3600 app.main:app
