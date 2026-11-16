import shlex
import base64
from typing import Optional, Sequence
from requests import Response, PreparedRequest
import base64
import json
import time
from datetime import datetime, timezone


def _is_likely_text(data: bytes, *, max_nonprintable_ratio: float = 0.3) -> bool:
    """
    Heuristic: true nếu data trông giống text UTF-8 (hoặc chủ yếu là printable).
    """
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False

    nonprintable = 0
    for ch in text:
        # Cho phép: khoảng trắng, printable, xuống dòng, tab, carriage return
        if ch.isprintable() or ch in ("\n", "\r", "\t"):
            continue
        nonprintable += 1

    if not text:
        return True

    return (nonprintable / len(text)) <= max_nonprintable_ratio


def _format_curl_tokens(
    tokens: Sequence[str],
    *,
    pretty: bool,
    continuation_style: str,
) -> str:
    line_continuations = {
        "unix": "\\",
        "windows": "`",  # PowerShell
    }

    try:
        line_continuation = line_continuations[continuation_style]
    except KeyError as exc:
        raise ValueError(
            "continuation_style must be either 'unix' or 'windows'"
        ) from exc

    quoted_tokens = [shlex.quote(token) for token in tokens]
    if not pretty:
        return " ".join(quoted_tokens)

    return (f" {line_continuation}\n  ").join(quoted_tokens)


def response_to_curl(
    resp: Response,
    *,
    pretty: bool = True,
    continuation_style: str = "unix",  # "unix" hoặc "windows" (PowerShell)
    binary_strategy: str = "base64",  # "base64" hoặc "text"
) -> str:
    """
    Chuyển 1 `requests.Response` thành 1 lệnh curl tương đương nhất có thể.

    - Giữ nguyên:
        + method
        + url
        + headers
        + body (text / json / form / multipart / binary)
    - `pretty=True`  -> lệnh nhiều dòng
      `pretty=False` -> lệnh một dòng
    - `continuation_style` (chỉ dùng khi `pretty=True`):
        + "unix":    dùng dấu '\\'
        + "windows": dùng dấu '`' của PowerShell
    - `binary_strategy`:
        + "base64":  nếu body là binary, dùng:
                     printf '...' | base64 -d | curl ... --data-binary @-
        + "text":    cố gắng nhét trực tiếp vào --data-binary (có thể không an toàn nếu dữ liệu rất “bẩn”)
    """
    req: PreparedRequest = resp.request

    method: str = req.method or "GET"
    url: str = req.url or ""

    # Chuẩn bị danh sách token cho phần `curl ...`
    curl_tokens = ["curl"]

    # Method
    if method.upper() != "GET":
        curl_tokens += ["-X", method.upper()]

    # Headers: giữ nguyên hết
    for k, v in req.headers.items():
        if k == 'User-Agent' or k == 'Accept-Encoding':
            continue
        header_str = f"{k}: {v}"
        curl_tokens += ["-H", header_str]

    # Body
    body: Optional[bytes] = None
    raw_body = req.body

    if raw_body is not None:
        if isinstance(raw_body, bytes):
            body = raw_body
        elif isinstance(raw_body, str):
            body = raw_body.encode("utf-8")
        else:
            # Ví dụ như dict / custom object, requests đã serialize trước đó,
            # nên giờ chỉ còn lại bản đã serialize trong raw_body (thường là bytes hoặc str).
            body = str(raw_body).encode("utf-8")

    # URL (để cuối cùng)
    curl_tokens.append(url)

    # Nếu không có body -> chỉ là curl + method + headers + url
    if body is None or len(body) == 0:
        return _format_curl_tokens(
            curl_tokens,
            pretty=pretty,
            continuation_style=continuation_style,
        )

    # Có body
    # --------------------------------------------------
    # Xử lý text vs binary
    is_text = _is_likely_text(body)

    if is_text or binary_strategy == "text":
        # Coi như text, decode UTF-8 (nếu fail đã được chặn trong _is_likely_text)
        try:
            body_text = body.decode("utf-8")
        except UnicodeDecodeError:
            # fallback: latin-1 để giữ nguyên byte mapping 0-255
            body_text = body.decode("latin-1")
        # Thêm --data-binary vào curl_tokens TRƯỚC url
        # Hiện tại curl_tokens = ["curl", ...options..., url]
        # Ta cần chèn trước phần url
        url_token = curl_tokens.pop()  # lấy url ra
        curl_tokens += ["--data-binary", body_text, url_token]

        return _format_curl_tokens(
            curl_tokens,
            pretty=pretty,
            continuation_style=continuation_style,
        )

    # Nếu đến đây: body là binary & strategy = "base64"
    # --------------------------------------------------
    b64 = base64.b64encode(body).decode("ascii")

    # Tạo phần `curl ... --data-binary @-` (dùng stdin)
    url_token = curl_tokens.pop()
    curl_tokens += ["--data-binary", "@-", url_token]

    curl_cmd = _format_curl_tokens(
        curl_tokens,
        pretty=pretty,
        continuation_style=continuation_style,
    )
    pipe_prefix = "printf %s " + shlex.quote(b64) + " | base64 -d |"

    if pretty:
        line_continuation = "\\" if continuation_style == "unix" else "`"
        indented_curl_cmd = curl_cmd.replace("\n", "\n  ")
        return f"{pipe_prefix} {line_continuation}\n  {indented_curl_cmd}"

    return f"{pipe_prefix} {curl_cmd}"


def is_jwt_expired(token: str) -> bool:
    """
    Check whether a JWT has expired without verifying its signature.

    Returns:
        True if expired, otherwise False.

    Raises:
        ValueError if the token is malformed or has no valid `exp` claim.
    """
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("JWT must contain exactly three parts")

        encoded_payload = parts[1]
        encoded_payload += "=" * (-len(encoded_payload) % 4)

        decoded_payload = base64.urlsafe_b64decode(encoded_payload)
        payload = json.loads(decoded_payload.decode("utf-8"))

        expiration_timestamp = payload.get("exp")
        if (
            isinstance(expiration_timestamp, bool)
            or not isinstance(expiration_timestamp, (int, float))
        ):
            raise ValueError("JWT does not contain a valid `exp` claim")

        expiration_time = datetime.fromtimestamp(
            expiration_timestamp,
            tz=timezone.utc,
        )

        if time.time() >= expiration_timestamp:
            print(f"Token expired at: {expiration_time:%Y-%m-%d %H:%M:%S UTC}")
            return True

        print(
            "Token is still valid. "
            f"It expires at: {expiration_time:%Y-%m-%d %H:%M:%S UTC}"
        )
        return False

    except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid JWT: {exc}") from exc
