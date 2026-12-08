FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Установка uv из PyPI
RUN pip install --no-cache-dir uv

# Установка зависимостей проекта в системное окружение Python 3.12
COPY pyproject.toml ./
RUN uv pip install --system --no-cache -r pyproject.toml

# Копирование исходного кода приложения
COPY app/ ./app

EXPOSE 8000

# Запуск FastAPI через uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]