from rest_framework import status
from enum import Enum


class ErrorCodes(Enum):
    UNAUTHORIZED = 1
    INVALID_INPUT = 2
    FORBIDDEN = 3
    NOT_FOUND = 4
    VALIDATION_FAILED = 5
    ALREADY_EXISTS = 6
    USER_DOES_NOT_EXIST = 7
    INCORRECT_PASSWORD = 8
    USER_BLOCKED = 9
    ATTEMPT_ALREADY_EXISTS = 10
    OTP_KEY_NOT_FOUND = 11
    INCORRECT_OTP = 12
    OTP_EXPIRED = 13
    OTP_ATTEMPTS_LIMITE = 14
    INVALID_TOKEN = 15
    OTP_NOT_EXPIRED = 16
    NEW_PASSWORD_NOT_MATCH = 17
    OLD_PASSWORD_NOT_MATCH = 18
    PROMOCODE_EXPIRED = 19
    OTP_NOT_FOUND = 20
    PRODUCT_QUANTITY_NOT_ENOUGH = 21
    REFRESH_TOKEN_INVALID = 22
    INTEGRATION_API_KEY_INVALID = 23
    INTEGRATION_INVALID_DATA = 24
    INTEGRATION_IMAGE_DECODE_FAILED = 25
    INTEGRATION_CATEGORY_NOT_FOUND = 26
    INTEGRATION_SUB_CATEGORY_NOT_FOUND = 27
    YANDEX_DELIVERY_ERROR = 28
    INTEGRATION_WAREHOUSE_NOT_FOUND = 29
    INTEGRATION_PRODUCT_NOT_FOUND = 30
    TELEGRAM_OTP_LIMIT = 31
    TELEGRAM_UNAVAILABLE = 32
    TELEGRAM_LINK_NOT_FOUND = 33
    PRO_REQUIRED = 34
    PROJECT_NAME_TAKEN = 35
    PROJECT_HAS_ITEMS = 36
    PROJECT_ITEMS_CONFLICT = 37
    PROJECT_ARCHIVED = 38
    ORDER_CANCELED = 39
    GONE = 40
    ASSISTANT_DISABLED = 41
    ASSISTANT_LIMIT_EXCEEDED = 42
    ASSISTANT_UNAVAILABLE = 43
    ASSISTANT_TOO_FREQUENT = 44
    PHONE_NOT_VERIFIED = 45
    CART_EMPTY = 46
    IKPU_MISSING = 47
    IMAGE_INVALID = 48
    IMAGE_TOO_LARGE = 49
    IMAGE_UNSUPPORTED_TYPE = 50
    IMAGE_LIMIT_EXCEEDED = 51
    ASSISTANT_TIMEOUT = 52
    ROLE_CHANGE_LIMIT = 53
    PROMOCODE_MIN_SUM = 54
    PROMOCODE_FIRST_ORDER_ONLY = 55
    PROMOCODE_TASHKENT_ONLY = 56
    ESTIMATE_ARCHIVED = 57
    ESTIMATE_HAS_PURCHASES = 58


error_messages = {
    1: {"result": "Unauthorized access", "http_status": status.HTTP_401_UNAUTHORIZED},
    2: {"result": "Invalid input provided", "http_status": status.HTTP_400_BAD_REQUEST},
    3: {"result": "Permission denied", "http_status": status.HTTP_403_FORBIDDEN},
    4: {"result": "Resource not found", "http_status": status.HTTP_404_NOT_FOUND},
    5: {"result": "Validate Error", "http_status": status.HTTP_400_BAD_REQUEST},
    6: {"result": "User Already exists", "http_status": status.HTTP_400_BAD_REQUEST},
    7: {"result": "User Does not exist", "http_status": status.HTTP_400_BAD_REQUEST},
    8: {"result": "Incorrect password", "http_status": status.HTTP_400_BAD_REQUEST},
    9: {"result": "User Blocked, Contact admins", "http_status": status.HTTP_400_BAD_REQUEST},
    10: {"result": "You already have 3 attempts, please return after 12 times",
         "http_status": status.HTTP_400_BAD_REQUEST},
    11: {"result": "Otp_key does not exist", "http_status": status.HTTP_400_BAD_REQUEST},
    12: {"result": "incorrect otp_code", "http_status": status.HTTP_400_BAD_REQUEST},
    13: {"result": "OTP key Expired", "http_status": status.HTTP_400_BAD_REQUEST},
    14: {"result": "OTP attempt riched it's limit", "http_status": status.HTTP_400_BAD_REQUEST},
    15: {"result": "Invalid Token", "http_status": status.HTTP_400_BAD_REQUEST},
    16: {"result": "Otp not expired", "http_status": status.HTTP_400_BAD_REQUEST},
    17: {"result": "New password and confirming new passoword fields are not match",
         "http_status": status.HTTP_400_BAD_REQUEST},
    18: {"result": "Old password not match your current password", "http_status": status.HTTP_400_BAD_REQUEST},
    19: {"result": "Promocode expired", "http_status": status.HTTP_400_BAD_REQUEST},
    20: {"result": "Otp not found", "http_status": status.HTTP_400_BAD_REQUEST},
    21: {"result": "Product does not enough in warehouse", "http_status": status.HTTP_400_BAD_REQUEST},
    22: {"result": "Refresh token is invalid or expired", "http_status": status.HTTP_401_UNAUTHORIZED},
    23: {"result": "Invalid integration API key", "http_status": status.HTTP_401_UNAUTHORIZED},
    24: {"result": "Invalid integration data", "http_status": status.HTTP_400_BAD_REQUEST},
    25: {"result": "Failed to decode image", "http_status": status.HTTP_400_BAD_REQUEST},
    26: {"result": "Category not found", "http_status": status.HTTP_404_NOT_FOUND},
    27: {"result": "Sub category not found", "http_status": status.HTTP_404_NOT_FOUND},
    28: {"result": "Yandex Delivery service error", "http_status": status.HTTP_400_BAD_REQUEST},
    29: {"result": "Warehouse not found", "http_status": status.HTTP_404_NOT_FOUND},
    30: {"result": "Product not found", "http_status": status.HTTP_404_NOT_FOUND},
    31: {"result": "Telegram OTP limit reached, try again later", "http_status": status.HTTP_400_BAD_REQUEST},
    32: {"result": "Telegram bot is unavailable", "http_status": status.HTTP_503_SERVICE_UNAVAILABLE},
    33: {"result": "Telegram is not linked", "http_status": status.HTTP_404_NOT_FOUND},
    34: {"result": "Available to PRO accounts only", "http_status": status.HTTP_403_FORBIDDEN},
    35: {"result": "An active project with this name already exists", "http_status": status.HTTP_400_BAD_REQUEST},
    36: {"result": "Project has linked order items, archive it instead", "http_status": status.HTTP_409_CONFLICT},
    37: {"result": "Some items are linked to another project", "http_status": status.HTTP_409_CONFLICT},
    38: {"result": "Project is archived", "http_status": status.HTTP_400_BAD_REQUEST},
    39: {"result": "Order is canceled", "http_status": status.HTTP_400_BAD_REQUEST},
    40: {"result": "Resource was deleted", "http_status": status.HTTP_410_GONE},
    41: {"result": "The assistant is switched off", "http_status": status.HTTP_503_SERVICE_UNAVAILABLE},
    42: {"result": "Daily limit of assistant messages is used up", "http_status": status.HTTP_429_TOO_MANY_REQUESTS},
    43: {"result": "The assistant could not answer, try again later", "http_status": status.HTTP_503_SERVICE_UNAVAILABLE},
    44: {"result": "Too many messages, wait a minute", "http_status": status.HTTP_429_TOO_MANY_REQUESTS},
    45: {"result": "Phone number is not verified, sign in with the SMS code",
         "http_status": status.HTTP_403_FORBIDDEN},
    46: {"result": "No checked products in the cart", "http_status": status.HTTP_400_BAD_REQUEST},
    47: {"result": "Order items without an IKPU code: the order can't be confirmed",
         "http_status": status.HTTP_400_BAD_REQUEST},
    48: {"result": "The file is not a picture or can't be read (the shorter side must be at least 200 px)",
         "http_status": status.HTTP_400_BAD_REQUEST},
    49: {"result": "The picture is too large (10 MB / 40 megapixels at most)",
         "http_status": status.HTTP_413_REQUEST_ENTITY_TOO_LARGE},
    50: {"result": "Unsupported picture type: JPEG, PNG, WEBP, HEIC or HEIF",
         "http_status": status.HTTP_415_UNSUPPORTED_MEDIA_TYPE},
    51: {"result": "Daily limit of searches by a picture is used up", "http_status": status.HTTP_429_TOO_MANY_REQUESTS},
    52: {"result": "The assistant did not answer in time, try again", "http_status": status.HTTP_504_GATEWAY_TIMEOUT},
    53: {"result": "The account type can be changed at most 3 times in 24 hours",
         "http_status": status.HTTP_429_TOO_MANY_REQUESTS},
    54: {"result": "The order is below the minimum sum of the promocode", "http_status": status.HTTP_400_BAD_REQUEST},
    55: {"result": "The promocode is for the first order only", "http_status": status.HTTP_400_BAD_REQUEST},
    56: {"result": "The promocode is for delivery within Tashkent only", "http_status": status.HTTP_400_BAD_REQUEST},
    57: {"result": "Estimate is archived", "http_status": status.HTTP_400_BAD_REQUEST},
    58: {"result": "Estimate has linked purchases, archive it instead", "http_status": status.HTTP_409_CONFLICT},
}


def get_error_message(code):
    return error_messages.get(code, 'Unknown error')
