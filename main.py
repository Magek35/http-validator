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
CHUNK_SIZE = 64 * 1024


@app.post("/upload")
async def upload_file(request: Request):
    # Проверяем заголовок Content-Length
    content_length = request.headers.get("content-length")

    if content_length is None:
        return error_response(400, "Нет заголовка Content-Length")

    try:
        content_length = int(content_length)
    except ValueError:
        return error_response(400, "Content-Length должен быть числом")

    if content_length < 0:
        return error_response(
            400,
            "Content-Length не может быть отрицательным"
        )

    if content_length > MAX_FILE_SIZE:
        return error_response(
            413,
            "Файл слишком большой. Максимум: 10 МБ"
        )

    # Проверяем заголовок Content-Type
    content_type = request.headers.get("content-type", "")

    if content_type != "application/octet-stream":
        return error_response(
            415,
            "Content-Type должен быть application/octet-stream"
        )

    # Проверяем кастомный заголовок X-Validate-Mode
    validate_mode = request.headers.get("x-validate-mode", "").lower()

    if validate_mode not in ("text", "binary"):
        return error_response(
            400,
            "X-Validate-Mode должен быть text или binary"
        )

    total_size = 0
    crc = 0
    file_start = b""

    try:
        # Читаем тело запроса порциями, а не целиком
        async for chunk in request.stream():
            total_size += len(chunk)

            # Проверяем лимит во время чтения
            if total_size > MAX_FILE_SIZE:
                return error_response(
                    413,
                    "Файл слишком большой. Максимум: 10 МБ"
                )

            # Сохраняем только начало файла для проверки магических байтов
            if len(file_start) < 10:
                file_start += chunk

            # Считаем контрольную сумму CRC32
            crc = zlib.crc32(chunk, crc)

    except Exception:
        return error_response(
            500,
            "Внутренняя ошибка при чтении файла"
        )

    # Проверяем, что файл не пустой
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


def error_response(status_code: int, message: str):
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "error",
            "message": message
        }
    )