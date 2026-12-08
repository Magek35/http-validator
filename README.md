# http-validator

# HTTP-валидатор больших файлов

Простой HTTP-сервер на FastAPI, который принимает файл через POST-запрос и проверяет его на лету.

## Что проверяется

- Заголовок `Content-Length`
- Заголовок `Content-Type`
- Кастомный заголовок `X-Validate-Mode`
- Размер файла
- Контрольную сумму CRC32
- Для текстовых файлов — кодировку UTF-8
- Для бинарных файлов — магические байты PDF

## Как запустить

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Сервер будет доступен по адресу:

```text
http://127.0.0.1:8000
```

## Как отправить файл

### Текстовый файл

```bash
curl -X POST http://127.0.0.1:8000/upload \
  -H "Content-Type: application/octet-stream" \
  -H "X-Validate-Mode: text" \
  --data-binary @test.txt
```

### Бинарный PDF-файл

```bash
curl -X POST http://127.0.0.1:8000/upload \
  -H "Content-Type: application/octet-stream" \
  -H "X-Validate-Mode: binary" \
  --data-binary @document.pdf
```

## Коды ответов

| Код | Когда возвращается |
|---|---|
| 200 | Файл прошёл проверку |
| 400 | Неверные заголовки или размер файла |
| 413 | Файл слишком большой |
| 415 | Неверный Content-Type |
| 422 | Файл не проходит валидацию |
| 500 | Внутренняя ошибка сервера |