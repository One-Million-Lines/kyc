"""Opt-in Sentry and OpenTelemetry configuration."""
from __future__ import annotations

from fastapi import FastAPI

from .config import settings


def initialize_observability() -> None:
    """Configure exporters before the FastAPI application is created."""
    if settings.SENTRY_DSN:
        import sentry_sdk

        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            environment=settings.SENTRY_ENVIRONMENT,
            release=settings.SENTRY_RELEASE or None,
            traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
            send_default_pii=False,
        )

    if settings.OTEL_EXPORTER_OTLP_ENDPOINT:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased

        endpoint = settings.OTEL_EXPORTER_OTLP_ENDPOINT.rstrip("/")
        if not endpoint.endswith("/v1/traces"):
            endpoint += "/v1/traces"

        provider = TracerProvider(
            resource=Resource.create({"service.name": settings.OTEL_SERVICE_NAME}),
            sampler=ParentBased(TraceIdRatioBased(settings.OTEL_TRACES_SAMPLE_RATE)),
        )
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        trace.set_tracer_provider(provider)


def instrument_app(app: FastAPI) -> None:
    """Add OpenTelemetry request spans without changing endpoint behavior."""
    if not settings.OTEL_EXPORTER_OTLP_ENDPOINT:
        return

    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app)


def capture_exception(exc: BaseException) -> None:
    """Send handled background-task failures to Sentry when configured."""
    if not settings.SENTRY_DSN:
        return

    import sentry_sdk

    sentry_sdk.capture_exception(exc)
