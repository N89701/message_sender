# Simple Notification Service

Простой Python микросервис для надежной отправки уведомлений пользователям через Email, SMS и Telegram с использованием RabbitMQ и логики повторных попыток.

## 🚀 Возможности

- **Простая архитектура**: Чистый Python без фреймворков
- **Множественные провайдеры**: Email, SMS, Telegram
- **Надежная доставка**: RabbitMQ с подтверждениями и Dead Letter Queue
- **Автоматический fallback**: Если один способ не работает, пробует другой
- **Retry логика**: Экспоненциальная задержка между попытками
- **Приоритизация**: Настраиваемый порядок провайдеров
- **Мониторинг**: Структурированное логирование
- **Docker**: Готовая контейнеризация с docker-compose

## 🏗️ Архитектура
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   HTTP API      │    │    RabbitMQ      │    │   Consumer      │
│   (aiohttp)     │───▶│    (Queue)       │───▶│   (Worker)      │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                                        │
                                                        ▼
                                              ┌─────────────────┐
                                              │  Notification   │
                                              │    Service      │
                                              └─────────────────┘
                                                        │
                                                        ▼
                                              ┌─────────────────┐
                                              │   Providers     │
                                              │ Email│SMS│Telegram│
                                              └─────────────────┘
```


## 🛠️ Установка и запуск

1. Склонировать репозиторий

2. Настройка переменных окружения

```bash
make setup
```
Отредактируйте `.env` файл при необходимости

### 3. Запуск с Docker Compose

```bash
make build
make up
```
Сервис будет доступен на:
- **API**: http://localhost:8080
- **RabbitMQ Management**: http://localhost:15672 (admin/password)

### 4. Проверка работы

```bash
# Проверка здоровья сервиса
curl http://localhost:8080/health
```

## 📚 API Документация

### Отправка уведомления

```http
POST /notifications/send
Content-Type: application/json

{
  "user_id": "user123",
  "contacts": {
    "email": "user@example.com",
    "phone": "+1234567890",
    "telegram_chat_id": "123456789"
  },
  "title": "Важное уведомление",
  "content": "Текст уведомления",
  "notification_type": "email",  // опционально
  "priority": "high",
  "metadata": {
    "source": "system"
  }
}
```


### Ответ

```json
{
  "id": "uuid",
  "status": "pending",
  "message": "Notification queued for processing"
}
```

## 🔄 Логика работы

1. **Получение запроса**: HTTP API получает запрос на отправку уведомления
2. **Очередь**: Сообщение помещается в RabbitMQ очередь
3. **Обработка**: Consumer забирает сообщение из очереди
4. **Выбор провайдера**: Определяется доступный провайдер по приоритету
5. **Отправка**: Попытка отправки через выбранный провайдер
6. **Fallback**: При неудаче - попытка следующего провайдера
7. **Retry**: При полной неудаче - повторная попытка через время
8. **DLQ**: После исчерпания попыток - в Dead Letter Queue

## 🛡️ Надежность

- **Persistent сообщения**: Сообщения сохраняются на диске RabbitMQ
- **Manual acknowledgment**: Подтверждение только после успешной отправки
- **Dead Letter Queue**: Сохранение неудачных сообщений
- **Exponential backoff**: Увеличение задержки между попытками

## 🔧 Настройка провайдеров

### Email (Gmail)

1. Включите 2FA в Google аккаунте
2. Создайте App Password
3. Используйте App Password в `EMAIL_PASSWORD`

### Telegram

1. Создайте бота через @BotFather
2. Получите токен бота
3. Узнайте chat_id пользователя (можно через @userinfobot)

### SMS

Используйте любой SMS провайдер с REST API. Пример для Twilio:

```env
SMS_API_URL=https://api.twilio.com/2010-04-01/Accounts/{AccountSid}/Messages.json
SMS_API_KEY=your-twilio-auth-token
```

## 🚀 Production готовность

Для production развертывания:

1. **Переменные окружения**: Используйте секреты
2. **Масштабирование**: Запустите несколько consumer процессов
3. **Балансировка**: Используйте load balancer для API

Контакт для вопросов: Tg: @NikolayKhvan