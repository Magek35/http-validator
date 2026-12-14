import zlib

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


app = FastAPI(
    title="HTTP File Validator",
    description="HTTP-валидатор больших файлов с потоковым чтением",
    version="1.0.0"
)

# Максимальный размер файла: 10 МБ
MAX_FILE_SIZE = 10 * 1024 * 1024


# Размер порции для чтения файла: 64 КБ
# (память зависит от размера порции, а не от размера файла)
CHUNK_SIZE = 64 * 1024

@app.post("/upload")
async def upload_file(request: Request):
    # Сначала проверка заголовок, тело ещё не читали - так проще отсечь плохой запрос
    # Проверяка заголовок Content-Length
    content_length = request.headers.get("content-length")

    # нет длины - не знаем, сколько ждать -> 400 (ошибка клиента)
    if content_length is None:
        return error_response(400, "Нет заголовка Content-Length")

    # заголовки приходят строками, поэтому переводим в int
    try:
        content_length = int(content_length)
    except ValueError:
        return error_response(400, "Content-Length должен быть числом")

    if content_length < 0:
        return error_response(
            400,
            "Content-Length не может быть отрицательным"
        )

    # 413 = Payload Too Large. Это быстрая проверка по заявленному размеру
    if content_length > MAX_FILE_SIZE:
        return error_response(
            413,
            "Файл слишком большой. Максимум: 10 МБ"
        )


    # Проверка заголовка Content-Type
    content_type = request.headers.get("content-type", "")


    # 415 = Unsupported Media Type: принимаем только сырые байты
    if content_type != "application/octet-stream":
        return error_response(
            415,
            "Content-Type должен быть application/octet-stream"
        )

    # Проверка кастомного заголовка X-Validate-Mode
    validate_mode = request.headers.get("x-validate-mode", "").lower()

    if validate_mode not in ("text", "binary"):
        return error_response(
            400,
            "X-Validate-Mode должен быть text или binary"
        )

    total_size = 0   # сколько байт действительно пришло
    crc = 0          # CRC32 копится постепенно, по кускам
    file_start = b""  # только начало файла, не весь файл

    try:
        # Читает тело запроса порциями,  не целиком
        # (иначе await request.body() загрузил бы всё в RAM)
        async for chunk in request.stream():
            total_size += len(chunk)

            # Проверка лимита во время чтения
            # (Content-Length мог соврать, считаем реальные байты)
            if total_size > MAX_FILE_SIZE:
                return error_response(
                    413,
                    "Файл слишком большой. Максимум: 10 МБ"
                )

            # Сохраняет только начало файла для проверки магических байтов
            if len(file_start) < 10:
                file_start += chunk

            # Считает контрольную сумму CRC32
            crc = zlib.crc32(chunk, crc)

    except Exception:
        # ошибка на нашей стороне или обрыв при чтении -> 500
        return error_response(
            500,
            "Внутренняя ошибка при чтении файла"
        )

    # Проверяем, что файл не пустой
    # 422 = запрос корректный по форме, но содержимое не подходит
    if total_size == 0:
        return error_response(422, "Файл пустой")

    # Проверяем, что размер совпадает с Content-Length
    if total_size != content_length:
        return error_response(
            400,
            "Размер файла не совпадает с Content-Length"
        )

    # Валидация текстового файла
    if validate_mode == "text":
        # проверяем по началу файла: если оно не декодируется как UTF-8, это не текст
        try:
            file_start.decode("utf-8")
        except UnicodeDecodeError:
            return error_response(
                422,
                "Файл не является корректным UTF-8 текстом"
            )

        return JSONResponse(
            status_code=200,
            content={
                "status": "ok",
                "mode": "text",
                "size": total_size,
                "crc32": crc
            }
        )

    # Валидация бинарного файла
    # здесь binary = проверка на PDF по сигнатуре в начале
    if not file_start.startswith(b"%PDF-"):
        return error_response(422, "Файл не является PDF")

    return JSONResponse(
        status_code=200,
        content={
            "status": "ok",
            "mode": "binary",
            "size": total_size,
            "crc32": crc
        }
    )

# общий формат ошибок, чтобы не повторять JSONResponse в каждом месте
def error_response(status_code: int, message: str):
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "error",
            "message": message
        }
    )