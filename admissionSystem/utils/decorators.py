import jwt
from jwt.exceptions import InvalidTokenError
from functools import wraps
from django.http import JsonResponse
from django.conf import settings

secret = settings.AUTH_SECRET_KEY  # Your shared secret key

def jwt_authentication_required(view_func):
    """
    Custom decorator for authenticating requests using JWT tokens with symmetric key.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        # Extract the Authorization header
        auth_header = request.headers.get('Authorization')
        print('Secret Key: ', secret)
        print ('Auth Header: ', auth_header)
        if not auth_header or not auth_header.startswith('Bearer '):
            return JsonResponse(
                {'error': 'Authentication credentials were not provided or invalid.'},
                status=401
            )

        token = auth_header.split(' ')[1]  # Extract the token from "Bearer <token>"
        print(token)

        try:
            # Decode the token
            print('Starting Decoding!')
            decoded_token = jwt.decode(
                token,
                secret,
                algorithms=['HS256'],
                options={"verify_aud": False, "require_sub": False, "verify_sub": False, "verify_iat": False},
                leeway=10
            )
            print('Decoded: ', decoded_token)
            
            # Attach the decoded claims to the request (optional, if you want to pass user info)
            request.user = decoded_token
            print('User: ', request.user)
            request.user_id = decoded_token.get("sub")
            # request.rolePermissions = decoded_token.get('rolePermissions', []) 
            # request.department_id = decoded_token.get('department_id', None)
        
            
            return view_func(request, *args, **kwargs)

        except InvalidTokenError as e:
            return JsonResponse({'error': f'Invalid token: {str(e)}'}, status=401)

    return _wrapped_view
