# Production-Ready FastAPI Boilerplate

## Overview

This repository provides a robust and scalable boilerplate for building FastAPI applications. It's designed with production readiness in mind, incorporating best practices for structure, configuration, logging, and deployment. It specifically includes integrations and considerations for:

* **MongoDB:** Configured for use with MongoDB, including support for Atlas Vector Search index creation.
* **Docker:** Fully containerized for consistent development and deployment.
* **Deployment Flexibility:** Supports local development, building images for registry pushes (e.g., ECR), and direct deployment to VMs using Docker Compose with automated updates via Watchtower.
* **Clean Code Principles:** Structured to promote maintainability and readability.
* **Asynchronous Operations:** Leverages FastAPI's async capabilities and Gevent workers for high performance.
* **Environment-Based Configuration:** Uses `pydantic-settings` for flexible configuration management.
* **Structured Logging & Error Tracking:** Integrated custom logging and Sentry support.

## Features

* **FastAPI Framework:** Modern, fast web framework for building APIs.
* **MongoDB Integration:** Seamless connection using `pymongo`, automatic creation of specified collections and Atlas Vector Search indexes.
* **Dockerized Environment:**
    * `docker-compose.yml` for local development and potential CI/CD image builds.
    * `docker-compose-prod.yml` tailored for VM/server deployments using images from a container registry (like AWS ECR) with Watchtower for updates.
    * Optimized `Dockerfile`.
* **Production-Grade Server:** Uses Gunicorn with Gevent workers.
* **Configuration Management:** Centralized settings via `pydantic-settings` (.env/environment variables).
* **Structured Logging:** Custom setup for clear logs.
* **Error Tracking:** Optional Sentry integration.
* **CORS Middleware:** Configurable cross-origin resource sharing.
* **Lifespan Management:** Handles application startup/shutdown events (DB checks, Sentry init).
* **Modular Structure:** Organizes code logically (core, db, utils, etc.).
* **Developer Experience:** `pre-commit` support, helpful startup messages, conditional API docs.

## Technology Stack

* **Backend:** Python 3.11, FastAPI
* **Database:** MongoDB
* **WSGI Server:** Gunicorn with Gevent workers
* **Containerization:** Docker, Docker Compose
* **Configuration:** Pydantic Settings
* **Error Tracking:** Sentry (Optional)
* **Caching/Task Queue (Optional):** Redis

## Running Locally (Development)

Follow these steps to get the application running on your local machine for development:

1.  **Prerequisites:**
    * Git
    * Docker & Docker Compose
    * A running MongoDB instance (local or cloud) and its connection string.

2.  **Clone the Repository:**
    ```bash
    git clone <your-repository-url>
    cd <repository-directory>
    ```

3.  **Configure Environment Variables:**
    * Copy the example environment file:
        ```bash
        cp example.env .env
        ```
    * **Edit the `.env` file** and provide your specific values, especially:
        * `MONGO_CONNECTION_STRING`: Your MongoDB connection URI.
        * `MONGO_DB_NAME`: The database name to use.
        * Ensure `CURRENT_ENVIRONMENT=local`.
        * Set `PROJECT_NAME`.
        * Optionally configure `SENTRY_DSN`, `FRONTEND_URL`.

    **Important:** The `.env` file contains configuration and potentially secrets. It is listed in `.gitignore` and should **never** be committed to version control.

4.  **Build and Run with Docker Compose:**
    ```bash
    docker-compose up --build -d
    ```
    * This command uses the `docker-compose.yml` file.
    * It builds the `app` image based on the `Dockerfile` if it doesn't exist or if changes are detected.
    * It starts the `app` container and, if defined, the `redis` container.
    * `-d` runs the containers in the background.

5.  **Redis Service (Optional):**
    * The `docker-compose.yml` includes a `redis` service definition.
    * **If your application does not use Redis**, you can safely remove the `redis` service definition from `docker-compose.yml` and remove `redis` from the `depends_on` list in the `app` service definition.

6.  **Access the Application:**
    * **API Endpoint:** `http://localhost:8000` (or the `PORT` defined in `.env`).
    * **API Documentation (enabled in `local` environment):**
        * Swagger UI: `http://localhost:8000/docs`
        * ReDoc: `http://localhost:8000/redoc`

7.  **View Logs:**
    ```bash
    docker-compose logs -f app
    ```

8.  **Stop the Application:**
    ```bash
    docker-compose down
    ```

## Configuration

Configuration is handled by `app.core.settings.py`, utilizing `pydantic-settings`. It loads settings from environment variables, which Docker Compose can conveniently source from the `.env` file during local development. Ensure all required variables (like `MONGO_CONNECTION_STRING`, `MONGO_DB_NAME`) are set either in `.env` for local runs or as actual environment variables in deployment environments.

## Clean Code & Best Practices

The boilerplate promotes clean code through a modular structure (separating database logic, core settings, utilities, etc.), centralized configuration, type hinting, structured logging, and the use of `pre-commit` for automated code quality checks.

## MongoDB Integration

* **Connection:** Managed via `app.db.connect.MongoDBConnection`.
* **Automatic Setup:** On application startup, it can check for the existence of specified collections and create them if they don't exist. (commented out)

## Deployment Strategies

This boilerplate supports multiple deployment approaches:

1.  **Local Development:** Use `docker-compose up` as described above.

2.  **Building Images for Registries (e.g., AWS ECR for ECS/Lambda):**
    * The `Dockerfile` defines how to build the application image.
    * In a CI/CD pipeline, you can use Docker commands (or `docker-compose build app`) to build the image.
    * Tag the built image appropriately for your container registry (e.g., AWS ECR).
    * Push the tagged image to the registry.
    * This image can then be used in ECS Task Definitions, Kubernetes deployments, AWS Lambda container images, etc.

3.  **Deployment to VMs/Servers with Docker Compose & Watchtower:**
    * The `docker-compose-prod.yml` file is designed for this scenario.
    * **Prerequisites:** Docker and Docker Compose installed on the target server. AWS credentials configured for ECR access (e.g., via `~/.aws/credentials` which is volume-mounted to Watchtower, or using environment variables `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` for Watchtower).
    * **Setup:**
        * Place the `docker-compose-prod.yml` file on the server.
        * Create a `.env` file on the server containing the *production* environment variables (DB connection strings, secrets, ECR repo details like `AWS_ECR_REPO_URL`, `IMAGE_NAME`, `IMAGE_TAG`). **Secure this file appropriately.**
        * Run `docker-compose -f docker-compose-prod.yml up -d`.
    * **How it works:**
        * The `app` service pulls the specified image (`${AWS_ECR_REPO_URL}/${IMAGE_NAME}:${IMAGE_TAG}`) from ECR.
        * The `watchtower` service monitors the same ECR image reference. When a new image is pushed to ECR with that tag (e.g., updating the `latest` tag), Watchtower automatically pulls the new image and restarts the `app` container.
    * **Redis Service (Optional):** Similar to the local setup, the `redis` service in `docker-compose-prod.yml` is optional. Remove it from the file if your application doesn't require Redis in production. Ensure you also remove it from the `depends_on` list for the `app` service if you remove Redis.

## Development Tooling

### Code Quality with Pre-commit

`pre-commit` helps maintain consistent code style and quality.

1.  **Install:**
    ```bash
    pip install -r requirements-dev.txt
    pre-commit install
    ```
    *(Ensure you have a `.pre-commit-config.yaml` file defining the hooks you want to run, e.g., black, flake8, isort).*

2.  **Usage:** `pre-commit` runs automatically on `git commit`. To run manually:
    ```bash
    pre-commit run --all-files
    ```

## Contributing

Contributions are welcome. Please create a feature branch, make your changes (including tests and passing pre-commit checks), and open a Pull Request.