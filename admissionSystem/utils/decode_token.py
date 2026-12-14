import jwt
from jwt.exceptions import InvalidTokenError
from django.http import JsonResponse
from django.conf import settings


SECRET_KEY = settings.AUTH_SECRET_KEY  # Your shared secret key
def decode_token(token):
    try:
        decoded_token = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=['HS256'],
            options={"verify_aud": False, "require_sub": False, "verify_sub": False, "verify_iat": False},
            leeway=10
        )
        return decoded_token
    except InvalidTokenError as e:
        return JsonResponse({'error': f'Invalid token: {str(e)}'}, status=401)