import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from redis import RedisError
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from school_management_system_lite.auth.routers import router as auth_module_routers
from school_management_system_lite.core.config import Settings, get_settings
from school_management_system_lite.core.database.connection import (
    build_db_engine,
    build_session_factory,
)
from school_management_system_lite.core.email_worker import run_email_worker
from school_management_system_lite.core.exceptions.handlers import (
    register_exception_handlers,
)
from school_management_system_lite.core.limiter import limiter
from school_management_system_lite.core.logging import configure_logging
from school_management_system_lite.core.middleware import RequestLoggingMiddleware
from school_management_system_lite.core.redis.client import (
    build_redis_client,
)
from school_management_system_lite.groups.router import router as groups_module_routers
from school_management_system_lite.subjects.router import (
    router as subjects_module_routers,
)
from school_management_system_lite.users.routers import router as users_module_routers

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """
    Initialize and clean up application-wide resources.

    On startup, creates the database engine and Redis client, verifies
    database connectivity, checks Redis availability, initializes the
    database session factory, and starts the email worker.

    Redis is optional. A Redis connection failure is logged and does not
    prevent the application from starting.

    On shutdown, stops the email worker and closes the Redis client and
    database engine. Cleanup errors are logged and do not prevent remaining
    shutdown steps from running.
    """

    settings: Settings = app.state.settings

    logger.info("application_starting", environment=settings.ENVIRONMENT)

    db_engine: AsyncEngine = build_db_engine(settings)
    redis_client: Redis = build_redis_client(settings)

    email_worker_task: asyncio.Task[None] | None = None

    app.state.redis_client = redis_client

    try:
        async with db_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

        logger.info("database_connected")

        try:
            await redis_client.ping()

            app.state.redis_client = redis_client

            logger.info("redis_client_connected")

        except RedisError as exc:
            logger.warning("redis_connection_failed", error=str(exc))

        app.state.db_engine = db_engine
        app.state.session_factory = build_session_factory(db_engine)

        email_worker_task = asyncio.create_task(
            run_email_worker(
                session_factory=app.state.session_factory,
                settings=settings,
            ),
            name="email_worker",
        )

        logger.info("application_ready")

        yield

    finally:
        logger.info("application_shutting_down")

        is_shutdown_completed = True

        if email_worker_task is not None:
            email_worker_task.cancel()

            result = await asyncio.gather(
                email_worker_task,
                return_exceptions=True,
            )

            result = result[0]

            if isinstance(result, BaseException) and not isinstance(
                result, asyncio.CancelledError
            ):
                is_shutdown_completed = False

                logger.error(
                    "worker_shutdown_error",
                    worker=email_worker_task.get_name(),
                    error=str(result),
                    error_type=type(result).__name__,
                )

            logger.info("email_worker_stopped")

        shutdown = (
            ("redis_client", redis_client.aclose, "redis_client_closed"),
            ("db_engine", db_engine.dispose, "db_engine_disposed"),
        )

        for step, close, log in shutdown:
            try:
                await close()

                logger.info(log)

            except Exception as exc:
                is_shutdown_completed = False

                logger.exception("shutdown_step_failed", step=step, error=str(exc))

        if is_shutdown_completed:
            logger.info("application_stopped")


def create_app(settings: Settings | None = None) -> FastAPI:
    """
    Build and configure the FastAPI application.

    1. Resolve application settings once. Explicit settings are used
       in tests; otherwise settings are loaded through get_settings().
    2. Configure application logging.
    3. Create the FastAPI application with the resource lifespan.
    4. Initialize optional shared resources on app.state.
    5. Attach settings to app.state.
    6. Register exception handlers.
    7. Register application routers.

    Database, Redis, and Resend resources are created by the lifespan
    rather than here. Tests that do not run the lifespan must provide
    any required resources on app.state themselves.
    """

    settings = settings or get_settings()

    configure_logging(log_level=settings.LOG_LEVEL)

    app = FastAPI(lifespan=lifespan)

    app.state.redis_client = None
    app.state.limiter = limiter

    # MIDDLEWARES
    app.add_middleware(RequestLoggingMiddleware)

    # EXCEPTIONS
    register_exception_handlers(app)

    # ROUTERS
    app.include_router(auth_module_routers)
    app.include_router(users_module_routers)
    app.include_router(subjects_module_routers)
    app.include_router(groups_module_routers)

    return app


app = create_app()
