"""Explicit, opt-in OTLP spans. No auto-instrumentation or ambient request context."""
from urllib.parse import urlsplit
from datetime import datetime, timezone
from backend.app.core.config import settings

_provider=None
_tracer=None
_state='not_configured'
_observed_at=None

def status():return _state
def observed_at():return _observed_at

def start_tracing():
    global _provider,_tracer,_state
    if _provider is not None:return
    if not settings.devops_otlp_endpoint:return
    try:
        endpoint=urlsplit(settings.devops_otlp_endpoint)
        if endpoint.scheme!='https' or not endpoint.hostname or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment or endpoint.port not in (None,443):
            raise ValueError('Invalid OTLP endpoint')
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.sampling import TraceIdRatioBased
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExportResult
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        class ObservedExporter(OTLPSpanExporter):
            def export(self, spans):
                global _state,_observed_at
                try:
                    result=super().export(spans)
                except Exception:
                    result=SpanExportResult.FAILURE
                _state='export_succeeded' if result==SpanExportResult.SUCCESS else 'export_failed'
                _observed_at=datetime.now(timezone.utc)
                return result
        headers={'Authorization' :settings.devops_otlp_authorization} if settings.devops_otlp_authorization else {}
        provider=TracerProvider(resource=Resource({'service.name':'jansahayak-api'}),
            sampler=TraceIdRatioBased(settings.devops_trace_sample_rate),shutdown_on_exit=False)
        provider.add_span_processor(BatchSpanProcessor(ObservedExporter(
            endpoint=settings.devops_otlp_endpoint,headers=headers,timeout=3),
            max_queue_size=256,max_export_batch_size=32,schedule_delay_millis=5000,export_timeout_millis=3000))
        _provider=provider;_tracer=provider.get_tracer('jansahayak.infrastructure')
        _state='configured_not_verified'
    except Exception:
        _state='unavailable'

def record_http(status_code,start_ns,end_ns):
    # Independent root spans: never propagate client trace headers, exceptions,
    # route, request IDs, IPs, users, database statements or complaint data.
    if _tracer is None:return
    try:
        from opentelemetry.context import Context
        from opentelemetry.trace import Status,StatusCode
        code=status_code//100 if isinstance(status_code,int) and 200<=status_code<600 else 0
        span=_tracer.start_span('http.server',context=Context(),start_time=start_ns,
            attributes={'http.response.status_class':code})
        try:
            if code==5:span.set_status(Status(StatusCode.ERROR))
        finally:span.end(end_time=end_ns)
    except Exception:pass

def stop_tracing():
    global _provider,_tracer,_state,_observed_at
    provider=_provider;_provider=None;_tracer=None
    if provider:
        try:provider.shutdown()
        except Exception:pass
    _state='not_configured'
    _observed_at=None
