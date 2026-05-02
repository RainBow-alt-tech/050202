from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from app.redis_client import redis_client
from app.config import settings
import re


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        client_ip = self._get_client_ip(request)
        
        write_endpoints = [
            (r"^/api/auth/(register|login|create-admin)$", "POST"),
            (r"^/api/polls$", "POST"),
            (r"^/api/polls/\d+$", ["PUT", "DELETE"]),
            (r"^/api/vote/\d+$", "POST"),
        ]
        
        is_write_endpoint = False
        path = request.url.path
        method = request.method
        
        for pattern, methods in write_endpoints:
            if re.match(pattern, path):
                if isinstance(methods, str):
                    methods = [methods]
                if method in methods:
                    is_write_endpoint = True
                    break
        
        if is_write_endpoint:
            limit = 10
        else:
            limit = settings.RATE_LIMIT_PER_MINUTE
        
        allowed = await redis_client.rate_limit_check(client_ip, limit, 60)
        
        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "请求过于频繁，请稍后再试"}
            )
        
        response = await call_next(request)
        return response
    
    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        return request.client.host if request.client else "127.0.0.1"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        
        csp = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "img-src 'self' data: https:; "
            "font-src 'self' data: https:; "
            "connect-src 'self';"
        )
        response.headers["Content-Security-Policy"] = csp
        
        return response
