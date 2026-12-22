import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from school_management_system_lite.academics.student_group_assignments.routers import (
    router as student_group_assignment_routers,
)
from school_management_system_lite.academics.student_lifecycle.routers import (
    router as student_lifecycle_routers,
)
from school_management_system_lite.auth.routers import router as auth_module_routers
from school_management_system_lite.core.config import Settings, get_settings
from school_management_system_lite.core.database.connection import (
    build_db_engine,
    build_session_factory,
)
from school_management_system_lite.core.email.worker import run_email_worker
from school_management_system_lite.core.exceptions.handlers import (
    register_exception_handlers,
)
from school_management_system_lite.core.limiter import limiter
from school_management_system_lite.core.logging import configure_logging
from school_management_system_lite.core.middleware import RequestLoggingMiddleware
from school_management_system_lite.core.redis.client import (
    build_redis_client,
)
from school_management_system_lite.emails.router import router as emails_module_routers
from school_management_system_lite.groups.routers import (
    router as groups_module_routers,
)
from school_management_system_lite.subjects.routers import (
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

    The application keeps working when Redis is unreachable.
    A Redis connection failure is logged and does not prevent startup.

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
    Create and configure the FastAPI application.

    Uses the provided settings or loads application settings through
    get_settings(). Configures logging, creates the application with its
    resource lifespan, initializes application state, registers middleware
    and exception handlers, and includes application routers.

    External resources such as the database engine and Redis client are
    initialized by the application lifespan rather than during app creation.
    Tests that do not run the lifespan must provide any required application
    state themselves.
    """

    settings = settings or get_settings()

    configure_logging(log_level=settings.LOG_LEVEL)

    app = FastAPI(lifespan=lifespan)

    app.state.settings = settings
    app.state.redis_client = None
    app.state.limiter = limiter

    # MIDDLEWARES
    app.add_middleware(RequestLoggingMiddleware)

    # EXCEPTIONS
    register_exception_handlers(app)

    # ROUTERS
    app.include_router(auth_module_routers)
    app.include_router(users_module_routers)
    app.include_router(emails_module_routers)
    app.include_router(groups_module_routers)
    app.include_router(subjects_module_routers)
    app.include_router(student_lifecycle_routers)
    app.include_router(student_group_assignment_routers)

    return app


app = create_app()
