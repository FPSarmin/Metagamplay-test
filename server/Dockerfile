FROM python:3.12

WORKDIR /app

# Копируем зависимости и устанавливаем их
COPY ./requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем исходный код
COPY ./app/ ./
COPY ./config.json .

# Запускаем сервер
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]