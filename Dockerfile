# Use the official Python image as a base image
FROM python:3.12

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set the working directory in the container
WORKDIR /app

# Install system dependencies (added supervisor)
RUN apt-get update && apt-get install -y \
    libpq-dev gcc supervisor \
    && apt-get clean

# Install Python dependencies
COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY .env.prod .env

# Copy the Django application code into the container
COPY . /app/

RUN mkdir -p /app/media && chmod -R 777 /app/media

# Copy supervisor config
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Expose the port the app runs on
EXPOSE 8000

# Run supervisord to manage all processes
CMD ["sh", "-c", "python manage.py migrate --noinput && exec /usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf"]