"""Measure HTTP response metadata without collecting paths or payloads."""
from time import monotonic,time_ns
from backend.app.core import devops_metrics,devops_tracing

class MetricsMiddleware:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':
            return await self.app(scope,receive,send)
        # Do not include monitoring traffic itself in user-request metrics.
        path=scope.get('path','')
        if path.endswith('/metrics') or '/admin/devops' in path:
            return await self.app(scope,receive,send)
        start=monotonic();stamp=time_ns();status=0
        devops_metrics.begin()
        async def observe(message):
            nonlocal status
            if message['type']=='http.response.start':status=message['status']
            await send(message)
        try:await self.app(scope,receive,observe)
        except Exception:
            status=500
            raise
        finally:
            # Monitoring failure must never override an application response or exception.
            try:devops_metrics.finish(status,monotonic()-start)
            except Exception:pass
            try:devops_tracing.record_http(status,stamp,time_ns())
            except Exception:pass
