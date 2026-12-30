"""Measure HTTP response metadata without collecting paths or payloads."""
import logging
from collections import deque
from time import monotonic,time_ns
from backend.app.core import devops_metrics,devops_tracing
from backend.app.middleware.request_context import request_id_context

logger=logging.getLogger(__name__)


class MetricsMiddleware:
    def __init__(self,app):
        self.app=app
        self.first=True
        self.timings=deque(maxlen=1024)
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':
            return await self.app(scope,receive,send)
        # Do not include monitoring traffic itself in user-request metrics.
        path=scope.get('path','')
        if path.endswith('/metrics') or '/admin/devops' in path:
            return await self.app(scope,receive,send)
        start=monotonic();stamp=time_ns();status=0
        first=self.first
        self.first=False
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
            try:
                route=getattr(scope.get('route'),'path','unmatched')
                duration=(monotonic()-start)*1000
                self.timings.append((route,status,first,duration))
                # Avoid a synchronous log write on every successful fast request.
                correlation=scope.get('state',{}).get('request_id')
                context_token=request_id_context.set(correlation)
                try:
                    logger.log(logging.INFO if first or duration>=500 or status>=400 else logging.DEBUG,
                           'request_timing route=%s status=%d first_request=%s duration_ms=%.1f',
                           route,status,first,duration)
                finally:
                    request_id_context.reset(context_token)
            except Exception:
                pass
            # Monitoring failure must never override an application response or exception.
            try:devops_metrics.finish(status,monotonic()-start)
            except Exception:pass
            try:devops_tracing.record_http(status,stamp,time_ns())
            except Exception:pass
